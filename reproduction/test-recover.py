"""Test recovery from a local bundle with disposable repositories and no network."""
from contextlib import redirect_stdout
import hashlib
import io
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
lib = runpy.run_path(str(HERE/'recover.py'))
recover = lib['recover']


def manifest(root):
    data = ''.join(f'SHA256 ({f.name}) = {hashlib.sha256(f.read_bytes()).hexdigest()}\n'
                   for f in sorted(root.iterdir()) if f.name!='SHA256').encode()
    (root/'SHA256').write_bytes(data)
    return hashlib.sha256(data).hexdigest()


class Recovery(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.umask,os.umask(0o077))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.src,self.inputs,self.out = (self.base/p for p in ('sources','inputs','new'))
        self.src.mkdir()
        self.inputs.mkdir()
        (self.inputs/'data').write_bytes(b'offline')
        adjust = patch.dict(recover.__globals__,INPUTS=manifest(self.inputs),TOTAL=(1,7))
        adjust.start()
        self.addCleanup(adjust.stop)
        for i in range(15):
            (self.src/str(i)).write_bytes(b'test')
        (self.src/'REVISION').write_text('0'*40+'\n')
        (self.src/'netbsd-cs.bundle').write_bytes(b'fixture')
        self.pin = manifest(self.src)

    def test_stop_before_git(self):
        with patch('subprocess.run') as invoke:
            for dest in (self.base,self.inputs/'bad',self.src/'bad'):
                self.assertRaises(ValueError,recover,self.src,self.pin,self.inputs,dest)
            self.assertRaises(ValueError,recover,self.src,'0'*64,self.inputs,self.out)
            (self.inputs/'data').write_bytes(b'changed')
            self.assertRaises(ValueError,recover,self.src,self.pin,self.inputs,self.out)
            invoke.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_staging(self):
        copy = lib['shutil'].copytree
        def modified(*a,**kw):
            stage = copy(*a,**kw)
            (stage/'netbsd-cs.bundle').write_bytes(b'bad')
            return stage
        with patch('shutil.copytree',modified),patch('subprocess.run') as invoke:
            self.assertRaises(ValueError,recover,self.src,self.pin,self.inputs,self.out)
            invoke.assert_not_called()
        self.assertEqual(manifest(self.src),self.pin)

    def test_restore(self):
        repo = self.base/'fixture'
        (repo/'reproduction').mkdir(parents=True)
        for name in ('sources','drill'):
            (repo/'reproduction'/(name+'.py')).write_text(
                'import os,sys,pathlib\nassert os.environ["GIT_ALLOW_PROTOCOL"]=="file"\n'
                f'pathlib.Path("{name}.txt").write_text(" ".join(sys.argv[1:]))\n')
        def git(*args):
            return subprocess.check_output(['git','-c','user.name=Test','-c','user.email=test@example.invalid',
                                            *args],cwd=repo,env=lib['ENV'])
        git('init','-q','--template=')
        git('add','reproduction')
        git('commit','-qm','test')
        git('bundle','create','-q',self.base/'repo.bundle','--all','HEAD')
        (self.base/'repo.bundle').replace(self.src/'netbsd-cs.bundle')
        (self.src/'REVISION').write_bytes(git('rev-parse','HEAD'))
        for i in range(6):
            (self.src/str(15+i)).write_bytes(b'test')
        pin = manifest(self.src)
        with redirect_stdout(io.StringIO()):
            recover(self.src,pin,self.inputs,self.out,check_only=True)
        replay = self.out/'replay'
        self.assertEqual((replay/'sources.txt').read_text(),f'{self.out}/sources --verify {pin} --with-research')
        self.assertEqual((replay/'drill.txt').read_text(),f'{self.inputs} {self.out}/drill --check-only')
        self.assertFalse((self.src/'netbsd-cs.bundle').samefile(self.out/'sources/netbsd-cs.bundle'))

    def test_drill_includes_all_tests(self):
        drill = runpy.run_path(str(HERE/'drill.py'))['drill']
        with redirect_stdout(io.StringIO()),patch('subprocess.run') as invoke:
            drill(self.inputs,self.out,False,True)
        commands = [call.args[0][2] for call in invoke.call_args_list]
        for path in [*HERE.glob('test*.py'),*HERE.glob('host/test*.py')]:
            self.assertEqual(commands.count(path),1,path.name)


if __name__=='__main__':
    unittest.main()
