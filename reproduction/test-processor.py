"""Keep the CPU preflight and safe handling of failed guest commands reproducible."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import runpy
import unittest

HERE = Path(__file__).resolve().parent
qa = runpy.run_path(str(HERE/'qa/run.py'))
processor = runpy.run_path(str(HERE/'processor.py'))


class Models(unittest.TestCase):
    def test_selection(self):
        for phase in qa['STEPS']:
            for cpu in ('core2duo','max'):
                for accept in (False,True):
                    args = SimpleNamespace(phase=phase,cpu=cpu,accept_advisories=accept)
                    if accept != (phase in ('optional','rebuild')):
                        with self.assertRaisesRegex(ValueError,'accept-advisories'):
                            qa['check_selection'](args)
                    elif phase=='optional' and cpu=='core2duo':
                        with self.assertRaisesRegex(ValueError,'--cpu max'):
                            qa['check_selection'](args)
                    else:
                        qa['check_selection'](args)

    def test_features(self):
        base = 'cpu0: features1 0x1234<SSE3,SSSE3,CX16>\ncpu0: features3 0x1<LAHF>\n'
        v2 = base+'cpu0: features1 0x1234<SSE41,SSE42,POPCNT>\n'
        failures = 'NumPy was built with baseline optimizations\n'*4
        verify = processor['verify']
        self.assertEqual(verify(base+failures,'core2duo'),['POPCNT','SSE41','SSE42'])
        self.assertEqual(verify(v2,'Nehalem'),[])
        for text,model in [('', 'Penryn'),(base,'core2duo'),(base+failures,'max'),
                           (v2,'Penryn'),(v2+failures,'max')]:
            with self.assertRaises(ValueError):
                verify(text,model)


class Replies(unittest.TestCase):
    def console(self, reply, phase='optional'):
        c = qa['Console'].__new__(qa['Console'])
        c.phase,c.text = phase,'ready\n#'
        c.enter,c.finish,c.note = Mock(),Mock(),Mock()
        def poll():
            if not reply or c.text.endswith(reply):
                return False
            c.text += reply
            return True
        c.poll = poll
        return c

    def check(self, c, **options):
        with patch.object(qa['secrets'],'token_hex',return_value='0123456789ab'):
            c.test('sample',**options)

    def test_failure(self):
        for status in (0,1):
            c = self.console(f'\nQA0123456789ab-{status}\n#')
            with self.assertRaises(ValueError):
                self.check(c,expect='absent')
            self.assertEqual(c.enter.call_count,2)
            c.enter.assert_called_with('poweroff')
            c.finish.assert_called_once_with()

    def test_preserve_failure(self):
        c = self.console('\nQA0123456789ab-2\n#')
        c.finish.side_effect = RuntimeError('lost serial connection')
        with self.assertRaisesRegex(ValueError,'Unexpected status 2'):
            self.check(c)
        c.finish.assert_called_once_with()

    def test_expected_refusal(self):
        c = self.console('\nQA0123456789ab-1\n#')
        self.check(c,status=1)
        c.enter.assert_called_once()
        c.finish.assert_not_called()

    def test_no_shutdown_without_verified_root_prompt(self):
        for suffix in ('\n$', '', '\n# running', '\npanic: guest'):
            c = self.console('\nQA0123456789ab-1'+suffix)
            with self.assertRaises((RuntimeError,ValueError)):
                self.check(c)
            c.enter.assert_called_once()
            c.finish.assert_not_called()


if __name__=='__main__':
    unittest.main()
