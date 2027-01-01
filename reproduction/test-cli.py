"""Use small fabricated Cargo reports, without compiling or running a binary."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

cli = runpy.run_path(str(Path(__file__).with_name('cli-check.py')))


class Trial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a,self.b = [Path(tmp.name).resolve()/k for k in ('first','longer-path')]
        for root in (self.a,self.b):
            (root/'work').mkdir(parents=True)
            (root/'file').write_bytes(b'abc')
            self.report(root)

    def report(self,root,finish=True,fresh=False,feature='std'):
        data = [dict(reason='compiler-artifact',name=name,features=[feature],fresh=fresh,
                     filename=str(root/'work'/name)) for name in ('a','b')]
        if root==self.b:
            data.reverse()
        if finish:
            data.append(dict(reason='build-finished',success=True))
        (root/'work/artifacts.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in data))

    def test_prefix_and_order(self):
        records = cli['records']
        self.assertEqual(records(self.a),records(self.b))
        self.report(self.a,feature='changed')
        self.assertNotEqual(records(self.a),records(self.b))

    def test_incomplete_or_incremental(self):
        for opts in ({'finish':False},{'fresh':True}):
            self.report(self.a,**opts)
            with self.assertRaises(ValueError):
                cli['records'](self.a)

    def test_compare(self):
        check = cli['check']
        fixtures = dict(RECORDS=cli['records'](self.a),FILES={'file':sha256(b'abc').hexdigest()})
        with redirect_stdout(io.StringIO()),patch.dict(check.__globals__,fixtures):
            check([self.a,self.b])
            with self.assertRaisesRegex(ValueError,'independent'):
                check([self.a,self.a])
            for data in (b'ab',b'abcd',b'x'):
                (self.b/'file').write_bytes(data)
                with self.assertRaisesRegex(ValueError,'Different bytes'):
                    check([self.a,self.b])
                with self.assertRaisesRegex(ValueError,'digest'):
                    check([self.b])


if __name__=='__main__':
    unittest.main()
