"""Recover one clean checkout and its exact cache from trusted, read-only media."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

SETS = ('base base32 comp etc games gpufw kern-GENERIC kern-GENERIC_KASLR '
        'man manhtml misc modules rescue tests text xbase xcomp xetc xfont xserver').split()
# These are unpacked or filtered in the installed library. Keep original bytes
# on the installer for the signature, revision and digest checks in inputs.py.
EXTRA = ('sets/SHA512', 'books/unix2.tgz', 'books/workbench.tgz', 'books/shelf.tgz',
         'projects/lc.tar', 'projects/mt7921u.tar', 'projects/codex-netbsd.tar',
         'projects/theseus-ccm.tar')
DIRECT = {**{'amd64/rebuild/'+name: name for name in EXTRA},
          **{'amd64/binary/sets/'+s+'.tar.xz': 'sets/'+s+'.tar.xz' for s in SETS}}
PACKED = {
    'audit/pkg-vulnerabilities': 'audit/pkg-vulnerabilities',
    'audit/pkg_summary.bz2': 'pkg/pkg_summary.bz2',
    'projects/wmaker.tar': 'projects/wmaker.tar',
    'projects/fcbsd.tar': 'projects/fcbsd.tar',
    'projects/bin/theseus-ccm': 'tools/theseus-ccm',
    'projects/kernels/netbsd.mt7921u': 'tools/netbsd.mt7921u',
    'projects/kernels/netbsd.mt7921u-probe': 'tools/netbsd.mt7921u-probe',
    'projects/codex-media.tar.gz': 'tools/codex-media.tar.gz',
    **{'audit/'+f+'.asc': 'auth/'+f+'.asc' for f in ('hashes', 'pkgsrc-security', 'security-officer')},
    **{'sources/'+s+'.tgz': 'src/'+s+'.tgz' for s in ('gnusrc', 'sharesrc', 'src', 'syssrc', 'xsrc')},
}
GIT_ENV = dict(PATH='/usr/pkg/bin:/usr/bin:/bin', HOME='/nonexistent', LC_ALL='C',
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null', GIT_TERMINAL_PROMPT='0')


def git(directory, *args, data=None):
    return subprocess.check_output(['git', *args], cwd=directory, env=GIT_ENV, input=data)


def preserve(cache, work, root, repo, copy_file):
    dest = root/'amd64/rebuild'
    dest.mkdir()
    for name in EXTRA:
        (dest/name).parent.mkdir(exist_ok=True)
        copy_file(cache/name, dest/name)
    revision = (work/'offline/REVISION').read_text().strip()
    (dest/'commit').write_bytes(git(repo, 'cat-file', 'commit', revision))
    copy_file(work/'offline/REVISION', dest/'REVISION')
    shutil.copyfile(Path(__file__), dest/'recover.py')
    return [p for p in dest.rglob('*') if p.is_file()]


def manifest(medium):
    expected = set(DIRECT) | {'etc/netbsd-cs/target.sh', 'sbin/newfs', 'usr/sbin/sysinst', 'amd64/offline.tar',
                              'amd64/rebuild/commit', 'amd64/rebuild/REVISION', 'amd64/rebuild/recover.py'}
    records = {}
    for line in (medium/'etc/netbsd-cs/INSTALL.SHA256').read_text().splitlines():
        match = re.fullmatch(r'SHA256 \(([^)]+)\) = ([a-f0-9]{64})', line)
        if not match or match[1] not in expected or match[1] in records:
            raise ValueError('invalid or duplicate installer checksum')
        records[match[1]] = match[2]
    if records.keys() != expected:
        raise ValueError('incomplete installer checksums')
    for name, sha in records.items():
        path = medium/name
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f'unsafe installer input {name}')
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != sha:
                raise ValueError(f'installer checksum failed for {name}')


def unpack(payload, source, cache, revision):
    """Copy only selected regular files. Never extract tar links, owners or flags."""
    needed = set(PACKED) | {'REVISION'}
    packages = {}
    seen = set()
    with tarfile.open(payload, 'r|') as archive:
        for item in archive:
            parts = item.name.split('/')
            if (parts[0] != 'offline' or any(p in ('', '.', '..', '.git') for p in parts)
                    or item.name in seen or not (item.isdir() or item.isreg())):
                raise ValueError(f'unsafe or duplicate archive entry {item.name!r}')
            seen.add(item.name)
            if item.isdir():
                continue
            name = item.name.removeprefix('offline/')
            executable = False
            package = re.fullmatch(r'All/([a-zA-Z0-9_+.-]+)\.tgz', name)
            if name == 'REVISION':
                if item.size != 41 or archive.extractfile(item).read() != (revision+'\n').encode():
                    raise ValueError('payload revision mismatch')
                needed.remove(name)
                continue
            if name.startswith('dist/'):
                path = source.joinpath(*parts[2:])
                executable = item.mode & 0o100
            elif name in PACKED:
                path = cache/PACKED[name]
                needed.remove(name)
            elif package:
                path = cache/'pkg'/parts[2]
            else:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            with archive.extractfile(item) as src, path.open('xb') as out:
                while chunk := src.read(1024*1024):
                    out.write(chunk)
                    if package:
                        digest.update(chunk)
            if executable:
                path.chmod(0o700)
            if package:
                packages[package[1]] = f'SHA256 ({name}) = {digest.hexdigest()}\n'
    if needed or not packages:
        raise ValueError(f'missing payload inputs {sorted(needed)}')
    lock = ''.join(packages[key] for key in sorted(packages)).encode()
    if hashlib.sha256(lock).hexdigest() != (source/'build/native/pkgsrc.sha256').read_text().strip():
        raise ValueError('recovered package lock mismatch')
    return len(packages)


def checkout(source, commit, revision):
    # The public commit object includes its parents' IDs. Mark this one commit
    # shallow. No remote configuration, hooks, reflogs or credentials are copied.
    git(source, 'init', '-q', '--template=', '-b', 'main')
    if git(source, 'hash-object', '-t', 'commit', '-w', '--stdin', data=commit) != (revision+'\n').encode():
        raise ValueError('commit ID does not match requested revision')
    git(source, 'add', '-f', '--all', '--', '.')
    if b'tree '+git(source, 'write-tree') != commit.partition(b'\n')[0]+b'\n':
        raise ValueError('recovered source tree mismatch')
    (source/'.git/shallow').write_text(revision+'\n')
    git(source, 'update-ref', 'refs/heads/main', revision)
    if git(source, 'status', '--porcelain'):
        raise ValueError('recovered checkout is dirty')


def restore(medium, dest, revision):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('supply the full independently recorded commit ID')
    if dest.is_symlink() or dest.exists():
        raise FileExistsError(dest)
    medium = medium.resolve(strict=True)
    extras = medium/'amd64/rebuild'
    if (extras/'REVISION').read_text() != revision+'\n':
        raise ValueError('unexpected installer revision')
    manifest(medium)
    print('Installer checksums passed.', flush=True)
    dest.mkdir(mode=0o700)
    cache, source = dest/'cache', dest/'source'
    for name, target in DIRECT.items():
        (cache/target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(medium/name, cache/target)
    count = unpack(medium/'amd64/offline.tar', source, cache, revision)
    checkout(source, (extras/'commit').read_bytes(), revision)
    print(f'Restored {revision} and {count} packages. Run workstation.py build to authenticate all inputs and rebuild.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('medium', type=Path, help='independently verified, read-only installer mount')
    parser.add_argument('dest', type=Path, help='new private directory under your control')
    parser.add_argument('revision', help='expected full Git commit ID')
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('run as an ordinary user')
    os.umask(0o077)
    restore(args.medium, args.dest, args.revision)
