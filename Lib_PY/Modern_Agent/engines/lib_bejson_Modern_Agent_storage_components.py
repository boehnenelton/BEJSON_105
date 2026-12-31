"""
Release_Version: 350
lib_bejson_Modern_Agent_storage_components.py | Deprecated V10108 compatibility shim re-exporting canonical Tier 1 storage engines | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_storage_components.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_storage_components module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  503ffb54-c358-410c-a2e0-4af097276e71
"""
from Lib_PY.Modern_Agent.engines.storage.lib_bejson_Modern_Agent_engine_storage_digest_sha256 import Sha256RowDigestEngine
from Lib_PY.Modern_Agent.engines.storage.lib_bejson_Modern_Agent_engine_storage_entity_105 import Bejson105EntityDocumentEngine
from Lib_PY.Modern_Agent.engines.storage.lib_bejson_Modern_Agent_engine_storage_lock_twotier import TwoTierPidPathLockEngine
from Lib_PY.Modern_Agent.engines.storage.lib_bejson_Modern_Agent_engine_storage_registry_105a import Bejson105aSchemaRegistryEngine
from Lib_PY.Modern_Agent.engines.storage.lib_bejson_Modern_Agent_engine_storage_sanitizer_boundary import BejsonBoundarySanitizerEngine
from Lib_PY.Modern_Agent.engines.storage.lib_bejson_Modern_Agent_engine_storage_shard_hashchain import HashChainedShardStoreEngine
from Lib_PY.Modern_Agent.engines.storage.lib_bejson_Modern_Agent_engine_storage_writer_posix import PosixAtomicWriterEngine

VERSION = 10108
DEPRECATED_SHIM = True

DefaultSanitizer = BejsonBoundarySanitizerEngine
DefaultRowDigest = Sha256RowDigestEngine
DefaultAtomicWriter = PosixAtomicWriterEngine
DefaultPathLock = TwoTierPidPathLockEngine
DefaultSchemaRegistry = Bejson105aSchemaRegistryEngine
DefaultEntityDocuments = Bejson105EntityDocumentEngine
DefaultShardStore = HashChainedShardStoreEngine
