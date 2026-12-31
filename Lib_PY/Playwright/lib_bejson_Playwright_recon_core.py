"""
Library:        lib_bejson_Playwright_recon_core.py
Family:         Playwright
Description:    Playwright Site Reconnaissance Engine, Offline HTML Extractor, and Atomic ZIP Bundler.
Version:        1.1.0
Date:           2026-12-12
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  a4d2b6e8-1f60-4c45-8b8d-202612120004
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Playwright Site Reconnaissance Engine, Offline HTML Extractor, and Atomic ZIP Bundler.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.1.0"

import hashlib
import json
import logging
import os
import re
import tempfile
import zipfile
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union
from urllib.parse import parse_qs, urljoin, urlparse

import sys

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
if os.path.isdir(_CORE_DIR) and _CORE_DIR not in sys.path:
    sys.path.insert(0, _CORE_DIR)

from lib_bejson_Core_bejson_core import sf_core_serialize
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_LAUNCH_FAILED,
    ERR_PLAYWRIGHT_RECON_DEPENDENCY_MISSING,
    ERR_PLAYWRIGHT_RECON_INVALID_URL,
    ERR_PLAYWRIGHT_RECON_NAVIGATION_FAILED,
    ERR_PLAYWRIGHT_RECON_PACKAGE_FAILED,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_recon_schemas import (
    RECON_BROWSER_ENGINES,
    build_recon_blueprint_from_scan,
)
from lib_bejson_Playwright_recon_validator import validate_recon_blueprint

logger: logging.Logger = logging.getLogger("bejson.playwright.recon.core")


def _redact_url_for_log(raw_url: str) -> str:
    """Strip userinfo, query string, and fragment before writing URLs to logs."""
    try:
        parsed = urlparse(str(raw_url or ""))
        if not parsed.scheme or not parsed.netloc:
            return str(raw_url or "").split("?", 1)[0].split("#", 1)[0][:120]
        hostname = parsed.hostname or ""
        netloc = f"{hostname}:{parsed.port}" if parsed.port else hostname
        return f"{parsed.scheme}://{netloc}{parsed.path}"
    except Exception:
        return "<unparseable-url>"


_INTERACTIVE_TAGS = frozenset({"a", "button", "input", "textarea", "select", "form"})
_CAPTCHA_HINTS = ("recaptcha", "hcaptcha", "challenges.cloudflare.com", "turnstile", "arkoselabs", "funcaptcha")
_COOKIE_HINTS = ("cookie", "consent", "gdpr", "accept all", "manage cookies")
_AUTH_HINTS = ("/login", "/signin", "/sign-in", "/auth", "/oauth", "/accounts/login")

_DOM_RECON_JS = r"""
(maxElements) => {
  const interactiveSelector = 'a, button, input, textarea, select, form, [role], [data-testid], [contenteditable="true"]';
  const nodes = Array.from(document.querySelectorAll(interactiveSelector));
  const forms = Array.from(document.querySelectorAll('form'));
  const elements = [];
  const seenKeys = new Set();

  function cssEscape(str) {
    return String(str).replace(/([!"#$%&'()*+,./:;<=>?@[\\\]^`{|}~])/g, '\\$1');
  }

  function buildCssFallback(el) {
    if (el.id) return '#' + cssEscape(el.id);
    const tag = el.tagName.toLowerCase();
    const name = el.getAttribute('name');
    if (name) return `${tag}[name="${name.replace(/"/g, '\\"')}"]`;
    const type = el.getAttribute('type');
    if (type) return `${tag}[type="${type.replace(/"/g, '\\"')}"]`;
    const aria = el.getAttribute('aria-label');
    if (aria) return `${tag}[aria-label="${aria.replace(/"/g, '\\"')}"]`;
    const cls = (typeof el.className === 'string' ? el.className : '')
      .trim().split(/\s+/).filter(Boolean).slice(0, 2);
    if (cls.length) return `${tag}.${cls.map(cssEscape).join('.')}`;
    return tag;
  }

  function implicitRole(el) {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit.trim().toLowerCase();
    const tag = el.tagName.toLowerCase();
    if (tag === 'button') return 'button';
    if (tag === 'a' && el.hasAttribute('href')) return 'link';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'select') return 'combobox';
    if (tag === 'form') return 'form';
    if (tag === 'input') {
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (t === 'submit' || t === 'button') return 'button';
      if (t === 'checkbox') return 'checkbox';
      if (t === 'radio') return 'radio';
      if (t === 'search') return 'searchbox';
      return 'textbox';
    }
    return '';
  }

  function resolveFormId(el) {
    const owner = el.tagName.toLowerCase() === 'form' ? el : (el.form || (el.closest ? el.closest('form') : null));
    if (!owner) return '';
    if (owner.id) return owner.id;
    const fname = owner.getAttribute('name');
    if (fname) return fname;
    const fidx = forms.indexOf(owner);
    return fidx >= 0 ? `form#${fidx}` : 'form';
  }

  for (const el of nodes) {
    if (elements.length >= maxElements) break;
    const rect = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    const visible = rect.width > 0 && rect.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';

    const tag = el.tagName.toLowerCase();
    const inputType = tag === 'input'
      ? (el.getAttribute('type') || 'text').trim().toLowerCase()
      : (tag === 'button' ? (el.getAttribute('type') || 'submit').trim().toLowerCase() : '');
    const href = tag === 'a'
      ? String(el.href || el.getAttribute('href') || '').trim().slice(0, 300)
      : (tag === 'form' ? String(el.action || el.getAttribute('action') || '').trim().slice(0, 300) : '');
    const formId = resolveFormId(el);
    let optionsJson = '[]';
    if (tag === 'select') {
      const opts = Array.from(el.options || []).slice(0, 30).map((opt) => ({
        value: String(opt.value || '').slice(0, 80),
        label: String(opt.textContent || opt.label || '').replace(/\s+/g, ' ').trim().slice(0, 80),
      }));
      optionsJson = JSON.stringify(opts);
    }

    const role = implicitRole(el);
    const testid = (el.getAttribute('data-testid') || el.getAttribute('data-test-id') || '').trim();
    const ariaLabel = (el.getAttribute('aria-label') || '').trim();
    const placeholder = (el.getAttribute('placeholder') || '').trim();
    const text = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80);
    const accName = (ariaLabel || placeholder || text || el.getAttribute('title') || '').slice(0, 80);
    const fallbackCss = buildCssFallback(el);

    let strategy = 'css';
    let value = fallbackCss;
    if (testid) {
      strategy = 'testid';
      value = testid;
    } else if (role && accName) {
      strategy = 'role';
      value = `${role}[name="${accName.replace(/"/g, '\\"')}"]`;
    } else if (ariaLabel) {
      strategy = 'label';
      value = ariaLabel;
    } else if (placeholder) {
      strategy = 'placeholder';
      value = placeholder;
    } else if (text && (tag === 'button' || tag === 'a')) {
      strategy = 'text';
      value = text;
    }

    const rawKey = (testid || accName || el.id || el.getAttribute('name') || tag)
      .toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 40) || tag;
    let key = `${tag}_${rawKey}`;
    let suffix = 1;
    while (seenKeys.has(key)) {
      suffix += 1;
      key = `${tag}_${rawKey}_${suffix}`;
    }
    seenKeys.add(key);

    elements.push({
      element_key: key,
      tag_name: tag,
      input_type: inputType,
      aria_role: role,
      accessible_name: accName,
      href: href,
      form_id: formId,
      frame_url: '',
      options_json: optionsJson,
      locator_strategy: strategy,
      locator_value: value,
      fallback_strategy: strategy === 'css' ? 'none' : 'css',
      fallback_value: strategy === 'css' ? '' : fallbackCss,
      match_count: 1,
      is_visible: Boolean(visible),
      is_interactive: true,
    });
  }

  const pairCounts = new Map();
  for (const item of elements) {
    const pairKey = `${item.locator_strategy}::${item.locator_value}`;
    pairCounts.set(pairKey, (pairCounts.get(pairKey) || 0) + 1);
  }
  for (const item of elements) {
    const pairKey = `${item.locator_strategy}::${item.locator_value}`;
    let count = pairCounts.get(pairKey) || 1;
    if (item.locator_strategy === 'css') {
      try {
        count = Math.max(count, document.querySelectorAll(item.locator_value).length);
      } catch (_e) {
        // Keep computed count
      }
    }
    item.match_count = count;
  }

  const sameOriginLinks = [];
  const seenLinks = new Set();
  const origin = window.location.origin;
  for (const anchor of Array.from(document.querySelectorAll('a[href]'))) {
    try {
      const resolved = new URL(anchor.getAttribute('href'), window.location.href);
      if (resolved.origin === origin && (resolved.protocol === 'http:' || resolved.protocol === 'https:')) {
        resolved.hash = '';
        const cleanHref = resolved.toString();
        if (!seenLinks.has(cleanHref)) {
          seenLinks.add(cleanHref);
          sameOriginLinks.push(cleanHref);
          if (sameOriginLinks.length >= 100) break;
        }
      }
    } catch (_e) {
      // Ignore malformed href
    }
  }

  const guards = [];
  for (const iframe of Array.from(document.querySelectorAll('iframe'))) {
    const src = (iframe.getAttribute('src') || '').toLowerCase();
    const title = (iframe.getAttribute('title') || '').toLowerCase();
    if (/(recaptcha|hcaptcha|turnstile|arkose|funcaptcha|captcha)/.test(src + ' ' + title)) {
      guards.push({
        signal_type: 'captcha_frame',
        locator_strategy: 'css',
        locator_value: iframe.id ? `#${iframe.id}` : 'iframe[src*="captcha"]',
        detail: src.slice(0, 160),
      });
    }
  }

  const cookieCandidates = Array.from(document.querySelectorAll('[id*="cookie" i], [class*="cookie" i], [id*="consent" i], [aria-label*="cookie" i]'));
  if (cookieCandidates.length > 0) {
    const first = cookieCandidates[0];
    guards.push({
      signal_type: 'cookie_banner',
      locator_strategy: 'css',
      locator_value: buildCssFallback(first),
      detail: (first.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 120),
    });
  }

  return { elements, guards, same_origin_links: sameOriginLinks };
}
"""

_ARIA_FALLBACK_JS = r"""
() => {
  const lines = [];
  const MAX_LINES = 200;
  function roleOf(el) {
    const explicit = el.getAttribute && el.getAttribute('role');
    if (explicit) return explicit.trim().toLowerCase();
    const tag = el.tagName ? el.tagName.toLowerCase() : '';
    const map = {
      header: 'banner', nav: 'navigation', main: 'main', footer: 'contentinfo',
      aside: 'complementary', section: 'region', form: 'form',
      h1: 'heading', h2: 'heading', h3: 'heading', h4: 'heading', h5: 'heading', h6: 'heading',
      a: 'link', button: 'button', input: 'textbox', textarea: 'textbox', select: 'combobox',
      ul: 'list', ol: 'list', li: 'listitem', table: 'table'
    };
    return map[tag] || '';
  }
  function walk(node, depth) {
    if (!node || lines.length >= MAX_LINES || depth > 8) return;
    if (node.nodeType !== 1) return;
    const style = window.getComputedStyle(node);
    if (style && (style.display === 'none' || style.visibility === 'hidden')) return;
    const role = roleOf(node);
    if (role) {
      const label = (
        node.getAttribute('aria-label') ||
        node.getAttribute('placeholder') ||
        (node.innerText || node.textContent || '').replace(/\s+/g, ' ').trim()
      ).slice(0, 80);
      const indent = '  '.repeat(Math.min(depth, 6));
      lines.push(label ? `${indent}- ${role} "${label}"` : `${indent}- ${role}`);
    }
    for (const child of Array.from(node.children || [])) {
      walk(child, role ? depth + 1 : depth);
    }
  }
  walk(document.body || document.documentElement, 0);
  return lines.join('\n') || '- document (empty)';
}
"""


@dataclass
class ReconConfig:
    """Runtime configuration for Playwright site reconnaissance."""

    browser_engine: str = "chromium"
    headless: bool = True
    viewport_w: int = 1280
    viewport_h: int = 800
    timeout_ms: int = 30000
    wait_until: str = "domcontentloaded"
    settle_ms: int = 1500
    storage_state_path: Optional[str] = None
    capture_screenshots: bool = True
    capture_aria_snapshot: bool = True
    max_elements_per_page: int = 250
    max_endpoints_per_page: int = 100
    crawl_depth: int = 0
    max_pages: int = 10
    scan_iframes: bool = True
    user_agent: Optional[str] = None


@dataclass
class ReconBundleResult:
    """Verified summary returned after packaging a recon ZIP bundle."""

    zip_path: Path
    sha256: str
    site_count: int
    page_count: int
    element_count: int
    endpoint_count: int
    guard_count: int


def normalize_and_validate_url(raw_url: str) -> str:
    """Normalize a user-supplied URL and enforce http/https scheme."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise PlaywrightLibraryError(ERR_PLAYWRIGHT_RECON_INVALID_URL, "URL cannot be empty")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", cleaned):
        cleaned = "https://" + cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_RECON_INVALID_URL,
            f"Unsupported or malformed URL: {raw_url!r}",
        )
    return cleaned


