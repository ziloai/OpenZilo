# SPDX-License-Identifier: MPL-2.0
"""Hardware-free unit tests for CLI styling (_cli_ui)."""

from __future__ import annotations

import io
import os
import unittest
from unittest import mock

from openzilo import _cli_ui as ui


class CliUiTests(unittest.TestCase):
    def tearDown(self) -> None:
        ui.set_color_mode("auto")

    def test_color_policy_respects_mode_and_env(self):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True):
            ui.set_color_mode("auto")
            self.assertFalse(ui.use_color(buf))
            ui.set_color_mode("always")
            self.assertTrue(ui.use_color(buf))
            self.assertIn("\x1b[", ui.ok("PASS", stream=buf))
            ui.set_color_mode("never")
            self.assertFalse(ui.use_color(buf))
            self.assertEqual(ui.ok("PASS", stream=buf), "PASS")

        with mock.patch.dict(os.environ, {"NO_COLOR": "1", "FORCE_COLOR": "1"}, clear=True):
            ui.set_color_mode("auto")
            self.assertFalse(ui.use_color(buf))

        with mock.patch.dict(os.environ, {"FORCE_COLOR": "1"}, clear=True):
            ui.set_color_mode("auto")
            self.assertTrue(ui.use_color(buf))

    def test_display_width_and_table_alignment(self):
        ui.set_color_mode("always")
        colored = ui.ok("PASS")
        self.assertEqual(ui.strip_ansi(colored), "PASS")
        self.assertEqual(ui.display_width(colored), 4)
        self.assertEqual(ui.display_width("戒指"), 4)
        rendered = ui.table(("Check", "Status"), [("IMU", colored)], right_align=(1,))
        self.assertIn("Check", ui.strip_ansi(rendered))
        self.assertIn("PASS", ui.strip_ansi(rendered))


if __name__ == "__main__":
    unittest.main()
