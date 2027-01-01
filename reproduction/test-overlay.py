"""Check the limits on disposable boots without starting an emulator."""
from pathlib import Path
from types import SimpleNamespace
import runpy
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
k = runpy.run_path(str(HERE/'kernels.py'))
o = k['overlay']
qa = runpy.run_path(str(HERE/'qa/run.py'))


class Overlay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name).resolve()

    def test_archives_only(self):
        tools = self.work/'tools'
        inputs = tools/'qa/inputs'
        inputs.mkdir(parents=True)
        for name in ('run.py','record.py'):
            (tools/'qa'/name).write_text('raise RuntimeError()')
        for name in qa['TERMINAL']:
            (inputs/name).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Unexpected terminal archive'):
            o['runner'](tools,self.work/'run')

    def test_link(self):
        inputs = self.work/'qa/inputs'
        inputs.mkdir(parents=True)
        for name in qa['TERMINAL']:
            (inputs/name).symlink_to(HERE/'qa/inputs/SHA256')
        with self.assertRaisesRegex(ValueError,'Invalid terminal archive'):
            o['runner'](self.work,self.work/'run')

    def test_drive(self):
        cmd,env = o['machine'](qa,self.work,None)
        self.assertEqual(cmd[cmd.index('-nic')+1],'none')
        self.assertNotIn('-netdev',cmd)
        self.assertNotIn('-drive',cmd)
        self.assertEqual(env['TMPDIR'],str(self.work))
        self.assertEqual(o['drive']('/trial/target.raw'),['-drive',
            'file=/trial/target.raw,format=raw,if=ide,index=0,snapshot=on','-boot','order=c,strict=on'])

    def test_default(self):
        k['select'](None,'GENERIC')
        with self.assertRaises(KeyError):
            k['select'](None,'other')

    def test_selection(self):
        for ident,name in k['KERNELS'].items():
            steps = []
            menu = '3. Drop to boot prompt\nSPACE to stop countdown.\nOption 1 will be chosen in 5 seconds.'
            prompts = iter([menu,menu+'\nOption: [1]:','\n>','> rndseed /var/db/entropy-file\n>'])
            def wait(pattern,timeout,context):
                view = next(prompts)
                self.assertRegex(view,pattern)
                for check in context:
                    self.assertRegex(view,check)
            pipe = SimpleNamespace(write=steps.append,flush=lambda:steps.append(None))
            c = SimpleNamespace(wait=wait,proc=SimpleNamespace(stdin=pipe))
            c.enter = lambda text:qa['Console'].enter(c,text)
            c.answer = lambda *a,**kw:qa['Console'].answer(c,*a,**kw)
            k['select'](c,ident)
            self.assertEqual(steps,[b' ',None,b'3\r',None,b'rndseed /var/db/entropy-file\r',None,
                ('boot '+k['BASE']+'projects/kernels/'+name+'\r').encode(),None])

    def test_busy(self):
        vm = self.work/'vm-1'
        vm.mkdir(mode=0o700)
        (vm/'control').touch()
        with self.assertRaisesRegex(ValueError,'Shut down'):
            with o['target']['stopped'](vm):
                self.fail('Accepted running VM')


if __name__=='__main__':
    unittest.main()