def _slugify_url(url: str, index: int) -> str:
    parsed = urlparse(url)
    raw = f"{parsed.netloc}{parsed.path}".strip("/") or "page"
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", raw).strip("_").lower()[:48]
    return f"{index:02d}_{slug or 'page'}"


def _route_name_from_url(url: str) -> str:
    parsed = urlparse(url)
    return parsed.path or "/"


class _OfflineHTMLReconParser(HTMLParser):
    """Stdlib HTML parser for offline/dry-run DOM locator and guard signal extraction."""

    def __init__(self, base_url: str = "", max_elements: int = 250) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.max_elements = max_elements
        self.title = ""
        self._in_title = False
        self._active_elem: Optional[Dict[str, Any]] = None
        self._active_option: Optional[Dict[str, Any]] = None
        self._form_stack: List[str] = []
        self._form_counter = 0
        self.elements: List[Dict[str, Any]] = []
        self.guards: List[Dict[str, Any]] = []
        self._seen_keys: set[str] = set()

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag_l == "title":
            self._in_title = True
            return

        if tag_l == "option" and self._active_elem is not None and self._active_elem["tag_name"] == "select":
            self._active_option = {"value": attr_map.get("value", "")[:80], "chunks": []}
            return

        if tag_l == "form":
            form_id = attr_map.get("id", "").strip() or attr_map.get("name", "").strip() or f"form#{self._form_counter}"
            self._form_counter += 1
            self._form_stack.append(form_id)

        if tag_l == "iframe":
            src = attr_map.get("src", "").lower()
            title = attr_map.get("title", "").lower()
            if any(h in src or h in title for h in _CAPTCHA_HINTS):
                self.guards.append({
                    "signal_type": "captcha_frame",
                    "locator_strategy": "css",
                    "locator_value": f"#{attr_map['id']}" if attr_map.get("id") else 'iframe[src*="captcha"]',
                    "detail": src[:160],
                })
            return

        id_cls_blob = f"{attr_map.get('id', '')} {attr_map.get('class', '')} {attr_map.get('aria-label', '')}".lower()
        if any(h in id_cls_blob for h in ("cookie", "consent", "gdpr")):
            if not any(g["signal_type"] == "cookie_banner" for g in self.guards):
                sel = f"#{attr_map['id']}" if attr_map.get("id") else f'{tag_l}[class*="cookie"]'
                self.guards.append({
                    "signal_type": "cookie_banner",
                    "locator_strategy": "css",
                    "locator_value": sel,
                    "detail": id_cls_blob.strip()[:120],
                })

        is_interactive = (
            tag_l in _INTERACTIVE_TAGS
            or bool(attr_map.get("role"))
            or bool(attr_map.get("data-testid"))
            or attr_map.get("contenteditable", "").lower() == "true"
        )
        if not is_interactive or len(self.elements) >= self.max_elements:
            return

        role = attr_map.get("role", "").strip().lower()
        if not role:
            if tag_l == "button":
                role = "button"
            elif tag_l == "a" and "href" in attr_map:
                role = "link"
            elif tag_l == "textarea":
                role = "textbox"
            elif tag_l == "select":
                role = "combobox"
            elif tag_l == "form":
                role = "form"
            elif tag_l == "input":
                t = attr_map.get("type", "text").lower()
                role = "button" if t in ("submit", "button") else ("checkbox" if t == "checkbox" else ("searchbox" if t == "search" else "textbox"))

        testid = attr_map.get("data-testid", "").strip()
        aria_label = attr_map.get("aria-label", "").strip()
        placeholder = attr_map.get("placeholder", "").strip()
        elem_id = attr_map.get("id", "").strip()
        name_attr = attr_map.get("name", "").strip()
        input_type = (
            attr_map.get("type", "text").strip().lower()
            if tag_l == "input"
            else (attr_map.get("type", "submit").strip().lower() if tag_l == "button" else "")
        )
        raw_href = attr_map.get("href", "").strip() if tag_l == "a" else (attr_map.get("action", "").strip() if tag_l == "form" else "")
        resolved_href = urljoin(self.base_url, raw_href)[:300] if (raw_href and self.base_url) else raw_href[:300]
        current_form_id = self._form_stack[-1] if self._form_stack else ""

        if elem_id:
            fallback_css = f"#{elem_id}"
        elif name_attr:
            fallback_css = f'{tag_l}[name="{name_attr}"]'
        elif aria_label:
            fallback_css = f'{tag_l}[aria-label="{aria_label}"]'
        else:
            fallback_css = tag_l

        elem_rec = {
            "tag_name": tag_l,
            "input_type": input_type,
            "aria_role": role,
            "href": resolved_href,
            "form_id": current_form_id,
            "testid": testid,
            "aria_label": aria_label,
            "placeholder": placeholder,
            "elem_id": elem_id,
            "name_attr": name_attr,
            "fallback_css": fallback_css,
            "options": [],
            "text_chunks": [],
        }

        if tag_l in ("input", "form"):
            self._active_elem = elem_rec
            self._finalize_active()
            return

        self._active_elem = elem_rec

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._active_option is not None:
            self._active_option["chunks"].append(data)
            return
        if self._active_elem is not None:
            self._active_elem["text_chunks"].append(data)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "title":
            self._in_title = False
        elif tag_l == "option" and self._active_option is not None:
            opt = self._active_option
            self._active_option = None
            if self._active_elem is not None and self._active_elem["tag_name"] == "select" and len(self._active_elem["options"]) < 30:
                label = " ".join(" ".join(opt["chunks"]).split())[:80]
                self._active_elem["options"].append({"value": opt["value"] or label, "label": label})
        elif tag_l == "form" and self._form_stack:
            self._form_stack.pop()
        elif self._active_elem is not None and tag_l == self._active_elem["tag_name"]:
            self._finalize_active()

    def _finalize_active(self) -> None:
        el = self._active_elem
        self._active_elem = None
        if el is None:
            return
        text = " ".join(" ".join(el["text_chunks"]).split())[:80]
        acc_name = (el["aria_label"] or el["placeholder"] or text)[:80]
        role = el["aria_role"]
        tag_l = el["tag_name"]
        fallback_css = el["fallback_css"]

        strategy = "css"
        value = fallback_css
        if el["testid"]:
            strategy = "testid"
            value = el["testid"]
        elif role and acc_name:
            strategy = "role"
            escaped = acc_name.replace('"', '\\"')
            value = f'{role}[name="{escaped}"]'
        elif el["aria_label"]:
            strategy = "label"
            value = el["aria_label"]
        elif el["placeholder"]:
            strategy = "placeholder"
            value = el["placeholder"]
        elif text and tag_l in ("button", "a"):
            strategy = "text"
            value = text

        raw_key = re.sub(r"[^a-z0-9]+", "_", (el["testid"] or acc_name or el["elem_id"] or el["name_attr"] or tag_l).lower()).strip("_")[:40] or tag_l
        key = f"{tag_l}_{raw_key}"
        suffix = 1
        while key in self._seen_keys:
            suffix += 1
            key = f"{tag_l}_{raw_key}_{suffix}"
        self._seen_keys.add(key)

        self.elements.append({
            "element_key": key,
            "tag_name": tag_l,
            "input_type": el["input_type"],
            "aria_role": role,
            "accessible_name": acc_name,
            "href": el["href"],
            "form_id": el["form_id"],
            "frame_url": "",
            "options_json": json.dumps(el["options"]),
            "locator_strategy": strategy,
            "locator_value": value,
            "fallback_strategy": "none" if strategy == "css" else "css",
            "fallback_value": "" if strategy == "css" else fallback_css,
            "match_count": 1,
            "is_visible": True,
            "is_interactive": True,
        })

    def compute_match_counts(self) -> None:
        counts: Dict[Tuple[str, str], int] = {}
        for item in self.elements:
            pair = (item["locator_strategy"], item["locator_value"])
            counts[pair] = counts.get(pair, 0) + 1
        for item in self.elements:
            pair = (item["locator_strategy"], item["locator_value"])
            item["match_count"] = counts.get(pair, 1)


