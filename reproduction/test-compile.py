"""Exercise the component builder's input boundaries without running build tools."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest

build = runpy.run_path(str(Path(__file__).with_name('compile.py')))


class Inputs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root/'original'
        self.cache = self.root/'cache'
        self.pins = {key:hashlib.sha256(key.encode()).hexdigest() for key in build['TOOLS']}
        self.source.mkdir(mode=0o700)
        for group in build['GROUPS']:
            (self.source/group).mkdir(mode=0o700)

    def stage(self):
        build['stage'](self.source,self.cache,self.pins)

    def test_reject_partial(self):
        (self.source/'tools/old').write_text('old')
        with self.assertRaisesRegex(ValueError,'832'):
            self.stage()
        self.assertFalse(list((self.cache/'tools').iterdir()))

    def test_reject_link(self):
        (self.source/'books/link').symlink_to(__file__)
        with self.assertRaisesRegex(ValueError,'regular download'):
            self.stage()

    def test_reject_different_input(self):
        for i in range(832):
            (self.source/'pkg'/str(i)).write_text('x')
        with self.assertRaisesRegex(ValueError,'Unrecognized downloads'):
            self.stage()

    def test_cli_kit(self):
        for key in ('SHA256','REVISION','port.bundle','work.tar','rebuild.sh'):
            (self.source/key).write_text('x')
        with self.assertRaisesRegex(ValueError,'Wrong CLI'):
            build['kit_check'](self.source)

    def test_output_bytes(self):
        copy = build['install_file']
        path = self.root/build['MEDIA']
        path.write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            copy(path,self.source,self.pins)
        path.write_text(path.name)
        copy(path,self.source,self.pins)
        self.assertEqual((self.source/'tools'/path.name).read_bytes(),path.read_bytes())
        with self.assertRaises(ValueError):
            copy(path,self.source,self.pins)


if __name__=='__main__':
    unittest.main()
