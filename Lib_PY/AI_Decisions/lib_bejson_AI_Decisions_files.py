"""
Library:         lib_bejson_AI_Decisions_files.py
Family:          AI_Decisions
Module Purpose:  Zero-dependency stdlib Files API resumable uploader, ACTIVE-state poller, and Temporary_Decision_File auto-cleanup context manager.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   6bf06afd-7d76-4a41-91d8-12a524bff41b
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from lib_bejson_AI_Decisions_errors import (
    AIDecisionException,
    E_DECISION_FILE_DELETE_FAILED,
    E_DECISION_FILE_PROCESSING_FAILED,
    E_DECISION_FILE_PROCESSING_TIMEOUT,
    E_DECISION_FILE_UPLOAD_FAILED,
)

VERSION = "1.0.0"
_LOGGER = logging.getLogger("lib_bejson_AI_Decisions_files")

DEFAULT_FILES_UPLOAD_URL = "https://generativelanguage.googleapis.com/upload/v1beta/files"
DEFAULT_FILES_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

MIME_TO_MODALITY: Dict[str, str] = {
    "application/pdf": "document",
}


def infer_modality_from_mime(mime_type: str) -> str:
    if mime_type in MIME_TO_MODALITY:
        return MIME_TO_MODALITY[mime_type]
    prefix = mime_type.split("/", 1)[0].strip().lower()
    if prefix in ("image", "audio", "video"):
        return prefix
    raise AIDecisionException(
        E_DECISION_FILE_UPLOAD_FAILED,
        f"Cannot infer Decisions input modality from mime_type '{mime_type}'.",
    )


class DecisionsFilesHelper:
    """Stdlib resumable uploader and lifecycle manager for Gemini Files API (/v1beta/files)."""

    def __init__(
        self,
        *,
        api_key_provider: Callable[[], str],
        upload_url: str = DEFAULT_FILES_UPLOAD_URL,
        base_url: str = DEFAULT_FILES_BASE_URL,
        timeout_seconds: float = 60.0,
        poll_interval_seconds: float = 1.5,
        max_poll_seconds: float = 120.0,
        opener: Optional[Callable[..., Any]] = None,
    ) -> None:
        self._api_key_provider = api_key_provider
        self._upload_url = upload_url.rstrip("/")
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = float(timeout_seconds)
        self._poll_interval_seconds = float(poll_interval_seconds)
        self._max_poll_seconds = float(max_poll_seconds)
        self._urlopen = opener or urllib.request.urlopen

    def upload_file(
        self,
        file_path: str | Path,
        *,
        mime_type: str,
        display_name: Optional[str] = None,
        wait_for_active: bool = True,
    ) -> Dict[str, Any]:
        path = Path(file_path)
        if not path.is_file():
            raise AIDecisionException(E_DECISION_FILE_UPLOAD_FAILED, f"File does not exist: {path}")
        raw_bytes = path.read_bytes()
        num_bytes = len(raw_bytes)
        api_key = self._api_key_provider()

        # Step 1: Start resumable upload session
        meta_body = json.dumps({"file": {"display_name": display_name or path.name}}).encode("utf-8")
        start_req = urllib.request.Request(
            self._upload_url,
            data=meta_body,
            method="POST",
            headers={
                "x-goog-api-key": api_key,
                "X-Goog-Upload-Protocol": "resumable",
                "X-Goog-Upload-Command": "start",
                "X-Goog-Upload-Header-Content-Length": str(num_bytes),
                "X-Goog-Upload-Header-Content-Type": mime_type,
                "Content-Type": "application/json",
            },
        )
        try:
            with self._urlopen(start_req, timeout=self._timeout_seconds) as resp:
                upload_session_url = resp.headers.get("X-Goog-Upload-URL") or resp.headers.get("x-goog-upload-url")
        except Exception as exc:
            raise AIDecisionException(E_DECISION_FILE_UPLOAD_FAILED, f"Files API upload start failed: {exc}") from exc

        if not upload_session_url:
            raise AIDecisionException(E_DECISION_FILE_UPLOAD_FAILED, "Files API did not return X-Goog-Upload-URL header.")

        # Step 2: Upload bytes and finalize
        upload_req = urllib.request.Request(
            upload_session_url,
            data=raw_bytes,
            method="POST",
            headers={
                "Content-Length": str(num_bytes),
                "X-Goog-Upload-Offset": "0",
                "X-Goog-Upload-Command": "upload, finalize",
            },
        )
        try:
            with self._urlopen(upload_req, timeout=self._timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise AIDecisionException(E_DECISION_FILE_UPLOAD_FAILED, f"Files API byte upload failed: {exc}") from exc

        file_info = body.get("file", body)
        if not isinstance(file_info, dict) or not file_info.get("uri") or not file_info.get("name"):
            raise AIDecisionException(E_DECISION_FILE_UPLOAD_FAILED, "Files API response missing 'name' or 'uri'.")

        if wait_for_active and file_info.get("state") == "PROCESSING":
            file_info = self.wait_until_active(file_info["name"])

        return file_info

    def get_file(self, file_name: str) -> Dict[str, Any]:
        api_key = self._api_key_provider()
        clean_name = file_name.lstrip("/")
        url = f"{self._base_url}/{clean_name}"
        req = urllib.request.Request(url, method="GET", headers={"x-goog-api-key": api_key})
        try:
            with self._urlopen(req, timeout=self._timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise AIDecisionException(E_DECISION_FILE_UPLOAD_FAILED, f"Files API status check failed: {exc}") from exc
        return body.get("file", body)

    def wait_until_active(self, file_name: str) -> Dict[str, Any]:
        deadline = time.monotonic() + self._max_poll_seconds
        while True:
            info = self.get_file(file_name)
            state = str(info.get("state", "ACTIVE")).upper()
            if state == "ACTIVE":
                return info
            if state == "FAILED":
                raise AIDecisionException(
                    E_DECISION_FILE_PROCESSING_FAILED,
                    f"Uploaded file '{file_name}' entered FAILED state.",
                )
            if time.monotonic() >= deadline:
                raise AIDecisionException(
                    E_DECISION_FILE_PROCESSING_TIMEOUT,
                    f"Timed out waiting for uploaded file '{file_name}' to become ACTIVE.",
                )
            time.sleep(self._poll_interval_seconds)

    def delete_file(self, file_name: str, *, strict: bool = False) -> bool:
        api_key = self._api_key_provider()
        clean_name = file_name.lstrip("/")
        url = f"{self._base_url}/{clean_name}"
        req = urllib.request.Request(url, method="DELETE", headers={"x-goog-api-key": api_key})
        try:
            with self._urlopen(req, timeout=self._timeout_seconds):
                return True
        except Exception as exc:
            if strict:
                raise AIDecisionException(E_DECISION_FILE_DELETE_FAILED, f"Files API delete failed for '{file_name}': {exc}") from exc
            _LOGGER.warning("Non-fatal Files API cleanup failure for %s: %s", file_name, exc)
            return False


class TemporaryDecisionFile:
    """Context manager uploading a local file for Decisions scoring and auto-deleting it on exit."""

    def __init__(
        self,
        helper: DecisionsFilesHelper,
        file_path: str | Path,
        *,
        mime_type: str,
        resolution: Optional[str] = None,
        auto_delete: bool = True,
        strict_cleanup: bool = False,
    ) -> None:
        self._helper = helper
        self._file_path = Path(file_path)
        self._mime_type = mime_type
        self._resolution = resolution
        self._auto_delete = bool(auto_delete)
        self._strict_cleanup = bool(strict_cleanup)
        self.file_info: Optional[Dict[str, Any]] = None

    def __enter__(self) -> Dict[str, Any]:
        self.file_info = self._helper.upload_file(self._file_path, mime_type=self._mime_type)
        block: Dict[str, Any] = {
            "type": infer_modality_from_mime(self._mime_type),
            "uri": self.file_info["uri"],
            "mime_type": self._mime_type,
        }
        if self._resolution is not None:
            block["resolution"] = self._resolution
        return block

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self._auto_delete and self.file_info and self.file_info.get("name"):
            self._helper.delete_file(str(self.file_info["name"]), strict=self._strict_cleanup)


Decisions_Files_Helper = DecisionsFilesHelper
Temporary_Decision_File = TemporaryDecisionFile