def extract_recon_from_html(
    html: str,
    url: str,
    *,
    http_status: int = 200,
    max_elements: int = 250,
) -> Dict[str, Any]:
    """Extract a normalized page scan dictionary from raw HTML without launching a browser."""
    norm_url = normalize_and_validate_url(url)
    parser = _OfflineHTMLReconParser(base_url=norm_url, max_elements=max_elements)
    parser.feed(html)
    parser.close()
    parser.compute_match_counts()

    return {
        "url": norm_url,
        "final_url": norm_url,
        "route_name": _route_name_from_url(norm_url),
        "http_status": int(http_status),
        "page_title": " ".join(parser.title.split()),
        "content_sha256": hashlib.sha256(html.encode("utf-8", errors="replace")).hexdigest(),
        "aria_snapshot_file": "",
        "screenshot_file": "",
        "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elements": parser.elements,
        "endpoints": [],
        "guard_signals": parser.guards,
    }


def _extract_request_keys(req: Any, url_str: str) -> List[str]:
    """Extract query parameter and POST body key names (never secret values) for recon."""
    keys: List[str] = []
    seen: set[str] = set()
    try:
        parsed = urlparse(url_str)
        for qk in parse_qs(parsed.query, keep_blank_values=True).keys():
            tag = f"query:{qk}"
            if tag not in seen and len(keys) < 25:
                seen.add(tag)
                keys.append(tag)
    except Exception as exc:
        logger.debug(
            "Query-key extraction failed for %s: %s",
            _redact_url_for_log(url_str),
            type(exc).__name__,
        )
    try:
        post_data = req.post_data
        if isinstance(post_data, str) and post_data.strip():
            stripped = post_data.strip()
            if stripped.startswith("{") or stripped.startswith("["):
                body_obj = json.loads(stripped)
                if isinstance(body_obj, dict):
                    for bk in list(body_obj.keys())[:25]:
                        tag = f"body:{bk}"
                        if tag not in seen and len(keys) < 35:
                            seen.add(tag)
                            keys.append(tag)
                elif isinstance(body_obj, list) and body_obj and isinstance(body_obj[0], dict):
                    for bk in list(body_obj[0].keys())[:25]:
                        tag = f"body:{bk}"
                        if tag not in seen and len(keys) < 35:
                            seen.add(tag)
                            keys.append(tag)
            elif "=" in stripped:
                for bk in parse_qs(stripped, keep_blank_values=True).keys():
                    tag = f"body:{bk}"
                    if tag not in seen and len(keys) < 35:
                        seen.add(tag)
                        keys.append(tag)
    except Exception as exc:
        logger.debug(
            "POST-body key extraction failed for %s: %s",
            _redact_url_for_log(url_str),
            type(exc).__name__,
        )
    return keys


