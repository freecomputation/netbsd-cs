"""Exercise the alternate superblock checks without using a device or a guest disk."""
import io
from pathlib import Path
import runpy
import struct
import unittest

verify = runpy.run_path(str(Path(__file__).resolve().parent/'qa/verify-target.py'))['alternates']


class Alternates(unittest.TestCase):
    def setUp(self):
        self.prefix = 4096
        self.length = 3*128*1024
        sb = bytearray(8192)
        for index, number in [(8,40),(44,3),(48,16384),(52,2048),(188,64),(1372,0x19012038)]:
            struct.pack_into('<I',sb,index,number)
        sb[144:152] = b'fixture!'
        self.disk = io.BytesIO(bytes(self.prefix+self.length))
        self.offsets = [self.prefix+65536]+[self.prefix+81920+i*128*1024 for i in range(3)]
        for pos in self.offsets:
            self.disk.seek(pos)
            self.disk.write(sb)

    def replace(self, group, index, number):
        self.disk.seek(self.offsets[group]+index)
        self.disk.write(struct.pack('<I',number))

    def check(self):
        return verify(self.disk,self.prefix,self.length)

    def test_dynamic_fields(self):
        self.replace(1,1072,42)
        self.assertEqual(self.check(),3)

    def test_wrong_alternate_format(self):
        self.replace(3,1372,0x19540119)
        with self.assertRaisesRegex(ValueError,'format in group 2'):
            self.check()

    def test_wrong_primary_format(self):
        self.replace(0,1372,0x19540119)
        with self.assertRaisesRegex(ValueError,'extended-attribute'):
            self.check()

    def test_identity(self):
        self.replace(2,144,0)
        with self.assertRaisesRegex(ValueError,'filesystem ID'):
            self.check()

    def test_group_geometry(self):
        self.replace(1,48,4096)
        with self.assertRaisesRegex(ValueError,'alternate geometry'):
            self.check()

    def test_out_of_bounds(self):
        self.replace(0,44,0xffffffff)
        with self.assertRaisesRegex(ValueError,'cylinder group'):
            self.check()

    def test_short_read(self):
        self.disk.truncate(self.offsets[-1]+4096)
        with self.assertRaisesRegex(ValueError,'Short read'):
            self.check()


if __name__=='__main__':
    unittest.main()
