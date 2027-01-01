"""Exercise fragmented prompts and private guest diagnostics."""
import contextlib
import io
import os
from pathlib import Path
import runpy
import tempfile
import unittest

qa = runpy.run_path(str(Path(__file__).parent/'qa/run.py'))
Console = qa['Console']


class Prompt(unittest.TestCase):
    def fake(self, chunks):
        c = Console.__new__(Console)
        c.phase, c.text = 'install', ''
        self.sent = []
        def read():
            if not chunks:
                return False
            c.text += chunks.pop(0)
            return True
        c.poll = read
        c.enter = self.sent.append
        return c

    def test_default(self):
        stream = ['Shall we continue?', '\n>a: ', 'No']
        self.fake(stream).answer(r'Shall we continue\?', 'b', required='>a: No')
        self.assertFalse(stream)
        self.assertEqual(self.sent,['b'])

    def test_wait_for_acknowledgement(self):
        reason = 'Account setup incomplete. Set both'
        chunks = [reason,' passwords', '\nCommand failed','\nHit enter to ', 'continue']
        qa['acknowledge'](self.fake(chunks),reason)
        self.assertFalse(chunks)
        self.assertEqual(self.sent,[''])

    def test_unrelated_pause(self):
        c = self.fake(['Unexpected error', '\nHit enter to continue'])
        with self.assertRaises(RuntimeError):
            qa['acknowledge'](c,'Use a new login starting with')
        self.assertFalse(self.sent)

    def test_wrong_default(self):
        c = self.fake(['Shall we continue?', '\n>a: Yes'])
        with self.assertRaises(RuntimeError):
            c.answer(r'Shall we continue\?', 'b', required='>a: No')
        self.assertFalse(self.sent)

    def test_wrong_account(self):
        c = self.fake(['passwd -l root\nNew password:'])
        with self.assertRaises(RuntimeError):
            c.answer('New password:', 'example', required='passwd -l student')
        self.assertFalse(self.sent)

    def test_fatal_diagnostic_first(self):
        c = self.fake(['panic: guest stopped\nShall we continue?\n>a: No'])
        with self.assertRaisesRegex(RuntimeError, 'Stopped by the QA guest'):
            c.answer(r'Shall we continue\?', 'b', required='>a: No')
        self.assertFalse(self.sent)

    def test_drive_menu(self):
        stream = ['Available disks\n>a: wd0 (48G, QEMU HARDDISK)', '\nb: sd0 (7G, USB)', '\nx: Exit']
        view = self.fake(stream).wait('wd0',context=('Available disks','x: Exit'))
        self.assertIn('sd0 (',view)
        self.assertFalse(stream)


class Diagnostics(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vm = Path(tmp.name).resolve()/'vm-1'
        self.vm.mkdir(mode=0o700)
        self.log = self.vm/'install.log'
        self.log.touch(mode=0o600)
        self.d = runpy.run_path(str(Path(__file__).parent/'diagnostics.py'))

    def test_counts(self):
        data = b'ddb.onpanic: 1 -> 0\r\n\x1b[1Hpiixide0:0:0: lost interrupt\r\n'
        data += b'wd0d: DMA error reading fsbn 0\nwd0: soft error (corrected)\n'
        counts = self.d['scan'](data)
        self.assertEqual(list(counts.values()),[1,1,1,0,0])
        self.assertEqual(sum(self.d['scan'](b'panic: guest\nI/O error\nfatal trap').values()),3)

    def test_private(self):
        self.log.write_bytes(b'private text')
        self.assertFalse(any(self.d['read'](self.log).values()))
        self.log.chmod(0o644)
        with self.assertRaises(ValueError):
            self.d['read'](self.log)
        self.log.chmod(0o600)
        link = self.vm/'cold.log'
        link.symlink_to(self.log)
        with self.assertRaises(ValueError):
            self.d['read'](link)

    def test_running(self):
        (self.vm/'control').touch(mode=0o600)
        with self.assertRaisesRegex(ValueError,'Shut down'):
            self.d['check'](self.vm)

    def test_output(self):
        self.d['target']['stopped'] = lambda path: contextlib.nullcontext()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.log.write_bytes(b'private text')
            self.assertEqual(self.d['check'](self.vm),0)
            self.log.write_bytes(b'private text\nlost interrupt')
            self.assertEqual(self.d['check'](self.vm),1)
        self.assertNotIn('private text',out.getvalue())
        self.assertNotIn(os.fspath(self.vm),out.getvalue())


if __name__=='__main__':
    unittest.main()
