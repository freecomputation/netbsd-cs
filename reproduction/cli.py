#!/usr/pkg/bin/python3.13
"""Save only the pinned port revision and its six prepared source inputs in a new private directory."""
from pathlib import Path
import argparse
import os
import re
import runpy
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
common = runpy.run_path(str(HERE/'prepare.py'))
require, git, digest = (common[k] for k in ('require','git','digest'))
REVISIONS = {
    '9ed49b73e79179cbdc873d0fe10d5c4402563ca0':
        (79,'86a9c3fbc0a6acdbb40d3f9153ff65e1ce15eddaf7836deb4502a08dab2bf644'),
    'ff34cb7b7acbc24ef22e5633742c42a370565140':
        (88,'661438b54df43d4b2e064a65a6c0f32a470b868f3e69f2d67adf78f7002a3720'),
}
PIN = '9898bc6d370354bd8efed302df2661e2d593d8692218918e2e3e328255ce42b0'
SIZE = 1587793920
NAMES = ('upstream','crates','vendor','upstream.toml','netbsd.patch','tokio-netbsd.patch')
FORBIDDEN = {'.git','.netrc','.ssh','.gnupg','credentials.toml','credentials.json','.bash_history','.sh_history'}


def archive(source, target):
    require(source.resolve()==source and source.is_dir(),'Use the prepared work directory before the first build')
    prefixes = [os.fsencode(Path.home())+b'/',os.fsencode(source)]
    files = links = size = 0
    def clean(info):
        nonlocal files,links,size
        name = Path(info.name)
        require(not set(name.parts)&FORBIDDEN and '..' not in name.parts and not name.is_absolute() and
                not re.search(r'[\x00-\x1f\x7f]',info.name),'Unexpected source entry')
        path = source/name
        if info.issym():
            require(not Path(info.linkname).is_absolute() and path.resolve(strict=True).is_relative_to(source),
                    'Unexpected link')
            links+=1
        elif info.isfile():
            size+=info.size
            require(size<=SIZE,'Unexpected source size')
            data = path.read_bytes()
            require(not any(prefix in data for prefix in prefixes),'Private source prefix')
            files+=1
        else:
            require(info.isdir(),'Unexpected archive entry')
        info.uname,info.gname = 'root','wheel'
        info.uid = info.gid = 0
        info.mtime = 1796083200
        info.mode = 0o755 if info.mode&0o111 or info.isdir() else 0o644
        info.pax_headers = {}
        return info
    with tarfile.open(target,'x:',format=tarfile.PAX_FORMAT) as tar:
        for name in NAMES:
            print('Checking',name,flush=True)
            tar.add(source/name,arcname=name,filter=clean)
    require((files,links)==(76558,1),'Unexpected source inventory')


def save(repo, out, saved):
    require(repo.resolve()==repo and repo.is_dir() and out.resolve()==out and not os.path.lexists(out) and
            not out.is_relative_to(repo) and not out.is_relative_to(HERE.parent),'Choose a fresh output outside both checkouts')
    require(out.parent.stat().st_uid==os.getuid() and not out.parent.stat().st_mode&0o022,'Use a protected parent directory')
    def read(*args):
        return git(repo,*args,stdout=subprocess.PIPE,text=True).stdout.strip()
    rev = read('rev-parse','HEAD')
    require(rev in REVISIONS and read('rev-parse','--is-shallow-repository')=='false' and
            not read('status','--porcelain'),'Expected a clean, full checkout of the reviewed port')
    out.mkdir(mode=0o700)
    target = out/'work.tar'
    if saved:
        require(saved.resolve()==saved and saved.is_file() and saved.stat().st_size==SIZE,'Use the original work.tar')
        shutil.copyfile(saved,target)
    else:
        archive(repo/'work',target)
    require(target.stat().st_size==SIZE and digest(target)==PIN,'Prepared inputs differ. Stop before building.')
    (out/'REVISION').write_text(rev+'\n')
    bundle = out/'port.bundle'
    common['bundle'](repo,bundle,rev,*REVISIONS[rev])
    require(read('rev-parse','HEAD')==rev and not read('status','--porcelain'),'Port checkout changed')
    shutil.copyfile(HERE/'artifacts/codex-inputs/rebuild.sh',out/'rebuild.sh')
    with (out/'SHA256').open('x') as f:
        for name in ('REVISION','port.bundle','work.tar','rebuild.sh'):
            value = PIN if name=='work.tar' else digest(out/name)
            print(f'SHA256 ({name}) = {value}',file=f)
    print('Verified source archive',PIN)
    print('Save this manifest digest separately',digest(out/'SHA256'))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('port',type=Path,help='the reviewed codex-netbsd checkout')
    p.add_argument('output',type=Path)
    p.add_argument('--saved',type=Path,help='reuse the exact work.tar instead of archiving prepared inputs')
    args = p.parse_args()
    if os.geteuid()==0 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        p.error('Use an ordinary account with python3.13 -IBS')
    os.umask(0o077)
    try:
        save(args.port.absolute(),args.output.absolute(),args.saved.absolute() if args.saved else None)
    except (ValueError,OSError,tarfile.TarError,subprocess.SubprocessError) as exc:
        sys.exit('Preservation stopped. '+str(exc))
