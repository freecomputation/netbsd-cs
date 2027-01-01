"""Exercise the guest package check with disposable files and simulated pkg_admin output."""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest

SCRIPT = (Path(__file__).resolve().parent/'qa/guest/pkgcheck.sh').read_text()
GROUPS = re.findall(r'^([0-9a-f]{64})\)\n    files=(\d+) count=(\d+) pin=(\S+) ;;',SCRIPT,re.M)


@unittest.skipUnless(sys.platform.startswith('netbsd') and os.geteuid()!=0,'NetBSD stat, ordinary user')
class Installed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root/'pkg/lib/ocaml/ld.conf'
        self.folders = ['pkg','pkg/lib','pkg/lib/ocaml','pkg/lib/ocaml/site-lib']
        for folder in self.folders:
            (self.root/folder).mkdir()
            (self.root/folder).chmod(0o755)
        self.config.write_text('pkg/lib/ocaml\n')
        self.config.chmod(0o644)
        self.assertEqual(len(GROUPS),3)
        guard = '''set -eu
fail() { echo "$*" >&2; exit 1; }
packages() { echo "$selection"; }
pkg_admin() { cat output; return "$code"; }
code=$1
'''
        self.script = SCRIPT.replace('. /mnt/guard.sh',guard).replace('/usr/pkg','pkg').replace('/var/tmp/qa-check','./qa-check')
        self.script = self.script.replace('0:40755',f'{os.getuid()}:40755')
        self.script = self.script.replace('0:0:100644:1',f'{os.getuid()}:{self.config.stat().st_gid}:100644:1')
        self.script = self.script.replace(GROUPS[1][-1],hashlib.sha256(self.config.read_bytes()).hexdigest())
        (self.root/'check').write_text(self.script)

    def trial(self, selection, expected, status, output):
        (self.root/'output').write_text(output)
        env = dict(selection=selection,LC_ALL='C',PATH='/bin:/usr/bin:/sbin:/usr/sbin')
        result = subprocess.run(['/bin/sh','check',str(status)],cwd=self.root,env=env,capture_output=True)
        self.assertEqual(result.returncode,expected,result.stderr)

    def test_foundation(self):
        group = GROUPS[0][0]
        report = 'Checked 13490 files from 46 packages.\nDone.\n'
        self.trial(group,0,0,report)
        self.trial(group,1,1,report)
        self.trial(group,1,0,'extra\n'+report)
        self.trial('unknown',1,0,report)

    def test_stub_directory(self):
        stub = self.config.parent/'site-lib/stublibs'
        old = hashlib.sha256(self.config.read_bytes()).hexdigest()
        self.config.write_text('pkg/lib/ocaml\npkg/lib/ocaml/site-lib/stublibs\n')
        new = hashlib.sha256(self.config.read_bytes()).hexdigest()
        (self.root/'check').write_text(self.script.replace(old,new).replace(GROUPS[2][-1],new))
        def check(middle,full):
            for i,result in ((1,middle),(2,full)):
                group,files,count,_ = GROUPS[i]
                report = ('pkg/lib/ocaml/ld.conf fails MD5 checksum\n'
                          f'Checked {files} files from {count} packages.\nDone.\n')
                self.trial(group,result,1,report)
        check(0,1)
        for target in ('missing','..'):
            stub.symlink_to(target)
            check(1,1)
            stub.unlink()
        stub.touch()
        check(1,1)
        stub.unlink()
        stub.mkdir()
        stub.chmod(0o755)
        check(1,0)
        stub.chmod(0o775)
        check(1,1)
        stub.chmod(0o755)
        stub.parent.chmod(0o777)
        check(1,1)

    def test_courses(self):
        group = GROUPS[1][0]
        report = 'pkg/lib/ocaml/ld.conf fails MD5 checksum\nChecked 82893 files from 300 packages.\nDone.\n'
        self.trial(group,0,1,report)
        self.trial(group,1,0,report)
        self.trial(group,1,1,report.replace('82893','82892'))
        self.trial(group,1,1,'additional mismatch\n'+report)
        self.trial(group,1,1,report.split('\n',1)[1])
        self.config.chmod(0o666)
        self.trial(group,1,1,report)
        self.config.chmod(0o644)
        self.config.write_bytes(self.config.read_bytes()+b'changed\n')
        self.trial(group,1,1,report)


if __name__=='__main__':
    unittest.main()
