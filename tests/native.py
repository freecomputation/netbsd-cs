"""Portable negative tests. No installation, real devices or network access."""
from html.parser import HTMLParser
import bz2
import hashlib
import io
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/'build/native'))
import catalog
import disk
import inputs
import installer
import media
import package_index
import registry
import workstation


class Native(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_geometry(self):
        # A synthetic label is sufficient to exercise all offsets.
        start, count = disk.START, 64
        data = bytearray((start + count)*512)
        data[510:512] = data[start*512+510:start*512+512] = b'\x55\xaa'
        data[446], data[450] = 0x80, 169
        struct.pack_into('<II', data, 454, start, count)
        label = (start + 1)*512
        data[label:label+4] = data[label+132:label+136] = b'WEV\x82'
        struct.pack_into('<II', data, label+148, count, start)
        image = self.root/'image'
        image.write_bytes(data)
        disk.verify(image)
        for offset in (446, 450, 454, 458, 510, 511, label-2, label, label+132, label+148, label+152):
            with self.subTest(offset=offset):
                broken = data.copy()
                broken[offset] ^= 1
                image.write_bytes(broken)
                with self.assertRaises(ValueError):
                    disk.verify(image)
        image.write_bytes(data[:-1])
        with self.assertRaises(ValueError):
            disk.verify(image)

    def test_archive_entries(self):
        archive = self.root/'input.tar'
        for i, name in enumerate(('../escape', '/absolute', 'a/../b', 'a\nb', 'bad(name)', 'duplicate', 'link')):
            with self.subTest(name=name):
                with tarfile.open(archive, 'w') as tf:
                    entry = tarfile.TarInfo(name)
                    if name == 'link':
                        entry.type = tarfile.SYMTYPE
                        entry.linkname = '../escape'
                    tf.addfile(entry)
                    if name == 'duplicate':
                        tf.addfile(entry)
                with self.assertRaises(ValueError):
                    catalog.extract(archive, self.root/str(i))
        self.assertFalse((self.root/'escape').exists())
        with tarfile.open(archive, 'w') as tf:
            entry = tarfile.TarInfo('text')
            entry.size = 5
            tf.addfile(entry, io.BytesIO(b'hello'))
        with self.assertRaises(ValueError):
            catalog.extract(archive, self.root/'partial', {'text', 'missing'})

    def test_deterministic_catalog(self):
        stage = self.root/'offline'
        stage.mkdir()
        data = stage/'data'
        data.write_bytes(bytes(range(256)))
        first = catalog.archive(stage, self.root/'a.tar')
        data.chmod(0o700)
        os.utime(data, (0, 0))
        second = catalog.archive(stage, self.root/'b.tar')
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with tarfile.open(second) as tf:
            entry = tf.getmember('offline/data')
            self.assertEqual((entry.uid, entry.gid, entry.mode, entry.mtime), (0, 0, 0o644, disk.EPOCH))
        (stage/'link').symlink_to('data')
        with self.assertRaises(ValueError):
            catalog.archive(stage, self.root/'c.tar')

    def test_fail_closed(self):
        artifact = self.root/'blob'
        artifact.write_bytes(b'original')
        sha = disk.digest(artifact)
        inputs.check(artifact, sha)
        link = self.root/'link'
        link.symlink_to(artifact)
        with self.assertRaises(ValueError):
            inputs.check(link, sha)
        with self.assertRaises(FileExistsError):
            media.copy_file(artifact, link)
        artifact.write_bytes(b'different')
        with self.assertRaises(ValueError):
            inputs.check(artifact, sha)
        with self.assertRaises(ValueError):
            registry.read_index(artifact)
        for value in ('different', 'twice twice'):
            with self.assertRaises(ValueError):
                installer.substitute(value, 'twice', 'new')

    def test_pins_and_profiles(self):
        self.assertEqual(len(media.SETS), 20)
        self.assertEqual(len(inputs.SOURCES), 5)
        self.assertEqual(set(inputs.PROJECTS), {'lc', 'mt7921u', 'codex-netbsd', 'theseus-ccm', 'wmaker', 'fcbsd'})
        for revision, sha in inputs.PROJECTS.values():
            self.assertRegex(revision, r'^[0-9a-f]{40}$')
            self.assertRegex(sha, r'^[0-9a-f]{64}$')
        pins = (ROOT/'build/native/components.txt').read_text().splitlines()
        self.assertEqual(len(pins), len(workstation.LOCATIONS))
        self.assertEqual({s.split()[1] for s in pins}, set(workstation.LOCATIONS))
        for line in pins:
            self.assertRegex(line, r'^[a-f0-9]{64}  [a-zA-Z0-9.-]+$')
        groups = registry.profiles()
        self.assertEqual(set(groups), {'foundation', 'languages', 'extended', 'workstation', 'systems', 'mathematics', 'desktop', 'writing'})
        self.assertIn('guile30', groups['foundation'])
        self.assertTrue(set(s[0] for s in registry.lines('core.txt')) <= set(groups['workstation']))
        self.assertTrue({'go126', 'ruby34', 'ghc', 'openjdk21'} <= set(groups['languages']))

    def test_archive_selection(self):
        sizes = package_index.archives()
        self.assertEqual(len(sizes), 792)
        self.assertEqual(sum(sizes.values()), 2979589604)
        self.assertEqual(list(sizes), sorted(sizes))
        self.assertEqual(registry.SUMMARY, catalog.guide.SUMMARY)

    def test_index_creation(self):
        package = self.root/'example-1.tgz'
        package.write_bytes(b'fixture')
        dest = self.root/'pkg_summary.bz2'
        lock = f'SHA256 (All/{package.name}) = {disk.digest(package)}\n'.encode()
        summary = b'PKGNAME=example-1\n\n'
        pin = hashlib.sha256(bz2.compress(summary)).hexdigest()
        with patch.object(package_index, 'archives', return_value={'example-1': 7}), \
             patch.object(registry, 'SUMMARY', pin), \
             patch.object(inputs, 'PACKAGE_LOCK', hashlib.sha256(lock).hexdigest()), \
             patch.object(subprocess, 'check_output', return_value=summary) as reader:
            for bad in (b'short', b'altered'):
                package.write_bytes(bad)
                with self.assertRaises(ValueError):
                    package_index.create(self.root)
                reader.assert_not_called()
                self.assertFalse(dest.exists())
            package.write_bytes(b'fixture')
            reader.return_value = b'wrong'
            with self.assertRaises(ValueError):
                package_index.create(self.root)
            self.assertFalse(dest.exists())
            reader.return_value = summary
            package_index.create(self.root)
            self.assertEqual(bz2.decompress(dest.read_bytes()), summary)
            reader.reset_mock()
            package_index.create(self.root)
            reader.assert_not_called()
            dest.write_bytes(b'keep')
            with self.assertRaises(ValueError):
                package_index.create(self.root)
            self.assertEqual(dest.read_bytes(), b'keep')

    def test_library(self):
        class Links(HTMLParser):
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if 'id' in attrs:
                    ids.append(attrs['id'])
                if tag == 'a':
                    links.append(attrs['href'])
                if tag in ('script', 'iframe', 'img', 'object', 'link', 'form'):
                    raise ValueError(f'unexpected active or external element {tag}')
        ids, links = [], []
        research = ROOT/'research'
        page = (research/'library.html').read_text()
        Links().feed(page)
        self.assertEqual(len(ids), len(set(ids)))
        for href in links:
            if href.startswith('#'):
                self.assertIn(href[1:], ids)
            elif not href.startswith('https://'):
                file = (research/href).resolve()
                self.assertTrue(file.is_relative_to(ROOT) and file.is_file(), href)
        listing = subprocess.check_output(['sh', ROOT/'libexec/cs-labs', ROOT, '--list'], text=True)
        labs = {line.split()[0] for line in listing.splitlines()}
        self.assertEqual(len(labs), 22)
        self.assertEqual(set(re.findall(r'csupdate lab ([a-z]+)</code>', page)), labs)
        index = (research/'README.md').read_text()
        self.assertEqual(set(re.findall(r'^\| `([a-z]+)` \|', index, re.M)), labs)

    @unittest.skipIf(os.geteuid() == 0, 'reader runs as a regular user')
    def test_reading_room(self):
        def invoke(*args):
            return subprocess.run(['sh', ROOT/'libexec/csupdate', *args], env={'PATH': '/usr/bin:/bin'},
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
        listing = invoke('read', '--list')
        self.assertEqual(listing.returncode, 0)
        self.assertIn(b'UNIX at the Terminal', listing.stdout)
        self.assertEqual(invoke('launch', 'reading-room').stdout, listing.stdout)
        for number, name in enumerate('start labs guide handbook software projects books'.split(), 1):
            self.assertEqual(invoke('read', name).returncode, 0)
            self.assertEqual(invoke('read', name).stdout, invoke('read', str(number)).stdout)
        for bad in ('../LICENSE', '/etc/passwd', '*', '19', ''):
            result = invoke('read', bad)
            self.assertEqual((result.returncode, result.stdout), (2, b''))


if __name__ == '__main__':
    unittest.main()
