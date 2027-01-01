#!/usr/pkg/bin/python3.13
"""Check the program groups against the pinned package and PaX reports without running binaries."""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import hashlib
import io
import re
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
REPORT = '5a521b4b5b1f59e22014ab2a04cae7c24561416e1b76578cf154063d307fff3c'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    require(path.is_file() and not path.is_symlink(), 'Expected regular file '+path.name)
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def table(report, seed):
    lock = seed/'packages.sha256'
    require(digest(lock)==(ROOT/'build/native/pkgsrc.sha256').read_text().strip(), 'Wrong package lock')
    require(digest(report)==REPORT, 'Wrong program report')
    hashes = dict(re.findall(r'SHA256 \(All/([^)]+)\.tgz\) = ([0-9a-f]{64})',lock.read_text()))
    packages = defaultdict(dict)
    modes = {'-mprotect':'m','-mprotect,-aslr':'am'}
    for row in csv.DictReader(io.StringIO(report.read_text()),delimiter='\t'):
        package, name = row['package'], row['path']
        require(name not in packages[package] and row['mode']=='0755' and
                re.fullmatch('[A-Za-z0-9_./+-]+',name) and '..' not in name and not name.startswith('/'),name)
        packages[package][name] = modes[row['settings']]
    require(len(packages)==7 and sum(map(len,packages.values()))==96,'Unexpected selection')
    for package, files in sorted(packages.items()):
        archive = seed/'cache/pkg'/(package+'.tgz')
        require(digest(archive)==hashes[package], 'Wrong build for '+package)
        found = {}
        with tarfile.open(archive,'r:xz',stream=True) as tar:
            for entry in tar:
                if entry.name in files:
                    require(entry.isreg() and entry.mode==0o755 and entry.name not in found,entry.name)
                    with tar.extractfile(entry) as src:
                        h = hashlib.sha256()
                        while data:=src.read(2**20):
                            h.update(data)
                        found[entry.name] = h.hexdigest()
        require(found.keys()==files.keys() and len(set(files.values()))==1, 'Manifest mismatch for '+package)
        rows = ''.join(f'SHA256 ({name}) = {found[name]}\n' for name in sorted(files))
        yield ' '.join([package,next(iter(files.values())),hashlib.sha256(rows.encode()).hexdigest(),*sorted(files)])


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('review',type=Path,help='prepared review with seed and validation directories')
    p.add_argument('--print',action='store_true',dest='show')
    args = p.parse_args()
    try:
        data = '\n'.join(table(args.review/'validation/program-settings.tsv',args.review/'seed'))+'\n'
        if args.show:
            sys.stdout.write(data)
        else:
            script = (ROOT/'libexec/cs-programs').read_text()
            require(script.count("done <<'PROGRAMS'\n"+data+'PROGRAMS\n')==1,'Program groups differ')
            print('Verified 96 files across seven package builds.')
    except (OSError,ValueError,tarfile.TarError) as error:
        sys.exit('Program check failed. '+str(error))
