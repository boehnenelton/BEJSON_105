"""
Library:         lib_bejson_BEHTML_validator.py
Family:          BEHTML
Module Purpose:  Anti-Drift Auditor for BEHTML 105 documents: structure, X/Y spatial laws and the Z layer rules, each rule hard, soft or off per policy.
Architecture:    BEHTML on BEJSON 105: one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access via the Core field map.
Version:         1.1.1
Release_Version: 320
Date:            2026-12-18
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   74f45179-fc11-46c8-97ec-5eec90774ce7
"""

import logging
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import lib_bejson_BEHTML_bootstrap  # noqa: F401 -- puts 105 Core on sys.path

try:
    from lib_bejson_Core_bejson_validator import validate_bejson
    from lib_bejson_BEHTML_bejson_errors import (
        E_BEHTML_DUPLICATE_ELEMENT_ID,
        E_BEHTML_INVALID_CONTENT_KIND,
        E_BEHTML_INVALID_ELEMENT_TYPE,
        E_BEHTML_INVALID_URL,
        E_BEHTML_INVALID_Y_SPAN,
        E_BEHTML_LIMIT_EXCEEDED,
        E_BEHTML_MISSING_ELEMENT_ID,
        E_BEHTML_MISSING_FIELD_BINDING,
        E_BEHTML_NOT_BEJSON,
        E_BEHTML_PARENT_CYCLE,
        E_BEHTML_PARENT_NOT_FOUND,
        E_BEHTML_SCHEMA_MISMATCH,
        behtml_errors_name_of,
    )
    from lib_bejson_BEHTML_bejson_schema import (
        BEHTML_ACCEPTED_FORMATS,
        BEHTML_ROOT_RECORDS_TYPE,
        KNOWN_CONTENT_KINDS,
        KNOWN_ELEMENT_TYPES,
    )
    from lib_bejson_BEHTML_core import (
        BEHTML_CHROME_TYPES,
        BEHTML_COLLISION_REPORT_CAP,
        BEHTML_WS_CHARS,
        BEHTML_MODAL_TYPES,
        BEHTML_RZ_PX,
        BEHTML_RZ_HALF_PX,
        BEHTML_SCRIM_TYPE,
        BEHTML_X_LANES,
        BEHTML_Z_RULES,
        SEVERITY_HARD,
        SEVERITY_OFF,
        SEVERITY_SOFT,
        BEHTMLError,
        ZPolicy,
        behtml_core_build_z_policy,
        behtml_core_layer_name,
        behtml_core_normalize_element,
        behtml_core_validate_x_address,
        behtml_core_validate_y_start,
        behtml_core_y_span_to_px,
        behtml_core_z_depth_px,
        behtml_core_z_validate,
    )
    from lib_bejson_Core_bejson_core import bejson_core_get_field_map
except ImportError as exc:
    logging.critical("[BEHTML_VALIDATOR] FATAL: dependency unreachable: %s", exc)
    raise SystemExit(1)

VERSION = "1.1.1"
_STRUCTURE_RULE = "structure"
_FIELD_TYPE_RULE = "field_type"
_URL_TYPES = frozenset({"link", "image", "media"})
_DANGEROUS_SCHEME_RE = re.compile(r"^(javascript|vbscript|data|file):", re.IGNORECASE)
_STRIP_RE = re.compile(r"[\x00-\x20]+")


def behtml_validator_is_dangerous_url(value: Any) -> bool:
    """
    True for values a browser could execute or treat as off-site: javascript:/vbscript:/data:/file:
    schemes, or any backslash (browsers read "\\" as "/", so "/\\host" and "\\\\host" are protocol-relative).
    Whitespace and control characters are stripped first because browsers ignore them inside a scheme.
    """
    probe = _STRIP_RE.sub("", str(value or ""))
    return "\\" in probe or probe.startswith("//") or bool(_DANGEROUS_SCHEME_RE.match(probe))


@dataclass(frozen=True)
class Finding:
    """One audit result. severity is 'hard' (validate raises) or 'soft' (advisory)."""
    code: int
    name: str
    rule: str
    severity: str
    element_id: Optional[str]
    message: str

    def __str__(self) -> str:
        who = f" [{self.element_id}]" if self.element_id else ""
        return f"{self.severity.upper()} {self.name}({self.code}){who}: {self.message}"


def _finding(code: int, rule: str, severity: str, element_id: Optional[str], message: str) -> Finding:
    return Finding(code, behtml_errors_name_of(code), rule, severity, element_id, message)