def _capture_aria_snapshot_text(page: Any) -> str:
    """Capture an accessibility tree snapshot using 3-tier fallback for cross-version Playwright compatibility."""
    tier_errors: List[str] = []
    try:
        snap = page.locator("body").aria_snapshot()
        if snap and str(snap).strip():
            return str(snap)
    except Exception as exc:
        tier_errors.append(f"aria_snapshot:{type(exc).__name__}")
        logger.debug("ARIA tier-1 (locator.aria_snapshot) failed: %s", type(exc).__name__)
    try:
        accessibility_api = getattr(page, "accessibility", None)
        if accessibility_api is not None:
            tree = accessibility_api.snapshot()
            if tree:
                return json.dumps(tree, indent=2)
    except Exception as exc:
        tier_errors.append(f"accessibility.snapshot:{type(exc).__name__}")
        logger.debug("ARIA tier-2 (page.accessibility.snapshot) failed: %s", type(exc).__name__)
    try:
        fallback_text = page.evaluate(_ARIA_FALLBACK_JS)
        if fallback_text and str(fallback_text).strip():
            return str(fallback_text)
    except Exception as exc:
        tier_errors.append(f"js_fallback:{type(exc).__name__}")
        logger.debug("ARIA tier-3 (JS fallback) failed: %s", type(exc).__name__)
    if tier_errors:
        logger.warning("All ARIA snapshot tiers failed (%s); returning empty snapshot.", ", ".join(tier_errors))
    return ""


