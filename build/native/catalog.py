"""Assemble a deterministic, self-describing offline catalog for sysinst."""
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

import disk
import guide
import inputs
import media
import registry

BASE = '/usr/local/share/netbsd-cs/offline'
HERE = Path(__file__).resolve().parent


def extract(path, dest, select=None):
    """Only ordinary files and directories from a verified archive."""
    dest.mkdir(exist_ok=True)
    with tarfile.open(path) as archive:
        seen = set()
        for entry in archive:
            if select is not None and entry.name not in select:
                continue
            name = Path(entry.name)
            if (name.is_absolute() or '..' in name.parts or name in seen or
                    not (entry.isdir() or entry.isfile()) or
                    any(c in entry.name for c in '\r\n()')):
                raise ValueError(f'invalid entry {entry.name!r} in {path.name}')
            seen.add(name)
            archive.extract(entry, dest, filter='data')
        if select is not None and seen != set(map(Path, select)):
            raise ValueError(f'incomplete collection in {path.name}')


def snapshot(work, stage):
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=registry.ROOT, text=True).strip()
    if git('status', '--porcelain', '--untracked-files=normal'):
        raise ValueError('build from a clean checkout')
    revision = git('rev-parse', '--verify', 'HEAD')
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('unexpected project revision')
    source = work/'netbsd-cs.tar'
    with source.open('xb') as dest:
        subprocess.run(['git', 'archive', '--format=tar', revision], cwd=registry.ROOT,
                       stdout=dest, check=True)
    extract(source, stage/'dist')
    (stage/'REVISION').write_text(revision+'\n')
    shutil.copyfile(stage/'dist/build/native/bootstrap.sh', stage/'bootstrap.sh')
    shutil.copyfile(stage/'dist/docs/start.txt', stage/'WELCOME.txt')
    return revision


def books(cache, stage):
    dest = stage/'books'
    for name in ('unix2.tgz', 'workbench.tgz'):
        extract(cache/'books'/name, dest)
    titles = 'Guide.pdf Internals.pdf bgc.pdf bgipc.pdf bgnet.pdf bgnet0.pdf'.split()
    library = {'shelf/library/'+name for name in titles + ['Internals.html', 'SOURCES', 'SHA256']}
    # Keep the books and their credits. Exclude the older bundled viewers.
    extract(cache/'books/shelf.tgz', dest, library | {'shelf/CREDITS'})
    shelf = dest/'shelf/library'
    original = shelf/'SHA256.original'
    (shelf/'SHA256').rename(original)
    # The UNIX title is stored just once alongside its complete course.
    expected = {name: shelf/name for name in titles}
    expected['unix2/UNIX.pdf'] = dest/'unix2/UNIX.pdf'
    for line in original.read_text().splitlines():
        sha, name = line.split()
        if name not in expected:
            raise ValueError('unknown or duplicate book record')
        inputs.check(expected.pop(name), sha)
    if expected:
        raise ValueError('missing book records')
    media.checksums(shelf, list(shelf.iterdir()), shelf/'SHA256')
    apue = dest/'apue'
    apue.mkdir()
    subprocess.run(['sh', stage/'dist/research/operating-systems/material.sh', apue], check=True)
    # The original kit included independent package installation instructions.
    (apue/'README.txt').unlink()
    (apue/'start.sh').unlink()
    shutil.copyfile(stage/'dist/docs/books.txt', dest/'README.txt')
    media.checksums(dest, [p for p in dest.rglob('*') if p.is_file()], dest/'SHA256')


def projects(cache, stage, components):
    dest = stage/'projects'
    dest.mkdir()
    with (dest/'REVISIONS').open('x') as stream:
        for name, (revision, sha) in sorted(inputs.PROJECTS.items()):
            archive = cache/'projects'/(name+'.tar')
            print(name, revision, sha, file=stream)
            if name in ('wmaker', 'fcbsd'):
                media.copy_file(archive, dest/archive.name)
            else:
                extract(archive, dest/name)
    for filename, (location, expected) in components.items():
        source = cache/'tools'/filename
        inputs.check(source, expected)
        target = dest/location
        target.parent.mkdir(parents=True, exist_ok=True)
        media.copy_file(source, target)
    shutil.copyfile(stage/'dist/docs/projects.txt', dest/'README.txt')


def populate(cache, work, components):
    stage = work/'offline'
    stage.mkdir()
    revision = snapshot(work, stage)
    inputs.authenticate(cache, stage/'audit')
    names = inputs.packages(cache, stage)
    for name in ('foundation', 'languages', 'extended'):
        if (stage/'profiles'/(name+'.audit')).stat().st_size:
            raise ValueError(f'review new advisories for {name}')
    (stage/'All').mkdir()
    for name in names:
        file = name + '.tgz'
        media.copy_file(cache/'pkg'/file, stage/'All'/file)
    for file in inputs.AUTH:
        media.copy_file(cache/'auth'/file, stage/'audit'/file)
    media.copy_file(cache/'audit/pkg-vulnerabilities', stage/'audit/pkg-vulnerabilities')
    media.copy_file(cache/'pkg/pkg_summary.bz2', stage/'audit/pkg_summary.bz2')
    key = f'GPG_KEYRING_PKGVULN={BASE}/audit/pkgsrc-security.gpg\n'
    (stage/'pkg_install.conf').write_text(key+f'PKGVULNDIR={BASE}/audit\n')
    (stage/'online.conf').write_text(key+f'PKGVULNURL={inputs.VULN_URL}\n')
    (stage/'sources').mkdir()
    for filename in inputs.SOURCES:
        media.copy_file(cache/'src'/filename, stage/'sources'/filename)
    shutil.copyfile(work/'sysinst/usr/src/distrib/notes/common/legal.common', stage/'sources/legal.common')
    books(cache, stage)
    projects(cache, stage, components)
    guide.generate(stage, stage/'guide')
    paths = [p for p in stage.rglob('*') if p.is_file() and p.parent != stage/'All']
    media.checksums(stage, paths, stage/'SHA256')
    print(f'{revision} with {len(names)} offline packages', flush=True)
    return stage


def archive(stage, output):
    # Ignore timestamps, filesystem traversal order, local ownership, hard-link
    # counts, umask and executable flags on downloaded files.
    with tarfile.open(output, 'x', format=tarfile.PAX_FORMAT) as tar:
        for path in [stage, *sorted(stage.rglob('*'))]:
            name = path.relative_to(stage.parent).as_posix()
            if path.is_symlink() or any(c in name for c in '\r\n()'):
                raise ValueError(f'invalid catalog path {name!r}')
            info = tarfile.TarInfo(name)
            info.uid = info.gid = 0
            info.uname, info.gname = 'root', 'wheel'
            info.mtime = disk.EPOCH
            if path.is_dir():
                info.type, info.mode = tarfile.DIRTYPE, 0o755
                tar.addfile(info)
            else:
                inputs.regular(path)
                info.size = path.stat().st_size
                executable = name == 'offline/projects/bin/theseus-ccm' or (
                    name.startswith(('offline/dist/', 'offline/projects/lc/', 'offline/projects/mt7921u/',
                                     'offline/projects/theseus-ccm/', 'offline/projects/codex-netbsd/',
                                     'offline/books/')) and path.stat().st_mode & 0o100)
                info.mode = 0o755 if executable else 0o644
                with path.open('rb') as src:
                    tar.addfile(info, src)
    return output
