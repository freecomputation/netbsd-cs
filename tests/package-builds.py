"""Exercise build identities without installing packages or changing the host."""
from pathlib import Path
from hashlib import sha256
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'build/native'))
import inputs

NAME = 'fixture-1.0'
FILES = {'+CONTENTS':b'@cwd /usr/pkg\n@name fixture-1.0\n',
         '+BUILD_INFO':b'BUILD_DATE=2026-12-24\n','+BUILD_VERSION':b'revision 123\n'}


def build(items):
    data = io.BytesIO()
    with tarfile.open(fileobj=data,mode='w') as archive:
        for name,value in items:
            member = tarfile.TarInfo(name)
            if value is None:
                member.type = tarfile.SYMTYPE
                member.linkname = '+CONTENTS'
            else:
                member.size = len(value)
            archive.addfile(member,io.BytesIO(value or b''))
    data.seek(0)
    with tarfile.open(fileobj=data,mode='r|') as package:
        return inputs.build_record(package,NAME,{'DEPENDS':[],'CONFLICTS':[]})


class Records(unittest.TestCase):
    def test_identity(self):
        original = build(FILES.items())
        self.assertEqual(original.split(),[NAME]+[sha256(v).hexdigest() for v in FILES.values()])
        changed = dict(FILES)
        changed['+BUILD_INFO'] += b'NEW=1\n'
        self.assertNotEqual(original,build(changed.items()))

    def test_malformed(self):
        items = list(FILES.items())
        self.assertEqual(build(items+[('bin/test',b'')]),build(items))
        for invalid in [items[:-1],items[::-1],items+items[:1],
                        items[:2]+[('+BUILD_VERSION',None)],items[:2]+[('+BUILD_VERSION',b'')],
                        [('+CONTENTS',b'@name different\n')]+items[1:]]:
            with self.assertRaises(ValueError):
                build(invalid)

    @unittest.skipUnless(sys.platform.startswith('netbsd') and os.geteuid()!=0,'Unprivileged NetBSD mtree')
    def test_installed(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            db = folder/'db'
            package = db/NAME
            package.mkdir(parents=True)
            db.chmod(0o755)
            package.chmod(0o755)
            for name,data in FILES.items():
                file = package/name
                file.write_bytes(data)
                file.chmod(0o644 if name=='+CONTENTS' else 0o444)
            # Model root ownership and the system directory only in the disposable copy.
            script = (ROOT/'libexec/cs-builds').read_text()
            script = script.replace("[ \"$(stat -f '%u:%p' /usr/pkg)\" = '0:40755' ]", ":")
            script = script.replace('database=/usr/pkg/pkgdb','database="$PWD/db"')
            script = script.replace('uid=0','uid='+str(os.getuid()))
            script = script.replace('$(pkg_admin config-var PKG_DBDIR)','$database')
            (folder/'check').write_text(script)
            record = build(FILES.items())
            def check(ok,records=record,selection=NAME+'\n'):
                (folder/'builds').write_text(records)
                (folder/'names').write_text(selection)
                p = subprocess.run(['/bin/sh','check','builds','names'],cwd=folder,
                                   stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                self.assertEqual(p.returncode==0,ok,p.stdout)
            check(True)
            check(False,record+record)
            check(False,record.replace(NAME,'../bad'))
            check(False,record,NAME+'\nother-1.0\n')
            check(False,record,'')
            check(False,record.replace(record.split()[2],'a'*64))
            content = package/'+CONTENTS'
            content.chmod(0o666)
            check(False)
            content.chmod(0o644)
            content.write_bytes(b'changed')
            check(False)
            content.unlink()
            check(False)
            alt = package/'other'
            alt.write_bytes(FILES['+CONTENTS'])
            alt.chmod(0o644)
            content.symlink_to(alt)
            check(False)


if __name__=='__main__':
    unittest.main()
