#!/usr/pkg/bin/python3.13
"""Inspect, restore or check the minimal private emulator prefix. Never install packages or start a guest."""
from collections import defaultdict
import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import runpy
import stat
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ARTIFACTS = HERE.parent/'artifacts'
FILES = '21d4177f45159829b7b21c09b35b778d9a4a9d5815e1714ad95f7750fcebcaed'
WARNINGS = '480fdb11878c4cb819bb4d4a90f21759ebb11404d2d9db716a7e8b8aecdc700a'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def private(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid==os.geteuid() and not info.st_mode & 0o077,
            'Use a private directory you own')


def digest(path):
    require(path.is_file() and not path.is_symlink(), 'Expected regular file '+path.name)
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def manifest():
    table = HERE/'qemu-files.tsv'
    require(digest(table)==FILES, 'Changed QEMU file list')
    result = defaultdict(dict)
    destinations = set()
    with table.open(encoding='ascii') as stream:
        for line in csv.DictReader(stream,delimiter='\t'):
            dest, pkg, name, sha = (line[k] for k in ('path','package','member','sha256'))
            for path in (dest,name):
                require(re.fullmatch(r'bin/qemu-system-x86_64|lib/lib[A-Za-z0-9.+_-]+\.so\.[0-9.]+|share/qemu/[a-z0-9-]+\.bin',path),
                        'Invalid member '+path)
            require(re.fullmatch(r'[A-Za-z0-9.+_-]+',pkg) and re.fullmatch('[0-9a-f]{64}',sha), 'Invalid package or digest')
            require(name not in result[pkg] and dest not in destinations, 'Duplicate file')
            destinations.add(dest)
            result[pkg][name] = (dest,sha)
    require(len(result)==29 and len(destinations)==39, 'Incomplete emulator file list')
    return result


def report(entries):
    file = ARTIFACTS/'catalog/advisories.txt'
    require(digest(file)==WARNINGS, 'Changed advisory list')
    selected = [line for line in file.read_text().splitlines() if line.split()[1] in entries]
    require(len(selected)==4, 'Review changed emulator package warnings')
    print('Reference QA emulator only. Package advisories in the 2026-12-24 snapshot follow.')
    print(*selected,sep='\n')
    print('Use a maintained QEMU where available. Keep the reference runtime private and use trusted guests only.',flush=True)


def check(out, entries):
    private(out)
    expected = {rel:sha for files in entries.values() for rel,sha in files.values()}
    seen = set()
    for folder in ('bin','lib','share','share/qemu'):
        private(out/folder)
    for p in out.rglob('*'):
        name = p.relative_to(out).as_posix()
        if name in ('bin','lib','share','share/qemu'):
            continue
        require(name in expected and digest(p)==expected[name], 'Unexpected or changed runtime file '+name)
        st = p.lstat()
        require(st.st_uid==os.geteuid() and st.st_nlink==1 and (st.st_mode & 0o7777)==(0o500 if name.startswith('bin/') else 0o400),
                'Wrong owner or permissions on '+name)
        seen.add(name)
    require(seen==expected.keys(), 'Missing emulator files')
    print('Verified 39 private emulator files from 29 packages.',flush=True)


def extract(out, entries):
    private(out.parent)
    require(not os.path.lexists(out) and out.resolve()==out, 'Choose a canonical, unused prefix')
    index = runpy.run_path(str(ARTIFACTS/'quarterly.py'))['selection']()
    out.mkdir(mode=0o700)
    for pkg, files in sorted(entries.items()):
        archive = ARTIFACTS/'seed/cache/pkg'/(pkg+'.tgz')
        require(archive.name in index and digest(archive)==index[archive.name][0], 'Changed archive '+pkg)
        with archive.open('rb') as src:
            require(hashlib.file_digest(src,'sha512').hexdigest()==index[archive.name][1], 'Quarterly checksum mismatch '+pkg)
        used = set()
        with tarfile.open(archive,'r:*',stream=True) as tar:
            for member in tar:
                if member.name not in files:
                    continue
                require(member.isfile() and 0<member.size<64*1024**2 and member.name not in used, 'Unexpected archive entry')
                rel, pin = files[member.name]
                target = out/rel
                target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                data = tar.extractfile(member).read()
                require(hashlib.sha256(data).hexdigest()==pin, 'Unexpected contents for '+rel)
                with target.open('xb') as f:
                    f.write(data)
                target.chmod(0o500 if rel.startswith('bin/') else 0o400)
                used.add(member.name)
        require(used==files.keys(), 'Missing file in '+pkg)
    check(out, entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument('--extract',type=Path,help='extract only the listed members into a fresh private directory')
    choice.add_argument('--verify',type=Path,help='verify a previously extracted prefix')
    args = parser.parse_args()
    require(os.geteuid()!=0, 'Use an ordinary account')
    os.umask(0o077)
    entries = manifest()
    report(entries)
    if args.extract:
        extract(args.extract.absolute(), entries)
    elif args.verify:
        check(args.verify.absolute(), entries)


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,tarfile.TarError) as err:
        sys.exit('Emulator review stopped. '+str(err))
