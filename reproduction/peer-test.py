"""Exercise lc between a disposable NetBSD snapshot and a private Linux test guest."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import fcntl
import os
import re
import runpy
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
peer = runpy.run_path(str(HERE/'peer.py'))
require = peer['require']
WIRE = ',addr.type=unix,addr.path=wire'
MACHINE = ['-no-user-config','-accel','tcg','-machine','pc','-cpu','max','-m','1536',
           '-nic','none','-display','none','-monitor','none','-parallel','none','-serial','stdio',
           '-no-reboot','-object','rng-random,filename=/dev/urandom,id=entropy',
           '-device','virtio-rng-pci,rng=entropy']
SMOKE = "su -l student -c 'cd lc && PATH=$PWD:$PATH make smoke'"


@contextmanager
def guest(work, cmd, env, stderr):
    with subprocess.Popen(cmd,cwd=work,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=stderr,bufsize=0) as proc:
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=90)


@contextmanager
def linux(work, base, env):
    wire = work/'wire'
    cmd = base+['-netdev','stream,id=lab,server=on'+WIRE,
                '-device','virtio-net-pci,netdev=lab,romfile=,mac=52:54:00:12:34:88',
                '-kernel','vmlinuz-virt','-initrd','guest.cpio','-append',
                'console=ttyS0,115200 rdinit=/init noapic quiet panic=1']
    with guest(work,cmd,env,subprocess.STDOUT) as proc:
        import selectors
        data = b''
        end = time.monotonic()+900
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout,selectors.EVENT_READ)
            while b'LC-GUEST-READY' not in data:
                require(time.monotonic()<end and len(data)<2**20,'Linux startup stalled')
                if sel.select(1):
                    chunk = proc.stdout.read(8192)
                    if not chunk:
                        reason = 'guest init' if b'LC-GUEST-FAILED' in data else 'emulator or kernel'
                        raise RuntimeError('Linux startup failed during '+reason)
                    data += chunk
        require(wire.is_socket() and all(token in data for token in
                (b'Ran 9 tests',b'LC-GUEST-CONTRACT-PASS',b'LC-GUEST-PRIVILEGE-PASS')),
                'Missing guest checks')
        print('Linux ready. Nine tests passed and privileged execution was refused.',flush=True)
        yield
        proc.stdin.write(b'halt\n')
        proc.communicate(timeout=120)
        require(proc.returncode==0,'Linux shutdown failed')
    if wire.is_socket():
        wire.unlink()


def connect(c):
    c.login('root')
    c.test('ifconfig wm0 inet 192.0.2.1 netmask 255.255.255.252 up')
    c.test('umask 077 && mkdir /tmp/keys && cd /tmp/keys && tar -xf /dev/rwd1d')
    c.test('cd /tmp/keys && mkdir -m 700 /home/student/.ssh && mv id_ed25519 known_hosts config /home/student/.ssh && chown -R student /home/student/.ssh')
    c.test('cd /tmp/keys && mkdir /home/student/lc && tar -xf lc.tar -C /home/student/lc && chown -R student /home/student/lc')
    c.test('cmp /home/student/lc/lc /usr/local/share/netbsd-cs/offline/projects/lc/lc')
    c.test("su -l student -c 'cd lc && make test-client'")
    c.test(SMOKE,'PASS fixed strings and no-match status')
    c.enter("su -l student -c 'cd lc || exit 1; (dd if=/dev/zero bs=65536 count=4096 2>/dev/null | "
            "timeout -k 5 180 ./lc run cat >partial 2>diagnostic; echo $? >result) & pid=$!; "
            "while test ! -s partial && kill -0 $pid 2>/dev/null; do sleep 1; done; "
            "test -s partial && echo RECEIVING; wait $pid'")
    c.wait(r'\nRECEIVING(?:\n|$)',200)


def trial(args, qa, disk, work, keys):
    pyte = qa['terminal'](work/'terminal')
    env = dict(qa['ENV'],HOME=str(work),TMPDIR=str(work))
    base = ['qemu-system-x86_64']
    if args.qemu_root:
        root = args.qemu_root.resolve(strict=True)
        require(re.fullmatch('/[A-Za-z0-9./_+-]+',str(root)),'Use a simple QEMU path')
        qa['plain'](root/'share/qemu/linuxboot_dma.bin')
        env['LD_LIBRARY_PATH'] = str(root/'lib')+':/usr/X11R7/lib'
        base = [str(root/'bin/qemu-system-x86_64'),'-L',str(root/'share/qemu')]
    base += MACHINE
    cmd = base+['-netdev','stream,id=lab,server=off'+WIRE+',reconnect-ms=1000','-device','e1000,netdev=lab,romfile=',
                '-drive',f'file={disk},format=raw,if=ide,index=0,snapshot=on',
                '-drive','file=client.tar,format=raw,if=ide,index=1,snapshot=on','-boot','order=c,strict=on']
    with (work/'client.log').open('xb') as log, (work/'client.err').open('xb') as err:
        with guest(work,cmd,env,err) as proc:
            c = qa['Console'](proc,pyte,work,keys,log,'peer')
            try:
                with linux(work,base,env):
                    connect(c)
                c.wait(r'\n#$',300)
                c.test('cd /home/student/lc && test "$(cat result)" = 255 && test -s diagnostic && test -s partial && test "$(wc -c <partial)" -lt 268435456')
                with linux(work,base,env):
                    c.test(SMOKE,'PASS fixed strings and no-match status')
                    c.enter('poweroff')
                    c.finish()
            finally:
                c.close()


def run(args):
    require(os.geteuid()!=0 and os.uname().sysname=='NetBSD' and sys.flags.isolated and
            sys.flags.no_site and sys.flags.dont_write_bytecode,'Use an ordinary NetBSD user and python3.13 -IBS')
    os.umask(0o077)
    runner = args.tools.resolve(strict=True)/'qa/run.py'
    require(runner.read_bytes()==(HERE/'qa/run.py').read_bytes(),'Prepare matching QA tools first')
    qa = runpy.run_path(str(runner))
    vm = args.guest.absolute()
    require(vm==vm.resolve() and re.fullmatch(r'/[A-Za-z0-9./_+-]+/vm-[0-9]+',str(vm)) and
            not any(os.path.lexists(vm/n) for n in ('control','monitor')),'Expected stopped vm-N')
    qa['owned'](vm.parent)
    qa['owned'](vm)
    disk = vm/'target.raw'
    before = qa['plain'](disk,48*1024**3,True)
    keys = qa['credentials'](vm,False)
    with disk.open('rb') as fd, tempfile.TemporaryDirectory(dir=vm.parent) as tmp:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        work = Path(tmp)/'private'
        peer['build'](args.client.absolute(),work,args.cache.resolve(strict=True))
        trial(args,qa,disk,work,keys)
        after = qa['plain'](disk,before.st_size,True)
        require(os.path.samestat(before,after) and before.st_mtime_ns==after.st_mtime_ns,'Disk changed')
    print('PASS isolated connection, interrupted stream and explicit reconnect')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('client','cache','tools','guest'):
        p.add_argument(name,type=Path)
    p.add_argument('--qemu-root',type=Path)
    run(p.parse_args())
