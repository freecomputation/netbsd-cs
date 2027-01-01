"""Exercise lc between a disposable NetBSD snapshot and a private Linux test guest."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import runpy
import subprocess
import time

HERE = Path(__file__).resolve().parent
peer = runpy.run_path(str(HERE/'peer.py'))
require = peer['require']
WIRE = ',addr.type=unix,addr.path=wire'
overlay = runpy.run_path(str(HERE/'overlay.py'))
guest = overlay['guest']
SMOKE = "su -l student -c 'cd lc && PATH=$PWD:$PATH make smoke'"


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
    base,env = overlay['machine'](qa,work,args.qemu_root)
    if args.qemu_root:
        require(qa['digest'](args.qemu_root/'share/qemu/linuxboot_dma.bin')==
                '9c49e255340c78fc12e54ed043462bca02fb7fca29b7cfab62ff88a5344b6950','Unexpected emulator firmware')
    cmd = base+overlay['drive'](disk)+['-netdev','stream,id=lab,server=off'+WIRE+',reconnect-ms=1000',
              '-device','e1000,netdev=lab,romfile=','-drive','file=client.tar,format=raw,if=ide,index=1,snapshot=on']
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
    with overlay['session'](args) as (qa,disk,root,keys):
        work = root/'private'
        peer['build'](args.client.absolute(),work,args.cache.resolve(strict=True))
        trial(args,qa,disk,work,keys)
    print('PASS isolated connection, interrupted stream and explicit reconnect')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('client','cache','tools','guest'):
        p.add_argument(name,type=Path)
    p.add_argument('--qemu-root',type=Path)
    run(p.parse_args())
