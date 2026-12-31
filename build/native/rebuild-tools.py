#!/usr/bin/env python3.13
"""Rebuild the non-base binaries as an ordinary user. Never write to a boot path."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile

sys.dont_write_bytecode = True
import catalog
import disk
import inputs
import registry

GO_PACKAGE = 'go126-1.26.12.tgz'
GO_SHA = '8c9b1379736e206d25f7161feb451d677a89ee9b30c34541ecb218ba85492d38'


def checkout(cache, work, name):
    revision, expected = inputs.PROJECTS[name]
    src = cache/'projects'/(name + '.tar')
    inputs.check(src, expected)
    with tarfile.open(src) as archive:
        if archive.pax_headers.get('comment') != revision:
            raise ValueError(f'wrong revision of {name}')
    catalog.extract(src, work/name)
    return work/name


def theseus(cache, work):
    src = checkout(cache, work, 'theseus-ccm')
    package = cache/'pkg'/GO_PACKAGE
    inputs.check(package, GO_SHA)
    with tarfile.open(package) as archive:
        # The package also contains absolute /usr/pkg links for installed use.
        for entry in archive:
            if not entry.name.startswith('go126/'):
                continue
            if not (entry.isfile() or entry.isdir()):
                raise ValueError(f'unexpected Go entry {entry.name!r}')
            archive.extract(entry, work/'go', filter='data')
    goroot = work/'go/go126'
    os.environ.update(GOROOT=str(goroot), GOCACHE=str(work/'go-cache'),
                      GOPATH=str(work/'go-path'), GOENV='off', GOPROXY='off',
                      GOTOOLCHAIN='local', CGO_ENABLED='0', GOMAXPROCS='2',
                      GOWORK='off', GOFLAGS='', GOAMD64='v1')
    go = goroot/'bin/go'
    def run(*args):
        subprocess.run(args, cwd=src, check=True)
    run(go, 'version')
    run(go, 'test', '-timeout=5m', './...')
    run(go, 'vet', './...')
    binary = work/'out/theseus-ccm'
    run(go, 'build', '-trimpath', '-buildvcs=false', '-ldflags=-buildid=',
        '-o', binary, './cmd/theseus-ccm')
    for trial in ('interrupt', 'restart'):
        run(sys.executable, '-B', src/f'testdata/vm/{trial}.py', binary)
    final = subprocess.check_output([sys.executable, '-I', src/'testdata/handoff.py', binary],
                                    cwd=src, text=True).strip()
    if final != 'befc3695521865dfa11abb92ce3e08f4f8e02f72a3e587d4f26202472fa6e038':
        raise ValueError('unexpected final worker checkpoint')
    print('Verified fresh worker handoff', final)
    return [binary]


def kernels(cache, work):
    src = checkout(cache, work, 'mt7921u')
    archive = cache/'src/syssrc.tgz'
    inputs.check(archive, inputs.SOURCES[archive.name], 'sha512')
    subprocess.run(['sh', src/'tools/native.sh', archive, work/'kernel'], cwd=src, check=True)
    return [work/'kernel/out'/name for name in ('netbsd.mt7921u', 'netbsd.mt7921u-probe')]


def codex(port):
    # This port needs a clean Git checkout and its prepared Cargo dependency tree.
    revision, expected = inputs.PROJECTS['codex-netbsd']
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=port).decode().strip()
    if git('rev-parse', 'HEAD') != revision or git('status', '--porcelain'):
        raise ValueError('use the clean, pinned Codex port checkout')
    import hashlib
    archive = subprocess.check_output(['git', 'archive', '--format=tar', revision], cwd=port)
    if hashlib.sha256(archive).hexdigest() != expected:
        raise ValueError('unexpected Codex sources')
    subprocess.run(['sh', 'tools/rebuild-media.sh'], cwd=port, check=True)
    return [port/'out/codex-media.tar.gz']


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=['theseus', 'kernels', 'codex'])
    cli.add_argument('cache', type=Path)
    cli.add_argument('work', type=Path, help='new private work directory')
    cli.add_argument('--port', type=Path, help='prepared Codex checkout, for codex only')
    args = cli.parse_args()
    if os.geteuid() == 0 or os.uname().sysname != 'NetBSD' or os.uname().release != '11.1' or os.uname().machine != 'amd64':
        cli.error('requires an ordinary account on NetBSD 11.1 amd64')
    if bool(args.port) != (args.action == 'codex'):
        cli.error('supply --port only for the codex build')
    if args.work.is_symlink() or args.cache.is_symlink():
        cli.error('use real directories')
    work, cache = args.work.resolve(), args.cache.resolve(strict=True)
    if (not re.fullmatch(r'[a-zA-Z0-9_+./-]+', str(work)) or work.is_relative_to(cache)
            or work.is_relative_to(registry.ROOT) or (args.port and work.is_relative_to(args.port.resolve()))):
        cli.error('choose a simple work path outside the checkout and cache')
    os.umask(0o022)
    os.environ.update(SOURCE_DATE_EPOCH=str(disk.EPOCH), LC_ALL='C', TZ='UTC',
                      GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_OBJECT_DIRECTORY', 'GIT_INDEX_FILE',
                'MAKEFLAGS', 'MAKEOBJDIR', 'MAKEOBJDIRPREFIX', 'MFLAGS'):
        os.environ.pop(key, None)
    work.mkdir(mode=0o700)
    (work/'out').mkdir()
    if args.action == 'codex':
        files = codex(args.port.resolve(strict=True))
    else:
        files = (theseus if args.action == 'theseus' else kernels)(cache, work)
    pins = {name: sha for sha, name in (line.split() for line in
            Path(__file__).with_name('components.txt').read_text().splitlines())}
    for path in files:
        print(f'SHA256 ({path.name}) = {disk.digest(path)}', flush=True)
        inputs.check(path, pins[path.name])
    for path in files:
        target = work/'out'/path.name
        if path != target:
            shutil.copy(path, target)
            inputs.check(target, pins[path.name])
    print('Verified component output in', work/'out')


if __name__ == '__main__':
    main()