def _short(value: Any, limit: int = 60) -> str:
    text = repr(value)
    return text if len(text) <= limit else text[:limit] + "..."


def behtml_validator_validate_container(doc: Any, core_check: bool = True) -> None:
    """Hard container checks: dict, 105/105a, Records_Type, Values is a list, and (optionally) the 105 Core validator."""
    if not isinstance(doc, dict):
        raise BEHTMLError(E_BEHTML_NOT_BEJSON, "doc must be a dict")
    if doc.get("Format_Version") not in BEHTML_ACCEPTED_FORMATS:
        raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH,
                          f"Format_Version must be one of {BEHTML_ACCEPTED_FORMATS}, got {_short(doc.get('Format_Version'))}")
    if doc.get("Records_Type") != [BEHTML_ROOT_RECORDS_TYPE]:
        raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH,
                          f"Records_Type must be ['{BEHTML_ROOT_RECORDS_TYPE}'], got {_short(doc.get('Records_Type'))}")
    if not isinstance(doc.get("Values", []), list):
        raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH, "Values must be a list")
    fields = doc.get("Fields")
    if not isinstance(fields, list) or not fields:
        raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH, "Fields must be a non-empty list")
    seen_names: Set[str] = set()
    for entry in fields:
        name = entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not name:
            raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH, f"every field needs a non-empty string name, got {_short(entry)}")
        if name in seen_names:
            raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH, f"duplicate field name {_short(name)}: a hidden second column would make different readers see different values")
        seen_names.add(name)
    if core_check:
        result = validate_bejson(doc)
        if not getattr(result, "is_valid", getattr(result, "valid", False)):
            detail = getattr(result, "errors", None) or getattr(result, "error", None) or result
            raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH, f"Core 105 validation failed: {_short(detail, 200)}")


def _field_type_problems(el: Dict[str, Any]) -> List[str]:
    """Fields that are present but not the type the schema declares (None is handled by the older rules)."""
    bad: List[str] = []
    for name in ("element_type", "content_kind", "parent_id_fk", "content_ref", "bem_modifiers"):
        value = el.get(name)
        if value is not None and not isinstance(value, str):
            bad.append(name)
    active = el.get("is_active")
    if active is not None and not isinstance(active, bool):
        bad.append("is_active")
    return bad


class _Work:
    """Shared comparison counter for the collision rules (deterministic, so Python and JS agree)."""
    def __init__(self, budget: int) -> None:
        self.budget = budget
        self.used = 0
        self.over = False


def _sweep_pairs(items: List[Tuple[int, int, int, Any]], x_overlap: Callable[[Any, Any], bool],
                 cap: int, work: Optional["_Work"] = None) -> Tuple[List[Tuple[int, int]], bool]:
    """
    items: (doc_index, y_top, y_bottom_exclusive, x_geometry). Sweep sorted by y; O(n log n + output)
    for sane documents. Returns (pairs as (earlier_index, later_index), truncated). Stops once `cap`
    pairs are found, or once the shared work budget is spent (work.over is then set).
    """
    ordered = sorted(items, key=lambda t: (t[1], t[0]))
    pairs: List[Tuple[int, int]] = []
    for i in range(len(ordered)):
        a = ordered[i]
        for j in range(i + 1, len(ordered)):
            b = ordered[j]
            if b[1] >= a[2]:
                break
            if work is not None:
                work.used += 1
                if work.used > work.budget:
                    work.over = True
                    return pairs, True
            if x_overlap(a[3], b[3]):
                pairs.append((min(a[0], b[0]), max(a[0], b[0])))
                if len(pairs) >= cap:
                    return pairs, True
    return pairs, False


def behtml_validator_audit_document(doc: Dict[str, Any], strict_types: bool = False,
                                    policy: Optional[ZPolicy] = None,
                                    core_check: bool = True) -> List[Finding]:
    """
    Collect every finding without raising on element-level faults. Container faults
    (not a dict, wrong format, element limit under a hard policy) still raise. Any unexpected
    internal failure on a hostile document is reported as a hard BEHTMLError, never a raw crash.
    """
    try:
        return _audit(doc, strict_types, policy or behtml_core_build_z_policy(), core_check)
    except BEHTMLError:
        raise
    except Exception as exc:  # noqa: BLE001 -- hostile input must never surface a raw traceback
        raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH,
                          f"validator could not process the document ({type(exc).__name__})") from exc


