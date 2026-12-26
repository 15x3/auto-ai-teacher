import unittest
from unittest.mock import patch
from types import SimpleNamespace
import verify_cycle as v

class CycleTests(unittest.TestCase):
    def setUp(self):
        for name in ('window','read','u'):
            p=patch.object(v,name)
            setattr(self,name,p.start())
            self.addCleanup(p.stop)
        self.window.return_value=SimpleNamespace(NativeWindowHandle=5)
        self.u.GetForegroundWindow.return_value=5
        self.u.PostMessageW.return_value=True

    def test_probe(self):
        self.read.return_value='EMPTY'
        v.cycle(None)
        self.u.PostMessageW.assert_not_called()

    def test_existing(self):
        self.read.return_value='OTHER'
        self.assertEqual(v.cycle(None,'foreground')['status'],'BLOCKED')
        self.u.PostMessageW.assert_not_called()

    def test_change_before_write(self):
        self.read.side_effect=['EMPTY','OTHER']
        self.assertEqual(v.cycle(None,'foreground')['status'],'BLOCKED')
        self.u.PostMessageW.assert_not_called()

    def test_change_after_write(self):
        self.read.side_effect=['EMPTY','EMPTY','TOKEN','OTHER']
        self.assertEqual(v.cycle(None,'foreground')['status'],'CHECK_MANUALLY')
        self.assertEqual([c.args[1] for c in self.u.PostMessageW.call_args_list],[0x102]*4)

    def test_no_enter(self):
        self.read.side_effect=['EMPTY','EMPTY','TOKEN','TOKEN','EMPTY','EMPTY']
        self.assertEqual(v.cycle(None,'foreground','测试')['status'],'VERIFIED_CLEARED')
        self.assertEqual([c.args[2] for c in self.u.PostMessageW.call_args_list],[ord('测'),ord('试'),8,8,8,8])

    def test_no_custom_payload(self):
        with self.assertRaises(ValueError):
            v.cycle(None,'foreground','TEST\r')
        self.u.PostMessageW.assert_not_called()

    def test_wrong_mode(self):
        with self.assertRaises(RuntimeError):
            v.cycle(None,'background')
        self.u.PostMessageW.assert_not_called()
