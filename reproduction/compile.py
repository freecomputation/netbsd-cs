"""Rebuild the four local image inputs without downloads, installation or access to host boot files."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
restore = runpy.run_path(str(HERE/'restore.py'))
common = restore['common']
require, digest = common['require'], common['digest']
KIT = '41b0f9ce2d0f600e62a59c9315d5b61d6aaa256703763266cd84ce122fca3660'
MEDIA = 'codex-media.tar.gz'
TOOLS = {'theseus-ccm','netbsd.mt7921u','netbsd.mt7921u-probe',MEDIA}
GROUPS = {'sets','src','auth','audit','pkg','books','projects','tools'}


def stage(downloads, cache, pins):
    restore['directory'](downloads)
    require({p.name for p in downloads.iterdir()}==GROUPS and set(pins)==TOOLS,'Unexpected cache or tool list')
    cache.mkdir()
    count = total = 0
    for group in sorted(GROUPS):
        folder = downloads/group
        restore['directory'](folder)
        (cache/group).mkdir()
        if group=='tools':
            continue  # Never take a local build from the input cache.
        for path in folder.iterdir():
            count += 1
            total += path.lstat().st_size
            require(count<=832 and total<=6*1024**3,'Oversize download tree')
            require(re.fullmatch('[A-Za-z0-9_+.-]+',path.name) and path.is_file() and not path.is_symlink(),
                    'Expected a regular download')
            shutil.copyfile(path,cache/group/path.name)
    names = sorted(p.relative_to(cache).as_posix() for p in cache.glob('*/*'))
    require(len(names)==832,'Expected 832 downloads, including the generated package summary')
    # The tools directory sorts last. Check the complete expected manifest before executing any inputs.
    data = restore['manifest'](cache,names)
    data += ''.join(f'SHA256 (tools/{key}) = {pins[key]}\n' for key in sorted(pins)).encode('ascii')
    require(hashlib.sha256(data).hexdigest()==restore['CACHE'],'Unrecognized downloads or component pins')
    print('Verified all 832 inputs and the four expected output hashes.',flush=True)


def install_file(path, cache, pins):
    target = cache/'tools'/path.name
    require(path.name in pins and not os.path.lexists(target) and digest(path)==pins[path.name],
            'Unexpected output '+path.name)
    shutil.copyfile(path,target)
    require(digest(target)==pins[path.name],'Changed output during copy')


def kit_check(kit):
    restore['directory'](kit)
    rows = restore['manifest'](kit,('REVISION','port.bundle','work.tar','rebuild.sh'))
    require(digest(kit/'SHA256')==KIT and hashlib.sha256(rows).hexdigest()==KIT,'Wrong CLI input kit')


def compile_all(args):
    out = args.output
    cli = args.cli_kit or args.cli_archive
    for path in (out,args.downloads,cli):
        require(re.fullmatch('/[A-Za-z0-9+_./-]+',str(path)) and path.resolve()==path and
                not path.is_relative_to(HERE.parent),'Use canonical absolute paths outside Git')
    require(not os.path.lexists(out) and not out.is_relative_to(args.downloads) and
            not out.is_relative_to(cli),'Use a separate new output')
    parent = out.parent.stat()
    require(parent.st_uid==os.geteuid() and not parent.st_mode & 0o077,'Use a private parent you own')
    out.mkdir(mode=0o700)
    home = out/'home'
    home.mkdir()
    env = dict(common['ENV'], HOME=str(home), JOBS=str(args.jobs), PYTHONDONTWRITEBYTECODE='1',
               PATH='/usr/pkg/bin:/usr/pkg/sbin:/usr/bin:/bin:/usr/sbin:/sbin:/usr/X11R7/bin')
    def run(*cmd):
        subprocess.run(cmd,env=env,cwd=out,check=True)
    if args.cli_kit:
        run('sh',HERE/'cli-test.sh','--preflight',out)
    bundle = out/'source.bundle'
    common['bundle'](HERE.parent,bundle)
    run('git','clone','-q','--template=',bundle,'source')
    native = out/'source/build/native'
    pins = {name:sha for sha,name in (row.split() for row in (native/'components.txt').read_text().splitlines())}
    cache = out/'cache'
    stage(args.downloads,cache,pins)
    if args.cli_kit:
        kit_check(cli)
    else:
        require(cli.name==MEDIA,'Use the pinned codex-media.tar.gz')
        install_file(cli,cache,pins)
        print('Reused a separately verified CLI archive. Rust compilation skipped.',flush=True)
    for action in ('theseus','kernels'):
        dest = out/action
        run(sys.executable,'-Bu',native/'rebuild-tools.py',action,cache,dest)
        for path in sorted((dest/'out').iterdir()):
            install_file(path,cache,pins)
    if args.cli_kit:
        port = out/'port'
        run('sh',cli/'rebuild.sh',port)
        run('sh',HERE/'cli-test.sh',port)
        install_file(port/'out'/MEDIA,cache,pins)
    (out/'cache.SHA256').write_bytes(restore['inputs'](cache))
    print('All 836 inputs match. Use restore.py with',cache)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('downloads',type=Path,help='completed native fetch or a saved seed/cache')
    p.add_argument('output',type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--cli-kit',type=Path,help='compile Rust using the five verified files from cli.py')
    mode.add_argument('--cli-archive',type=Path,help='skip Rust and supply the exact archive from another build')
    p.add_argument('--jobs',type=int,default=1)
    args = p.parse_args()
    if (os.geteuid()==0 or os.uname().sysname!='NetBSD' or os.uname().release!='11.1' or
            os.uname().machine!='amd64' or args.jobs<1 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode)):
        p.error('Use an ordinary NetBSD 11.1 amd64 account, python3.13 -IBS and a positive job count')
    os.umask(0o077)
    try:
        compile_all(args)
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        sys.exit('Component build stopped. '+str(exc))
