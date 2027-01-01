"""Explicit, optional network step. The builder never calls this module."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
import inputs
import media
import package_index
import registry


def download(url, path, sha=None, *, size=None, algorithm='sha256', decompress=False):
    def valid(file):
        inputs.regular(file)
        if size is not None and file.stat().st_size != size:
            raise ValueError(f'unexpected size for {file.name}')
        if sha is not None:
            inputs.check(file, sha, algorithm)

    if path.is_symlink() or path.exists():
        valid(path)
        return
    with TemporaryDirectory(dir=path.parent) as tmp:
        temp = Path(tmp)/path.name
        dest = temp.with_suffix('.gz') if decompress else temp
        print(f'Fetching {path.name}', flush=True)
        limit = ['--max-filesize', str(size)] if size is not None else []
        subprocess.run(['curl', '-q', '--fail', '--silent', '--show-error', '--location',
                        '--proto', '=https', '--proto-redir', '=https', '--retry', '5',
                        '--retry-all-errors', '--connect-timeout', '30', '--speed-limit', '256',
                        '--speed-time', '90', *limit, '--output', dest, url], check=True)
        if decompress:
            with gzip.open(dest, 'rb') as source, temp.open('xb') as out:
                shutil.copyfileobj(source, out)
        valid(temp)
        os.link(temp, path)


def project(cache, name, revision, sha):
    dest = cache/'projects'/(name+'.tar')
    if dest.exists() or dest.is_symlink():
        inputs.check(dest, sha)
        return
    owner = 'window-maker' if name == 'wmaker' else 'freecomputation'
    url = f'https://github.com/{owner}/{name}.git'
    with TemporaryDirectory(dir=dest.parent) as tmp:
        def git(*args, **kwargs):
            env = {'PATH': os.environ['PATH'], 'HOME': str(Path(tmp).resolve()),
                   'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
                   'GIT_TERMINAL_PROMPT': '0', 'LC_ALL': 'C'}
            subprocess.run(['git', *args], cwd=tmp, env=env, check=True, **kwargs)
        git('init', '--bare', '-q')
        git('fetch', '--depth=1', '--no-tags', url, revision)
        candidate = Path(tmp)/dest.name
        with candidate.open('xb') as file:
            git('-c', 'tar.umask=0002', 'archive', '--format=tar', revision, stdout=file)
        inputs.check(candidate, sha)
        os.link(candidate, dest)


def main(cache):
    if os.geteuid() == 0 or cache.is_symlink():
        raise ValueError('use a private cache as an ordinary user')
    cache.mkdir(mode=0o700, exist_ok=True)
    if cache.stat().st_uid != os.geteuid() or cache.stat().st_mode & 0o022:
        raise ValueError('cache must be yours and protected from changes by other users')
    for directory in ('sets', 'src', 'audit', 'auth', 'books', 'projects', 'pkg', 'tools'):
        path = cache/directory
        path.mkdir(exist_ok=True)
        if path.is_symlink() or path.stat().st_uid != os.geteuid() or path.stat().st_mode & 0o022:
            raise ValueError(f'unsafe location {path}')
    for file, (path, sha) in inputs.AUTH.items():
        download('https://cdn.netbsd.org/pub/NetBSD/security/'+path, cache/'auth'/file, sha)
    download(inputs.VULN_URL, cache/'audit/pkg-vulnerabilities', registry.VULNS, decompress=True)
    if os.path.lexists(cache/'pkg/pkg_summary.bz2'):
        inputs.check(cache/'pkg/pkg_summary.bz2', registry.SUMMARY)
    sets = media.RELEASE+'amd64/binary/sets/'
    download(sets+'SHA512', cache/'sets/SHA512', media.SET_INDEX)
    for file, sha in media.set_pins(cache).items():
        download(sets+file, cache/'sets'/file, sha, algorithm='sha512')
    for file, sha in inputs.SOURCES.items():
        download(media.RELEASE+'source/sets/'+file, cache/'src'/file, sha, algorithm='sha512')
    for file, (tag, sha) in inputs.BOOKS.items():
        url = f'https://github.com/freecomputation/netbsd-cs/releases/download/{tag}/{file}'
        download(url, cache/'books'/file, sha)
    for name, (revision, sha) in inputs.PROJECTS.items():
        project(cache, name, revision, sha)
    with TemporaryDirectory(dir=cache) as tmp:
        inputs.authenticate(cache, Path(tmp)/'auth')
        chosen = package_index.archives()

        def package(name):
            file = name+'.tgz'
            download(registry.URL+file, cache/'pkg'/file, size=chosen[name])

        with ThreadPoolExecutor(2) as pool:
            list(pool.map(package, sorted(chosen)))
        package_index.create(cache/'pkg')
        names = inputs.packages(cache, Path(tmp))
        print(f'Verified {len(names)} archives. Supply the local component builds under tools/.')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: python3.13 build/native/fetch.py CACHE')
    os.umask(0o022)
    os.environ.update(LC_ALL='C', TZ='UTC')
    main(Path(sys.argv[1]).absolute())
