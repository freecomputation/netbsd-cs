#!/usr/pkg/bin/python3.13
"""Rebuild the reviewed installer from a full checkout and 836 verified local inputs."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
common = runpy.run_path(str(HERE/'prepare.py'))
require, digest, revision = (common[k] for k in ('require','digest','REV'))
CACHE = common['REFERENCE']['cache']
VERIFIER = '72e5c22a806cbb38f537132309716b09340cbaccb8ee6e2238405ebecbe587bc'
OUTPUTS = common['REFERENCE']['outputs']
# Copy just these regular members. Never execute package hooks.
MEMBERS = {
    'gpgv':('gnupg2-2.5.25','bin/gpgv'),
    'lib/libgcrypt.so.20':('libgcrypt-1.12.5','lib/libgcrypt.so.20.9.0'),
    'lib/libgpg-error.so.0':('libgpg-error-1.62','lib/libgpg-error.so.0.43.0'),
    'lib/libassuan.so.9':('libassuan-3.0.2','lib/libassuan.so.9.0.2'),
    'lib/libnpth.so.0':('npth-1.8','lib/libnpth.so.0.3.0'),
}
WRAPPER = '''#!/bin/sh
# Private local verification tools for NetBSD 11.1 amd64.
set -eu
base=$(CDPATH= cd "$(dirname "$0")/.." && pwd -P)
export GNUPGHOME="$base/home" LD_LIBRARY_PATH="$base/lib"
exec "$base/gpgv" "$@"
'''


def directory(p):
    st = p.lstat()
    require(p.is_dir() and not p.is_symlink() and st.st_uid in (0,os.geteuid()) and
            not st.st_mode & 0o022, 'Unsafe directory '+p.name)


def manifest(base, files):
    return ''.join(f'SHA256 ({key}) = {digest(base/key)}\n' for key in files).encode('ascii')


def inputs(base):
    directory(base)
    groups = ('sets','src','auth','audit','pkg','books','projects','tools')
    require({p.name for p in base.iterdir()}==set(groups), 'Expected exactly the eight cache directories')
    paths = []
    for group in groups:
        directory(base/group)
        for f in (base/group).iterdir():
            require(re.fullmatch(r'[A-Za-z0-9_+.\-]+', f.name) and f.is_file() and not f.is_symlink() and
                    f.stat().st_uid in (0,os.geteuid()) and not f.stat().st_mode & 0o022, 'Unexpected cache entry')
            paths.append(group+'/'+f.name)
    require(len(paths)==836, 'Expected 836 build inputs')
    data = manifest(base,sorted(paths))
    require(hashlib.sha256(data).hexdigest()==CACHE, 'The cache differs from the reviewed version')
    return data


def working_copy(source, target, rows):
    # The native builder hard-links inputs into its staging tree on the same filesystem.
    require(hashlib.sha256(rows).hexdigest()==CACHE,'Unexpected cache manifest')
    target.mkdir(mode=0o700)
    for line in rows.decode('ascii').splitlines():
        name,pin = line[8:].split(') = ')
        dest = target/name
        dest.parent.mkdir(mode=0o700,exist_ok=True)
        shutil.copyfile(source/name,dest,follow_symlinks=False)
        require(digest(dest)==pin and dest.stat().st_nlink==1,'Changed input '+name)


def verifier(base, out):
    print('Isolated replay only. The frozen audit flags the archived GnuPG package.',flush=True)
    out.mkdir(mode=0o700)
    for name in ('bin','lib','home'):
        (out/name).mkdir()
    lines = ['file\tpackage\tmember\tarchive_sha256\n']
    for key,(pkg,member) in MEMBERS.items():
        src = base/'pkg'/(pkg+'.tgz')
        lines.append(f'{key}\t{pkg}\t{member}\t{digest(src)}\n')
        with tarfile.open(src,'r|xz',stream=True) as archive:
            for item in archive:
                if item.name==member:
                    require(item.isfile() and 0<item.size<2**24, 'Invalid verifier member')
                    with archive.extractfile(item) as data,(out/key).open('xb') as dest:
                        shutil.copyfileobj(data,dest)
        require((out/key).is_file(),'Missing verifier member')
    (out/'SOURCES.tsv').write_text(''.join(lines))
    (out/'bin/gpgv').write_text(WRAPPER)
    names = ['bin/gpgv','gpgv',*sorted(k for k in MEMBERS if k.startswith('lib/')),'SOURCES.tsv']
    (out/'SHA256').write_bytes(manifest(out,names))
    require(digest(out/'SHA256')==VERIFIER,'Unexpected archived verifier')
    for exe in ('gpgv','bin/gpgv'):
        (out/exe).chmod(0o700)


def rebuild(cache, out, archived, check_only):
    require(all(p==p.resolve() and re.fullmatch(r'/[A-Za-z0-9+_./-]+',str(p)) for p in (cache,out)),
            'Use simple canonical paths')
    require(not out.is_relative_to(HERE.parent) and not out.is_relative_to(cache) and not os.path.lexists(out),
            'Choose a new directory outside the cache and checkout')
    directory(out.parent)
    rows = inputs(cache)
    print('All 836 input paths and hashes match.',flush=True)
    env = dict(common['ENV'],PATH='/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/X11R7/bin',
               PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
    require(archived or shutil.which('gpgv',path=env['PATH']), 'A maintained gpgv is required by default')
    out.mkdir(mode=0o700)
    (out/'cache.SHA256').write_bytes(rows)
    if archived:
        verifier(cache,out/'verification')
        env['PATH'] = str(out/'verification/bin')+':'+env['PATH']
    bundle = out/'netbsd-cs.bundle'
    common['bundle'](HERE.parent,bundle)
    def run(*args):
        subprocess.run(args,env=env,cwd=out,check=True)
    run('git','clone','--quiet','--template=',bundle,'source')
    run('git','-C','source','fsck','--strict','--no-progress')
    head = subprocess.check_output(['git','rev-parse','HEAD'],cwd=out/'source',env=env,text=True)
    require(head==revision+'\n','Wrong checkout')
    builder = out/'source/build/native/workstation.py'
    if check_only:
        run(sys.executable,'-Bu',builder,'verify',cache,out/'checked')
        return
    image = out/'image'
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        working = Path(tmp)/'cache'
        working_copy(cache,working,rows)
        run(sys.executable,'-Bu',builder,'build',working,image)
    for name,pin in OUTPUTS.items():
        require(digest(image/name)==pin,'Output differs for '+name)
    run(sys.executable,'-IBS',out/'source/tests/inspect-catalog.py',image/'offline.tar',revision)
    run(sys.executable,'-IBS',HERE/'artifacts/inventory.py',image/'offline',out/'catalog')
    run('diff','-qr',image/'offline/guide',out/'catalog')
    print('Rebuilt the exact installer at',image/'netbsd-cs.img')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path,help='original seed/cache or a recovered cache')
    parser.add_argument('output',type=Path,help='new directory in a protected location')
    parser.add_argument('--check-only',action='store_true',help='verify inputs, source and signatures without building')
    parser.add_argument('--archived-verifier',action='store_true',help='use flagged GnuPG from the verified cache in isolation')
    args = parser.parse_args()
    require(os.geteuid()!=0 and os.uname()[:1]==('NetBSD',) and os.uname().release=='11.1' and
            os.uname().machine=='amd64' and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
            'Use an ordinary NetBSD 11.1 amd64 account with python3.13 -IBS')
    os.umask(0o077)
    rebuild(args.cache.absolute(),args.output.absolute(),args.archived_verifier,args.check_only)


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError,tarfile.TarError,subprocess.SubprocessError) as exc:
        sys.exit('Recovery stopped. '+str(exc))
