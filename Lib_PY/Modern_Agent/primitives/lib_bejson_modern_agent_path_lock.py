"""
Library:         lib_bejson_modern_agent_path_lock.py
Family:          Modern_Agent
Description:     Async per-path asyncio.Lock + Core ResilientPIDLock (executor, shielded, cancel-safe)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   222d5205-f059-44ef-9e73-4d198b976890
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
import asyncio
import weakref
from pathlib import Path

from primitives.lib_bejson_Modern_Agent_core_bootstrap import BEJSONCoreError, ResilientPIDLock
import lib_bejson_Core_bejson_errors as core_errors

VERSION = 10102

_async_lock_registry_by_loop: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, dict]" = (
    weakref.WeakKeyDictionary()
)


def path_async_lock_for(target_resource_path: Path) -> asyncio.Lock:
    """Return the per-path asyncio.Lock bound to the running loop."""
    running_loop = asyncio.get_running_loop()
    lock_map = _async_lock_registry_by_loop.setdefault(running_loop, {})
    canonical_key = str(Path(target_resource_path).resolve())
    if canonical_key not in lock_map:
        lock_map[canonical_key] = asyncio.Lock()
    return lock_map[canonical_key]


async def acquire_file_lock_shielded(file_lock: ResilientPIDLock) -> None:
    """Acquire in the executor; if the awaiting task is cancelled after the lock was taken, release it."""
    running_loop = asyncio.get_running_loop()
    acquire_future = running_loop.run_in_executor(None, file_lock.acquire)
    try:
        acquired_flag = await asyncio.shield(acquire_future)
    except asyncio.CancelledError:
        def release_if_acquired(finished_future: "asyncio.Future") -> None:
            if (not finished_future.cancelled() and finished_future.exception() is None
                    and finished_future.result()):
                file_lock.release()
        acquire_future.add_done_callback(release_if_acquired)
        raise
    if not acquired_flag:
        raise BEJSONCoreError(
            "E_MFDB_CORE_LOCK_FAILED: file-lock timeout", code=core_errors.E_MFDB_CORE_LOCK_FAILED
        )


class TwoTierPathLock:
    def __init__(self, target_resource_path: Path, timeout_seconds: int = 10):
        self.target_resource_path = Path(target_resource_path)
        self.target_resource_path.parent.mkdir(parents=True, exist_ok=True)  # lock dir lives beside the target
        self._async_lock = path_async_lock_for(self.target_resource_path)
        self._file_lock = ResilientPIDLock(self.target_resource_path, timeout_seconds)

    async def __aenter__(self) -> "TwoTierPathLock":
        await self._async_lock.acquire()
        try:
            await acquire_file_lock_shielded(self._file_lock)
        except BaseException:
            self._async_lock.release()
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            await asyncio.get_running_loop().run_in_executor(None, self._file_lock.release)
        finally:
            self._async_lock.release()
