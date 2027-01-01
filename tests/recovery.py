"""Build a tiny installer tree locally and exercise offline recovery."""
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'build/native'))
import catalog
import disk
import inputs
import media
import recover
import workstation


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        work = Path(temp.name)
        self.dest = work/'new'
        self.medium = work/'mount'
        self.index = self.medium/'etc/netbsd-cs/INSTALL.SHA256'
        self.payload = self.medium/'amd64/offline.tar'
        self.stage = work/'offline'
        self.cache = work/'cache'
        self.repo = work/'repo'
        self.repo.mkdir()
        for name in recover.DIRECT.values():
            put(self.cache/name, name.encode())
        for key, name in recover.PACKED.items():
            put(self.cache/name, name.encode())
            put(self.stage/key, name.encode())
        lock = hashlib.sha256()
        for name in ['a-1', 'a-10', 'b+-2']:
            filename = name+'.tgz'
            put(self.cache/'pkg'/filename, name.encode())
            path = put(self.stage/'All'/filename, name.encode())
            lock.update(f'SHA256 (All/{filename}) = {disk.digest(path)}\n'.encode())
        put(self.repo/'build/native/pkgsrc.sha256', lock.hexdigest().encode())
        put(self.repo/'script', b'example\n').chmod(0o755)
        shutil.copytree(self.repo, self.stage/'dist')
        recover.git(self.repo, 'init', '-q', '--template=', '-b', 'main')
        recover.git(self.repo, 'add', '--all')
        for msg in ('first', 'second'):
            recover.git(self.repo, '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
                        'commit', '-q', '--allow-empty', '-m', msg)
        self.rev = recover.git(self.repo, 'rev-parse', 'HEAD').decode().strip()
        put(self.stage/'REVISION', (self.rev+'\n').encode())
        for name in ('etc/netbsd-cs/target.sh', 'sbin/newfs', 'usr/sbin/sysinst'):
            put(self.medium/name, name.encode())
        for name, target in recover.DIRECT.items():
            if name.startswith('amd64/binary/'):
                put(self.medium/name, target.encode())
        put(self.cache/'tools/do-not-copy', b'local')
        recover.preserve(self.cache, work, self.medium, self.repo, media.copy_file)
        self.pack()

    def pack(self):
        self.payload.unlink(missing_ok=True)
        self.index.unlink(missing_ok=True)
        catalog.archive(self.stage, self.payload)
        files = [p for p in self.medium.rglob('*') if p.is_file()]
        media.checksums(self.medium, files, self.index)

    def restore(self):
        recover.restore(self.medium, self.dest, self.rev)

    def test_round_trip(self):
        self.restore()
        source = self.dest/'source'
        self.assertEqual(recover.git(source, 'archive', 'HEAD'), recover.git(self.repo, 'archive', 'HEAD'))
        self.assertEqual(recover.git(source, 'rev-list', '--count', 'HEAD'), b'1\n')
        self.assertEqual(recover.git(source, 'remote'), b'')
        def files(directory):
            return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob('*') if p.is_file()}
        expected = files(self.cache)
        del expected['tools/do-not-copy']
        self.assertEqual(files(self.dest/'cache'), expected)
        with self.assertRaises(FileExistsError):
            self.restore()

    def test_coverage(self):
        # New pinned inputs must also be recoverable from the installer.
        required = {'pkg/pkg_summary.bz2', 'audit/pkg-vulnerabilities', 'sets/SHA512'}
        for folder, names in [('tools', workstation.LOCATIONS), ('src', inputs.SOURCES),
                              ('auth', inputs.AUTH), ('books', inputs.BOOKS)]:
            required.update(folder+'/'+s for s in names)
        required.update('projects/'+s+'.tar' for s in inputs.PROJECTS)
        required.update('sets/'+s+'.tar.xz' for s in media.SETS)
        self.assertEqual(required, set(recover.DIRECT.values()) | set(recover.PACKED.values()))

    def test_changed_formatter(self):
        (self.medium/'sbin/newfs').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'installer checksum failed for sbin/newfs'):
            self.restore()
        self.assertFalse(self.dest.exists())

    def test_bad_manifest(self):
        lines = self.index.read_text().splitlines(keepends=True)
        for invalid in (lines[1:], lines+lines[:1], lines+['unknown\n']):
            self.index.write_text(''.join(invalid))
            with self.assertRaises(ValueError):
                self.restore()
            self.assertFalse(self.dest.exists())

    def test_wrong_revision_and_damage(self):
        for rev in ('', self.rev[:12], '0'*40):
            with self.assertRaises(ValueError):
                recover.restore(self.medium, self.dest, rev)
        self.payload.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'checksum failed'):
            self.restore()
        self.assertFalse(self.dest.exists())

    def test_changed_commit(self):
        path = self.medium/'amd64/rebuild/commit'
        path.write_bytes(path.read_bytes()+b'more')
        self.pack()
        with self.assertRaisesRegex(ValueError, 'commit ID'):
            self.restore()

    def test_changed_tree(self):
        (self.stage/'dist/script').chmod(0o644)
        self.pack()
        with self.assertRaisesRegex(ValueError, 'tree mismatch'):
            self.restore()

    def test_changed_packages(self):
        (self.stage/'All/a-1.tgz').write_bytes(b'changed')
        self.pack()
        with self.assertRaisesRegex(ValueError, 'package lock'):
            self.restore()

    def test_bad_members(self):
        for name in ('/outside', 'offline/dist/../bad', 'offline/dist/.git/config', 'offline/dist/link', 'offline/dist/twice'):
            with self.subTest(name=name):
                with tarfile.open(self.payload, 'w') as tar:
                    item = tarfile.TarInfo(name)
                    if name.endswith('link'):
                        item.type = tarfile.SYMTYPE
                        item.linkname = '../bad'
                    tar.addfile(item)
                    if name.endswith('twice'):
                        tar.addfile(item)
                with self.assertRaisesRegex(ValueError, 'unsafe or duplicate'):
                    recover.unpack(self.payload, self.dest, self.cache, self.rev)
        self.assertFalse((self.dest.parent/'bad').exists())


if __name__ == '__main__':
    unittest.main()
