"""Fail before unpacking an altered, incomplete or unexpected local snapshot."""
from pathlib import Path
import os
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
backup = runpy.run_path(str(HERE/'sources.py'))
components = runpy.run_path(str(HERE/'components.py'))


class Sources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.files = self.root/'sources'
        self.files.mkdir()
        for name in backup['NAMES']:
            for suffix in ('.bundle','.tips'):
                (self.files/(name+suffix)).write_bytes(b'fixture')
        (self.files/'REVISION').write_text('0'*40+'\n')
        manifest = self.files/'SHA256'
        manifest.write_bytes(backup['manifest'](self.files))
        self.pin = backup['digest'](manifest)

    def test_research_selection(self):
        snapshot = backup['snapshot']
        with self.assertRaisesRegex(ValueError,'contents'):
            snapshot(self.files,self.pin,True)
        projects = ['arbiter-synthesis','theseus','theseus-csm']
        names = sorted(backup['NAMES']+projects)
        self.assertEqual(len(names),11)
        for project in projects:
            for suffix in ('.bundle','.tips'):
                (self.files/(project+suffix)).write_bytes(b'fixture')
        manifest = self.files/'SHA256'
        manifest.write_bytes(backup['manifest'](self.files,names))
        pin = backup['digest'](manifest)
        with self.assertRaisesRegex(ValueError,'contents'):
            snapshot(self.files,pin)
        restore = Mock()
        with patch.dict(snapshot.__globals__,restore=restore), patch('builtins.print'):
            snapshot(self.files,pin,True)
        self.assertEqual([c.args[1] for c in restore.call_args_list],names)
        (self.files/'theseus.tips').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Changed source'):
            snapshot(self.files,pin,True)

    def test_wrong_pin(self):
        for pin in ('','0'*64):
            with self.assertRaisesRegex(ValueError,'pin mismatch'):
                backup['snapshot'](self.files,pin)

    def test_altered(self):
        (self.files/'lc.tips').write_text('changed')
        with self.assertRaisesRegex(ValueError,'Changed source'):
            backup['snapshot'](self.files,self.pin)

    def test_extra_and_missing(self):
        extra = self.files/'unknown'
        extra.touch()
        with self.assertRaisesRegex(ValueError,'contents'):
            backup['snapshot'](self.files,self.pin)
        extra.unlink()
        (self.files/'lc.bundle').unlink()
        with self.assertRaisesRegex(ValueError,'contents'):
            backup['snapshot'](self.files,self.pin)

    def test_linked(self):
        linked = self.files/'lc.bundle'
        linked.unlink()
        linked.symlink_to('lc.tips')
        with self.assertRaisesRegex(ValueError,'regular file'):
            backup['snapshot'](self.files,self.pin)
        with self.assertRaisesRegex(ValueError,'regular file'):
            components['source'](linked)

    def test_existing(self):
        with self.assertRaisesRegex(ValueError,'fresh output'):
            backup['snapshot'](self.files,None)
        self.assertEqual(backup['digest'](self.files/'SHA256'),self.pin)

    def test_project_drift(self):
        (self.root/'projects').mkdir()
        (self.root/'projects/lc.tar').write_bytes(b'bad archive')
        with self.assertRaisesRegex(ValueError,'Unexpected input'):
            components['trial'](self.root,self.files)


if __name__=='__main__':
    if os.geteuid()==0:
        raise SystemExit('Use an ordinary account')
    os.umask(0o077)
    unittest.main()
