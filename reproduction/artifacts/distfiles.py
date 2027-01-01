#!/usr/pkg/bin/python3.13
"""Index candidate sources from the pinned pkgsrc tree, without downloads or makefile evaluation."""
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
import argparse
import csv
import hashlib
import os
import re
import stat
import sys
import tarfile

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT/'pkgsrc/pkgsrc-2026Q4.tar.xz'
SOURCES = {
    SNAPSHOT:'3a12dea9fbe79b6f0e9abbfa3e43e3309331d586f66653543022835afa8b0eb6',
    ROOT/'recipes/files.tsv':'6f085486842aba12e2f9b7562cbd9948725583db5712d2fb70fe763864028140',
    ROOT/'recipes/packages.tsv':'2f93ab287b9bd7d084a0bdf90bbd8093b86e11432d9f6c94318319a4c8f13dd6',
    ROOT/'pkgsrc/updates/devel/glib2/distinfo':'182f69dd40b8bc32ac2c45c1da1a765c4365ccd591cdcae494989e288166000a',
}
# For packages with no recorded distinfo, require the literal shared Makefile
# include before listing its likely source references. These are review leads.
SHARED = {
    'math/blas':'math/lapack', 'math/cblas':'math/lapack', 'math/lapacke':'math/lapack',
    'devel/boost-libs':'meta-pkgs/boost', 'lang/gcc14-libjit':'lang/gcc14',
    'devel/gettext-tools':'devel/gettext', 'devel/git-contrib':'devel/git',
    'devel/git-docs':'devel/git', 'devel/git-perlscripts':'devel/git',
    'print/libcups':'print/cups', 'devel/libltdl':'devel/libtool',
    'devel/libtool-base':'devel/libtool', 'devel/libtool-fortran':'devel/libtool',
    'devel/libtool-info':'devel/libtool', 'multimedia/mplayer':'multimedia/mplayer-share',
    'print/poppler-utils':'print/poppler',
}
ALTERNATE = {'devel/git':'devel/git-base', 'print/cups':'print/cups-base'}


def require(test, message):
    if not test:
        raise ValueError(message)


def safe(name):
    path = PurePosixPath(name)
    require(re.fullmatch(r'[A-Za-z0-9./_+@~%-]+', name) and path.parts and not path.is_absolute() and
            '..' not in path.parts and str(path)==name and not name.startswith('-'), 'Invalid source name '+name)
    return name


def digest(file, kind='sha256'):
    require(stat.S_ISREG(file.lstat().st_mode), 'Expected a regular file at '+str(file))
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, kind).hexdigest()


def table(file):
    with file.open(encoding='utf-8') as stream:
        return list(csv.DictReader(stream,delimiter='\t'))


def select():
    for name, sha in SOURCES.items():
        require(digest(name)==sha, 'Changed source input '+name.name)
    packages = {row['name']:row['pkgsrc'] for row in table(ROOT/'recipes/packages.tsv')}
    recorded = defaultdict(dict)
    pins = {}
    for row in table(ROOT/'recipes/files.tsv'):
        name = row['file']
        require(name not in pins or pins[name]==row['verified_sha256'], 'Conflicting recipe hashes')
        pins[name] = row['verified_sha256']
        recorded[row['name']][name] = pins[name]
    require(len(packages)==792 and recorded.keys()==packages.keys(), 'Unexpected package records')
    direct = {pkg:sorted(k for k in records if k.endswith('distinfo')) for pkg, records in recorded.items()}
    wanted = {d for names in direct.values() for d in names}
    wanted.update(path+'/Makefile' for pkg,path in packages.items() if not direct[pkg])
    wanted.update(path+'/Makefile.common' for pkg,path in packages.items()
                  if not direct[pkg] and path+'/Makefile.common' in recorded[pkg])
    wanted.update(ALTERNATE.get(common,common)+'/distinfo' for common in SHARED.values())
    contents = {}
    with tarfile.open(SNAPSHOT, mode='r|xz',stream=True) as tar:
        for member in tar:
            key = member.name.removeprefix('./').removeprefix('pkgsrc/')
            if key not in wanted:
                continue
            require(key not in contents and member.isfile() and member.size<8*1024**2, 'Unexpected recipe entry '+key)
            data = tar.extractfile(member).read()
            if key=='devel/glib2/distinfo':
                data = (ROOT/'pkgsrc/updates'/key).read_bytes()
            if key in pins:
                require(hashlib.sha256(data).hexdigest()==pins[key], 'Recorded recipe differs '+key)
            contents[key] = data
    require(wanted==contents.keys(), 'Missing recipe '+repr(sorted(wanted-contents.keys())))
    rows = []
    files = defaultdict(set)
    for pkg, path in sorted(packages.items()):
        if direct[pkg]:
            for source in direct[pkg]:
                files[source].add(pkg)
                rows.append((pkg,path,'recorded distinfo',source))
            continue
        makefile = path+'/Makefile'
        require(makefile in recorded[pkg], 'Unrecorded package Makefile '+pkg)
        text = contents[makefile].decode('utf-8','replace')
        shared = path+'/Makefile.common'
        if shared in recorded[pkg] and '"../../'+shared+'"' in text:
            text += '\n'+contents[shared].decode('utf-8','replace')
        if re.search(r'^META_PACKAGE=\s*yes\s*$',text,re.M):
            rows.append((pkg,path,'meta package',''))
        elif path=='pkgtools/pkg_install':
            require(any(f.startswith(path+'/files/') for f in recorded[pkg]), 'Missing pkg_install source records')
            rows.append((pkg,path,'in-tree files',''))
        else:
            common = SHARED[path]
            require(re.search(r'^\.include\s+"\.\./\.\./'+re.escape(common)+r'/Makefile\.common"',text,re.M),
                    'Unexpected shared recipe '+pkg)
            source = ALTERNATE.get(common,common)+'/distinfo'
            files[source].add(pkg)
            rows.append((pkg,path,'shared recipe lead',source))
    return [(pkg,path,kind,source,hashlib.sha256(contents[source]).hexdigest() if source else '')
            for pkg,path,kind,source in rows], {path:contents[path] for path in files}


