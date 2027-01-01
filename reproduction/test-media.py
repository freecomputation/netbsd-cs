"""Check media comparisons using tiny disposable files, never a disk device."""
from hashlib import sha256
import io
import os
from pathlib import Path
import runpy
import tempfile
import unittest

media = runpy.run_path(str(Path(__file__).with_name('media.py')))


class Trial(unittest.TestCase):
    def test_bytes(self):
        for value in (b'abc!',b'ab',b'xxx'):
            with self.assertRaisesRegex(ValueError,'Difference'):
                media['compare'](io.BytesIO(b'abc'),io.BytesIO(value),'sample')

    def test_independence(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp)/'a'
            b = Path(tmp)/'b'
            a.write_bytes(b'abc')
            b.hardlink_to(a)
            for alias in (a,b):
                with self.assertRaisesRegex(ValueError,'independent'):
                    media['pair'](a,alias,'sample')
            b.unlink()
            b.symlink_to(a)
            with self.assertRaisesRegex(ValueError,'independent'):
                media['pair'](a,b,'sample')

    @unittest.skipUnless(os.uname().sysname=='NetBSD','uses NetBSD cksum and gzip')
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            a,b,out = [root/s for s in ('a','b','out')]
            raw = media['RAW']
            data = bytes(range(256))*13
            for path in (a,b):
                for name in ('offline/REVISION','sysinst/usr/src/usr.sbin/sysinst/arch/amd64/sysinst',
                             'netbsd-cs.tar','root/usr/sbin/sysinst','root/sbin/newfs','root/sbin/mount_mfs',
                             'offline/packages.builds','root/etc/netbsd-cs/INSTALL.SHA256','SHA256','offline.tar',raw):
                    member = path/name
                    member.parent.mkdir(parents=True,exist_ok=True)
                    member.write_bytes(data)
            build = media['build']
            with self.assertRaisesRegex(ValueError,'7 GiB'):
                build(a,b,out,'0'*64)
            self.assertFalse(out.exists())
            old = build.__globals__['SIZE']
            try:
                build.__globals__['SIZE'] = len(data)
                for name in ('root/sbin/newfs','root/sbin/mount_mfs','root/usr/sbin/sysinst','offline/packages.builds'):
                    (b/name).write_bytes(b'changed')
                    with self.assertRaisesRegex(ValueError,'Difference in '+name):
                        build(a,b,out,sha256(data).hexdigest())
                    self.assertFalse(out.exists())
                    (b/name).write_bytes(data)
                with self.assertRaisesRegex(ValueError,'digest'):
                    build(a,b,root/'bad','0'*64)
                build(a,b,out,sha256(data).hexdigest())
                self.assertEqual((out/raw).read_bytes(),data)
                with self.assertRaisesRegex(ValueError,'new output'):
                    build(a,b,out,'0'*64)
            finally:
                build.__globals__['SIZE'] = old


if __name__=='__main__':
    if os.geteuid()==0:
        raise SystemExit('Use an ordinary account')
    os.umask(0o077)
    unittest.main()
