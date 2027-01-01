#!/usr/pkg/bin/python3.13
"""Exercise recovery failure paths without downloading packages or booting a guest."""
import hashlib
import io
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
restore = runpy.run_path(str(HERE/'restore.py'))
prepare = restore['common']


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root/'result'
        self.cache = self.root/'cache'
        for name in 'sets src auth audit pkg books projects tools'.split():
            (self.cache/name).mkdir(parents=True)

    def refuse(self, reason):
        with self.assertRaisesRegex(ValueError,reason):
            restore['rebuild'](self.cache,self.out,True,False)
        self.assertFalse(self.out.exists())

    def test_bad_contents(self):
        self.refuse('836')
        for n in range(836):
            (self.cache/'pkg'/str(n)).touch()
        self.refuse('differs')
        (self.cache/'more').mkdir()
        self.refuse('eight')

    def test_permissions(self):
        (self.cache/'pkg').chmod(0o770)
        self.refuse('Unsafe')

    def test_link(self):
        (self.cache/'pkg/file').symlink_to(self.root/'absent')
        self.refuse('Unexpected')

    def test_overlap(self):
        self.out = self.cache/'inside'
        self.refuse('outside')

    def test_existing_output(self):
        self.out.write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError,'new directory'):
            restore['rebuild'](self.cache,self.out,False,True)
        self.assertEqual(self.out.read_bytes(),b'keep')

    def test_verifier_type(self):
        pkg,member = restore['MEMBERS']['gpgv']
        with tarfile.open(self.cache/'pkg'/(pkg+'.tgz'),'w:xz') as tar:
            item = tarfile.TarInfo(member)
            item.type = tarfile.SYMTYPE
            item.linkname = '../../other'
            tar.addfile(item)
        with self.assertRaisesRegex(ValueError,'Invalid verifier'):
            restore['verifier'](self.cache,self.out)
        self.assertFalse(os.path.lexists(self.out/'gpgv'))

    def test_verifier_pin(self):
        for pkg,member in restore['MEMBERS'].values():
            with tarfile.open(self.cache/'pkg'/(pkg+'.tgz'),'w:xz') as tar:
                item = tarfile.TarInfo(member)
                item.size = 4
                tar.addfile(item,io.BytesIO(b'test'))
        with self.assertRaisesRegex(ValueError,'Unexpected archived verifier'):
            restore['verifier'](self.cache,self.out)
        self.assertFalse(os.access(self.out/'gpgv',os.X_OK))

    def test_checkout(self):
        prepare['bundle'](HERE.parent,self.out)
        self.assertEqual(hashlib.sha256(self.out.read_bytes()).hexdigest(),prepare['PIN'])
        self.assertEqual(subprocess.check_output(['git','bundle','list-heads',self.out],env=prepare['ENV'],
                                                text=True),prepare['REV']+' HEAD\n')
        self.assertEqual((HERE/'artifacts/REVISION').read_text(),prepare['REV']+'\n')
        raw = restore['OUTPUTS']['netbsd-cs.img']
        self.assertEqual((HERE/'artifacts/SHA256.raw').read_text(),f'SHA256 (netbsd-cs.img) = {raw}\n')


if __name__=='__main__':
    os.umask(0o077)
    if os.geteuid()==0 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        sys.exit('Run as an ordinary user with python3.13 -IBS')
    unittest.main()
