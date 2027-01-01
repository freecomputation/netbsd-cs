"""Small offline checks for the report and CLI recovery tools."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
reports = runpy.run_path(str(HERE/'reports.py'))
cli = runpy.run_path(str(HERE/'cli.py'))
settings = runpy.run_path(str(HERE/'settings.py'))


class Inputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root/'new'
        self.src = self.root/'src'
        self.src.mkdir()

    def test_ledger(self):
        data = self.src/'input'
        data.write_bytes(b'one')
        pin = sha256(('SHA256 (input) = '+sha256(b'one').hexdigest()+'\n').encode()).hexdigest()
        ledger = reports['ledger']
        ledger(self.src,['input'],expected=pin)
        with self.assertRaises(FileExistsError):
            ledger(self.src,['input'])
        data.write_bytes(b'two')
        with self.assertRaisesRegex(ValueError,'Different'):
            ledger(self.src,['input'],'second',pin)

    def test_saved_source(self):
        (self.src/'quarterly').mkdir()
        (self.src/'quarterly/SHA512.bz2').symlink_to(HERE/'README.md')
        with self.assertRaisesRegex(ValueError,'unsafe input'):
            reports['sources'](self.out,self.src)
        self.assertFalse((self.out/'quarterly/SHA512.bz2').exists())

    def test_settings(self):
        (self.src/'validation').mkdir()
        (self.src/'validation/program-settings.tsv').write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError,'Different program report'):
            settings['verify'](self.src)

    def test_private_entry(self):
        for i,name in enumerate(('.git','.netrc','credentials.toml','credentials.json','.ssh','.gnupg')):
            folder = self.src/str(i)
            (folder/'upstream').mkdir(parents=True)
            (folder/'upstream'/name).touch()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError,'Unexpected source entry'):
                cli['archive'](folder,self.root/str(i))

    def test_link(self):
        (self.src/'upstream').symlink_to(HERE/'README.md')
        with self.assertRaisesRegex(ValueError,'Unexpected link'):
            cli['archive'](self.src,self.out)

    def test_prefix(self):
        (self.src/'upstream').write_bytes(os.fsencode(self.src))
        with self.assertRaisesRegex(ValueError,'Private source prefix'):
            cli['archive'](self.src,self.out)

    def test_existing_and_nested(self):
        self.out.write_bytes(b'unchanged')
        for target in (self.out,self.src/'inside'):
            with self.assertRaisesRegex(ValueError,'fresh output'):
                cli['save'](self.src,target,None)
        self.assertEqual(self.out.read_bytes(),b'unchanged')

    def test_wrong_checkout(self):
        git = cli['git']
        git(self.src,'init','-q')
        git(self.src,'-c','user.name=Fixture','-c','user.email=fixture@example.invalid',
            'commit','-q','--allow-empty','-m','fixture')
        with self.assertRaisesRegex(ValueError,'reviewed port'):
            cli['save'](self.src,self.out,None)
        self.assertFalse(self.out.exists())


if __name__=='__main__':
    if os.geteuid()==0:
        raise SystemExit('Use an ordinary account')
    os.umask(0o077)
    unittest.main()
