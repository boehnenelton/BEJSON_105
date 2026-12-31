"""
Release_Version: 350
lib_bejson_Modern_Agent_confinement_helpers.py | Shared pure Tier 5 confinement, path-resolution, and risk-ranking helpers (imported by any gatekeeper or tool engine) | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_confinement_helpers.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_confinement_helpers module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  e4935229-179e-4a1f-aad5-e2db8280f9f9
"""
from pathlib import Path

from Lib_PY.Modern_Agent.lib_bejson_Modern_Agent_errors import (
    E_AGENT_PATH_CONFINEMENT_VIOLATION, AgentError,
)
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import RISK_LEVEL_ORDER

VERSION = 10108

READ_ONLY_SHELL_COMMANDS = frozenset({
    "ls", "cat", "head", "tail", "pwd", "echo", "true", "false",
    "stat", "wc", "uname", "whoami", "id", "date", "which",
})
DENIED_SHELL_EXECUTABLES = frozenset({
    "sudo", "su", "mkfs", "fdisk", "parted", "dd", "shutdown", "reboot",
    "halt", "poweroff", "mount", "umount", "insmod", "rmmod", "chroot",
})
DENIED_COMMAND_SUBSTRINGS = (
    "rm -rf /",
    ":(){ :|:& };:",
    "secureenv_file.json",
    "/.env/secure",
)
SHELL_WRITE_OPERATORS = (">", ">>", "| tee")


def risk_rank(risk_level_enum: str) -> int:
    return RISK_LEVEL_ORDER.index(risk_level_enum)


def resolve_confined_path(workspace_root_path: Path, working_directory_path: Path,
                          raw_target_path: str) -> Path:
    """Resolve symlinks and verify that target path stays inside workspace_root_path."""
    resolved_workspace = Path(workspace_root_path).resolve()
    base_dir = Path(working_directory_path).resolve()
    candidate = Path(raw_target_path)
    if not candidate.is_absolute():
        candidate = base_dir / candidate
    resolved_candidate = candidate.resolve(strict=False)
    try:
        resolved_candidate.relative_to(resolved_workspace)
    except ValueError as exc:
        raise AgentError(
            f"path {raw_target_path!r} resolves outside workspace {resolved_workspace}",
            E_AGENT_PATH_CONFINEMENT_VIOLATION,
        ) from exc
    return resolved_candidate
