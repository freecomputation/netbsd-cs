"""Check private copy validation with disposable files and no network access."""
import hashlib
import os
from pathlib import Path
import runpy
import tempfile
import unittest

check = runpy.run_path(str(Path(__file__).with_name('check-copy.py')))['check']


class Copies(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.umask,os.umask(0o077))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.root = self.parent/'copy'
        self.file = self.root/'nested/example'
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(b'example')
        self.manifest = self.root/'SHA256'
        self.row = 'SHA256 (nested/example) = '+hashlib.sha256(b'example').hexdigest()+'\n'
        self.write(self.row)

    def write(self, data):
        self.manifest.write_bytes(data.encode())
        self.pin = hashlib.sha256(data.encode()).hexdigest()

    def refuse(self):
        self.assertRaises(ValueError,check,self.root,self.pin)

    def test_data(self):
        self.assertEqual(check(self.root,self.pin),(1,7))
        self.assertRaises(ValueError,check,self.root,'0'*64)
        self.file.write_bytes(b'changed')
        self.refuse()
        self.file.unlink()
        self.refuse()

    def test_paths(self):
        for text in ('',self.row*2,self.row+'invalid\n'):
            self.write(text)
            self.refuse()
        for name in ('/tmp/file','../other','nested/../example','./nested/example','SHA256','nested//example'):
            self.write(self.row.replace('nested/example',name))
            self.refuse()

    def test_empty_file_and_nested_manifest(self):
        empty = self.file.parent/'SHA256'
        empty.touch()
        self.write(self.row+'SHA256 (nested/SHA256) = '+hashlib.sha256(b'').hexdigest()+'\n')
        self.assertEqual(check(self.root,self.pin),(2,7))

    def test_links(self):
        alias = self.parent/'alias'
        for path in (self.file,self.manifest):
            alias.hardlink_to(path)
            self.refuse()
            alias.unlink()
        for path in (self.file,self.manifest,self.file.parent,self.root):
            path.rename(alias)
            path.symlink_to(alias)
            self.refuse()
            path.unlink()
            alias.rename(path)

    def test_permissions(self):
        for path in (self.root,self.file.parent,self.file,self.manifest):
            before = path.stat().st_mode
            path.chmod(before|0o040)
            self.refuse()
            path.chmod(before)
        self.file.chmod(0o400)
        self.assertEqual(check(self.root,self.pin),(1,7))

    def test_extras_and_special_files(self):
        extra = self.root/'extra'
        extra.touch()
        self.refuse()
        extra.unlink()
        extra.mkdir()
        self.refuse()
        extra.rmdir()
        self.file.unlink()
        os.mkfifo(self.file)
        self.refuse()


if __name__=='__main__':
    unittest.main()
