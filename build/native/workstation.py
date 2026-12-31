#!/usr/bin/env python3.13
"""Offline rebuild, validation and preservation of a NetBSD-CS candidate."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
import catalog
import disk
import inputs
import installer
import media
import registry

MIB = 7168
LOCATIONS = {'theseus-ccm': 'bin/theseus-ccm', 'netbsd.mt7921u': 'kernels/netbsd.mt7921u',
             'netbsd.mt7921u-probe': 'kernels/netbsd.mt7921u-probe',
             'codex-media.tar.gz': 'codex-media.tar.gz'}


def components(cache):
    found = {}
    for line in Path(__file__).with_name('components.txt').read_text().splitlines():
        sha, name = line.split()
        if name not in LOCATIONS or name in found or not re.fullmatch('[0-9a-f]{64}', sha):
            raise ValueError(f'invalid component pin {name}')
        inputs.check(cache/'tools'/name, sha)
        found[name] = (LOCATIONS[name], sha)
    if found.keys() != LOCATIONS.keys():
        raise ValueError('missing component pin')
    return found


def verify(cache, output):
    inputs.authenticate(cache, output/'audit')
    names = inputs.packages(cache, output)
    for name in ('foundation', 'languages', 'extended'):
        if (output/'profiles'/(name+'.audit')).stat().st_size:
            raise ValueError(f'new advisories for {name}')
    print(f'Verified {len(names)} packages, {len(inputs.SOURCES)} source sets, '
          f'{len(media.SETS)} binary sets and {len(inputs.PROJECTS)} projects.')
    return names


def freeze(cache, dest):
    """Save only explicitly listed inputs. Never traverse a home or build tree."""
    if subprocess.check_output(['git', 'rev-parse', '--is-shallow-repository'],
                               cwd=registry.ROOT, text=True).strip() != 'false':
        raise ValueError('use a complete checkout to save an independent source bundle')
    names = verify(cache, dest)
    files = {'pkg': ['pkg_summary.bz2', *(name+'.tgz' for name in names)],
             'audit': ['pkg-vulnerabilities'], 'auth': inputs.AUTH, 'books': inputs.BOOKS,
             'src': inputs.SOURCES, 'sets': ['SHA512', *media.set_pins(cache)],
             'projects': [name+'.tar' for name in inputs.PROJECTS], 'tools': LOCATIONS}
    for group, entries in files.items():
        directory = dest/'cache'/group
        directory.mkdir(parents=True)
        for name in entries:
            # A preservation copy must remain intact if a working cache changes.
            shutil.copyfile(cache/group/name, directory/name)
    bundle = dest/'netbsd-cs.bundle'
    subprocess.run(['git', 'bundle', 'create', bundle, 'HEAD'], cwd=registry.ROOT, check=True)
    subprocess.run(['git', 'bundle', 'verify', bundle], cwd=registry.ROOT, check=True)
    shutil.copyfile(Path(__file__).with_name('rebuild.sh'), dest/'rebuild.sh')
    media.checksums(dest, [p for p in dest.rglob('*') if p.is_file()], dest/'SHA256')
    print(f'Saved offline rebuild inputs in {dest}')


def build(cache, work, tools):
    binary = installer.build(cache, work/'sysinst')
    stage = catalog.populate(cache, work, tools)
    payload = catalog.archive(stage, work/'offline.tar')
    print(f'SHA256 (offline.tar) = {disk.digest(payload)}', flush=True)
    media.stage(cache, work, binary, payload)
    # An unprivileged makefs needs to enumerate this empty 0111 directory.
    # The release mtree specification still sets mode 0111 in the image.
    (work/'root/var/spool/ftp/hidden').chmod(0o700)
    image = disk.build(work, MIB)
    print((work/'SHA256').read_text().strip(), flush=True)
    print(f'Local BIOS candidate in {image}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('build', 'verify', 'freeze'))
    cli.add_argument('cache', type=Path)
    cli.add_argument('output', type=Path, help='new private directory, outside the checkout')
    args = cli.parse_args()
    if os.geteuid() == 0 or os.uname()[:1] != ('NetBSD',) or os.uname().release != '11.1' or os.uname().machine != 'amd64':
        cli.error('run as an ordinary user on NetBSD 11.1 amd64')
    os.umask(0o022)
    os.environ.update(TZ='UTC', LC_ALL='C', SOURCE_DATE_EPOCH=str(disk.EPOCH),
                      GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
    for key in ('MAKEFLAGS', 'MAKEOBJDIR', 'MAKEOBJDIRPREFIX', 'MFLAGS', 'GIT_DIR',
                'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_OBJECT_DIRECTORY'):
        os.environ.pop(key, None)
    if args.cache.is_symlink() or args.output.is_symlink():
        cli.error('use real directories')
    cache = args.cache.resolve(strict=True)
    work = args.output.resolve()
    if not re.fullmatch(r'[a-zA-Z0-9_+./-]+', str(work)):
        cli.error('choose a simple path for native make')
    if work.is_relative_to(registry.ROOT) or work.is_relative_to(cache):
        cli.error('output must be separate from the cache and checkout')
    for p in [cache, *(cache/d for d in ('tools', 'auth', 'audit', 'sets', 'src', 'projects', 'pkg', 'books'))]:
        if p.is_symlink() or not p.is_dir() or p.stat().st_uid not in (0, os.geteuid()) or p.stat().st_mode & 0o022:
            cli.error(f'unsafe cache directory {p}')
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=registry.ROOT):
        cli.error('use a clean checkout')
    tools = components(cache)
    work.mkdir(mode=0o700)
    if args.action == 'verify':
        verify(cache, work)
    elif args.action == 'freeze':
        freeze(cache, work)
    else:
        build(cache, work, tools)


if __name__ == '__main__':
    main()
