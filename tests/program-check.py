"""Verify the program groups and exercise the read-only checker in a private test tree."""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest

SCRIPT = (Path(__file__).resolve().parents[1]/'libexec/cs-programs').read_text()
HEADER, GROUPS = SCRIPT.split("done <<'PROGRAMS'\n")


class Groups(unittest.TestCase):
    def test_table(self):
        packages = set()
        files = set()
        counts = dict(m=0,am=0)
        for line in GROUPS.split('\nPROGRAMS\n')[0].splitlines():
            pkg, flags, sha, *names = line.split()
            self.assertRegex(pkg,r'^[A-Za-z0-9][A-Za-z0-9.+_-]+$')
            self.assertNotIn(pkg,packages)
            packages.add(pkg)
            self.assertRegex(sha,'^[0-9a-f]{64}$')
            self.assertEqual(names,sorted(set(names)))
            for name in names:
                self.assertTrue(re.fullmatch(r'[a-zA-Z0-9_./+-]+',name) and '/' in name)
                self.assertFalse(name.startswith('/') or '..' in name or name in files)
                files.add(name)
            counts[flags] += len(names)
        self.assertEqual((len(packages),len(files),counts),(7,96,dict(m=93,am=3)))

    @unittest.skipUnless(sys.platform.startswith('netbsd') and os.geteuid()!=0,'NetBSD file modes')
    def test_privileges(self):
        script = (Path(__file__).resolve().parents[1]/'libexec/cs-privileges').read_text()
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            directory = w/'pkg/libexec'
            directory.mkdir(parents=True)
            directory.chmod(0o755)
            (w/'pkg').chmod(0o755)
            helper = directory/'dbus-daemon-launch-helper'
            raw = b'disposable fixture\n'
            pin = 'af74e7f75038f7282163daac62818b51ac688eac0588219bf48965e01a3c8df9'
            script = script.replace('/usr/pkg','pkg').replace('/var/db/netbsd-cs/*.lock','profile')
            script = script.replace('$(id -u)','0').replace('0:40755',f'{os.getuid()}:40755')
            script = script.replace('%u:%Sg:%p:%l','%u:%p:%l').replace('0:dbus:',f'{os.getuid()}:')
            (w/'check').write_text(script.replace(pin,hashlib.sha256(raw).hexdigest()))
            def trial(status):
                result = subprocess.run(['/bin/sh','check'],cwd=w,capture_output=True)
                self.assertEqual(result.returncode,status,result.stderr)
            lock = w/'profile'
            lock.write_text('other-1\n')
            trial(0)
            helper.write_bytes(raw)
            helper.chmod(0o4511)
            trial(1)
            lock.write_text('dbus-1.16.6nb2\n')
            trial(0)
            extra = directory/'other'
            extra.write_text('fixture')
            extra.chmod(0o2755)
            trial(1)
            extra.chmod(0o755)
            helper.chmod(0o511)
            trial(1)
            helper.chmod(0o600)
            helper.write_bytes(b'different')
            helper.chmod(0o4511)
            trial(1)
            helper.unlink()
            trial(1)

    @unittest.skipUnless(sys.platform.startswith('netbsd'),'uses native stat and cksum')
    def test_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            lib = w/'lib'
            lib.mkdir()
            lib.chmod(0o755)
            file = lib/'demo'
            raw = b'disposable text fixture\n'
            file.write_bytes(raw)
            file.chmod(0o755)
            sha = hashlib.sha256(raw).hexdigest()
            check = hashlib.sha256(f'SHA256 (lib/demo) = {sha}\n'.encode()).hexdigest()
            # Simulate ownership and paxctl output in the test tree only.
            prologue = HEADER.replace('/usr/pkg','.')
            prologue = prologue.replace('0:40755',f'{os.getuid()}:40700',1)
            prologue = prologue.replace('0:100755',f'{os.getuid()}:100755').replace('0:40[57]',f'{os.getuid()}:40[57]')
            prologue = prologue.replace('paxctl "$file"','cat flags')
            script = prologue+"done <<'PROGRAMS'\n"+f'demo-1 m {check} lib/demo\nPROGRAMS\n'+GROUPS.split('\nPROGRAMS\n')[1]
            self.assertNotIn('cd /usr/pkg',script)
            (w/'check').write_text(script)
            (w/'lock').write_text('demo-1\n')
            (w/'flags').write_text('  m: fixture explicit disable\n')
            def trial(expected):
                result = subprocess.run(['/bin/sh','check','lock'],cwd=w,capture_output=True,text=True)
                self.assertEqual(result.returncode,expected,result.stderr)
            trial(0)
            for mode in (0o775,0o4755,0o2755):
                file.chmod(mode)
                with self.subTest(mode=oct(mode)):
                    self.assertEqual(file.stat().st_mode & 0o7777,mode)
                    trial(1)
            file.chmod(0o755)
            file.write_bytes(b'different')
            trial(1)
            file.write_bytes(raw)
            (w/'flags').write_text('')
            trial(1)
            (w/'flags').write_text('  m: fixture explicit disable\n')
            lib.rename(w/'other')
            lib.symlink_to('other')
            trial(1)
            lib.unlink()
            (w/'other').rename(lib)
            trial(0)
            (w/'lock').write_text('unexpected-1\n')
            trial(1)


if __name__=='__main__':
    unittest.main()
