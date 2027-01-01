"""Reconstruct the selected pkgsrc records from checksum-pinned local archives."""
import bz2
import hashlib
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from disk import digest
import inputs
import registry

LIST = 'fc130e64895f6168e51b505faa52a5d54d993c011a9da0e949ba11cd5ee33d1c'


def archives():
    path = registry.ROOT/'packages/archives.txt'
    inputs.check(path, LIST)
    result = {}
    for line in path.read_text('ascii').splitlines():
        name, size = line.split()
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9+._-]*', name) or name in result or int(size) <= 0:
            raise ValueError('invalid archive list')
        result[name] = int(size)
    if list(result) != sorted(result) or len(result) != 792 or sum(result.values()) != 2979589604:
        raise ValueError('unexpected archive selection')
    return result


def create(folder):
    names = archives()
    dest = folder/'pkg_summary.bz2'
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('expected a private package directory')
    if os.path.lexists(dest):
        inputs.check(dest, registry.SUMMARY)
        return
    files = []
    manifest = hashlib.sha256()
    for name, size in names.items():
        path = folder/(name+'.tgz')
        inputs.regular(path)
        if path.stat().st_size != size:
            raise ValueError(f'wrong size for {name}')
        manifest.update(f'SHA256 (All/{path.name}) = {digest(path)}\n'.encode('ascii'))
        files.append(path.absolute())
    if manifest.hexdigest() != inputs.PACKAGE_LOCK:
        raise ValueError('archive lock mismatch before indexing')

    # Only now let the native metadata reader see the archives. No package installation.
    env = dict(PATH='/bin:/sbin:/usr/bin:/usr/sbin', HOME='/nonexistent', LC_ALL='C', TZ='UTC')
    rows = []
    for start in range(0, len(files), 20):
        batch = files[start:start+20]
        rows.append(subprocess.check_output(['/usr/sbin/pkg_info', '-X', *batch], env=env))
    with TemporaryDirectory(dir=folder) as tmp:
        candidate = Path(tmp)/dest.name
        candidate.write_bytes(bz2.compress(b''.join(rows)))
        inputs.check(candidate, registry.SUMMARY)
        os.link(candidate, dest)
