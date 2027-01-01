"""Offline fixtures for package policy and the private review manifest."""
from hashlib import sha256, sha512
import io
import os
from pathlib import Path
import runpy
import struct
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent/'artifacts'
policy = runpy.run_path(str(ROOT/'package-policy.py'))
kit = runpy.run_path(str(ROOT/'kit-contents.py'))


def frame(flags, pos=120):
    header = policy['HEADER'].pack(b'\x7fELF\x02\x01\x01'+bytes(9),3,62,1,0,64,0,0,64,56,1,0,0,0)
    segment = policy['PROGRAM'].pack(4,4,pos,0,0,20,20,4)
    return header+segment+bytes(pos-120)+struct.pack('<III4sI',4,4,3,b'PaX\0',flags)


class Policy(unittest.TestCase):
    def test_notes(self):
        parse = policy['pax_segments']
        for flag,label in policy['FLAGS']:
            obj = frame(flag)
            self.assertEqual(parse(obj,len(obj)),(label,))
        for pos in (120,65524,65536,75001):
            obj = frame(34,pos)
            with self.subTest(offset=pos):
                self.assertEqual(parse(obj[:65536],len(obj),io.BytesIO(obj)),('-mprotect','-aslr'))
                self.assertEqual(parse(obj[:65536],len(obj)-1,io.BytesIO(obj)),'unread')
                self.assertEqual(parse(obj[:-1][:65536],len(obj),io.BytesIO(obj[:-1])),'unread')
        self.assertEqual(parse(frame(64),140),'unread')
        self.assertEqual(parse(frame(0),140),())
        self.assertIsNone(parse(b'other',5))

    def test_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'fixture-1.tgz'
            def create(name):
                with tarfile.open(path,'w:xz') as tar:
                    for key,mode,data in ((name,0o4755,frame(2,75001)),('share/info',0o666,b'info'),
                                          ('+INSTALL',0o4777,b'ignored')):
                        entry = tarfile.TarInfo(key)
                        entry.mode,entry.size = mode,len(data)
                        tar.addfile(entry,io.BytesIO(data))
                    link = tarfile.TarInfo('lib/x')
                    link.type,link.linkname = tarfile.SYMTYPE,'/etc'
                    tar.addfile(link)
                return tuple(h(path.read_bytes()).hexdigest() for h in (sha256,sha512))
            inspect = policy['inspect_package']
            pins = create('bin/tool')
            counts,rows = inspect(path,pins)
            self.assertEqual(counts,dict(regular=2,set_uid=1,native_elf=1,pax_note=1,no_mprotect=1,
                                         group_write=1,other_write=1,symbolic_link=1))
            self.assertEqual(rows,[('bin/tool','4755','set_uid,-mprotect'),
                                   ('share/info','0666','group_write,other_write')])
            for bad in [('0'*64,pins[1]),(pins[0],'0'*128)]:
                with self.assertRaises(ValueError):
                    inspect(path,bad)
            with self.assertRaises(ValueError):
                inspect(path,create('bin/../outside'))


class Summary(unittest.TestCase):
    def test_generated_index(self):
        bom = runpy.run_path(str(ROOT/'bom.py'))
        summary = 'pkg/pkg_summary.bz2'
        pin = '995a8b61d12226749c418ad3690b36845a84120c4fde7d55b1d956ebe464dbf4'
        tools = ['netbsd.mt7921u','netbsd.mt7921u-probe','theseus-ccm','codex-media.tar.gz']
        projects = ['mt7921u','theseus-ccm','codex-netbsd']
        pins = {'tools/'+name:'a'*64 for name in tools}
        pins.update({'projects/'+name+'.tar':'b'*64 for name in projects})
        revision = 'c'*40
        remaining = bom['remaining']
        remaining.__globals__['project_records'] = lambda rev: (
            [name+' '+revision+' '+'b'*64 for name in projects], ['a'*64+' '+name for name in tools])
        def render(count, sha):
            root = bom['ET'].Element('components')
            graph = {'image':set()}
            graph.update({'pkgsrc:'+str(i):set() for i in range(count)})
            remaining(root,{**pins,summary:sha},graph,revision)
            return root.find("component[@bom-ref='input:pkg/pkg_summary.bz2']"),graph['input:'+summary]
        record, edges = render(792,pin)
        self.assertEqual(len(edges),792)
        self.assertEqual(record.find('.//reference').attrib['type'],'vcs')
        self.assertIn('/'+revision+'/build/native/package_index.py',record.findtext('.//url'))
        with self.assertRaisesRegex(ValueError,'summary input'):
            render(791,pin)
        with self.assertRaisesRegex(ValueError,'wrong generated'):
            render(792,'0'*64)


class Ledger(unittest.TestCase):
    def test_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'SHA256'
            for name in ('/absolute','../escape','a//b','a/./b',''):
                path.write_text('SHA256 ('+name+') = '+'a'*64+'\n')
                with self.assertRaises(ValueError):
                    kit['listed'](path)
            path.write_text(('SHA256 (file) = '+'a'*64+'\n')*2)
            with self.assertRaises(ValueError):
                kit['listed'](path)
            (path.parent/'link').symlink_to(path)
            with self.assertRaises(ValueError):
                kit['files'](path.parent)


if __name__=='__main__':
    if os.geteuid()==0:
        raise SystemExit('Use an ordinary account')
    os.umask(0o077)
    unittest.main()
