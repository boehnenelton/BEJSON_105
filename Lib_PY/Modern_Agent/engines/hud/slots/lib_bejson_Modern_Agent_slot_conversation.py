"""
Release_Version: 350
lib_bejson_Modern_Agent_slot_conversation.py | Active Slot 1: Conversation prompt/transcript and tool timeline | 10109 | 2026-12-02 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_slot_conversation.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_slot_conversation module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  8efaf23c-a570-4e16-8c66-586951fe4cfb
"""
from __future__ import annotations

from typing import Any, List, Optional, Tuple

from Lib_PY.Modern_Agent.hud.lib_bejson_Modern_Agent_hud_formatting import clip_visible
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_hud_interfaces import (
    HudCommand,
    HudPanelSlotInterface,
    HudSnapshot,
)
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import EngineHealthReport

VERSION = 10109


class ConversationSlotEngine(HudPanelSlotInterface):
    def __init__(self, slot_descriptor: Any = None, config: Any = None, **ignored: Any):
        self._desc = slot_descriptor
        self._config = config

    def slot_id(self) -> str:
        return "slot.conversation"

    def health_check(self) -> EngineHealthReport:
        return EngineHealthReport(healthy=True, engine_name=type(self).__name__, capabilities=self.capabilities())

    def capabilities(self) -> Tuple[str, ...]:
        return ("active", "conversation")

    def telemetry_badge(self, snapshot: HudSnapshot) -> str:
        return f"{len(snapshot.transcript)}T"[:6]

    def render_mobile_submenu_lines(self, snapshot: HudSnapshot, max_width: int) -> Tuple[str, ...]:
        lines: List[str] = []
        if not snapshot.transcript:
            lines.append("No turns yet. Enter prompt text.")
        else:
            for role, ts, text in snapshot.transcript[-8:]:
                lines.append(clip_visible(f"{role[:1]} {ts[:5]} {text}", max_width))
        if snapshot.tool_timeline:
            last = snapshot.tool_timeline[-1]
            lines.append(clip_visible(f"Tool: {last.tool_name} [{last.status}]", max_width))
        return tuple(lines)

    def render_desktop_pane_lines(self, snapshot: HudSnapshot, width: int, height: int) -> Tuple[str, ...]:
        lines: List[str] = []
        for role, ts, text in snapshot.transcript[-max(1, height):]:
            lines.append(clip_visible(f"[{ts}] {role}: {text}", width))
        return tuple(lines[: max(1, height)])

    def handle_slot_input(self, raw_input: str, snapshot: HudSnapshot) -> Optional[HudCommand]:
        text = raw_input.strip()
        if not text:
            return None
        return HudCommand("prompt", {"text": text, "session_uuid": snapshot.active_session_uuid})