def scan_urls_with_playwright(
    urls: Sequence[str],
    config: Optional[ReconConfig] = None,
    *,
    artifacts_dir: Optional[Union[str, Path]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Launch Playwright, visit each URL (and optional shallow same-origin links), capture
    DOM/ARIA locators (including iframes), XHR/JSON endpoints with request/response keys,
    guard signals, and optional screenshots/ARIA snapshots, and return
    (blueprint_105sf_doc, raw_page_scans).
    """
    cfg = config or ReconConfig()
    if cfg.browser_engine not in RECON_BROWSER_ENGINES or cfg.browser_engine == "offline_html":
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"Unsupported live browser_engine: {cfg.browser_engine!r}",
        )

    normalized_urls = [normalize_and_validate_url(u) for u in urls]
    if not normalized_urls:
        raise PlaywrightLibraryError(ERR_PLAYWRIGHT_RECON_INVALID_URL, "At least one URL is required")

    use_termux_playwright = False
    sync_pw_ctx_factory: Any = None
    termux_launch_sync: Any = None

    if cfg.browser_engine == "chromium":
        try:
            from termux_playwright import launch_sync as _termux_launch_sync
            from termux_playwright import sync_playwright_termux as _sync_playwright_termux
            use_termux_playwright = True
            sync_pw_ctx_factory = _sync_playwright_termux
            termux_launch_sync = _termux_launch_sync
        except ImportError:
            use_termux_playwright = False

    if not use_termux_playwright:
        try:
            from playwright.sync_api import sync_playwright as _sync_playwright
            sync_pw_ctx_factory = _sync_playwright
        except ImportError as exc:
            raise PlaywrightLibraryError(
                ERR_PLAYWRIGHT_RECON_DEPENDENCY_MISSING,
                "Playwright runtime is not installed (install termux-playwright on Termux or playwright on desktop)",
            ) from exc

    art_root = Path(artifacts_dir).expanduser().resolve() if artifacts_dir else None
    if art_root:
        (art_root / "screenshots").mkdir(parents=True, exist_ok=True)
        (art_root / "aria").mkdir(parents=True, exist_ok=True)

    page_scans: List[Dict[str, Any]] = []
    max_pages = max(len(normalized_urls), int(cfg.max_pages))
    crawl_depth = max(0, int(cfg.crawl_depth))
    queue: deque[Tuple[str, int]] = deque((u, 0) for u in normalized_urls)
    queued_or_visited: set[str] = {u.rstrip("/") for u in normalized_urls}

    with sync_pw_ctx_factory() as pw:
        try:
            if use_termux_playwright:
                browser = termux_launch_sync(pw, headless=cfg.headless)
            else:
                launcher = getattr(pw, cfg.browser_engine)
                browser = launcher.launch(headless=cfg.headless)
        except Exception as exc:
            raise PlaywrightLibraryError(
                ERR_PLAYWRIGHT_LAUNCH_FAILED,
                f"Failed to launch {cfg.browser_engine} browser: {exc}",
            ) from exc
        ctx_kwargs: Dict[str, Any] = {
            "viewport": {"width": cfg.viewport_w, "height": cfg.viewport_h},
        }
        if cfg.user_agent:
            ctx_kwargs["user_agent"] = cfg.user_agent
        if cfg.storage_state_path and os.path.isfile(cfg.storage_state_path):
            ctx_kwargs["storage_state"] = cfg.storage_state_path

        context = browser.new_context(**ctx_kwargs)
        try:
            idx = 0
            while queue and len(page_scans) < max_pages:
                target_url, current_depth = queue.popleft()
                idx += 1
                page = context.new_page()
                try:
                    from lib_bejson_Browser_browser_core import _attach_monitor_live_feed as _recon_attach_monitor

                    _recon_attach_monitor(page, ensure_running=True)
                except Exception as exc:
                    logger.warning(
                        "Playwright monitor live-feed attach failed for %s: %s",
                        _redact_url_for_log(target_url),
                        type(exc).__name__,
                    )
                captured_endpoints: List[Dict[str, Any]] = []
                network_capture_errors = 0
                skipped_iframes = 0
                rate_limited = False

                def _on_response(resp: Any) -> None:
                    nonlocal rate_limited, network_capture_errors
                    try:
                        status = int(resp.status)
                        if status == 429:
                            rate_limited = True
                        req = resp.request
                        rtype = str(req.resource_type or "")
                        ctype = str(resp.headers.get("content-type", ""))
                        is_json = "application/json" in ctype.lower() or "+json" in ctype.lower()
                        if rtype in ("xhr", "fetch") or is_json:
                            if len(captured_endpoints) < cfg.max_endpoints_per_page:
                                sample_keys: List[str] = []
                                if is_json:
                                    try:
                                        payload = resp.json()
                                        if isinstance(payload, dict):
                                            sample_keys = [str(k) for k in list(payload.keys())[:20]]
                                        elif isinstance(payload, list) and payload and isinstance(payload[0], dict):
                                            sample_keys = [str(k) for k in list(payload[0].keys())[:20]]
                                    except Exception as json_exc:
                                        logger.debug(
                                            "JSON payload key inspection skipped for %s: %s",
                                            _redact_url_for_log(str(resp.url)),
                                            type(json_exc).__name__,
                                        )
                                        sample_keys = []
                                req_keys = _extract_request_keys(req, str(resp.url))
                                captured_endpoints.append({
                                    "method": str(req.method or "GET").upper(),
                                    "url": str(resp.url),
                                    "resource_type": rtype or "fetch",
                                    "http_status": status,
                                    "content_type": ctype[:120],
                                    "is_json": is_json,
                                    "request_keys_json": json.dumps(req_keys),
                                    "sample_keys_json": json.dumps(sample_keys),
                                })
                    except Exception as resp_exc:
                        network_capture_errors += 1
                        logger.debug(
                            "Network response capture error during scan of %s: %s",
                            _redact_url_for_log(target_url),
                            type(resp_exc).__name__,
                        )

                page.on("response", _on_response)
                try:
                    response = page.goto(target_url, wait_until=cfg.wait_until, timeout=cfg.timeout_ms)
                    if cfg.settle_ms > 0:
                        page.wait_for_timeout(cfg.settle_ms)
                    final_url = str(page.url)
                    http_status = int(response.status) if response is not None else 0
                    title = str(page.title() or "")
                    html_content = str(page.content() or "")
                    dom_data = page.evaluate(_DOM_RECON_JS, cfg.max_elements_per_page)
                except Exception as exc:
                    page.close()
                    if current_depth > 0:
                        logger.warning(
                            "Skipping crawled URL at depth=%d (%s): %s",
                            current_depth,
                            _redact_url_for_log(target_url),
                            type(exc).__name__,
                        )
                        continue
                    raise PlaywrightLibraryError(
                        ERR_PLAYWRIGHT_RECON_NAVIGATION_FAILED,
                        f"Failed scanning {target_url}: {exc}",
                    ) from exc

                elements: List[Dict[str, Any]] = list(dom_data.get("elements", []))
                guards: List[Dict[str, Any]] = list(dom_data.get("guards", []))

                # Optional iframe DOM scanning
                if cfg.scan_iframes and len(elements) < cfg.max_elements_per_page:
                    for frame in page.frames:
                        if frame == page.main_frame:
                            continue
                        f_url = str(frame.url or "")
                        if not f_url or f_url.startswith("about:"):
                            continue
                        remaining = cfg.max_elements_per_page - len(elements)
                        if remaining <= 0:
                            break
                        try:
                            frame_data = frame.evaluate(_DOM_RECON_JS, remaining)
                            for fe in frame_data.get("elements", []):
                                fe["frame_url"] = f_url[:300]
                                elements.append(fe)
                            for fg in frame_data.get("guards", []):
                                guards.append(fg)
                        except Exception as frame_exc:
                            skipped_iframes += 1
                            logger.debug(
                                "Iframe scan skipped (%s on %s): %s",
                                _redact_url_for_log(f_url),
                                _redact_url_for_log(target_url),
                                type(frame_exc).__name__,
                            )
                            continue

                if network_capture_errors or skipped_iframes:
                    logger.debug(
                        "Page scan telemetry for %s: network_capture_errors=%d skipped_iframes=%d",
                        _redact_url_for_log(final_url),
                        network_capture_errors,
                        skipped_iframes,
                    )

                # Optional shallow same-origin link discovery
                if current_depth < crawl_depth:
                    for discovered_url in dom_data.get("same_origin_links", []):
                        norm_disc = str(discovered_url).rstrip("/")
                        if norm_disc and norm_disc not in queued_or_visited:
                            queued_or_visited.add(norm_disc)
                            queue.append((str(discovered_url), current_depth + 1))

                if any(h in final_url.lower() for h in _AUTH_HINTS) and final_url.rstrip("/") != target_url.rstrip("/"):
                    guards.append({
                        "signal_type": "auth_redirect",
                        "locator_strategy": "none",
                        "locator_value": "",
                        "detail": f"Redirected from {target_url} to {final_url}",
                    })
                if rate_limited or http_status == 429:
                    guards.append({
                        "signal_type": "rate_limit",
                        "locator_strategy": "none",
                        "locator_value": "",
                        "detail": f"HTTP 429 encountered while loading {target_url}",
                    })

                slug = _slugify_url(final_url, idx)
                screenshot_rel = ""
                aria_rel = ""

                if art_root and cfg.capture_screenshots:
                    shot_path = art_root / "screenshots" / f"{slug}.png"
                    try:
                        page.screenshot(path=str(shot_path), full_page=True)
                        screenshot_rel = f"screenshots/{slug}.png"
                    except Exception:
                        screenshot_rel = ""

                if art_root and cfg.capture_aria_snapshot:
                    aria_path = art_root / "aria" / f"{slug}.txt"
                    aria_text = _capture_aria_snapshot_text(page)
                    if aria_text:
                        try:
                            aria_path.write_text(aria_text, encoding="utf-8")
                            aria_rel = f"aria/{slug}.txt"
                        except Exception:
                            aria_rel = ""

                page.close()

                page_scans.append({
                    "url": target_url,
                    "final_url": final_url,
                    "route_name": _route_name_from_url(final_url),
                    "http_status": http_status,
                    "page_title": title,
                    "content_sha256": hashlib.sha256(html_content.encode("utf-8", errors="replace")).hexdigest(),
                    "aria_snapshot_file": aria_rel,
                    "screenshot_file": screenshot_rel,
                    "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "elements": elements,
                    "endpoints": captured_endpoints,
                    "guard_signals": guards,
                })
        finally:
            context.close()
            browser.close()

    blueprint = build_recon_blueprint_from_scan(
        page_scans,
        browser_engine=cfg.browser_engine,
        viewport_w=cfg.viewport_w,
        viewport_h=cfg.viewport_h,
    )
    return blueprint, page_scans


def package_recon_bundle_zip(
    blueprint_doc: Dict[str, Any],
    output_zip_path: Union[str, Path],
    *,
    artifacts_dir: Optional[Union[str, Path]] = None,
) -> ReconBundleResult:
    """
    Validate a BEJSON 105SF Site Recon Blueprint and atomically package it with
    optional captured screenshots/ARIA snapshots and a summary manifest into a ZIP archive.
    """
    validation = validate_recon_blueprint(blueprint_doc)
    if not validation.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Cannot package invalid recon blueprint: " + "; ".join(validation.errors),
        )

    target_zip = Path(output_zip_path).expanduser().resolve()
    target_zip.parent.mkdir(parents=True, exist_ok=True)

    summary = {
        "format": "BEJSON-105SF-Recon-Bundle",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "site_count": len(blueprint_doc.get("Values_SiteProfile", [])),
        "page_count": len(blueprint_doc.get("Values_PageRoute", [])),
        "element_count": len(blueprint_doc.get("Values_ElementLocator", [])),
        "endpoint_count": len(blueprint_doc.get("Values_NetworkEndpoint", [])),
        "guard_count": len(blueprint_doc.get("Values_GuardSignal", [])),
        "blueprint_file": "site_blueprint.105sf.bejson",
    }

    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".recon_bundle_", suffix=".zip", dir=str(target_zip.parent))
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)

    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "site_blueprint.105sf.bejson",
                json.dumps(sf_core_serialize(blueprint_doc), indent=2, ensure_ascii=False) + "\n",
            )
            zf.writestr(
                "recon_summary.json",
                json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            )
            if artifacts_dir is not None:
                art_root = Path(artifacts_dir).expanduser().resolve()
                if art_root.is_dir():
                    for file_path in sorted(art_root.rglob("*")):
                        if file_path.is_file():
                            rel = file_path.relative_to(art_root).as_posix()
                            zf.write(file_path, arcname=rel)

        with zipfile.ZipFile(tmp_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"ZIP CRC verification failed on {bad}")

        os.replace(tmp_path, target_zip)
    except Exception as exc:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_RECON_PACKAGE_FAILED,
            f"Failed to package recon ZIP {target_zip}: {exc}",
        ) from exc

    digest = hashlib.sha256(target_zip.read_bytes()).hexdigest()
    return ReconBundleResult(
        zip_path=target_zip,
        sha256=digest,
        site_count=summary["site_count"],
        page_count=summary["page_count"],
        element_count=summary["element_count"],
        endpoint_count=summary["endpoint_count"],
        guard_count=summary["guard_count"],
    )


def validate_recon_zip(zip_path: Union[str, Path]) -> Tuple[bool, List[str]]:
    """Verify ZIP integrity and two-tier validate site_blueprint.105sf.bejson inside it."""
    target = Path(zip_path).expanduser().resolve()
    if not target.is_file():
        return False, [f"ZIP file not found: {target}"]
    try:
        with zipfile.ZipFile(target, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                return False, [f"Corrupt ZIP entry: {bad}"]
            if "site_blueprint.105sf.bejson" not in zf.namelist():
                return False, ["Missing site_blueprint.105sf.bejson inside ZIP"]
            raw = zf.read("site_blueprint.105sf.bejson").decode("utf-8")
    except Exception as exc:
        return False, [f"Failed reading ZIP archive: {exc}"]

    res = validate_recon_blueprint(raw, is_file=False)
    return res.valid, list(res.errors)


__all__ = [
    "ReconConfig",
    "ReconBundleResult",
    "normalize_and_validate_url",
    "extract_recon_from_html",
    "scan_urls_with_playwright",
    "package_recon_bundle_zip",
    "validate_recon_zip",
]
