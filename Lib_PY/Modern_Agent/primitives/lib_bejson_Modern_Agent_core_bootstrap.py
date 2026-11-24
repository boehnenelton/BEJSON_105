"""
Library:         lib_bejson_modern_agent_core_bootstrap.py
Family:          Modern_Agent
Description:     Modern_Agent family module (lib_bejson_modern_agent_core_bootstrap.py).
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   f3859c37-3aad-404e-b04d-bbde43a4d521
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
import sys
from pathlib import Path

VERSION = "10104"

_THIS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT_PATH = _THIS_DIR.parents[2]
_CANDIDATES = [
    _THIS_DIR.parents[1] / "Core",
    _THIS_DIR.parents[2] / "Lib_PY" / "Core",
    _THIS_DIR.parents[1] / "lib" / "Core",
    _THIS_DIR.parents[2] / "lib" / "Core",
]
VENDORED_CORE_DIRECTORY_PATH = next((p for p in _CANDIDATES if p.is_dir()), _CANDIDATES[0])

if not VENDORED_CORE_DIRECTORY_PATH.is_dir():
    raise ImportError(f"Core not found in candidates: {_CANDIDATES}")
if str(VENDORED_CORE_DIRECTORY_PATH) not in sys.path:
    sys.path.insert(0, str(VENDORED_CORE_DIRECTORY_PATH))

import lib_bejson_Core_bejson_core as core_module  # noqa: E402
import lib_bejson_Core_bejson_errors as core_errors_module  # noqa: E402

BEJSONCoreError = core_module.BEJSONCoreError
ResilientPIDLock = core_module.ResilientPIDLock
core_get_field_map = core_module.bejson_core_get_field_map
core_define_field = core_module.bejson_core_define_field
core_add_record_105 = core_module.bejson_core_add_record_105
core_verify_105_integrity = core_module.bejson_core_verify_105_integrity
core_serialize = core_module.bejson_core_serialize
core_load_file = core_module.bejson_core_load_file
core_create_104a = core_module.bejson_core_create_104a
core_atomic_write = core_module.bejson_core_atomic_write

_AI_CANDIDATES = [
    _THIS_DIR.parents[1] / "AI_Core",
    _THIS_DIR.parents[2] / "Lib_PY" / "AI_Core",
    _THIS_DIR.parents[1] / "lib" / "AI_Core",
    _THIS_DIR.parents[2] / "lib" / "AI_Core",
]
for _ai_dir in _AI_CANDIDATES:
    if _ai_dir.is_dir() and str(_ai_dir) not in sys.path:
        sys.path.insert(0, str(_ai_dir))
        break