def index(contents):
    items = {}
    seen = defaultdict(set)
    for recipe, data in sorted(contents.items()):
        sizes, hashes = {}, {}
        for line in data.decode('utf-8','strict').splitlines():
            if not line.startswith(('SHA512 ', 'Size ')):
                continue
            match = re.fullmatch(r'(SHA512|Size) \((.+)\) = (.+)',line)
            require(match, 'Invalid source record '+recipe)
            kind, raw, value = match.groups()
            name = safe(raw)
            if kind=='SHA512':
                require(re.fullmatch('[a-f0-9]{128}',value) and name not in hashes, 'Invalid SHA-512 '+name)
                hashes[name] = value
            else:
                require(re.fullmatch(r'[0-9]+ bytes',value) and name not in sizes, 'Invalid source size '+name)
                sizes[name] = int(value.split()[0])
        require(hashes and sizes.keys()==hashes.keys(), 'Incomplete source entries in '+recipe)
        for name, sha in hashes.items():
            entry = sizes[name],sha
            require(name not in items or items[name]==entry, 'Conflicting entries for '+name)
            items[name] = entry
            seen[name].add(recipe)
    return [(name,*items[name],','.join(sorted(seen[name]))) for name in sorted(items)]


def write(out, packages, entries):
    out.mkdir(mode=0o700)
    for name, headings, rows in (
            ('packages.tsv',('package','pkgsrc','basis','distinfo','distinfo_sha256'), packages),
            ('archives.tsv',('relative_name','bytes','sha512','distinfo'), entries)):
        with (out/name).open('x', encoding='utf-8') as f:
            for row in (headings,*rows):
                require(not any('\t' in str(v) or '\n' in str(v) for v in row), 'Invalid table data')
                print(*row,sep='\t',file=f)
    (out/'SHA256').write_text(''.join(f'SHA256 ({p.name}) = {digest(p)}\n' for p in sorted(out.iterdir())))


def inventory(folder, rows):
    require(folder.is_dir() and not folder.is_symlink(), 'Use a real local directory')
    checked, missing = 0, 0
    for name,size,sha,_ in rows:
        path = folder
        try:
            for part in PurePosixPath(safe(name)).parts:
                path = path/part
                st = path.lstat()
                require(not stat.S_ISLNK(st.st_mode), 'Refusing linked path '+str(path))
        except FileNotFoundError:
            missing += 1
            continue
        require(st.st_size==size and digest(path,'sha512')==sha, 'Different source bytes for '+name)
        checked += 1
    print(f'{checked} referenced files matched. {missing} were absent. A recipe may list optional or alternate files.')
    return 1 if missing else 0


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument('--write',type=Path,help='create a new reference directory')
    choice.add_argument('--compare',type=Path,help='inspect a local distfiles directory without changing it')
    args = cli.parse_args()
    require(os.geteuid()!=0,'Use an ordinary account')
    os.umask(0o077)
    packages,contents = select()
    entries = index(contents)
    counts = Counter(kind for _,kind in {(r[0],r[2]) for r in packages})
    print('Package counts by basis',dict(sorted(counts.items())))
    print(len(contents),'distinfo files,',len(entries),'candidate upstream files,',sum(row[1] for row in entries),'listed bytes.')
    if args.write:
        write(args.write,packages,entries)
        return 0
    return inventory(args.compare,entries)


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError,KeyError,tarfile.TarError) as exc:
        print('Incomplete source inventory.',str(exc),file=sys.stderr)
        sys.exit(2)
