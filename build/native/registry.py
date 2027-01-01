"""Resolve only the pinned quarterly pkgsrc snapshot, without a host pkgin DB."""
import bz2
from collections import defaultdict
from functools import cache
from pathlib import Path
import re
import subprocess

from disk import digest

ROOT = Path(__file__).resolve().parents[2]
URL = 'https://cdn.netbsd.org/pub/pkgsrc/packages/NetBSD/x86_64/11.0_2026Q4/All/'
SUMMARY = '995a8b61d12226749c418ad3690b36845a84120c4fde7d55b1d956ebe464dbf4'
VULNS = '5e2d34bf0f64f5abeabeb79db444c294959f2a4bdce0108ad27fa7fa323c9432'
# Some stems are provided by several versions in different pkgsrc directories.
PREFER = dict(qemu='emulators/qemu', SDL2='devel/SDL2', SDL2_image='graphics/SDL2_image',
              bash='shells/bash', pkgconf='devel/pkgconf', pari='math/pari',
              libimagequant='graphics/libimagequant', dillo='www/dillo',
              librsvg='graphics/librsvg', ghc='lang/ghc910')


def lines(file):
    for line in (ROOT/'packages'/file).read_text().splitlines():
        if words := line.partition('#')[0].split():
            yield words


def profiles():
    groups = {'foundation': [word for word, in lines('foundation.txt')]}
    for group, *stems in lines('profiles.txt'):
        if group in groups or not re.fullmatch('[a-z]+', group) or not stems:
            raise ValueError(f'invalid profile {group}')
        groups[group] = stems
    groups['workstation'] += [word for word, in lines('core.txt')]
    return groups


@cache
def matches(pattern, name):
    status = subprocess.run(['pkg_admin', 'pmatch', pattern, name]).returncode
    if status not in (0, 1):
        raise ValueError(f'cannot compare {pattern} to {name}')
    return status == 0


def read_index(file):
    if file.is_symlink() or digest(file) != SUMMARY:
        raise ValueError('package index changed, use the original cached snapshot')
    index = defaultdict(list)
    for block in bz2.decompress(file.read_bytes()).decode(errors='replace').split('\n\n'):
        fields = defaultdict(list)
        for line in block.splitlines():
            key, _, value = line.partition('=')
            if key in ('DEPENDS', 'CONFLICTS', 'PKGNAME', 'PKGPATH', 'FILE_SIZE', 'SIZE_PKG',
                       'LICENSE', 'MACHINE_ARCH', 'OPSYS', 'OS_VERSION', 'FILE_NAME'):
                fields[key].append(value)
        if fields:
            name, = fields['PKGNAME']
            index[name.rsplit('-', 1)[0]].append(fields)
    return index


def stem(pattern):
    return re.split(r'[<>=]|-(?=\[|[0-9*])', pattern, 1)[0]


def resolve(file):
    index = read_index(file)
    chosen, result = {}, {}
    for group, roots in profiles().items():
        active, done, order = set(), set(), []

        def visit(key, pattern=None):
            rows = index[key]
            if key in PREFER:
                rows = [r for r in rows if r['PKGPATH'] == [PREFER[key]]]
            if len(rows) != 1 or key in active:
                raise ValueError(f'missing, ambiguous or cyclic dependency {key}')
            row, = rows
            name, = row['PKGNAME']
            if (not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9+._-]*', name) or
                    row['FILE_NAME'] != [name + '.tgz'] or row['OPSYS'] != ['NetBSD'] or
                    row['OS_VERSION'] != ['11.0'] or row['MACHINE_ARCH'] != ['x86_64'] or
                    (pattern and not matches(pattern, name))):
                raise ValueError(f'unexpected package {name} for {pattern or key}')
            if key in done:
                return
            active.add(key)
            for dep in sorted(row['DEPENDS']):
                visit(stem(dep), dep)
            active.remove(key)
            done.add(key)
            order.append(name)
            chosen[name] = row

        for key in roots:
            visit(key)
        result[group] = order
    for name, row in chosen.items():
        for pat in row['CONFLICTS']:
            # Restrict comparison by the literal initial portion, including
            # patterns like py[0-9]*-imaging-[0-9]* with a wildcard stem.
            prefix = re.match('[a-zA-Z0-9+._-]*', stem(pat)).group()
            for other in chosen:
                if other != name and other.startswith(prefix) and matches(pat, other):
                    raise ValueError(f'conflict between {name} and {other}')
    return result, chosen


def check_advisories(cache_dir, output, groups):
    audit = (cache_dir/'audit').resolve()
    database = audit/'pkg-vulnerabilities'
    if database.is_symlink() or digest(database) != VULNS:
        raise ValueError('incorrect advisory snapshot')
    subprocess.run(['pkg_admin', 'check-pkg-vulnerabilities', database], check=True)
    output.mkdir()
    config = output/'pkg_install.conf'
    config.write_text(f'PKGVULNDIR={audit}\n')
    try:
        for group, names in groups.items():
            lock = output/(group + '.list')
            lock.write_text(''.join(name+'\n' for name in names))
            check = subprocess.run(['pkg_admin', '-C', config, 'audit-batch', lock],
                                   capture_output=True, text=True)
            report = check.stdout.splitlines()
            if (check.stderr or check.returncode != int(bool(report)) or
                    any(not line.startswith('Package ') for line in report)):
                raise ValueError(f'advisory check failed for {group}: {check.stderr}')
            (output/(group + '.audit')).write_text(check.stdout)
            if group == 'foundation' and report:
                raise ValueError('foundation has outstanding advisories')
    finally:
        config.unlink()


def write_index(output, chosen):
    with output.open('x') as file:
        print('name\tpkgsrc\tarchive_bytes\tinstalled_bytes\tlicense', file=file)
        for name, row in sorted(chosen.items()):
            print(name, row['PKGPATH'][0], int(row['FILE_SIZE'][0]), int(row['SIZE_PKG'][0]),
                  (row['LICENSE'] or [''])[0] or 'review required', sep='\t', file=file)
