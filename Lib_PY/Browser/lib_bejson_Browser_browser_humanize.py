"""
Library:        lib_bejson_Browser_browser_humanize.py
Family:         Browser
Description:    Randomized pointer and keyboard timing for Playwright actions: curved mouse
                paths with wobble and optional overshoot, random click offsets inside the
                element box, pre-action and button-hold delays, and uneven per-key typing gaps.
                Browser core routes click, fill, select, press, goto, and settle pauses through
                BrowserHumanizer when Session_Config.humanize_enabled is true (default).
Version:        1.0.0
Date:           2026-12-15
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  3e9d7b21-5c4a-4f0e-9a6b-8d2c1f7e4a90
Release_Version: 350
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Randomized pointer and keyboard timing for Playwright actions: curved mouse
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.0.0"

import dataclasses
import logging
import math
import random
import time
from typing import Any, Callable, Dict, List, NamedTuple, Optional

logger: logging.Logger = logging.getLogger("BrowserHumanize")


class BrowserHumanizePoint(NamedTuple):
    """Viewport coordinate in CSS pixels."""

    x_pos: float
    y_pos: float


@dataclasses.dataclass
class BrowserHumanizeProfile:
    """Tunable ranges for every randomized delay, offset, and path parameter."""

    move_steps_min: int = 18
    move_steps_max: int = 42
    move_jitter_px: float = 1.6
    move_step_delay_ms_min: int = 4
    move_step_delay_ms_max: int = 14
    overshoot_probability: float = 0.18
    overshoot_px_max: float = 9.0
    click_offset_spread: float = 0.22
    click_edge_margin: float = 0.15
    pre_action_delay_ms_min: int = 120
    pre_action_delay_ms_max: int = 480
    click_hold_ms_min: int = 45
    click_hold_ms_max: int = 140
    key_delay_ms_min: int = 45
    key_delay_ms_max: int = 165
    key_pause_probability: float = 0.06
    key_pause_ms_min: int = 220
    key_pause_ms_max: int = 650
    idle_wander_px: float = 120.0
    settle_jitter_ratio: float = 0.20
    focus_loss_after_ms: int = 300_000
    focus_loss_probability: float = 0.12
    focus_loss_cooldown_ms_min: int = 45_000
    focus_loss_afk_ms_min: int = 4_000
    focus_loss_afk_ms_max: int = 18_000
    focus_loss_tab_switch_ms_min: int = 3_000
    focus_loss_tab_switch_ms_max: int = 12_000
    random_seed: Optional[int] = None


def browser_humanize_profile_from_config(config_dict: Optional[Dict[str, Any]]) -> BrowserHumanizeProfile:
    """
    Build a profile from a playbook Session_Config.
    Reads optional 'humanize_seed' (int) and 'humanize_profile' (dict of field overrides).
    Unknown override keys are ignored and logged.
    """
    profile_obj = BrowserHumanizeProfile()
    if not config_dict:
        return profile_obj

    seed_value = config_dict.get("humanize_seed")
    if isinstance(seed_value, int) and not isinstance(seed_value, bool):
        profile_obj.random_seed = seed_value

    override_map = config_dict.get("humanize_profile")
    if isinstance(override_map, dict):
        known_field_names = {field_def.name for field_def in dataclasses.fields(BrowserHumanizeProfile)}
        for override_key, override_value in override_map.items():
            if override_key in known_field_names:
                setattr(profile_obj, override_key, override_value)
            else:
                logger.warning("Ignoring unknown humanize_profile key: %s", override_key)
    return profile_obj


def browser_humanize_create_rng(profile_obj: BrowserHumanizeProfile) -> random.Random:
    """Seeded generator when random_seed is set (reproducible tests), OS-seeded otherwise."""
    if profile_obj.random_seed is not None:
        return random.Random(profile_obj.random_seed)
    return random.Random()


def browser_humanize_sample_delay_ms(rng_source: random.Random, delay_low_ms: int, delay_high_ms: int) -> int:
    """Delay skewed toward the lower third of the range, matching typical human reaction spread."""
    if delay_high_ms <= delay_low_ms:
        return max(0, int(delay_low_ms))
    mode_ms = delay_low_ms + (delay_high_ms - delay_low_ms) * 0.35
    return int(rng_source.triangular(delay_low_ms, delay_high_ms, mode_ms))


def browser_humanize_sample_click_offset(
    rng_source: random.Random,
    box_width: float,
    box_height: float,
    profile_obj: BrowserHumanizeProfile,
) -> BrowserHumanizePoint:
    """
    Offset from the box's top-left corner. Gaussian around the centre, clamped to the inner
    area defined by click_edge_margin, and nudged off the exact centre pixel.
    """
    half_width = box_width / 2.0
    half_height = box_height / 2.0
    if box_width < 4.0 or box_height < 4.0:
        return BrowserHumanizePoint(half_width, half_height)

    limit_x = max(0.0, (0.5 - profile_obj.click_edge_margin) * box_width)
    limit_y = max(0.0, (0.5 - profile_obj.click_edge_margin) * box_height)
    deviation_x = rng_source.gauss(0.0, profile_obj.click_offset_spread * half_width)
    deviation_y = rng_source.gauss(0.0, profile_obj.click_offset_spread * half_height)
    deviation_x = max(-limit_x, min(limit_x, deviation_x))
    deviation_y = max(-limit_y, min(limit_y, deviation_y))

    if abs(deviation_x) < 0.5 and abs(deviation_y) < 0.5:
        deviation_x = rng_source.choice((-1.0, 1.0)) * min(1.5, limit_x)

    return BrowserHumanizePoint(half_width + deviation_x, half_height + deviation_y)


def _browser_humanize_cubic_point(
    progress_value: float,
    start_point: BrowserHumanizePoint,
    control_one: BrowserHumanizePoint,
    control_two: BrowserHumanizePoint,
    end_point: BrowserHumanizePoint,
) -> BrowserHumanizePoint:
    """Evaluate a cubic Bezier curve at progress_value in [0, 1]."""
    inverse_value = 1.0 - progress_value
    weight_start = inverse_value ** 3
    weight_one = 3.0 * inverse_value * inverse_value * progress_value
    weight_two = 3.0 * inverse_value * progress_value * progress_value
    weight_end = progress_value ** 3
    return BrowserHumanizePoint(
        weight_start * start_point.x_pos + weight_one * control_one.x_pos
        + weight_two * control_two.x_pos + weight_end * end_point.x_pos,
        weight_start * start_point.y_pos + weight_one * control_one.y_pos
        + weight_two * control_two.y_pos + weight_end * end_point.y_pos,
    )


def _browser_humanize_curve_segment(
    rng_source: random.Random,
    start_point: BrowserHumanizePoint,
    end_point: BrowserHumanizePoint,
    profile_obj: BrowserHumanizeProfile,
    step_count: int,
) -> List[BrowserHumanizePoint]:
    """One eased Bezier segment with perpendicular bend and decaying wobble; last point is exact."""
    delta_x = end_point.x_pos - start_point.x_pos
    delta_y = end_point.y_pos - start_point.y_pos
    distance_px = math.hypot(delta_x, delta_y)
    if distance_px < 2.0 or step_count < 2:
        return [end_point]

    normal_x = -delta_y / distance_px
    normal_y = delta_x / distance_px
    bend_one = rng_source.uniform(-0.28, 0.28) * distance_px
    bend_two = rng_source.uniform(-0.28, 0.28) * distance_px
    along_one = rng_source.uniform(0.2, 0.4)
    along_two = rng_source.uniform(0.6, 0.8)
    control_one = BrowserHumanizePoint(
        start_point.x_pos + delta_x * along_one + normal_x * bend_one,
        start_point.y_pos + delta_y * along_one + normal_y * bend_one,
    )
    control_two = BrowserHumanizePoint(
        start_point.x_pos + delta_x * along_two + normal_x * bend_two,
        start_point.y_pos + delta_y * along_two + normal_y * bend_two,
    )

    path_points: List[BrowserHumanizePoint] = []
    for step_number in range(1, step_count + 1):
        linear_progress = step_number / step_count
        eased_progress = linear_progress * linear_progress * (3.0 - 2.0 * linear_progress)
        curve_point = _browser_humanize_cubic_point(
            eased_progress, start_point, control_one, control_two, end_point
        )
        if step_number < step_count:
            wobble_scale = profile_obj.move_jitter_px * (1.0 - linear_progress)
            curve_point = BrowserHumanizePoint(
                curve_point.x_pos + rng_source.gauss(0.0, wobble_scale),
                curve_point.y_pos + rng_source.gauss(0.0, wobble_scale),
            )
        path_points.append(curve_point)
    path_points[-1] = end_point
    return path_points


def browser_humanize_mouse_path(
    rng_source: random.Random,
    start_point: BrowserHumanizePoint,
    end_point: BrowserHumanizePoint,
    profile_obj: BrowserHumanizeProfile,
) -> List[BrowserHumanizePoint]:
    """
    Full pointer path from start_point to end_point. Step count scales with distance.
    Long moves may overshoot the target slightly and then correct back to it.
    The final point always equals end_point.
    """
    distance_px = math.hypot(end_point.x_pos - start_point.x_pos, end_point.y_pos - start_point.y_pos)
    if distance_px < 2.0:
        return [end_point]

    base_steps = int(profile_obj.move_steps_min + distance_px / 40.0) + rng_source.randint(-3, 3)
    step_count = max(profile_obj.move_steps_min, min(profile_obj.move_steps_max, base_steps))

    if distance_px > 80.0 and rng_source.random() < profile_obj.overshoot_probability:
        unit_x = (end_point.x_pos - start_point.x_pos) / distance_px
        unit_y = (end_point.y_pos - start_point.y_pos) / distance_px
        overshoot_px = rng_source.uniform(3.0, max(3.0, profile_obj.overshoot_px_max))
        sideways_px = rng_source.uniform(-3.0, 3.0)
        overshoot_point = BrowserHumanizePoint(
            end_point.x_pos + unit_x * overshoot_px - unit_y * sideways_px,
            end_point.y_pos + unit_y * overshoot_px + unit_x * sideways_px,
        )
        main_segment = _browser_humanize_curve_segment(
            rng_source, start_point, overshoot_point, profile_obj, step_count
        )
        correction_steps = max(3, step_count // 6)
        correction_segment = _browser_humanize_curve_segment(
            rng_source, overshoot_point, end_point, profile_obj, correction_steps
        )
        return main_segment + correction_segment

    return _browser_humanize_curve_segment(rng_source, start_point, end_point, profile_obj, step_count)


class BrowserHumanizer:
    """
    Wraps a live Playwright page. Tracks the last cursor position (Playwright does not expose
    it) so every move starts where the previous one ended.
    """

    def __init__(
        self,
        page: Any,
        profile: Optional[BrowserHumanizeProfile] = None,
        viewport_width: int = 1280,
        viewport_height: int = 720,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.page: Any = page
        self.profile: BrowserHumanizeProfile = profile or BrowserHumanizeProfile()
        self.rng_source: random.Random = browser_humanize_create_rng(self.profile)
        self.viewport_width: int = int(viewport_width)
        self.viewport_height: int = int(viewport_height)
        self.clock_fn: Callable[[], float] = clock_fn
        self.session_started_monotonic: float = self.clock_fn()
        self.last_focus_loss_monotonic: Optional[float] = None
        self.cursor_point: BrowserHumanizePoint = BrowserHumanizePoint(
            self.rng_source.uniform(0.3, 0.7) * self.viewport_width,
            self.rng_source.uniform(0.3, 0.7) * self.viewport_height,
        )

    def _clamp_to_viewport(self, target_point: BrowserHumanizePoint) -> BrowserHumanizePoint:
        return BrowserHumanizePoint(
            max(1.0, min(self.viewport_width - 1.0, target_point.x_pos)),
            max(1.0, min(self.viewport_height - 1.0, target_point.y_pos)),
        )

    def settle_ms(self, base_wait_ms: int) -> int:
        """Randomize a fixed settle pause by +/- settle_jitter_ratio. Zero stays zero."""
        if base_wait_ms <= 0:
            return 0
        jitter_ratio = self.profile.settle_jitter_ratio
        return int(base_wait_ms * self.rng_source.uniform(1.0 - jitter_ratio, 1.0 + jitter_ratio))

    async def pause(self, delay_low_ms: int, delay_high_ms: int) -> int:
        delay_ms = browser_humanize_sample_delay_ms(self.rng_source, delay_low_ms, delay_high_ms)
        if delay_ms > 0:
            await self.page.wait_for_timeout(delay_ms)
        return delay_ms

    async def pre_action_pause(self) -> int:
        return await self.pause(self.profile.pre_action_delay_ms_min, self.profile.pre_action_delay_ms_max)

    async def move_to_point(self, target_point: BrowserHumanizePoint) -> BrowserHumanizePoint:
        """Move the cursor along a randomized path; updates the tracked cursor position."""
        path_points = browser_humanize_mouse_path(
            self.rng_source, self.cursor_point, target_point, self.profile
        )
        for waypoint in path_points:
            await self.page.mouse.move(waypoint.x_pos, waypoint.y_pos)
            step_delay_ms = browser_humanize_sample_delay_ms(
                self.rng_source,
                self.profile.move_step_delay_ms_min,
                self.profile.move_step_delay_ms_max,
            )
            if step_delay_ms > 0:
                await self.page.wait_for_timeout(step_delay_ms)
        self.cursor_point = target_point
        return target_point

    async def move_to_locator(self, locator: Any, timeout_ms: int = 30000) -> Optional[BrowserHumanizePoint]:
        """
        Scroll the element into view, pick a random point inside its box, and move there.
        Returns None when the element has no box (hidden, detached, zero size).
        """
        await locator.scroll_into_view_if_needed(timeout=timeout_ms)
        box_dict = await locator.bounding_box(timeout=timeout_ms)
        if not box_dict:
            return None
        offset_point = browser_humanize_sample_click_offset(
            self.rng_source, float(box_dict["width"]), float(box_dict["height"]), self.profile
        )
        target_point = BrowserHumanizePoint(
            float(box_dict["x"]) + offset_point.x_pos,
            float(box_dict["y"]) + offset_point.y_pos,
        )
        return await self.move_to_point(target_point)

    async def click_locator(self, locator: Any, timeout_ms: int = 30000) -> None:
        """Visible-wait, curved move to an in-box offset, pause, then press/hold/release."""
        await locator.wait_for(state="visible", timeout=timeout_ms)
        target_point = await self.move_to_locator(locator, timeout_ms)
        hold_ms = browser_humanize_sample_delay_ms(
            self.rng_source, self.profile.click_hold_ms_min, self.profile.click_hold_ms_max
        )
        if target_point is None:
            logger.debug("No bounding box; falling back to locator.click with hold delay")
            await locator.click(timeout=timeout_ms, delay=hold_ms)
            return
        await self.pre_action_pause()
        await self.page.mouse.down()
        await self.page.wait_for_timeout(hold_ms)
        await self.page.mouse.up()

    async def type_text(self, text_value: str) -> None:
        """Type one character at a time with uneven gaps and occasional longer pauses."""
        for character_value in text_value:
            await self.page.keyboard.type(character_value)
            await self.pause(self.profile.key_delay_ms_min, self.profile.key_delay_ms_max)
            if self.rng_source.random() < self.profile.key_pause_probability:
                await self.pause(self.profile.key_pause_ms_min, self.profile.key_pause_ms_max)

    async def fill_locator(self, locator: Any, text_value: str, timeout_ms: int = 30000) -> None:
        """Click into the field, clear it, then type the value key by key."""
        await self.click_locator(locator, timeout_ms)
        await locator.fill("", timeout=timeout_ms)
        await self.type_text(text_value)

    async def select_locator(self, locator: Any, option_value: str, timeout_ms: int = 30000) -> None:
        """Move to the dropdown, pause, then select the option."""
        await locator.wait_for(state="visible", timeout=timeout_ms)
        await self.move_to_locator(locator, timeout_ms)
        await self.pre_action_pause()
        await locator.select_option(option_value, timeout=timeout_ms)

    async def press_key(self, key_value: str, locator: Optional[Any] = None, timeout_ms: int = 30000) -> None:
        """Short pause, then press with a random key-down/key-up gap."""
        await self.pause(self.profile.key_delay_ms_min, self.profile.pre_action_delay_ms_max)
        hold_ms = browser_humanize_sample_delay_ms(
            self.rng_source, self.profile.click_hold_ms_min, self.profile.click_hold_ms_max
        )
        if locator is not None:
            await locator.press(key_value, timeout=timeout_ms, delay=hold_ms)
        else:
            await self.page.keyboard.press(key_value, delay=hold_ms)

    async def idle_wander(self) -> None:
        """One or two short cursor drifts near the current position (used after navigation)."""
        drift_count = self.rng_source.randint(1, 2)
        for _drift_index in range(drift_count):
            drift_target = self._clamp_to_viewport(
                BrowserHumanizePoint(
                    self.cursor_point.x_pos + self.rng_source.uniform(-1.0, 1.0) * self.profile.idle_wander_px,
                    self.cursor_point.y_pos + self.rng_source.uniform(-1.0, 1.0) * self.profile.idle_wander_px,
                )
            )
            await self.move_to_point(drift_target)
            await self.pause(self.profile.pre_action_delay_ms_min, self.profile.pre_action_delay_ms_max)

    async def _simulate_afk_pause(self) -> None:
        """Move pointer toward viewport edge, idle for AFK duration, then wake with a small twitch."""
        edge_point = self._clamp_to_viewport(
            BrowserHumanizePoint(
                self.rng_source.choice((12.0, float(self.viewport_width - 12))),
                self.rng_source.uniform(0.2, 0.8) * self.viewport_height,
            )
        )
        await self.move_to_point(edge_point)
        await self.pause(self.profile.focus_loss_afk_ms_min, self.profile.focus_loss_afk_ms_max)
        wake_point = self._clamp_to_viewport(
            BrowserHumanizePoint(
                self.cursor_point.x_pos + self.rng_source.uniform(-35.0, 35.0),
                self.cursor_point.y_pos + self.rng_source.uniform(-35.0, 35.0),
            )
        )
        await self.move_to_point(wake_point)

    async def _simulate_tab_switch(self) -> None:
        """Emit blur/visibilitychange(hidden), wait, then emit focus/visibilitychange(visible)."""
        try:
            await self.page.evaluate(
                "() => { window.dispatchEvent(new Event('blur')); "
                "document.dispatchEvent(new Event('visibilitychange')); }"
            )
        except Exception as eval_exc:
            logger.debug("Tab-switch blur event skipped: %s", eval_exc)

        await self.pause(
            self.profile.focus_loss_tab_switch_ms_min,
            self.profile.focus_loss_tab_switch_ms_max,
        )

        try:
            await self.page.evaluate(
                "() => { window.dispatchEvent(new Event('focus')); "
                "document.dispatchEvent(new Event('visibilitychange')); }"
            )
        except Exception as eval_exc:
            logger.debug("Tab-switch focus event skipped: %s", eval_exc)

    async def maybe_trigger_focus_loss(self) -> Optional[str]:
        """
        Once automation runtime exceeds focus_loss_after_ms (default 5 minutes), randomly
        trigger an AFK pause or tab-switch blur/focus cycle subject to cooldown.
        Returns 'afk', 'tab_switch', or None.
        """
        if self.profile.focus_loss_probability <= 0.0:
            return None

        now_monotonic = self.clock_fn()
        elapsed_ms = (now_monotonic - self.session_started_monotonic) * 1000.0
        if elapsed_ms < float(self.profile.focus_loss_after_ms):
            return None

        if self.last_focus_loss_monotonic is not None:
            since_last_ms = (now_monotonic - self.last_focus_loss_monotonic) * 1000.0
            if since_last_ms < float(self.profile.focus_loss_cooldown_ms_min):
                return None

        if self.rng_source.random() >= self.profile.focus_loss_probability:
            return None

        self.last_focus_loss_monotonic = now_monotonic
        trigger_mode = self.rng_source.choice(("afk", "tab_switch"))
        if trigger_mode == "afk":
            logger.info("Triggering simulated AFK pause after %.1fs runtime", elapsed_ms / 1000.0)
            await self._simulate_afk_pause()
        else:
            logger.info("Triggering simulated tab-switch focus loss after %.1fs runtime", elapsed_ms / 1000.0)
            await self._simulate_tab_switch()
        return trigger_mode


__all__ = [
    "BrowserHumanizePoint",
    "BrowserHumanizeProfile",
    "BrowserHumanizer",
    "browser_humanize_profile_from_config",
    "browser_humanize_create_rng",
    "browser_humanize_sample_delay_ms",
    "browser_humanize_sample_click_offset",
    "browser_humanize_mouse_path",
]
