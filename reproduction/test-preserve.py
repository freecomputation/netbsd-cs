"""Check the backup writer using disposable synthetic inputs only."""
from pathlib import Path
from unittest.mock import patch
import hashlib
import os
import runpy
import tempfile
import unittest

mod = runpy.run_path(str(Path(__file__).with_name('preserve.py')))
preserve = mod['preserve']


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root/'out'
        self.src = self.root/'input'
        self.src.mkdir()
        self.data = b'example\n'
        self.sha = hashlib.sha256(self.data).hexdigest()
        (self.src/'one').write_bytes(self.data)
        (self.src/'private').write_bytes(b'exclude this file')
        def select(first,*unused):
            return {'artifacts/one':(first/'one',self.sha)}
        edit = patch.dict(preserve.__globals__,selection=select)
        edit.start()
        self.addCleanup(edit.stop)

    def save(self):
        preserve(self.out,[self.src])

    def test_read_back(self):
        self.save()
        preserve(self.out)
        self.assertFalse((self.out/'artifacts/private').exists())
        self.assertFalse(os.path.samefile(self.src/'one',self.out/'artifacts/one'))
        self.assertRaises(ValueError,self.save)
        (self.out/'artifacts/one').write_bytes(b'changed')
        self.assertRaises(ValueError,preserve,self.out)
        self.assertEqual((self.src/'one').read_bytes(),self.data)

    def test_unexpected_file(self):
        self.save()
        (self.out/'extra').touch()
        self.assertRaises(ValueError,preserve,self.out)

    def test_bad_input(self):
        (self.src/'one').write_bytes(b'wrong')
        self.assertRaises(ValueError,self.save)
        self.assertFalse((self.out/'SHA256').exists())
        self.assertFalse((self.out/'artifacts/one').exists())

    def test_links(self):
        (self.src/'one').rename(self.src/'real')
        (self.src/'one').symlink_to('real')
        self.assertRaises(ValueError,self.save)

    def test_permissions(self):
        self.save()
        (self.out/'artifacts/one').chmod(0o644)
        self.assertRaises(ValueError,preserve,self.out)

    def test_manifest(self):
        self.save()
        (self.out/'SHA256').write_bytes(b'wrong')
        self.assertRaises(ValueError,preserve,self.out)


if __name__=='__main__':
    os.umask(0o077)
    unittest.main()
