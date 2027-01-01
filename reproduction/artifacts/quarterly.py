#!/usr/pkg/bin/python3.13
"""Compare saved packages with NetBSD's archived 11.0_2026Q4 x86_64 SHA-512 index, offline."""
import argparse
import bz2
import hashlib
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parent
INDEX = '2300883e1df9a8e20c3c6e73b672de0e0942defb2ba2e92d2cc96d762bc78492'
LOCK = 'a97c4ca87bf753e577ba146246770be0af4e74a653dfa1c56ccf08744077e6ba'
SUMMARY = '995a8b61d12226749c418ad3690b36845a84120c4fde7d55b1d956ebe464dbf4'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, expected):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 4000000, 'Unexpected input '+path.name)
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest()==expected, 'Different bytes for '+path.name)
    return data


def records(data, kind):
    found = {}
    for line in data.decode('ascii').splitlines():
        match = re.fullmatch(r'SHA'+str(kind)+r' \(All/([A-Za-z0-9_.+-]+\.tgz|pkg_summary\.(?:bz2|gz))\) = ([0-9a-f]+)', line)
        require(match and len(match[2]) == kind//4 and match[1] not in found, 'Invalid or repeated index entry')
        found[match[1]] = match[2]
    return found


def selection():
    upstream = records(bz2.decompress(pinned(ROOT/'quarterly/SHA512.bz2', INDEX)), 512)
    lock = records(pinned(ROOT/'seed/packages.sha256', LOCK), 256)
    require(len(upstream) == 29828 and len(lock) == 792 and all(n.endswith('.tgz') for n in lock), 'Unexpected inventory')
    require(lock.keys() <= upstream.keys(), 'Some packages are missing from the saved quarterly index')
    # This summary is rebuilt locally from verified archives. Only the archives use the upstream index.
    pinned(ROOT/'seed/cache/pkg/pkg_summary.bz2', SUMMARY)
    lock['pkg_summary.bz2'] = SUMMARY
    require({p.name for p in (ROOT/'seed/cache/pkg').iterdir()} == lock.keys(), 'Saved package directory differs from lock')
    return {k:(lock[k], None if k == 'pkg_summary.bz2' else upstream[k]) for k in sorted(lock)}


def verify_files(selected, rate):
    mismatches = []
    total = 0
    start = time.monotonic()
    for index, (name, expected) in enumerate(selected.items(), 1):
        package = ROOT/'seed/cache/pkg'/name
        require(package.is_file() and not package.is_symlink(), 'Expected a regular package file '+name)
        one = hashlib.sha256()
        two = hashlib.sha512()
        with package.open('rb') as f:
            while chunk := f.read(2**20):
                one.update(chunk)
                two.update(chunk)
                total += len(chunk)
                if rate:
                    delay = start+total/(rate*1024**2)-time.monotonic()
                    if delay>0:
                        time.sleep(delay)
        if one.hexdigest() != expected[0] or (expected[1] and two.hexdigest() != expected[1]):
            mismatches.append(name)
        if index%100==0:
            print('Checked', index, 'archives', flush=True)
    require(not mismatches, 'Review mismatches for '+', '.join(mismatches))
    print(f'All {len(selected)-1} packages match the lock and quarterly index. The reconstructed summary matches its own pin. Checked {total} bytes.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    choice = p.add_mutually_exclusive_group()
    choice.add_argument('--index-only', action='store_true', help='check the index and selection, omit the archive contents')
    choice.add_argument('--list', action='store_true', help='produce an expected SHA-512 list with paths relative to seed/cache/pkg')
    p.add_argument('--rate', type=int, default=0, help='limit reads to this many MiB/s, zero for unlimited')
    options = p.parse_args()
    require(options.rate >= 0 and os.geteuid()!=0, 'Use an ordinary account and a nonnegative rate')
    selected = selection()
    entries = ''.join(f'SHA512 ({name}) = {sha}\n' for name, (_,sha) in selected.items() if sha)
    if options.list:
        sys.stdout.write(entries)
        return
    recorded = ROOT/'quarterly/selected.SHA512'
    require(recorded.is_file() and not recorded.is_symlink() and recorded.read_bytes() == entries.encode('ascii'), 'Saved selection differs from upstream records')
    if options.index_only:
        print(f'{len(selected)-1} package names, quarterly digests and the separate summary pin checked. Archives skipped.')
    else:
        verify_files(selected, options.rate)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, EOFError) as error:
        sys.exit('Quarterly check stopped. '+str(error))
