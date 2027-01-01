"""Run offline component checks with pinned inputs and disposable workspaces."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OS = ROOT/'research/operating-systems'
NATIVE = ROOT/'build/native'
PROJECTS = {name:(rev,pin) for name,rev,pin in
            (s.split() for s in (NATIVE/'revisions.txt').read_text().splitlines())}
TOOLS = {name:pin for pin,name in (s.split() for s in (NATIVE/'components.txt').read_text().splitlines())}


def source(path):
    if path.resolve()!=path or not path.is_file():
        raise ValueError('Expected a regular file '+path.name)
    return path.open('rb')


def check(src, pin):
    if hashlib.file_digest(src,'sha256').hexdigest()!=pin:
        raise ValueError('Unexpected input '+Path(src.name).name)


def trial(cache, tmp):
    env = dict(PATH='/usr/pkg/bin:/usr/bin:/bin:/usr/sbin:/sbin',HOME=str(tmp),TMPDIR=str(tmp),LC_ALL='C',TZ='UTC')
    def run(*args, cwd=tmp):
        subprocess.run(args,env=env,cwd=cwd,check=True)
    for name in ('lc','mt7921u'):
        revision,pin = PROJECTS[name]
        src = cache/'projects'/(name+'.tar')
        with source(src) as stream:
            check(stream,pin)
            stream.seek(0)
            with tarfile.open(fileobj=stream,mode='r:') as tar:
                if tar.pax_headers.get('comment')!=revision or any(not (m.isdir() or m.isfile()) for m in tar):
                    raise ValueError('Unexpected project archive')
                tar.extractall(tmp/name,filter='data')
    run('make','test-client',cwd=tmp/'lc')
    run('sh','tools/install-firmware.sh','--check',cwd=tmp/'mt7921u')
    run('sh','tests/run.sh',cwd=tmp/'mt7921u')
    for make in ('make','gmake'):
        work = tmp/make
        work.mkdir()
        run('sh',OS/'material.sh',work)
        run(make,'check',cwd=work/'labs')
    bad = tmp/'incorrect'
    bad.write_text('#!/bin/sh\nexec tr a b\n')
    bad.chmod(0o700)
    test = subprocess.run(['sh',OS/'check-copy.sh',bad],env=env,cwd=tmp,capture_output=True)
    if test.returncode!=1 or b'differ' not in test.stdout+test.stderr:
        raise ValueError('Expected the copy check to detect changed data')
    print('Intentional corruption detected.',flush=True)
    worker = tmp/'theseus-ccm'
    with source(cache/'tools'/worker.name) as src,worker.open('xb') as dst:
        shutil.copyfileobj(src,dst)
    with worker.open('rb') as src:
        check(src,TOOLS[worker.name])
    worker.chmod(0o500)
    for lab in ('insertion','paths','priority','machine','threads','frames','paging','checkpoint'):
        run('sh',ROOT/'libexec/cs-experiment',ROOT,lab,tmp,worker,tmp)
        print('Passed',lab,flush=True)


if __name__=='__main__':
    if len(sys.argv)!=2 or os.geteuid()==0 or os.uname().sysname!='NetBSD':
        raise SystemExit('Use an ordinary NetBSD account with python3.13 -IBS components.py CACHE')
    os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory() as work:
            trial(Path(sys.argv[1]).resolve(strict=True),Path(work))
    except (ValueError,OSError,tarfile.TarError,subprocess.SubprocessError) as exc:
        sys.exit('Component checks stopped. '+str(exc))
