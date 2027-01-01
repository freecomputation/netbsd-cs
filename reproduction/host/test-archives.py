#!/usr/pkg/bin/python3.13
"""Exercise package comparison using only temporary unprivileged fixtures."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import io
import os
import runpy
import tarfile
import tempfile
import unittest
from unittest.mock import patch

code=runpy.run_path(str(Path(__file__).with_name('check-archives.py')))
zero=code['Budget'](0)
pin=hashlib.sha256(b'good').hexdigest()


class Fixtures(unittest.TestCase):
    def setUp(self):
        scratch=tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.tmp=Path(scratch.name)
        self.file=self.tmp/'file'
        self.file.write_bytes(b'good')
        self.file.chmod(0o600)
        self.fd=os.open(self.tmp,code['D_FLAGS'])
        self.addCleanup(os.close,self.fd)

    def parse(self,row):
        raw=(code['HEADER']+row).encode('ascii')
        return list(code['parse_reference'](raw,{'fixture-1'}))

    def test_reference_validation(self):
        row='fixture-1\tfile\t0600\t4\t'+pin+'\tbin/file\n'
        self.assertEqual(len(self.parse(row)),1)
        for key in ('/bin/file','etc/file','share','bin//file','lib/../file','lib/./file','lib/\x01',''):
            with self.assertRaises(ValueError):
                self.parse(row.replace('bin/file',key))
        for bad in ('',row+row,row[:-1],row.replace('fixture','other'),row.replace('0600','0888'),
                    row.replace(pin,pin[1:]),row.replace('file','pipe'),row.replace('\t4\t','\t-1\t')):
            with self.assertRaises(ValueError):
                self.parse(bad)

    def test_build_records(self):
        row='fixture-1\t2026Q4\t2026-12-24 00:00:00 +0000\t'+pin*2+('\t'+pin)*3+'\n'
        def parse(data):
            raw=(code['BUILD_HEADER']+data).encode('ascii')
            return list(code['parse_builds'](raw,{'fixture-1':pin*2}))
        self.assertEqual([item[1] for item in parse(row)],list(code['METADATA']))
        for bad in ('',row+row,row[:-1],row.replace('fixture','other'),row.replace('Q4','Q2'),
                    row.replace('2026-12','2026_12'),row.replace(pin*2,pin),row.replace(pin,'g'*64)):
            with self.assertRaises(ValueError):
                parse(bad)

    def check(self,kind='file',length=4,digest=pin):
        # Model a root-owned file without creating any files owned by root.
        def owned(info):
            return SimpleNamespace(st_uid=0,**{'st_'+key:getattr(info,'st_'+key)
                for key in ('dev','ino','gid','mode','size','mtime_ns','ctime_ns')})
        original_stat,original_fstat=os.stat,os.fstat
        with patch.object(os,'stat',lambda *a,**kw:owned(original_stat(*a,**kw))), \
             patch.object(os,'fstat',lambda fd:owned(original_fstat(fd))):
            return code['check_entry'](self.fd,'file',kind,'0600',length,digest,zero)

    def test_file_checks(self):
        self.assertEqual(self.check(),[])
        self.assertEqual(self.check(length=2),['size'])
        self.file.chmod(0o644)
        self.assertEqual(self.check(),['mode'])
        self.file.write_bytes(b'evil')
        self.assertEqual(self.check(),['mode','data'])
        self.assertEqual(code['check_entry'](self.fd,'file','file','0644',4,pin,zero),['owner'])
        self.file.unlink()
        with self.assertRaises(FileNotFoundError):
            self.check()

    def test_link_and_type_checks(self):
        self.assertEqual(self.check('symlink'),['type'])
        self.file.unlink()
        self.file.symlink_to('good')
        self.assertEqual(self.check(),['type'])
        self.assertEqual(self.check('symlink'),[])
        self.assertEqual(self.check('symlink',length=1),['target'])
        self.file.unlink()
        os.mkfifo(self.file)
        self.assertEqual(self.check(),['type'])

    def test_changed_while_reading(self):
        def changed(src,throttle):
            self.file.chmod(0o644)
            return pin
        with patch.dict(code['check_entry'].__globals__,digest=changed):
            self.assertEqual(self.check(),['changed'])

    def test_independent_archive(self):
        folder=self.tmp/'seed/cache/pkg'
        folder.mkdir(parents=True)
        pkg=folder/'fixture-1.tgz'
        with tarfile.open(pkg,'w:gz') as tar:
            for name,data in (('+CONTENTS',b'@cwd /usr/pkg\n@name fixture-1\n'),
                              ('+BUILD_INFO',b'BUILD_DATE=2026-12-24 00:00:00 +0000\n'),
                              ('+BUILD_VERSION',b'fixture-1\n'),
                              ('bin/file',b'good'),('etc/ignored',b'ignored')):
                entry=tarfile.TarInfo(name)
                entry.size=len(data)
                tar.addfile(entry,io.BytesIO(data))
            for name,kind in (('bin/hard',tarfile.LNKTYPE),('bin/soft',tarfile.SYMTYPE)):
                entry=tarfile.TarInfo(name)
                entry.type=kind
                entry.linkname='bin/file'
                tar.addfile(entry)
        value=hashlib.sha512(pkg.read_bytes()).hexdigest()
        builds=[]
        result=code['archive_files'](pkg,value,zero,builds,'2026Q4')
        self.assertTrue(builds[0].startswith('fixture-1\t2026Q4\t2026-12-24 00:00:00 +0000\t'+value+'\t'))
        self.assertEqual(set(result),{'bin/file','bin/hard','bin/soft'})
        self.assertEqual(result['bin/hard'],result['bin/file'])
        self.assertEqual(result['bin/file'][3],pin)
        self.assertEqual(result['bin/soft'][0],'symlink')
        with self.assertRaises(ValueError):
            code['archive_files'](pkg,'0'*128,zero,[],'2026Q4')


if __name__=='__main__':
    if os.geteuid()==0:
        raise SystemExit('Use an ordinary account')
    os.umask(0o077)
    unittest.main()
