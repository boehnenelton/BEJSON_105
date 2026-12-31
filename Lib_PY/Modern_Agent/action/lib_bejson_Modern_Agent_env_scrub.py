"""
Release_Version: 350
lib_bejson_Modern_Agent_env_scrub.py | Shared pure Tier 5 subprocess environment scrubbing helpers (imported by any containment engine) | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_env_scrub.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_env_scrub module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  28b171b1-c895-4cbb-a283-db8436d2fc7e
"""
from typing import Dict, Mapping

VERSION = 10108
SENSITIVE_ENV_SUBSTRINGS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "CREDENTIAL", "SECUREENV", "DEFINITIONS_FILE")
SAFE_ENV_ALLOWLIST = frozenset({"PATH", "HOME", "LANG", "LC_ALL", "TERM", "TMPDIR", "USER", "LOGNAME", "SHELL"})


def scrub_environment(raw_environment: Mapping[str, str]) -> Dict[str, str]:
    """Strip any variable whose name matches sensitive patterns unless explicitly safe."""
    scrubbed: Dict[str, str] = {}
    for var_name, var_value in raw_environment.items():
        upper_name = var_name.upper()
        if var_name in SAFE_ENV_ALLOWLIST:
            scrubbed[var_name] = str(var_value)
            continue
        if any(marker in upper_name for marker in SENSITIVE_ENV_SUBSTRINGS):
            continue
        scrubbed[var_name] = str(var_value)
    return scrubbed
