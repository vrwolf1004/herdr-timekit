import os
import sys
import unittest

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
sys.path.insert(0, SRC)
os.environ.setdefault("HERDR_TIMEKIT_LANG", "en")

from extend import timekit  # noqa: E402
class QuitConfirmTest(unittest.TestCase):
    def make_host(self):
        host = timekit.Host.__new__(timekit.Host)
        host.quit_asked = False
        host.quit_requested = False
        host.help_open = False
        host.input_mode = None
        host.notice = ""
        return host

    def test_ctrl_q_asks_then_y_quits(self):
        host = self.make_host()
        host.handle_key("\x11", None)
        self.assertTrue(host.quit_asked)
        self.assertFalse(host.quit_requested)
        self.assertNotEqual(host.notice, "")
        host.handle_key("y", None)
        self.assertTrue(host.quit_requested)

    def test_other_key_cancels_quit(self):
        host = self.make_host()
        host.handle_key("\x11", None)
        host.handle_key("n", None)
        self.assertFalse(host.quit_asked)
        self.assertFalse(host.quit_requested)
        self.assertEqual(host.notice, "")

    def test_ctrl_q_inside_input_mode_still_asks(self):
        host = self.make_host()
        host.input_mode = "world"
        host.handle_key("\x11", None)
        self.assertTrue(host.quit_asked)


if __name__ == "__main__":
    unittest.main()
