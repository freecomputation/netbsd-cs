"""Test recovery boundaries without real inputs or a guest."""
from contextlib import redirect_stdout
import hashlib
import io
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

here = Path(__file__).resolve().parent
lib = runpy.run_path(str(here/'drill.py'))
restore = runpy.run_path(str(here/'restore.py'))


class Drill(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.out = self.base/'restore'
        self.saved = self.base/'inputs'
        self.saved.mkdir(mode=0o700)

    def test_cache_isolation(self):
        original = self.saved/'pkg/one'
        original.parent.mkdir()
        original.write_bytes(b'original')
        rows = restore['manifest'](self.saved,['pkg/one'])
        copy = restore['working_copy']
        with patch.dict(copy.__globals__,CACHE=hashlib.sha256(rows).hexdigest()):
            copy(self.saved,self.out,rows)
            staged = self.base/'payload'
            staged.hardlink_to(self.out/'pkg/one')
            staged.write_bytes(b'changed')
            self.assertEqual(original.stat().st_nlink,1)
            self.assertEqual(original.read_bytes(),b'original')
            original.write_bytes(b'changed')
            self.assertRaises(ValueError,copy,self.saved,self.base/'invalid',rows)
            self.assertRaises(ValueError,copy,self.saved,self.base/'bad',rows+b'x')
            self.assertFalse((self.base/'bad').exists())

    def test_recheck_after_build(self):
        with redirect_stdout(io.StringIO()), patch('subprocess.run') as invoke:
            lib['drill'](self.saved,self.out,False,False)
        commands = [c.args[0] for c in invoke.call_args_list]
        checks = [c for c in commands if c[2].name=='preserve.py']
        self.assertEqual(checks,[commands[-1]]*2)
        self.assertEqual(commands[-1][3:],[self.saved,'--verify'])

    def test_overlap(self):
        link = self.base/'link'
        link.symlink_to(self.saved)
        for path in (self.saved,self.saved/'inside',link/'inside',lib['HERE']/'new',Path('relative')):
            with self.assertRaises(ValueError):
                lib['check_paths'](self.saved,path)
        self.assertEqual(list(self.saved.iterdir()),[])

    def test_private(self):
        self.saved.chmod(0o750)
        with self.assertRaises(ValueError):
            lib['check_paths'](self.saved,self.out)

    def test_stop(self):
        with redirect_stdout(io.StringIO()), patch('subprocess.run',side_effect=subprocess.CalledProcessError(1,'test')) as invoke:
            with self.assertRaises(subprocess.CalledProcessError):
                lib['drill'](self.saved,self.out,False,False)
            invoke.assert_called_once()
        self.assertFalse(self.out.exists())

    def test_check_only(self):
        with redirect_stdout(io.StringIO()), patch('subprocess.run') as invoke:
            lib['drill'](self.saved,self.out,False,True)
        calls = [c.args[0] for c in invoke.call_args_list]
        self.assertEqual([c[2].name for c in calls[-3:]],['preserve.py','prepare.py','restore.py'])
        self.assertIn('--check-only',calls[-1])
        for command in calls:
            self.assertNotIn('--archived-verifier',command)
            self.assertNotIn('--download',command)
        self.assertFalse((self.out/'build').exists())


if __name__=='__main__':
    unittest.main()
