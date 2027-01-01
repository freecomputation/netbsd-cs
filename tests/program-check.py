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
