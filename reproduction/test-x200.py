"""Exercise the read-only USB helper without booting a guest or opening a device."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
import io
import runpy
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
tool = runpy.run_path(str(HERE/'x200.py'))


class Media(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(tool['SIZE'],7168*2**20)
        self.assertEqual((HERE/'artifacts/SHA256.raw').read_text(),
                         'SHA256 (netbsd-cs.img) = '+tool['PIN']+'\n')

    def test_prefix(self):
        data = b'boot image'
        digest = hashlib.sha256(data).hexdigest()
        with patch('builtins.print'):
            stream = io.BytesIO(data+b'other sectors')
            tool['check'](stream,len(data),digest)
            self.assertEqual(stream.read(),b'other sectors')
        for bad in (data[:-1],b'X'+data[1:]):
            with self.assertRaises(ValueError):
                tool['check'](io.BytesIO(bad),len(data),digest)

    def test_no_launch(self):
        with tempfile.TemporaryDirectory() as temp,patch('subprocess.run') as launch:
            root = Path(temp)
            regular,link = root/'short',root/'link'
            regular.write_bytes(b'corrupt')
            link.symlink_to(regular)
            for path in (root,regular,link):
                with self.assertRaises(ValueError):
                    tool['image'](path,True)
            launch.assert_not_called()

    def test_preview(self):
        with patch('os.uname',return_value=SimpleNamespace(sysname='NetBSD')):
            with patch('os.geteuid',return_value=0),self.assertRaises(ValueError):
                tool['preview'](5)
            with patch('os.geteuid',return_value=1000):
                cmd = tool['preview'](5)
                with self.assertRaises(ValueError):
                    tool['preview'](0)
        self.assertEqual(cmd[cmd.index('-nic')+1],'none')
        self.assertEqual(cmd[cmd.index('-cpu')+1],'Penryn')
        self.assertEqual(cmd[cmd.index('-monitor')+1],'none')
        self.assertIn('-nodefaults',cmd)
        self.assertNotIn('-drive',cmd)
        blocks = [cmd[i+1] for i,x in enumerate(cmd) if x=='-blockdev']
        self.assertEqual(len(blocks),2)
        self.assertIn('filename=/dev/fd/5,',blocks[0])
        self.assertTrue(all('read-only=on' in block for block in blocks))


if __name__=='__main__':
    unittest.main()
