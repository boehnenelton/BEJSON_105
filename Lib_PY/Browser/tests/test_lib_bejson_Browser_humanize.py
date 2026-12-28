#!/usr/bin/env python3
"""
Name: test_lib_bejson_Browser_humanize.py
Description: Unit tests for lib_bejson_Browser_browser_humanize and BrowserHumanizer integration.
Version: 1.0.0
Date Created: 2026-12-15
Author Credit: Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID: 2f4a8c10-9d3e-4b7a-8c12-1e3f4a5b6c7d
Domains:        [global, libraries_105, python]
License: PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

VERSION = "1.0.0"

import asyncio
import random
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BROWSER_LIB_DIR: Path = Path(__file__).resolve().parent.parent
if str(BROWSER_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(BROWSER_LIB_DIR))

from lib_bejson_Browser_browser_humanize import (  # noqa: E402
    BrowserHumanizePoint,
    BrowserHumanizeProfile,
    BrowserHumanizer,
    browser_humanize_mouse_path,
    browser_humanize_profile_from_config,
    browser_humanize_sample_click_offset,
    browser_humanize_sample_delay_ms,
)


class MockMouseDevice:
    """Mock Playwright page.mouse recording moves and button presses."""

    def __init__(self) -> None:
        self.moves: List[Tuple[float, float]] = []
        self.events: List[str] = []

    async def move(self, x_coord: float, y_coord: float) -> None:
        self.moves.append((x_coord, y_coord))

    async def down(self) -> None:
        self.events.append("down")

    async def up(self) -> None:
        self.events.append("up")


class MockKeyboardDevice:
    """Mock Playwright page.keyboard recording typed chars and key presses."""

    def __init__(self) -> None:
        self.typed_chars: List[str] = []
        self.pressed_keys: List[Tuple[str, Optional[int]]] = []

    async def type(self, char_str: str) -> None:
        self.typed_chars.append(char_str)

    async def press(self, key_str: str, delay: Optional[int] = None) -> None:
        self.pressed_keys.append((key_str, delay))


class MockPageObject:
    """Mock Playwright Page for offline BrowserHumanizer tests."""

    def __init__(self) -> None:
        self.mouse: MockMouseDevice = MockMouseDevice()
        self.keyboard: MockKeyboardDevice = MockKeyboardDevice()
        self.waits: List[int] = []
        self.evaluations: List[str] = []

    async def wait_for_timeout(self, timeout_ms: int) -> None:
        self.waits.append(int(timeout_ms))

    async def evaluate(self, script_str: str) -> None:
        self.evaluations.append(script_str)


class MockLocatorObject:
    """Mock Playwright Locator with a bounding box."""

    def __init__(self, box_rect: Optional[Dict[str, float]]) -> None:
        self._box_rect: Optional[Dict[str, float]] = box_rect
        self.filled_values: List[str] = []
        self.selected_values: List[str] = []
        self.pressed_keys: List[str] = []

    async def wait_for(self, state: str = "visible", timeout: int = 30000) -> None:
        return None

    async def scroll_into_view_if_needed(self, timeout: int = 30000) -> None:
        return None

    async def bounding_box(self, timeout: int = 30000) -> Optional[Dict[str, float]]:
        return self._box_rect

    async def fill(self, value_str: str, timeout: int = 30000) -> None:
        self.filled_values.append(value_str)

    async def select_option(self, value_str: str, timeout: int = 30000) -> None:
        self.selected_values.append(value_str)

    async def press(self, key_str: str, timeout: int = 30000, delay: int = 0) -> None:
        self.pressed_keys.append(key_str)


class TestBrowserHumanize(unittest.TestCase):
    """Unit tests for randomized pointer trajectories, click offsets, and delays."""

    def test_click_offset_stays_inside_margin_and_avoids_exact_center(self) -> None:
        rng_obj = random.Random(42)
        profile_obj = BrowserHumanizeProfile(click_edge_margin=0.15)
        box_w, box_h = 120.0, 40.0
        for _sample_idx in range(50):
            offset_pt = browser_humanize_sample_click_offset(rng_obj, box_w, box_h, profile_obj)
            self.assertGreaterEqual(offset_pt.x_pos, box_w * 0.15 - 1e-6)
            self.assertLessEqual(offset_pt.x_pos, box_w * 0.85 + 1e-6)
            self.assertGreaterEqual(offset_pt.y_pos, box_h * 0.15 - 1e-6)
            self.assertLessEqual(offset_pt.y_pos, box_h * 0.85 + 1e-6)
            dist_from_center = abs(offset_pt.x_pos - box_w / 2.0) + abs(offset_pt.y_pos - box_h / 2.0)
            self.assertGreater(dist_from_center, 0.2)

    def test_mouse_path_is_nonlinear_and_ends_at_target(self) -> None:
        rng_obj = random.Random(105)
        profile_obj = BrowserHumanizeProfile(overshoot_probability=0.0)
        start_pt = BrowserHumanizePoint(50.0, 60.0)
        end_pt = BrowserHumanizePoint(450.0, 320.0)
        path_points = browser_humanize_mouse_path(rng_obj, start_pt, end_pt, profile_obj)
        self.assertGreaterEqual(len(path_points), profile_obj.move_steps_min)
        self.assertEqual(path_points[-1], end_pt)

    def test_profile_from_config_ignores_unknown_keys(self) -> None:
        config_map = {
            "humanize_seed": 777,
            "humanize_profile": {
                "move_steps_min": 10,
                "unknown_bad_key": 999,
            },
        }
        profile_obj = browser_humanize_profile_from_config(config_map)
        self.assertEqual(profile_obj.random_seed, 777)
        self.assertEqual(profile_obj.move_steps_min, 10)
        self.assertFalse(hasattr(profile_obj, "unknown_bad_key"))

    def test_sample_delay_and_settle_ms(self) -> None:
        rng_obj = random.Random(7)
        for _idx in range(25):
            sampled_ms = browser_humanize_sample_delay_ms(rng_obj, 50, 150)
            self.assertGreaterEqual(sampled_ms, 50)
            self.assertLessEqual(sampled_ms, 150)

        page_obj = MockPageObject()
        humanizer = BrowserHumanizer(page_obj, profile=BrowserHumanizeProfile(random_seed=7))
        self.assertEqual(humanizer.settle_ms(0), 0)
        jittered_ms = humanizer.settle_ms(1000)
        self.assertGreaterEqual(jittered_ms, 800)
        self.assertLessEqual(jittered_ms, 1200)

    def test_async_humanizer_click_and_fill_routing(self) -> None:
        async def _run_sequence() -> None:
            page_obj = MockPageObject()
            profile_obj = BrowserHumanizeProfile(
                random_seed=123,
                move_steps_min=6,
                move_steps_max=10,
                pre_action_delay_ms_min=1,
                pre_action_delay_ms_max=2,
                move_step_delay_ms_min=0,
                move_step_delay_ms_max=1,
                click_hold_ms_min=5,
                click_hold_ms_max=10,
                key_delay_ms_min=1,
                key_delay_ms_max=2,
                key_pause_probability=0.0,
            )
            humanizer = BrowserHumanizer(page_obj, profile=profile_obj)
            locator_obj = MockLocatorObject({"x": 100.0, "y": 200.0, "width": 160.0, "height": 40.0})

            await humanizer.click_locator(locator_obj)
            self.assertGreaterEqual(len(page_obj.mouse.moves), 6)
            self.assertEqual(page_obj.mouse.events, ["down", "up"])

            await humanizer.fill_locator(locator_obj, "abc")
            self.assertEqual(locator_obj.filled_values, [""])
            self.assertEqual(page_obj.keyboard.typed_chars, ["a", "b", "c"])

            await humanizer.press_key("Enter", locator=locator_obj)
            self.assertEqual(locator_obj.pressed_keys, ["Enter"])

        asyncio.run(_run_sequence())

    def test_focus_loss_triggers_only_after_five_minutes(self) -> None:
        async def _run_focus_loss() -> None:
            clock_state = {"now": 1000.0}
            page_obj = MockPageObject()
            profile_obj = BrowserHumanizeProfile(
                random_seed=99,
                focus_loss_after_ms=300_000,
                focus_loss_probability=1.0,
                focus_loss_cooldown_ms_min=45_000,
                focus_loss_afk_ms_min=5,
                focus_loss_afk_ms_max=10,
                focus_loss_tab_switch_ms_min=5,
                focus_loss_tab_switch_ms_max=10,
                move_steps_min=4,
                move_steps_max=6,
                move_step_delay_ms_min=0,
                move_step_delay_ms_max=1,
            )
            humanizer = BrowserHumanizer(
                page_obj,
                profile=profile_obj,
                clock_fn=lambda: clock_state["now"],
            )

            # Under 5 minutes (299s): never triggers
            clock_state["now"] = 1299.0
            self.assertIsNone(await humanizer.maybe_trigger_focus_loss())

            # At 5m01s (301s): triggers afk or tab_switch
            clock_state["now"] = 1301.0
            first_mode = await humanizer.maybe_trigger_focus_loss()
            self.assertIn(first_mode, ("afk", "tab_switch"))

            # Within 45s cooldown: suppressed
            clock_state["now"] = 1320.0
            self.assertIsNone(await humanizer.maybe_trigger_focus_loss())

            # After cooldown: triggers again
            clock_state["now"] = 1360.0
            second_mode = await humanizer.maybe_trigger_focus_loss()
            self.assertIn(second_mode, ("afk", "tab_switch"))

        asyncio.run(_run_focus_loss())


if __name__ == "__main__":
    unittest.main()
