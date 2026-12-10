import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
sys.path.insert(0, SRC)
os.environ.setdefault("HERDR_TIMEKIT_LANG", "en")

from extend import timekit  # noqa: E402
class HelpKeyTest(unittest.TestCase):
    def make_host(self):
        host = timekit.Host.__new__(timekit.Host)
        host.quit_asked = False
        host.quit_requested = False
        host.help_open = False
        host.input_mode = None
        host.input_text = ""
        host.notice = ""
        return host

    def test_ctrl_h_opens_help_and_esc_closes_it(self):
        host = self.make_host()
        host.handle_key(timekit.BS, {})  # Ctrl+H
        self.assertTrue(host.help_open)
        host.handle_key(timekit.BS, {})  # Ctrl+H again does not close it
        self.assertTrue(host.help_open)
        host.handle_key(timekit.ESC, {})
        self.assertFalse(host.help_open)

    def test_other_keys_do_nothing_while_help_is_open(self):
        host = self.make_host()
        host.help_open = True
        host.handle_key("t", {})
        self.assertTrue(host.help_open)
        self.assertFalse(host.quit_asked)

    def test_ctrl_q_while_help_open_asks_to_quit(self):
        host = self.make_host()
        host.help_open = True
        host.handle_key("", {})  # Ctrl+Q closes the help and asks, so the prompt is visible
        self.assertFalse(host.help_open)
        self.assertTrue(host.quit_asked)
        host.handle_key("y", {})
        self.assertTrue(host.quit_requested)

    def test_backspace_in_world_input_erases_instead_of_help(self):
        host = self.make_host()
        host.input_mode = "world"
        host.input_text = "Seoul"
        host.handle_key(timekit.BS, {})
        self.assertEqual(host.input_text, "Seou")
        self.assertFalse(host.help_open)

    def test_ctrl_c_neither_quits_nor_asks(self):
        host = self.make_host()
        host.handle_key("\x03", {})
        self.assertFalse(host.quit_requested)
        self.assertFalse(host.quit_asked)
        self.assertFalse(host.help_open)

    def test_help_command_prints_title_then_body(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(timekit.cmd_help(None), 0)
        title, *body = out.getvalue().splitlines()
        self.assertEqual(title, timekit.t("help.title"))
        self.assertEqual(body, timekit.t("help.body").split("\n"))


if __name__ == "__main__":
    unittest.main()
