"""Share a stopped QA disk with a temporary QEMU instance in snapshot mode only."""
from contextlib import contextmanager
from pathlib import Path
import fcntl
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
target = runpy.run_path(str(HERE/'qa/verify-target.py'))
require = target['require']
MACHINE = ['-no-user-config','-accel','tcg','-machine','pc','-cpu','max','-m','1536',
           '-nic','none','-display','none','-monitor','none','-parallel','none','-serial','stdio',
           '-no-reboot','-object','rng-random,filename=/dev/urandom,id=entropy',
           '-device','virtio-rng-pci,rng=entropy']


def runner(tools, tmp):
    # Only the two pinned terminal archives come from the saved tools. Never
    # execute Python or trust a reference record from that directory.
    inputs = tools/'qa/inputs'
    (tmp/'qa/inputs').mkdir(parents=True)
    (tmp/'artifacts').mkdir()
    for name in ('qa/run.py','qa/record.py','artifacts/REVISION','artifacts/SHA256.raw','artifacts/build-info.json'):
        shutil.copyfile(HERE/name,tmp/name)
    qa = runpy.run_path(str(tmp/'qa/run.py'))
    for name, pin in qa['TERMINAL'].items():
        src = inputs/name
        require(src==src.resolve() and 0<qa['plain'](src).st_size<2**20,'Invalid terminal archive')
        dst = tmp/'qa/inputs'/name
        shutil.copyfile(src,dst)
        require(qa['digest'](dst)==pin,'Unexpected terminal archive')
    return qa


@contextmanager
def session(args):
    require(os.geteuid()!=0 and os.uname().sysname=='NetBSD' and sys.flags.isolated and
            sys.flags.no_site and sys.flags.dont_write_bytecode,'Use an ordinary NetBSD user and python3.13 -IBS')
    os.umask(0o077)
    vm = args.guest.absolute()
    require(vm==vm.resolve() and re.fullmatch(r'/[A-Za-z0-9./_+-]+/vm-[0-9]+',str(vm)) and
            not vm.is_relative_to(HERE.parent),'Expected stopped vm-N outside Git')
    target['private'](vm.parent)
    with target['stopped'](vm) as fd, tempfile.TemporaryDirectory(dir=vm.parent) as tmp:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        root = Path(tmp)
        qa = runner(args.tools.resolve(strict=True),root/'tools')
        passed = vm/'cold.passed'
        qa['plain'](passed,41,True)
        require(passed.read_bytes()==(qa['REV']+'\n').encode(),'Expected the current cold boot test')
        yield qa,vm/'target.raw',root,qa['credentials'](vm,False)


def machine(qa, work, prefix):
    env = dict(qa['ENV'],HOME=str(work),TMPDIR=str(work))
    base = ['qemu-system-x86_64']
    if prefix:
        root = prefix.resolve(strict=True)
        require(re.fullmatch('/[A-Za-z0-9./_+-]+',str(root)),'Use a simple QEMU path')
        exe = root/'bin/qemu-system-x86_64'
        qa['plain'](exe)
        env['LD_LIBRARY_PATH'] = str(root/'lib')+':/usr/X11R7/lib'
        base = [str(exe),'-L',str(root/'share/qemu')]
    return base+MACHINE,env


def drive(disk):
    return ['-drive',f'file={disk},format=raw,if=ide,index=0,snapshot=on','-boot','order=c,strict=on']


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
