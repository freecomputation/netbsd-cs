#!/usr/bin/env python3
"""Stream an offline.tar without extracting it or executing its contents."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import tarfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def records(data):
    result = {}
    for line in data.decode().splitlines():
        match = re.fullmatch(r'SHA256 \(([^()]+)\) = ([0-9a-f]{64})', line)
        require(match and match[1] not in result, 'bad or duplicate checksum record')
        result[match[1]] = match[2]
    return result


def inspect(path, revision):
    require(path.is_file() and not path.is_symlink(), 'use a regular file')
    require(re.fullmatch('[0-9a-f]{40}', revision), 'expected the reviewed Git commit')
    seen, dirs, files, saved = set(), set(), {}, {}
    with tarfile.open(path, 'r|') as archive:
        for item in archive:
            name = item.name
            parts = PurePosixPath(name)
            require(parts.parts[:1] == ('offline',) and '..' not in parts.parts and
                    name == str(parts) and name not in seen and not re.search(r'[\x00-\x1f()]', name),
                    f'unsafe or repeated entry {name!r}')
            require((item.uid, item.gid, item.uname, item.gname, item.mtime) ==
                    (0, 0, 'root', 'wheel', 1796083200), f'noncanonical metadata on {name}')
            require(name == 'offline' or str(parts.parent) in dirs, f'missing parent for {name}')
            seen.add(name)
            if item.isdir():
                require(item.mode == 0o755 and item.size == 0, f'bad directory {name}')
                dirs.add(name)
                continue
            require(item.isfile() and item.mode in (0o644, 0o755) and not item.issparse(), f'bad file {name}')
            key = name.removeprefix('offline/')
            if item.mode == 0o755:
                require(key.startswith(('dist/', 'books/', 'projects/lc/', 'projects/mt7921u/',
                        'projects/theseus-ccm/', 'projects/codex-netbsd/')) or key == 'projects/bin/theseus-ccm',
                        f'unexpected executable {name}')
            if key in ('projects/lc/lc', 'projects/bin/theseus-ccm'):
                require(item.mode == 0o755, f'missing executable bit on {name}')
            source = archive.extractfile(item)
            if key in ('REVISION', 'SHA256', 'packages.sha256', 'books/SHA256', 'projects/REVISIONS') or key.startswith('profiles/'):
                require(item.size <= 4*1024*1024, f'oversized manifest {name}')
                saved[key] = source.read()
                files[key] = hashlib.sha256(saved[key]).hexdigest()
            else:
                files[key] = hashlib.file_digest(source, 'sha256').hexdigest()
    require(saved['REVISION'] == (revision+'\n').encode(), 'wrong source revision')
    packages = {name: sha for name, sha in files.items() if name.startswith('All/')}
    require(records(saved['packages.sha256']) == packages, 'package digest or coverage error')
    other = {name: sha for name, sha in files.items() if name != 'SHA256' and name not in packages}
    require(records(saved['SHA256']) == other, 'catalog digest or coverage error')
    books = {name[6:]: sha for name, sha in files.items() if name.startswith('books/') and name != 'books/SHA256'}
    require(records(saved['books/SHA256']) == books, 'book digest or coverage error')
    root = Path(__file__).resolve().parents[1]/'build/native'
    require(saved['projects/REVISIONS'] == (root/'revisions.txt').read_bytes(), 'wrong project revisions')
    for line in (root/'components.txt').read_text().splitlines():
        sha, name = line.split()
        folder = 'kernels/' if name.startswith('netbsd.') else 'bin/' if name == 'theseus-ccm' else ''
        require(files['projects/'+folder+name] == sha, f'component mismatch for {name}')
    require('projects/lc/lc' in files and 'projects/bin/theseus-ccm' in files, 'missing project commands')
    covered = set()
    for group in 'foundation languages extended workstation desktop systems mathematics writing'.split():
        base = 'profiles/'+group
        names = saved[base+'.list'].decode().splitlines()
        subset = {'All/'+n+'.tgz': packages['All/'+n+'.tgz'] for n in names}
        require(names and len(subset) == len(names) and records(saved[base+'.sha256']) == subset,
                f'wrong package selection for {group}')
        if group in ('foundation', 'languages', 'extended'):
            require(not saved[base+'.audit'], f'advisories for {group}')
        covered.update(subset)
    require(covered == set(packages), 'packages outside selected profiles')
    print(f'Checked {len(seen)} entries, {len(packages)} packages and {len(books)} library files for {revision}.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('revision')
    args = cli.parse_args()
    inspect(args.archive, args.revision)
