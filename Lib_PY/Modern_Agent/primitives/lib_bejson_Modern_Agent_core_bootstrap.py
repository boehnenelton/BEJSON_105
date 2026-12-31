"""
Release_Version: 350
core_bootstrap.py | Locates the vendored libraries_105 Core relative to this file and exposes its public API | 10102 | 2026-11-10 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_core_bootstrap.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_core_bootstrap module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  ae240905-ea5f-4b2e-8229-07ce75ff8076
"""
import sys
from pathlib import Path

VERSION = 10102

PROJECT_ROOT_PATH = Path(__file__).resolve().parents[2]
VENDORED_CORE_DIRECTORY_PATH = PROJECT_ROOT_PATH / "Core"

if not VENDORED_CORE_DIRECTORY_PATH.is_dir():
    raise ImportError(f"Vendored Core not found: {VENDORED_CORE_DIRECTORY_PATH}")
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
core_create_105a = core_module.bejson_core_create_105a
