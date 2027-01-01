#!/usr/pkg/bin/python3.13
"""Restore the disconnected QA harness from a full Git checkout into a fresh private directory."""
import argparse
import bz2
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REFERENCE = runpy.run_path(str(HERE/'qa/record.py'))['REFERENCE']
REV = REFERENCE['revision']
PIN = REFERENCE['bundle']
QUARTER = 'https://cdn.netbsd.org/pub/pkgsrc/packages/NetBSD/x86_64/11.0_2026Q4/'
SETS = 'https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.1/amd64/binary/sets/'
ENV = {'PATH':'/usr/pkg/bin:/usr/bin:/bin:/usr/sbin:/sbin','LC_ALL':'C','TZ':'UTC','HOME':'/nonexistent',
       'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_ALLOW_PROTOCOL':'file',
       'GIT_NO_REPLACE_OBJECTS':'1','GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    require(path.is_file() and not path.is_symlink(), 'Expected a regular file '+path.name)
    with path.open('rb') as src:
        return hashlib.file_digest(src,'sha256').hexdigest()


def git(repo, *args, **opts):
    return subprocess.run(['git','-C',repo,*args],check=True,env=ENV,**opts)


def bundle(repo, target, revision=REV, objects=REFERENCE['objects'], pin=PIN):
    require(re.fullmatch('[0-9a-f]{40}',revision),'Expected a full commit ID')
    names = git(repo,'rev-list','--objects','--no-object-names',revision,stdout=subprocess.PIPE).stdout.splitlines()
    require(len(set(names))==len(names)==objects and all(re.fullmatch(b'[0-9a-f]{40}',s) for s in names),
            'Use the full history of the recorded revision')
    ordered = b'\n'.join(sorted(names))+b'\n'
    # Discard the source checkout's existing pack order, delta and compression choices.
    data = git(repo,'pack-objects','--stdout','--threads=1',input=ordered,stdout=subprocess.PIPE).stdout
    with tempfile.TemporaryDirectory() as tmp:
        git(tmp,'init','--bare','--object-format=sha1','-q')
        git(tmp,'unpack-objects','-q',input=data)
        with target.open('xb') as dst:
            dst.write(('# v2 git bundle\n'+revision+' HEAD\n\n').encode('ascii'))
            dst.flush()
            git(tmp,'pack-objects','--stdout','--no-reuse-object','--no-reuse-delta','--window=0',
                '--threads=1','--compression=0','--no-use-bitmap-index',input=ordered,stdout=dst)
        require(digest(target)==pin,'Unexpected canonical source bundle')
        git(tmp,'bundle','verify',target,stdout=subprocess.PIPE)
        git(tmp,'fsck','--strict','--no-progress',revision)


def materialize(dest, source, base_set):
    qa = dest/'qa'
    kit = dest/'artifacts'
    (qa/'inputs').mkdir(parents=True)
    (qa/'guest').mkdir()
    (kit/'quarterly').mkdir(parents=True)
    for name in ('run.py','record.py','test.py','verify-target.py','qemu.py','qemu-files.tsv','README.md','inputs/SHA256'):
        shutil.copyfile(HERE/'qa'/name,qa/name)
    for script in (HERE/'qa/guest').glob('*.sh'):
        shutil.copyfile(script,qa/'guest'/script.name)
    for name in ('REVISION','SHA256.raw','build-info.json','quarterly.py'):
        shutil.copyfile(HERE/'artifacts'/name,kit/name)
    bundle(HERE.parent,qa/'inputs/netbsd-cs.bundle')
    runner = runpy.run_path(str(qa/'run.py'))
    ledger = runpy.run_path(str(kit/'quarterly.py'))
    require(runner['BUNDLE']==PIN and runner['REV']==REV,'Wrong runner revision')

    def take(path, url, pin, limit):
        if source:
            original = source/path.relative_to(dest)
            require(original.is_file() and not original.is_symlink() and original.stat().st_size<=limit,
                    'Missing or invalid saved input '+path.name)
            shutil.copyfile(original,path)
        else:
            subprocess.run(['curl','-q','--proto','=https','--proto-redir','=https','--location','--max-redirs','3',
                            '--max-filesize',str(limit),'--max-time','300','--fail','--show-error','--silent',
                            '--output',path,url],env=ENV,check=True)
        require(path.stat().st_size<=limit and digest(path)==pin,'Changed input '+path.name)

    index = kit/'quarterly/SHA512.bz2'
    take(index,QUARTER+'SHA512.bz2',ledger['INDEX'],4000000)
    records = ledger['records'](bz2.decompress(index.read_bytes()),512)
    for name,pin in runner['TERMINAL'].items():
        path = qa/'inputs'/name
        take(path,QUARTER+'All/'+name,pin,1000000)
        require(hashlib.sha512(path.read_bytes()).hexdigest()==records[name],'Quarterly checksum mismatch')
    if base_set:
        path = kit/'seed/cache/sets/base.tar.xz'
        path.parent.mkdir(parents=True)
        take(path,SETS+path.name,runner['BASE'],64000000)
    files = sorted(p for p in dest.rglob('*') if p.is_file())
    (qa/'SHA256').write_text(''.join(f'SHA256 ({os.path.relpath(p,qa)}) = {digest(p)}\n' for p in files))
    subprocess.run(['cksum','-a','SHA256','-c','SHA256'],env=ENV,cwd=qa,check=True)
    subprocess.run([sys.executable,'-IBS','test.py'],env=ENV,cwd=qa,check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='new directory outside the repository')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--saved',type=Path,help='offline input root containing qa/inputs and artifacts/quarterly')
    group.add_argument('--download',action='store_true',help='download just the pinned QA inputs with curl')
    parser.add_argument('--with-base',action='store_true',help='include the NetBSD base archive for refusal testing')
    args = parser.parse_args()
    require(os.geteuid()!=0 and os.uname().sysname=='NetBSD' and sys.flags.isolated and
            sys.flags.no_site and sys.flags.dont_write_bytecode,'Run as an ordinary NetBSD user with python3.13 -IBS')
    os.umask(0o077)
    out = args.output.absolute()
    require(out==out.resolve() and not out.is_relative_to(HERE.parent) and not os.path.lexists(out),
            'Choose a fresh canonical path outside the checkout')
    out.mkdir(mode=0o700)
    materialize(out,args.saved,args.with_base)
    print('QA workspace verified at',out)


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as exc:
        sys.exit('Preparation incomplete. '+str(exc))
