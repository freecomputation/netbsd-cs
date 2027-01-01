#!/usr/pkg/bin/python3.13
"""Check that manifests describe every file in the private review directory."""
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

ROOT = Path(__file__).resolve().parent
GROUPS = 'base-reference catalog codex-inputs distfiles licenses pkgsrc quarterly recipes review schema seed verification'.split()
IMAGES = {'netbsd-cs.img', 'netbsd-cs.img.gz'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def listed(file, algorithm='SHA256'):
    require(file.is_file() and not file.is_symlink() and file.stat().st_size < 2**20, 'unexpected manifest '+file.name)
    records = {}
    for line in file.read_text(encoding='utf-8').splitlines():
        m = re.fullmatch(algorithm+r' \(([^()\x00-\x1f]+)\) = ([0-9a-f]+)', line)
        require(m and len(m[2]) == int(algorithm[3:])//4, 'invalid record in '+str(file))
        name, digest = m.groups()
        path = PurePosixPath(name)
        require(path.parts and not path.is_absolute() and '..' not in path.parts and name == path.as_posix(), 'invalid file name')
        require(name not in records, 'duplicate name in '+str(file))
        records[name] = digest
    require(records, 'empty manifest '+file.name)
    return records


def files(root):
    def fail(error):
        raise error
    result = set()
    for base, dirs, names in os.walk(root, onerror=fail, followlinks=False):
        for name in dirs+names:
            path = Path(base)/name
            rel = path.relative_to(root).as_posix()
            mode = path.lstat().st_mode
            require(stat.S_ISDIR(mode) or stat.S_ISREG(mode), 'unexpected link or special file '+rel)
            if stat.S_ISREG(mode):
                result.add(rel)
    return result


def check(root):
    actual = files(root)
    review = listed(root/'SHA256.review')
    for name, digest in review.items():
        require(name in actual and (root/name).stat().st_size < 64*1024**2, 'unexpected review file '+name)
        require(sha256((root/name).read_bytes()).hexdigest() == digest, 'changed review file '+name)
    expected = {'SHA256.review'} | set(review) | IMAGES
    for item in ('SHA256', 'SHA256.raw', 'SHA512', 'SHA256.inputs', 'REVISION', 'verify-kit.sh', 'kit-contents.py', 'bom.py', 'audit-catalog.py', 'advisory-impact.py', 'coverage.py', 'license-evidence.py', 'recipe-check.py', 'quarterly.py', 'package-policy.py', 'distfiles.py', 'netbsd-cs.cdx.xml'):
        require(item in review, 'unrecorded review file '+item)
    for group in GROUPS:
        require(group+'/SHA256' in review, 'missing manifest for '+group)
        for name in listed(root/group/'SHA256'):
            full = group+'/'+name
            require(full not in expected, 'overlapping checksum records for '+full)
            expected.add(full)
    require(expected == actual, 'unlisted or missing files '+repr(sorted(expected ^ actual)[:10]))
    require(listed(root/'SHA256.inputs').keys() <= review.keys(), 'untracked build inputs')
    sha = listed(root/'SHA256')
    require(sha.keys() == listed(root/'SHA512', 'SHA512').keys() == IMAGES, 'both images must have both digests')
    require(listed(root/'SHA256.raw') == {'netbsd-cs.img': sha['netbsd-cs.img']}, 'different raw checksums')
    require((root/'netbsd-cs.img').stat().st_size == 7*1024**3 and 0 < (root/'netbsd-cs.img.gz').stat().st_size < 7*1024**3, 'unexpected image size')
    print(f'{len(actual)} files accounted for, including {len(review)} checked review files.')


if __name__ == '__main__':
    try:
        check(ROOT)
    except (ValueError, OSError) as exc:
        sys.exit('Review check failed. '+str(exc))
