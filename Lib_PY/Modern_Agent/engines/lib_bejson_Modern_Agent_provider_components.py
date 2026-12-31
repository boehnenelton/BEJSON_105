"""
Release_Version: 350
lib_bejson_Modern_Agent_provider_components.py | Deprecated V10108 compatibility shim re-exporting canonical Tier 4 provider engines | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_provider_components.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_provider_components module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  9aef64c9-2a95-4f8f-a238-16897b6be3c9
"""
from Lib_PY.Modern_Agent.engines.provider.lib_bejson_Modern_Agent_engine_provider_aicore_rest import AiCoreGeminiRestTransportEngine
from Lib_PY.Modern_Agent.engines.provider.lib_bejson_Modern_Agent_engine_provider_cred_vault import SecureEnvVaultCredentialEngine
from Lib_PY.Modern_Agent.engines.provider.lib_bejson_Modern_Agent_engine_provider_stdlib_rest import StdlibGeminiRestTransportEngine

VERSION = 10108
DEPRECATED_SHIM = True

DefaultCredentialResolver = SecureEnvVaultCredentialEngine
DefaultProviderTransport = StdlibGeminiRestTransportEngine
RestTransport = StdlibGeminiRestTransportEngine
AICoreTransport = AiCoreGeminiRestTransportEngine
