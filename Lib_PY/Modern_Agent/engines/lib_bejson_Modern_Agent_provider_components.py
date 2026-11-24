"""
Library:         lib_bejson_modern_agent_provider_components.py
Family:          Modern_Agent
Description:     Default implementations of Tier 4 provider interfaces (selected via config only)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   605145a6-c51b-4cd2-9828-ff3cf25e536d
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from engines.lib_bejson_Modern_Agent_ai_core_transport import AICoreProviderTransport
from provider.lib_bejson_Modern_Agent_credentials import VaultCredentialResolver
from provider.lib_bejson_Modern_Agent_provider_transport import RestProviderTransport

VERSION = 10102

DefaultCredentialResolver = VaultCredentialResolver
DefaultProviderTransport = RestProviderTransport
RestTransport = RestProviderTransport
AICoreTransport = AICoreProviderTransport  # default in config.json via component.provider.provider_transport.implementation
