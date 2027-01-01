"""Test the boot file review with disposable fixtures only."""
from contextlib import redirect_stdout
import hashlib
import io
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

lib = runpy.run_path(str(Path(__file__).with_name('kernel.py')))
version = b'NetBSD 11.1 (GENERIC) #0: test'


class Boot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root/'netbsd'
        self.file.write_bytes(version)
        self.file.chmod(0o644)
        self.pin = hashlib.sha256(version).hexdigest()

    def read(self, name='netbsd'):
        return lib['inspect'](self.root,name,self.pin,os.geteuid())

    def test_protection(self):
        self.assertEqual(self.read(),version)
        self.file.chmod(0o664)
        self.assertRaises(ValueError,self.read)
        self.file.chmod(0o644)
        self.root.chmod(0o770)
        self.assertRaises(ValueError,self.read)
        self.root.chmod(0o700)
        self.file.write_bytes(version+b'!')
        self.assertRaises(ValueError,self.read)

    def test_links(self):
        (self.root/'alias').symlink_to(self.file)
        (self.root/'parent').symlink_to(self.root)
        for path in ('alias','parent/netbsd','../netbsd','/netbsd'):
            self.assertRaises(ValueError,self.read,path)

    def test_selection(self):
        select = lib['selected']
        with patch.dict(select.__globals__,inspect=lambda *a:version):
            for name in ('netbsd','/netbsd.test',lib['ARCHIVE']+'netbsd.test'):
                select(name,version,self.pin)
            for name in ('','//netbsd','../netbsd','/etc/passwd','netbsd/other'):
                self.assertRaises(ValueError,select,name,version,self.pin)
            self.assertRaises(ValueError,select,'netbsd',version+b'x',self.pin)
            self.assertRaises(ValueError,select,'netbsd',version,'invalid')

    def test_level(self):
        audit = lib['audit']
        files = []
        def record(root,name,pin):
            files.append(name)
            return version
        with patch.dict(audit.__globals__,inspect=record),redirect_stdout(io.StringIO()):
            for level in (b'-1',b'0',b'1',b'2'):
                with patch('subprocess.check_output',side_effect=[b'netbsd',version,level]):
                    if int(level)<1:
                        self.assertRaisesRegex(ValueError,'Securelevel',audit,'generic',False)
                    else:
                        audit('generic',True)
        self.assertEqual(files.count('netbsd'),8)
        self.assertEqual(len(files),14)


if __name__=='__main__':
    unittest.main()
