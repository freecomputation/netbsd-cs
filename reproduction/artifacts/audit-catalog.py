#!/usr/pkg/bin/python3.13
"""Audit every archived package against the pinned or a newer signed pkgsrc database."""
import argparse
import base64
from collections import Counter
import datetime as dt
import gzip
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
INDEX = '681884c657a67fa8d7c996df2f9c1181e999c347c7f264851b84d62879eddd0c'
RING = 'f7f9bf30623bdc55f445e9704eb8b4460640e0c7a24892d28542c981971eab06'
ARMORED = '6d940d7f07253d1ab565e9a932af50220ee6c3032f3ee3319763b996f3233361'
FROZEN = '5e2d34bf0f64f5abeabeb79db444c294959f2a4bdce0108ad27fa7fa323c9432'
URL = 'https://cdn.NetBSD.org/pub/NetBSD/packages/vulns/pkg-vulnerabilities.gz'
ENV = dict(PATH='/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/bin', HOME='/nonexistent', LC_ALL='C', TZ='UTC')
MAX = 32 * 1024**2


def require(test, reason):
    if not test:
        raise ValueError(reason)


def read(path, pin=None, maximum=MAX):
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= maximum, 'unexpected file '+str(path))
    data = path.read_bytes()
    require(pin is None or sha256(data).hexdigest() == pin, 'checksum mismatch in '+str(path))
    return data


def index():
    base = ROOT / 'catalog'
    manifest = read(base/'SHA256', INDEX).decode('ascii')
    digest = dict(re.findall(r'^SHA256 \(([^()\n]+)\) = ([a-f0-9]{64})$', manifest, re.M))
    def lines(rel):
        return read(base/rel, digest[rel]).decode('utf-8').splitlines()
    names = {line.split('\t', 1)[0] for line in lines('inventory.tsv')[1:]}
    require(len(names) == 792, 'unexpected catalog size')
    groups = {}
    for row in lines('profiles.tsv')[1:]:
        name, count, *_ = row.split('\t')
        members = set(lines('profiles/'+name+'.list'))
        require(members <= names and len(members) == int(count), 'unexpected profile membership')
        groups[name] = members
    require(len(groups) == 8 and set.union(*groups.values()) == names, 'incomplete profile coverage')
    return names, groups, set(lines('advisories.txt'))


def database(data, work, names):
    path = work/'pkg-vulnerabilities'
    path.write_bytes(data)
    config = work/'pkg.conf'
    args = ['/usr/sbin/pkg_admin', '-C', str(config)]
    def run(*flags):
        return subprocess.run(args+list(flags), cwd=work, env=ENV, capture_output=True, timeout=180)
    check = run('check-pkg-vulnerabilities', '-s', str(path))
    require(check.returncode == 0 and not check.stderr, 'signed advisory file rejected by pkg_admin')
    stamp = re.findall(rb'^# \$NetBSD: pkg-vulnerabilities,v [0-9.]+ (\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) ', data, re.M)
    require(len(stamp) == 1, 'cannot identify the signed revision date')
    when = dt.datetime.strptime(stamp[0].decode('ascii'), '%Y/%m/%d %H:%M:%S').replace(tzinfo=dt.UTC)
    require(when <= dt.datetime.now(dt.UTC)+dt.timedelta(minutes=5), 'unexpected future date')
    audit = run('audit-batch', '-s', 'names')
    require(not audit.stderr, 'pkg_admin audit reported an error')
    lines = audit.stdout.decode('utf-8').splitlines()
    require(audit.returncode == int(bool(lines)), 'audit status inconsistent with output')
    for line in lines:
        fields = line.split()
        require(line.isprintable() and len(fields) >= 4 and fields[0] == 'Package' and fields[1] in names and fields[2] == 'has', 'unrecognized advisory format')
    require(len(lines) == len(set(lines)), 'duplicate advisory lines')
    return when, set(lines)


def compare(options, work):
    names, groups, reference = index()
    cache = ROOT/'seed/cache'
    armor = read(cache/'auth/pkgsrc-security.asc', ARMORED).decode('ascii').split('\n\n', 1)[1]
    key = base64.b64decode(''.join(s for s in armor.splitlines() if not s.startswith(('=', '-'))), validate=True)
    require(sha256(key).hexdigest() == RING, 'unexpected pkgsrc keyring')
    (work/'keyring').write_bytes(key)
    (work/'names').write_text(''.join(n+'\n' for n in sorted(names)))
    (work/'pkg.conf').write_text(f'GPG_KEYRING_PKGVULN={work}/keyring\nPKGVULNDIR={work}\n')
    data = read(cache/'audit/pkg-vulnerabilities', FROZEN)
    frozen, old = database(data, work, names)
    require(old == reference, 'saved advisory report differs from a fresh audit of the snapshot')
    if options.refresh:
        archive = work/'new.gz'
        subprocess.run(['/usr/pkg/bin/curl', '-q', '--silent', '--show-error', '--fail', '--proto', '=https',
                        '--proto-redir', '=https', '--location', '--max-time', '120', '--max-filesize', '8388608',
                        '--output', str(archive), URL], env=ENV, cwd=work, timeout=130, check=True)
        with gzip.open(archive, 'rb') as stream:
            data = stream.read(MAX+1)
        require(0 < len(data) <= MAX, 'unexpected database size')
    elif options.database:
        data = read(options.database)
    if options.refresh or options.database:
        stamp, observed = database(data, work, names)
        require(stamp > frozen or (stamp == frozen and sha256(data).hexdigest() == FROZEN), 'stale or inconsistent advisory revision')
    else:
        stamp, observed = frozen, old
    counts = Counter(line.split()[1] for line in observed)
    print('Signed pkgsrc data', stamp.isoformat(), 'SHA256', sha256(data).hexdigest())
    print('Profile          Versions   Affected   Matches')
    for group, members in groups.items():
        print(f'{group:15} {len(members):9} {len(members & counts.keys()):10} {sum(counts[m] for m in members):9}')
    print(f'{len(names)} distinct versions, {len(counts)} affected, {len(observed)} advisory matches.')
    print(f'{len(observed-old)} added and {len(old-observed)} absent compared with {frozen.date()} in this catalog.')
    for label, lines in [('+', observed-old), ('-', old-observed)]:
        for line in sorted(lines):
            print(label, line)
    if options.list:
        for line in sorted(observed):
            print(line)
    return int(bool(observed))


def main():
    cli = argparse.ArgumentParser(description=__doc__, epilog='Exit 0 for no matches, 1 for review, 2 for incomplete checks.')
    source = cli.add_mutually_exclusive_group()
    source.add_argument('--refresh', action='store_true', help='retrieve the public database over HTTPS in private scratch space')
    source.add_argument('--database', type=Path, help='compare a newer, signed, uncompressed pkg-vulnerabilities file')
    cli.add_argument('--list', action='store_true', help='print each advisory match')
    opts = cli.parse_args()
    if os.geteuid() == 0 or os.uname().sysname != 'NetBSD':
        cli.error('run as an ordinary NetBSD user')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='catalog-audit.', dir='/tmp') as d:
        return compare(opts, Path(d))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, KeyError, IndexError, OSError, EOFError, subprocess.SubprocessError) as exc:
        print('Incomplete audit.', exc, file=sys.stderr)
        sys.exit(2)