def _audit(doc: Dict[str, Any], strict_types: bool, policy: ZPolicy, core_check: bool) -> List[Finding]:
    if not isinstance(policy, ZPolicy):
        raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH, "policy must be built with behtml_core_build_z_policy() or behtml_core_untrusted_policy()")
    behtml_validator_validate_container(doc, core_check=core_check)
    field_map = bejson_core_get_field_map(doc)
    if not field_map:
        raise BEHTMLError(E_BEHTML_SCHEMA_MISMATCH, "document has no Fields")
    row_len = max(field_map.values()) + 1

    findings: List[Finding] = []

    def z_add(rule: str, element_id: Optional[str], message: str, code: Optional[int] = None) -> None:
        level = policy.level(rule)
        if level != SEVERITY_OFF:
            findings.append(_finding(code if code is not None else BEHTML_Z_RULES[rule][0], rule, level, element_id, message))

    values = doc.get("Values", [])
    if len(values) > policy.max_elements:
        level = policy.level("limits")
        if level == SEVERITY_HARD:
            raise BEHTMLError(E_BEHTML_LIMIT_EXCEEDED, f"{len(values)} elements exceeds max_elements ({policy.max_elements})")
        z_add("limits", None, f"{len(values)} elements exceeds max_elements ({policy.max_elements})")

    elements: Dict[str, Dict[str, Any]] = {}
    ordered: List[Dict[str, Any]] = []
    index_of: Dict[str, int] = {}
    typed_bad: Set[str] = set()
    good_xy: Set[str] = set()
    good_z: Set[str] = set()

    # ---- Pass 1: per-row structure, types, X/Y, depth -----------------------------
    for row in values:
        if not isinstance(row, (list, tuple)) or len(row) != row_len:
            findings.append(_finding(E_BEHTML_SCHEMA_MISMATCH, _STRUCTURE_RULE, SEVERITY_HARD, None,
                                     f"row must be a list of {row_len} cells, got {_short(row)}"))
            continue
        el = behtml_core_normalize_element({name: row[pos] for name, pos in field_map.items()})
        eid = el.get("element_id")
        if eid is None or eid == "":
            findings.append(_finding(E_BEHTML_MISSING_ELEMENT_ID, _STRUCTURE_RULE, SEVERITY_HARD, None,
                                     f"record missing element_id: {_short(el, 80)}"))
            continue
        if not isinstance(eid, str):
            findings.append(_finding(E_BEHTML_SCHEMA_MISMATCH, _FIELD_TYPE_RULE, SEVERITY_HARD, None,
                                     f"element_id must be a string, got {_short(eid)}"))
            continue
        if eid in elements:
            findings.append(_finding(E_BEHTML_DUPLICATE_ELEMENT_ID, _STRUCTURE_RULE, SEVERITY_HARD, eid,
                                     f"duplicate element_id: {_short(eid)}"))
            continue
        elements[eid] = el
        index_of[eid] = len(ordered)
        ordered.append(el)

        problems = _field_type_problems(el)
        if problems:
            typed_bad.add(eid)
            findings.append(_finding(E_BEHTML_SCHEMA_MISMATCH, _FIELD_TYPE_RULE, SEVERITY_HARD, eid,
                                     f"field(s) with the wrong type: {', '.join(problems)}"))
            continue

        etype = el.get("element_type")
        if etype not in KNOWN_ELEMENT_TYPES:
            findings.append(_finding(E_BEHTML_INVALID_ELEMENT_TYPE, "element_type",
                                     SEVERITY_HARD if strict_types else SEVERITY_SOFT, eid,
                                     f"unrecognized element_type {_short(etype)}"))
        try:
            behtml_core_validate_x_address(el.get("x_start"), el.get("x_span"))
            behtml_core_y_span_to_px(el.get("y_span"))
            behtml_core_validate_y_start(el.get("y_start"))
            if el["y_start"] + el["y_span"] > policy.max_rows:
                level = policy.level("limits")
                if level != SEVERITY_OFF:
                    findings.append(_finding(E_BEHTML_INVALID_Y_SPAN, "limits", level, eid,
                                             f"y_start + y_span ({el['y_start'] + el['y_span']}) exceeds max_rows ({policy.max_rows})"))
                if level == SEVERITY_HARD:
                    raise _SkipXY()
            good_xy.add(eid)
        except _SkipXY:
            pass
        except BEHTMLError as exc:
            findings.append(_finding(exc.code, _STRUCTURE_RULE, SEVERITY_HARD, eid, exc.message))
        try:
            behtml_core_z_validate(el.get("z_layer"), el.get("z_half"), policy.max_layer)
            good_z.add(eid)
        except BEHTMLError as exc:
            z_add("invalid_depth", eid, exc.message)

        ckind = el.get("content_kind")
        cref = el.get("content_ref") or ""
        if ckind not in KNOWN_CONTENT_KINDS:
            findings.append(_finding(E_BEHTML_INVALID_CONTENT_KIND, _STRUCTURE_RULE, SEVERITY_HARD, eid,
                                     f"content_kind {_short(ckind)} not in {sorted(KNOWN_CONTENT_KINDS)}"))
        elif ckind == "url" and not (cref.startswith(("https://", "http://", "/")) and not cref.startswith("//")
                                     and not behtml_validator_is_dangerous_url(cref)):
            findings.append(_finding(E_BEHTML_INVALID_URL, _STRUCTURE_RULE, SEVERITY_HARD, eid,
                                     f"content_kind='url' requires http(s):// or a single-slash path with no backslash, got {_short(cref)}"))
        elif etype in _URL_TYPES and behtml_validator_is_dangerous_url(cref):
            findings.append(_finding(E_BEHTML_INVALID_URL, _STRUCTURE_RULE, SEVERITY_HARD, eid,
                                     f"'{etype}' content_ref uses a disallowed scheme or a backslash: {_short(cref)}"))
        elif ckind == "field_binding" and not str(cref).strip(BEHTML_WS_CHARS):
            findings.append(_finding(E_BEHTML_MISSING_FIELD_BINDING, _STRUCTURE_RULE, SEVERITY_HARD, eid,
                                     "content_kind='field_binding' requires a non-empty content_ref"))

    def parent_of(el: Dict[str, Any]) -> Optional[str]:
        parent = el.get("parent_id_fk")
        return parent if isinstance(parent, str) else None

    # ---- Pass 2: parent references ---------------------------------------------
    for el in ordered:
        parent = parent_of(el)
        if parent is not None and parent not in elements:
            findings.append(_finding(E_BEHTML_PARENT_NOT_FOUND, _STRUCTURE_RULE, SEVERITY_HARD, el["element_id"],
                                     f"parent_id_fk {_short(parent)} not found in document"))

    # ---- Pass 2b: parent cycles, O(n) (three-colour walk with a visited map) ------
    state: Dict[str, int] = {}
    cycle_nodes: Set[str] = set()
    for el in ordered:
        start = el["element_id"]
        if start in state:
            continue
        path: List[str] = []
        cursor: Optional[str] = start
        while cursor is not None and cursor in elements and cursor not in state:
            state[cursor] = 1
            path.append(cursor)
            cursor = parent_of(elements[cursor])
        if cursor is not None and cursor in elements and state.get(cursor) == 1:
            loop = path[path.index(cursor):]
            first = min(loop, key=lambda n: index_of[n])
            k = loop.index(first)
            loop = loop[k:] + loop[:k]
            cycle_nodes.update(loop)
            findings.append(_finding(E_BEHTML_PARENT_CYCLE, _STRUCTURE_RULE, SEVERITY_HARD, first,
                                     f"parent_id_fk cycle: {' -> '.join(loop + [loop[0]])}"))
        for name in path:
            state[name] = 2

    # ---- Pass 2c: nesting depth (iterative, memoised) ---------------------------
    depth: Dict[str, Optional[int]] = {}
    for el in ordered:
        chain: List[str] = []
        cursor = el["element_id"]
        base: Optional[int]
        while True:
            if cursor in depth:
                base = depth[cursor]
                break
            if cursor in cycle_nodes or cursor not in elements:
                base = None
                break
            chain.append(cursor)
            nxt = parent_of(elements[cursor])
            if nxt is None:
                base = -1
                break
            cursor = nxt
        for name in reversed(chain):
            if base is None:
                depth[name] = None
            else:
                base += 1
                depth[name] = base
    too_deep = [el["element_id"] for el in ordered if (depth.get(el["element_id"]) or 0) > policy.max_nesting_depth]
    if too_deep:
        z_add("limits", too_deep[0],
              f"nesting depth {depth[too_deep[0]]} exceeds max_nesting_depth ({policy.max_nesting_depth}); {len(too_deep)} element(s) too deep")

    def depth_of(el: Dict[str, Any]) -> int:
        return behtml_core_z_depth_px(el["z_layer"], el["z_half"])

    # ---- Pass 3: Z rules ---------------------------------------------------------
    scrims: Set[Tuple[Optional[str], int]] = set()
    groups: Dict[Tuple[Optional[str], int], List[Dict[str, Any]]] = defaultdict(list)
    for el in ordered:
        if el["element_id"] in good_z and el["element_id"] not in typed_bad:
            d = depth_of(el)
            groups[(parent_of(el), d)].append(el)
            if el.get("element_type") == BEHTML_SCRIM_TYPE:
                scrims.add((parent_of(el), d))

    for el in ordered:
        eid = el["element_id"]
        if eid not in good_z or eid in typed_bad:
            continue
        etype = el.get("element_type")
        layer, half = el["z_layer"], el["z_half"]
        d = depth_of(el)

        if half:
            if etype not in policy.half_types:
                z_add("half_content_mismatch", eid,
                      f"{_short(etype)} sits on half-layer {d}px; half-layers hold attachments "
                      f"({', '.join(sorted(policy.half_types))})")
        else:
            if etype in policy.half_types:
                z_add("semantic_mismatch", eid, f"attachment {_short(etype)} sits on full layer z{layer}; use a half-layer")
            rule = policy.type_rules.get(etype)
            if rule and not (rule.min_layer <= layer <= rule.max_layer):
                z_add("semantic_mismatch", eid,
                      f"{_short(etype)} is on z{layer} ({behtml_core_layer_name(layer)}); "
                      f"allowed z{rule.min_layer}-z{rule.max_layer}")

        parent_id = parent_of(el)
        parent = elements.get(parent_id) if parent_id else None
        if parent is not None and parent["element_id"] in good_z and parent["element_id"] not in typed_bad:
            gap = d - depth_of(parent)
            if gap <= 0:
                z_add("nesting_not_above", eid,
                      f"depth {d}px is not above container {_short(parent['element_id'])} ({depth_of(parent)}px)")
            elif not half and gap > BEHTML_RZ_PX:
                z_add("skipped_layer", eid,
                      f"{gap}px above container {_short(parent['element_id'])} skips {gap // BEHTML_RZ_PX - 1} layer(s)")

        if etype in BEHTML_MODAL_TYPES and not half and layer >= 1:
            if (parent_id, d - BEHTML_RZ_HALF_PX) not in scrims:
                z_add("missing_scrim", eid, f"{_short(etype)} at {d}px has no scrim at {d - BEHTML_RZ_HALF_PX}px")

        if etype in BEHTML_CHROME_TYPES:
            tokens = [t.strip(BEHTML_WS_CHARS) for t in (el.get("bem_modifiers") or "").split(",")]
            if "scroll" in tokens:
                z_add("chrome_scrolls", eid, f"docked chrome {_short(etype)} carries the 'scroll' modifier")

    for (scope, d), members in groups.items():
        if len(members) > policy.crowd_limit:
            z_add("layer_crowded", None,
                  f"{len(members)} elements at {d}px in scope {_short(scope)} (limit {policy.crowd_limit})")

    # ---- Pass 4: collisions (sweep, no per-cell maps) -----------------------------
    cap = BEHTML_COLLISION_REPORT_CAP
    work = _Work(policy.max_collision_work) if policy.level("limits") != SEVERITY_OFF else None

    def emit_pairs(rule: str, pairs: List[Tuple[int, int]], truncated: bool, describe: Callable[[Dict[str, Any], Dict[str, Any]], str]) -> None:
        for first, later in sorted(pairs, key=lambda p: (p[1], p[0])):
            a, b = ordered[first], ordered[later]
            z_add(rule, b["element_id"], describe(a, b))
        if truncated and not (work is not None and work.over):
            z_add(rule, None, f"collision report truncated after {cap} pairs")

    if policy.level("layer_collision") != SEVERITY_OFF:
        all_pairs: List[Tuple[int, int]] = []
        any_truncated = False
        for (scope, d), members in groups.items():
            items = [(index_of[m["element_id"]], m["y_start"], m["y_start"] + m["y_span"], (m["x_start"], m["x_start"] + m["x_span"]))
                     for m in members if m["element_id"] in good_xy]
            if len(items) < 2:
                continue
            pairs, trunc = _sweep_pairs(items, lambda p, q: p[0] < q[1] and q[0] < p[1], cap - len(all_pairs), work)
            all_pairs.extend(pairs)
            if trunc or len(all_pairs) >= cap:
                any_truncated = True
                break
        emit_pairs("layer_collision", all_pairs, any_truncated,
                   lambda a, b: f"overlaps {_short(a['element_id'])} on the same layer ({depth_of(a)}px) at "
                                f"x={max(a['x_start'], b['x_start'])}, y={max(a['y_start'], b['y_start'])}")

    want_abs = policy.level("absolute_collision") != SEVERITY_OFF
    want_contain = policy.level("containment") != SEVERITY_OFF
    if want_abs or want_contain:
        # Exact absolute geometry: left = ln/den, width = wn/den (den = 8^(depth+1)); rows are integers.
        geom: Dict[str, Tuple[int, int, int, int, int]] = {}   # eid -> (ln, wn, den, top_row, rows)
        for el in sorted((e for e in ordered if depth.get(e["element_id"]) is not None and e["element_id"] in good_xy),
                         key=lambda e: (depth[e["element_id"]], index_of[e["element_id"]])):
            eid, parent_id = el["element_id"], parent_of(el)
            if parent_id is None:
                geom[eid] = (el["x_start"], el["x_span"], BEHTML_X_LANES, el["y_start"], el["y_span"])
            elif parent_id in geom:
                pln, pwn, pden, ptop, prows = geom[parent_id]
                geom[eid] = (BEHTML_X_LANES * pln + el["x_start"] * pwn, el["x_span"] * pwn, BEHTML_X_LANES * pden,
                             ptop + el["y_start"], el["y_span"])
                if want_contain and el["y_start"] + el["y_span"] > prows:
                    z_add("containment", eid,
                          f"rows {el['y_start']}-{el['y_start'] + el['y_span']} overflow container {_short(parent_id)} ({prows} rows)")
        if want_abs:
            by_depth: Dict[int, List[Tuple[int, int, int, Any]]] = defaultdict(list)
            for el in ordered:
                eid = el["element_id"]
                if eid in geom and eid in good_z and eid not in typed_bad:
                    ln, wn, den, top, rows = geom[eid]
                    by_depth[depth_of(el)].append((index_of[eid], top, top + rows, (ln, wn, den, parent_of(el))))

            def abs_x_overlap(p: Any, q: Any) -> bool:
                if p[3] == q[3]:
                    return False  # same scope: already covered by layer_collision
                return p[0] * q[2] < (q[0] + q[1]) * p[2] and q[0] * p[2] < (p[0] + p[1]) * q[2]

            abs_pairs: List[Tuple[int, int]] = []
            abs_trunc = False
            for d in sorted(by_depth):
                pairs, trunc = _sweep_pairs(by_depth[d], abs_x_overlap, cap - len(abs_pairs), work)
                abs_pairs.extend(pairs)
                if trunc or len(abs_pairs) >= cap:
                    abs_trunc = True
                    break
            emit_pairs("absolute_collision", abs_pairs, abs_trunc,
                       lambda a, b: f"renders over {_short(a['element_id'])} at the same depth ({depth_of(a)}px) in a different scope")
    if work is not None and work.over:
        z_add("limits", None,
              f"collision analysis stopped after {policy.max_collision_work} comparisons (max_collision_work): "
              "the document is too complex to verify; reduce overlapping same-depth boxes or raise the limit")
    return findings


class _SkipXY(Exception):
    """Internal: element rejected by the row limit (kept out of the collision sweep)."""


def behtml_validator_validate_document(doc: Dict[str, Any], strict_types: bool = False,
                                       policy: Optional[ZPolicy] = None,
                                       core_check: bool = True) -> List[Finding]:
    """
    Audit and enforce. Raises BEHTMLError for the first hard finding; returns the
    soft findings (warnings) otherwise.
    """
    findings = behtml_validator_audit_document(doc, strict_types=strict_types, policy=policy, core_check=core_check)
    for item in findings:
        if item.severity == SEVERITY_HARD:
            raise BEHTMLError(item.code, item.message)
    return findings


def behtml_validator_format_report(findings: List[Finding]) -> str:
    """Plain-text report: one line per finding plus a hard/soft tally."""
    hard = sum(1 for f in findings if f.severity == SEVERITY_HARD)
    soft = sum(1 for f in findings if f.severity == SEVERITY_SOFT)
    lines = [str(f) for f in findings] or ["clean"]
    lines.append(f"-- {hard} hard, {soft} soft")
    return "\n".join(lines)
