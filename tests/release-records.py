"""Independently check cs-base pins against a verified 11.1 input cache."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'build/native'))
import inputs
import media

GROUPS = 'base base32 comp games gpufw man manhtml misc modules rescue tests text xbase xcomp xfont xserver'.split()
PREFIXES = {'bin', 'lib', 'libexec', 'rescue', 'sbin', 'stand', 'usr'}


def read_record(archive, name):
    with tarfile.open(archive, 'r|xz') as members:
        for entry in members:
            if entry.name != name:
                continue
            if not entry.isreg() or entry.size > 64*1024**2:
                raise ValueError(f'invalid entry {name}')
            return members.extractfile(entry).read()
    raise ValueError(f'missing {name}')


def reference(table):
    data = ''.join(f'SHA256 ({path}) = {sha}\n' for path, sha in sorted(table.items()))
    return hashlib.sha256(data.encode()).hexdigest()


def parse(records, data):
    for line in records.decode().splitlines():
        if ' type=file ' not in line or ' sha256=' not in line:
            continue
        fields = line.split()
        name = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), fields[0])
        path = Path(name)
        if not name.startswith('./') or '..' in path.parts or any(c in name for c in '\n\r\t\\()'):
            raise ValueError(f'invalid path {name!r}')
        if path.parts[0] not in PREFIXES or path.parts[:2] in (('usr', 'local'), ('usr', 'pkg')):
            continue
        sha = dict(field.split('=', 1) for field in fields[1:] if '=' in field)['sha256']
        if not re.fullmatch('[a-f0-9]{64}', sha) or data.setdefault(name, sha) != sha:
            raise ValueError(f'bad or conflicting digest for {name}')


def check(cache):
    with tempfile.TemporaryDirectory() as work:
        inputs.authenticate(cache, Path(work)/'audit')
    if not set(GROUPS + ['kern-GENERIC']).issubset(media.SETS):
        raise ValueError('unexpected release selection')
    root = cache/'sets'
    kernel = hashlib.sha256(read_record(root/'kern-GENERIC.tar.xz', './netbsd')).hexdigest()
    records, data = {}, {}
    for group in GROUPS:
        name = './etc/mtree/set.' + group
        raw = read_record(root/(group+'.tar.xz'), name)
        records[name] = hashlib.sha256(raw).hexdigest()
        parse(raw, data)
    found = dict(kernel=kernel, records=reference(records), contents=reference(data))
    script = (ROOT/'libexec/cs-base').read_text()
    for key, value in found.items():
        print(f'{key}={value}')
        if re.findall('^'+key+'=(.*)$', script, re.M) != [value]:
            raise ValueError(f'unexpected {key} pin')
    if len(records) != 16 or len(data) != 45446:
        raise ValueError('unexpected release file count')
    print(f'Confirmed GENERIC, {len(records)} manifests and {len(data)} static files.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path, help='complete native build cache')
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('use an ordinary account')
    check(args.cache.resolve(strict=True))
