"""Pinned inputs for a local NetBSD-CS build. No network operations here."""
import base64
from pathlib import Path
import re
import subprocess
import tarfile

from disk import digest
import media
import registry

PROJECTS = {
    'lc': ('bb1e1abf61340984f86d77f64769c9e5a4aeeac8',
           '859dc12063d6d015bcc49a15aac225d6b7ebff5cbdc8085b0fd58f75a33dc4fa'),
    'theseus-ccm': ('426b7d83b5bd9633a89e935267d17883fb6460d8',
                    '528d82cad6dfb30d96284501c1f8059539dffa03b375a1518ec92a742cc0cd8a'),
    'fcbsd': ('7aad88c16ce8227e10e1cef346ac69ab667d2b42',
              'd3c926f669d0daaae9a936da1df895af86d19c27cd9cfbd3da24c9a8fae52f59'),
    'wmaker': ('d0aa2cefcdd3ea72fa463213314757647cde46b3',
               'd2add730ea748707e1bb1bb5c7d4416bec9cdff1b421526daf2d01fea27c4f24'),
    'mt7921u': ('6bd079a9d8b140c1c8ce61263ffe531ca812231c',
                '90a666acd194019f1ac61508db6b8e79f00df28e1e20b9460fda159c24e30e36'),
    'codex-netbsd': ('9ed49b73e79179cbdc873d0fe10d5c4402563ca0',
                     '48c5de0981acc05bf3928c3a61ad54b0a045b329dfc5b5f38ba4298e2d2c41a1'),
}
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
PACKAGE_LOCK = '60910a7df19c5532d2e8c96e69955e24d4dff9a1672f6b38c96692f8f4c71699'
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
    for name in lines:
        with tarfile.open(cache/'pkg'/(name+'.tgz'), 'r|xz') as package:
            entry = next(iter(package))
            if entry.name != '+CONTENTS' or not entry.isfile() or entry.size > 32*1024**2:
                raise ValueError(f'invalid package metadata for {name}')
            names = [s for s in package.extractfile(entry).read().splitlines() if s.startswith(b'@name ')]
            if names != [b'@name '+name.encode()]:
                raise ValueError(f'invalid package identity for {name}')
    registry.check_advisories(cache, output/'profiles', groups)
    registry.write_index(output/'packages.tsv', chosen)
    for group, names in groups.items():
        with (output/'profiles'/(group+'.sha256')).open('x') as stream:
            stream.writelines(lines[n] for n in sorted(names))
    return sorted(lines)
