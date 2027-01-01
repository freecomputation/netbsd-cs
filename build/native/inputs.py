"""Pinned inputs for a local NetBSD-CS build. No network operations here."""
import base64
import hashlib
from pathlib import Path
import re
import subprocess
import tarfile

from disk import digest
import media
import registry

PROJECTS = {name: (revision, sha) for name, revision, sha in (s.split() for s in
            Path(__file__).with_name('revisions.txt').read_text().splitlines())}
BOOKS = {
    'unix2.tgz': ('unix-at-the-terminal-v2', '854093cb7ce0a37ab619c02596ae004d60d15eddbab3a1dd832587f57c9f0e14'),
    'workbench.tgz': ('c-at-work-v1', 'a533eccae07510147dd1003d25be7b9b3db3586aecd08b86ef489c82ad549008'),
    'shelf.tgz': ('netbsd-shelf-v1', 'a6aec0108f39ab16a08e2ad04ab0b0296f46635128397f2ef610a2bc8a94046b'),
}
AUTH = {
    'hashes.asc': ('hashes/NetBSD-11.1_hashes.asc', '78effd5832c8cc8c1c46cc4fdcb31c6e7c27ac845e922a9381fb7ab8e149c913'),
    'security-officer.asc': ('PGP/security-officer%40netbsd.org.asc', 'c5cc5ce722aa878189eb4e9095d22bb309259ffec3ec30abd0799095aa013499'),
    'pkgsrc-security.asc': ('PGP/pkgsrc-security%40NetBSD.org.asc', '6d940d7f07253d1ab565e9a932af50220ee6c3032f3ee3319763b996f3233361'),
}
RELEASE_KEY = '271133262BF35CB50D4F504689261E17F5EF49FF'
ADVISORY_KEY = 'B8DD404FC682CF473AEEE227CD605D62E1EC970A'
PACKAGE_LOCK = Path(__file__).with_name('pkgsrc.sha256').read_text().strip()
VULN_URL = 'https://cdn.NetBSD.org/pub/NetBSD/packages/vulns/pkg-vulnerabilities.gz'
SOURCES = {name: sha for sha, name in (s.split() for s in
           (registry.ROOT/'build/source-sha512.txt').read_text().splitlines())}


def regular(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f'expected regular input {path}')


def check(path, expected, algorithm='sha256'):
    regular(path)
    if digest(path, algorithm) != expected:
        raise ValueError(f'input checksum mismatch at {path}')


def signature(auth, scratch, key, fingerprint, document):
    armored = (auth/(key+'.asc')).read_text().split('\n\n', 1)[1]
    packets = ''.join(line for line in armored.splitlines() if not line.startswith(('=', '-')))
    ring = scratch/(key+'.gpg')
    with ring.open('xb') as f:
        f.write(base64.b64decode(packets, validate=True))
    result = subprocess.run(['gpgv', '--keyring', ring.resolve(), '--status-fd', '1', document],
                            text=True, stdout=subprocess.PIPE, check=True)
    valid = re.findall(r'^\[GNUPG:\] VALIDSIG ([A-F0-9]+) ', result.stdout, re.M)
    if valid != [fingerprint]:
        raise ValueError(f'unexpected signer of {document}')


def authenticate(cache, scratch):
    scratch.mkdir(mode=0o700)
    auth = cache/'auth'
    for name, (_, expected) in AUTH.items():
        check(auth/name, expected)
    report = auth/'hashes.asc'
    db = cache/'audit/pkg-vulnerabilities'
    check(db, registry.VULNS)
    signature(auth, scratch, 'security-officer', RELEASE_KEY, report)
    signature(auth, scratch, 'pkgsrc-security', ADVISORY_KEY, db)
    entries = re.findall(r'^SHA512 \(NetBSD-11\.1/([^()\n]+)\) = ([0-9a-f]{128})$',
                         report.read_text(), re.M)
    for folder, prefix, pins in [('sets', 'amd64/binary/sets/', media.set_pins(cache)),
                                 ('src', 'source/sets/', SOURCES)]:
        for name, expected in pins.items():
            if [sha for path, sha in entries if path == prefix + name] != [expected]:
                raise ValueError(f'no unique signed release hash for {name}')
            check(cache/folder/name, expected, 'sha512')
    for name, (_, expected) in BOOKS.items():
        check(cache/'books'/name, expected)
    for name, (rev, expected) in PROJECTS.items():
        path = cache/'projects'/(name+'.tar')
        check(path, expected)
        with tarfile.open(path, 'r:') as archive:
            if archive.pax_headers.get('comment') != rev:
                raise ValueError(f'wrong git archive revision for {name}')


def metadata(contents, name, row):
    """Reconcile the installer's dependency and conflict rules with the resolver."""
    fields = {b'@name': [name], b'@pkgdep': row['DEPENDS'], b'@pkgcfl': row['CONFLICTS']}
    lines = [line.split(None, 1) for line in contents.splitlines() if line.startswith(b'@')]
    for tag, expected in fields.items():
        actual = [parts[1].decode() if len(parts) == 2 else '' for parts in lines if parts[0] == tag]
        if sorted(actual) != sorted(expected):
            raise ValueError(f'{tag.decode()} mismatch for {name}')


def build_record(package, name, row):
    """Identify the exact build even when another archive has the same name and version."""
    keys = ('+CONTENTS', '+BUILD_INFO', '+BUILD_VERSION')
    hashes = {}
    for index, entry in enumerate(package):
        if not entry.name.startswith('+'):
            break
        if index == 0 and entry.name != keys[0]:
            raise ValueError(f'invalid first package member for {name}')
        if entry.name not in keys:
            continue
        if entry.name in hashes or not entry.isfile() or not 0 < entry.size <= 32*1024**2:
            raise ValueError(f'invalid package metadata for {name}')
        contents = package.extractfile(entry).read()
        if entry.name == keys[0]:
            metadata(contents, name, row)
        hashes[entry.name] = hashlib.sha256(contents).hexdigest()
    if len(hashes) != len(keys):
        raise ValueError(f'missing package metadata for {name}')
    return ' '.join([name, *(hashes[k] for k in keys)]) + '\n'


def packages(cache, output):
    """Check the aggregate lock before parsing any package archive."""
    groups, chosen = registry.resolve(cache/'pkg/pkg_summary.bz2')
    lines = {}
    for name, row in sorted(chosen.items()):
        path = cache/'pkg'/(name+'.tgz')
        regular(path)
        if path.stat().st_size != int(row['FILE_SIZE'][0]):
            raise ValueError(f'wrong size for {name}')
        lines[name] = f'SHA256 (All/{path.name}) = {digest(path)}\n'
    lock = output/'packages.sha256'
    with lock.open('x') as stream:
        stream.writelines(lines.values())
    check(lock, PACKAGE_LOCK)
    with (output/'packages.builds').open('x') as stream:
        for name in lines:
            with tarfile.open(cache/'pkg'/(name+'.tgz'), 'r|xz') as package:
                stream.write(build_record(package, name, chosen[name]))
    registry.check_advisories(cache, output/'profiles', groups)
    registry.write_index(output/'packages.tsv', chosen)
    for group, names in groups.items():
        with (output/'profiles'/(group+'.sha256')).open('x') as stream:
            stream.writelines(lines[n] for n in sorted(names))
    return sorted(lines)
