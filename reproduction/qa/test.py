#!/usr/pkg/bin/python3.13
"""Local unit checks for the offline guest harness, without booting QEMU."""
from pathlib import Path
import argparse, io, os, runpy, socket, tempfile
import unittest

HERE = Path(__file__).resolve().parent
run = runpy.run_path(str(HERE/'run.py'))
target = runpy.run_path(str(HERE/'verify-target.py'))


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.vm = self.work/'vm-20'
        self.args = argparse.Namespace(guest=self.vm, phase='install', accept_advisories=False,
                                       image=self.work/'fixture.img', cpu='core2duo', memory=1536, qemu_root=None)
        self.args.image.write_text('invalid')

    def reject(self, match):
        with self.assertRaisesRegex((ValueError, OSError), match):
            run['prepare'](self.args)

    def test_existing_target(self):
        self.vm.mkdir()
        (self.vm/'target.raw').write_bytes(b'unchanged')
        self.reject('fresh VM name')
        self.assertEqual((self.vm/'target.raw').read_bytes(), b'unchanged')

    def test_linked_target(self):
        self.vm.symlink_to(self.work/'other')
        self.reject('canonical')

    def test_ambiguous_path(self):
        self.args.guest = self.work/'vm-20,option'
        self.reject('canonical')

    def test_wrong_image(self):
        self.reject('file size')
        self.assertFalse(self.vm.exists())

    def test_linked_image(self):
        self.args.image = self.work/'image-link'
        self.args.image.symlink_to(self.work/'fixture.img')
        self.reject('canonical')

    def test_permissions(self):
        self.work.chmod(0o750)
        self.reject('private directory')

    def test_explicit_review(self):
        for step in ('optional','rebuild'):
            self.args.phase = step
            self.reject('accept-advisories')
        self.args.phase = 'foundation'
        self.args.accept_advisories = True
        self.reject('accept-advisories')

    def test_credentials(self):
        self.vm.mkdir()
        first = run['credentials'](self.vm, True)
        second = run['credentials'](self.work, True)
        self.assertEqual(first, run['credentials'](self.vm, False))
        self.assertTrue(set(first.values()).isdisjoint(second.values()))
        obj = run['Console'].__new__(run['Console'])
        obj.keys, obj.log, obj.pending = first, io.BytesIO(), b''
        secret = first['@admin'].encode('ascii')
        obj.record(b'X'*300+secret[:15])
        obj.record(secret[15:]+b'Y'*300, final=True)
        self.assertEqual(obj.log.getvalue(), b'X'*300+b'[private]'+b'Y'*300)

    def test_credentials_private(self):
        run['credentials'](self.work, True)
        (self.work/'ephemeral').chmod(0o640)
        with self.assertRaises(ValueError):
            run['credentials'](self.work, False)

    def test_in_use(self):
        self.vm.mkdir()
        with socket.socket(socket.AF_UNIX) as sock:
            sock.bind(str(self.vm/'monitor'))
            with self.assertRaisesRegex(ValueError, 'Shut down'):
                with target['stopped'](self.vm):
                    self.fail('Live disk accepted')

    def test_bad_layout(self):
        with self.assertRaises(ValueError):
            target['layout'](io.BytesIO(bytes(2048)))

    def test_blank_target(self):
        zero = bytes(1024**2)
        run['verify_zero'](io.BytesIO(zero+zero), 2)
        for content in (zero[:-1], zero+b'x'+zero[1:], zero+zero+b'x'):
            with self.assertRaises(ValueError):
                run['verify_zero'](io.BytesIO(content), 2)

    def test_target_counters(self):
        stats = b'ide0-hd0: idle_time_ns=1\r\n    bytes  operations  total_time_ns  merged\r\nRead: 512 1 42 0\r\nWrite: 0 0 0 0\r\n'
        run['untouched'](stats)
        for value in (stats+stats, stats.replace(b'ide0-hd0', b'usb'), stats.replace(b'Write: 0', b'Write: 512'),
                      stats.replace(b'Write: 0 0', b'Write: 0 1'), stats.split(b'Write:')[0]):
            with self.assertRaises(ValueError):
                run['untouched'](value)

    def test_quarterly(self):
        import bz2
        ledger = runpy.run_path(str(HERE.parent/'artifacts/quarterly.py'))
        data = ledger['pinned'](HERE.parent/'artifacts/quarterly/SHA512.bz2',ledger['INDEX'])
        records = ledger['records'](bz2.decompress(data),512)
        for name in run['TERMINAL']:
            with (HERE/'inputs'/name).open('rb') as fp:
                actual = run['hashlib'].file_digest(fp, 'sha512').hexdigest()
            self.assertEqual(records[name],actual)

    def test_pyte(self):
        pyte = run['terminal'](self.work/'py')
        screen = pyte.Screen(80,24)
        pyte.ByteStream(screen).feed(b'console\r\nlogin: ')
        self.assertEqual(screen.display[1].strip(), 'login:')

    def test_read_only_test_disc(self):
        file = run['disc'](self.work)
        self.assertTrue(file.is_file() and file.stat().st_mode & 0o777 == 0o400)
        self.assertFalse((self.work/'disc/ephemeral').exists())
        self.assertEqual(run['digest'](self.work/'disc/source.bundle'), run['BUNDLE'])


if __name__ == '__main__':
    os.umask(0o077)
    unittest.main()
