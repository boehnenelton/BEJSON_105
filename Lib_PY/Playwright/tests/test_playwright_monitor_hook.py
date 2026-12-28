"""
Library:        test_playwright_monitor_hook.py
Family:         Playwright
Description:    Tests for Playwright/Browser monitor check & autostart hook.
Version:        1.0.0
Date:           2026-12-28
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  882ee977-e683-4272-aab3-112be5cc3381
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

VERSION = "1.0.0"

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

_PW_DIR = Path(__file__).resolve().parent.parent
_BROWSER_DIR = _PW_DIR.parent / "Browser"
for _path_entry in (_PW_DIR, _BROWSER_DIR):
    if str(_path_entry) not in sys.path:
        sys.path.insert(0, str(_path_entry))

import lib_bejson_Browser_browser_core as browser_core  # noqa: E402


class TestPlaywrightMonitorHook(unittest.TestCase):
    def test_autostart_respects_disable_env_flag(self) -> None:
        with mock.patch.dict(os.environ, {"PLAYWRIGHT_MONITOR_AUTOSTART": "0"}):
            result_dict = browser_core.ensure_playwright_monitor_running()
            self.assertTrue(result_dict.get("skipped"))
            self.assertEqual(result_dict.get("reason"), "autostart_disabled")

    def test_ensure_monitor_starts_when_port_closed(self) -> None:
        fake_root = Path("/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/playwright_monitor")
        if not fake_root.is_dir():
            self.skipTest("playwright_monitor directory not present")

        with mock.patch.dict(
            os.environ,
            {
                "PLAYWRIGHT_MONITOR_ROOT": str(fake_root),
                "PLAYWRIGHT_MONITOR_AUTOSTART": "true",
                "PLAYWRIGHT_MONITOR_PORT": "5075",
            },
        ), mock.patch.object(
            browser_core, "_is_monitor_port_listening", side_effect=[False, True]
        ), mock.patch("subprocess.run") as mocked_run:
            result_dict = browser_core.ensure_playwright_monitor_running(open_browser=False)
            self.assertTrue(result_dict["running"])
            self.assertTrue(result_dict["started"])
            self.assertEqual(mocked_run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
