"""Save public source histories or verify a private snapshot by restoring every repository offline."""
from pathlib import Path
import argparse
import hashlib
import os
import re
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
common = runpy.run_path(str(ROOT/'reproduction/prepare.py'))
require,digest = (common[k] for k in ('require','digest'))
PROJECTS = {name:(rev,pin) for name,rev,pin in
            (s.split() for s in (ROOT/'build/native/revisions.txt').read_text().splitlines())}
NAMES = sorted([*PROJECTS,'netbsd-cs','freecomputation.org'])
RESEARCH = {
    'arbiter-synthesis':['d5cb81881335ea91dc37a2e24f545a404a9ac0d7'],
    'theseus':['9bd3fa35c1a7423e97122f855fc6cd0622c76f44'],
    'theseus-csm':['fcd319578a068da66b57a42c2ddef87a1318efef'],
}
REQUIRED = {
    **RESEARCH,
    'freecomputation.org':['f5ef63e154c3583f09596006d2a7ed0ddf39470e'],
    'codex-netbsd':['ff34cb7b7acbc24ef22e5633742c42a370565140'],
    'netbsd-cs':[common['REV'],'194517ef3d26b6371e2e700669ad734f3b5c7a64','4da4c875b89229a4544b3168aaee6cc6cb273350'],
}


def git(path, *args, online=False):
    env = dict(common['ENV'],GIT_ALLOW_PROTOCOL='https' if online else 'file')
    return subprocess.check_output(['git','-C',path,'-c','core.hooksPath=/dev/null',*args],env=env)


def tips(repo):
    return git(repo,'for-each-ref','--format=%(objectname) %(refname)')


def save(folder, name, work):
    owner = 'window-maker' if name=='wmaker' else 'freecomputation'
    url = f'https://github.com/{owner}/{name}.git'
    select = ['--single-branch','-b','wmaker-0.96.0'] if name=='wmaker' else []
    repo = work/'bare'
    git(work,'clone','-q','--bare','--template=',*select,url,repo,online=True)
    require(git(repo,'rev-parse','--is-shallow-repository')==b'false\n','Incomplete clone')
    (folder/(name+'.tips')).write_bytes(tips(repo))
    git(repo,'bundle','create','-q',folder/(name+'.bundle'),'--all','HEAD')


def restore(folder, name, work, revision):
    bundle = folder/(name+'.bundle')
    repo = work/'mirror'
    git(work,'clone','-q','--mirror','--template=',bundle,repo)
    git(repo,'bundle','verify',bundle)
    git(repo,'fsck','--full','--no-progress')
    require(tips(repo)==(folder/(name+'.tips')).read_bytes(),'Restored references differ for '+name)
    for ref in REQUIRED.get(name,[])+([revision] if name=='netbsd-cs' else []):
        require(git(repo,'cat-file','-t',ref)==b'commit\n','Missing revision '+ref)
    if name in PROJECTS:
        rev,pin = PROJECTS[name]
        data = git(repo,'-c','tar.umask=0002','archive','--format=tar',rev)
        require(hashlib.sha256(data).hexdigest()==pin,'Source archive differs for '+name)
    print('Restored and checked',name,flush=True)


def manifest(folder, names=NAMES):
    keys = ['REVISION']+[n+suffix for n in names for suffix in ('.bundle','.tips')]
    require({path.name for path in folder.iterdir()}-{'SHA256'}==set(keys),'Unexpected source backup contents')
    return ''.join(f'SHA256 ({key}) = {digest(folder/key)}\n' for key in keys).encode('ascii')


def snapshot(folder, pin, research=False):
    names = sorted([*NAMES,*RESEARCH]) if research else NAMES
    require(folder==folder.resolve() and not folder.is_relative_to(ROOT),'Choose a canonical path outside Git')
    target = folder/'SHA256'
    if pin is not None:
        require(re.fullmatch('[0-9a-f]{64}',pin) and digest(target)==pin,'Manifest pin mismatch')
        require(manifest(folder,names)==target.read_bytes(),'Changed source backup')
    else:
        require(not os.path.lexists(folder),'Choose a fresh output directory')
        folder.mkdir(mode=0o700)
        (folder/'REVISION').write_bytes(git(ROOT,'rev-parse','HEAD'))
    revision = (folder/'REVISION').read_text().strip()
    require(re.fullmatch('[0-9a-f]{40}',revision),'Invalid recovery revision')
    for name in names:
        with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
            if pin is None:
                save(folder,name,Path(tmp))
            restore(folder,name,Path(tmp),revision)
    if pin is None:
        with target.open('xb') as f:
            f.write(manifest(folder,names))
    print('Recovery revision',revision)
    print('Keep the manifest SHA-256 separately',digest(target))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('--with-research',action='store_true',help='also include arbiter-synthesis, theseus and theseus-csm')
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--download',action='store_true')
    mode.add_argument('--verify',metavar='SHA256')
    args = p.parse_args()
    if os.geteuid()==0 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        p.error('Use an ordinary account with python3.13 -IBS')
    os.umask(0o077)
    try:
        snapshot(args.directory.absolute(),None if args.download else args.verify,args.with_research)
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        sys.exit('Source backup stopped. '+str(exc))
