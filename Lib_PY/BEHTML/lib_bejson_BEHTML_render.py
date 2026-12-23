"""
Library:         lib_bejson_BEHTML_render.py
Family:          BEHTML
Module Purpose:  Minimal Tri-Color HTML5 renderer for BEHTML 105 documents (8-lane X, Ry=32px Y, Rz=32px Z).
Architecture:    BEHTML on BEJSON 105: one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access via the Core field map.
Version:         1.1.1
Release_Version: 320
Date:            2026-12-18
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   5b1a6554-3429-4f2c-b469-4122619a674b
"""

import html
import re
from typing import Any, Dict, List, Optional

import lib_bejson_BEHTML_bootstrap  # noqa: F401 -- puts 105 Core on sys.path

from lib_bejson_BEHTML_bejson_errors import E_BEHTML_RENDER_FAILED
from lib_bejson_BEHTML_core import (
    BEHTML_RY_PX,
    BEHTML_COLOR_ACCENT,
    BEHTML_COLOR_BLACK,
    BEHTML_COLOR_WHITE,
    BEHTMLError,
    ZPolicy,
    behtml_core_grid_cell_classes,
    behtml_core_row_to_dict,
    behtml_core_x_span_to_percent,
    behtml_core_y_span_to_px,
    behtml_core_z_css,
    behtml_core_z_depth_px,
)
from lib_bejson_BEHTML_validator import behtml_validator_validate_document

VERSION = "1.1.1"

_SEMANTIC_TAGS = {
    "header": "header",
    "footer": "footer",
    "sidebar": "aside",
    "section": "section",
    "button": "button",
    "link": "a",
    "label": "label",
    "table": "table",
    "image": "img",
}


_SCHEME_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):")
_ALLOWED_SCHEMES = frozenset({"http", "https", "mailto"})


def behtml_render_safe_url(value: Any) -> str:
    """
    Allow-list for href/src: http, https, mailto, or a relative path/fragment.
    Anything else becomes "#": javascript:/data:/vbscript:/file:/blob:/etc., protocol-relative
    "//host", and ANY value containing a backslash (browsers read "\\" as "/", so "/\\host" and
    "\\\\host" would leave the site). Whitespace and control characters are stripped before the
    check because browsers ignore them inside a scheme.
    """
    raw = str(value or "")
    probe = re.sub(r"[\x00-\x20]+", "", raw)
    if not probe or "\\" in probe or probe.startswith("//"):
        return "#"
    match = _SCHEME_RE.match(probe)
    if match and match.group(1).lower() not in _ALLOWED_SCHEMES:
        return "#"
    return html.escape(raw.strip(), quote=True)


def behtml_render_element_html(el: Dict[str, Any], children_html: str = "",
                               geom: Optional[Dict[str, float]] = None) -> str:
    """
    Render one BEHTMLElement dict to deterministic positioned HTML.
    geom (left_pct, width_pct, top_px) overrides the element's own box; the flat
    renderer uses it to place children at absolute stage coordinates.
    """
    eid = html.escape(str(el.get("element_id") or ""))
    etype = str(el.get("element_type") or "div")
    tag = _SEMANTIC_TAGS.get(etype, "div")
    classes = behtml_core_grid_cell_classes(
        el["x_start"], el["x_span"], el["y_span"], active=bool(el.get("is_active"))
    )
    classes.append(f"behtml-el--{html.escape(etype)}")
    if geom is None:
        geom = {
            "left": behtml_core_x_span_to_percent(el["x_start"]) if el["x_start"] else 0.0,
            "width": behtml_core_x_span_to_percent(el["x_span"]),
            "top": el["y_start"] * BEHTML_RY_PX,
        }
    height_px = behtml_core_y_span_to_px(el["y_span"])
    z_css = behtml_core_z_css(el["z_layer"], el["z_half"])
    style = (
        f"position:absolute;left:{round(geom['left'], 4)}%;width:{round(geom['width'], 4)}%;"
        f"top:{geom['top']}px;height:{height_px}px;{z_css}"
    )
    depth = behtml_core_z_depth_px(el["z_layer"], el["z_half"])
    content = html.escape(str(el.get("content_ref") or ""))
    if tag == "img":
        return (f'<img id="{eid}" class="{" ".join(classes)}" src="{behtml_render_safe_url(el.get("content_ref"))}" '
                f'alt="{eid}" data-depth="{depth}" style="{style}" />')
    attrs = f'id="{eid}" class="{" ".join(classes)}" data-z="{el["z_layer"]}" data-depth="{depth}" style="{style}"'
    if el.get("parent_id_fk"):
        attrs += f' data-parent="{html.escape(str(el["parent_id_fk"]))}"'
    if tag == "a":
        attrs += f' href="{behtml_render_safe_url(el.get("content_ref"))}"'
    return f"<{tag} {attrs}>{content}{children_html}</{tag}>"


def behtml_render_document_html(doc: Dict[str, Any], title: str = "BEHTML Document",
                                policy: Optional[ZPolicy] = None, flatten: bool = True) -> str:
    """
    Validate and render a BEHTML 105 document into a standalone Tri-Color HTML5 page.

    flatten=True (default): every element is a direct child of the stage, placed at absolute
    coordinates (a child's lanes are relative to its parent's box, as in the validator's scope
    rule). z-index stays global, so a nested z5 tooltip is not trapped under its z1 parent's
    stacking context and can still overlap a z3 header.
    flatten=False: legacy nested DOM (a positioned parent with z-index traps its children).

    Traversal is iterative (no recursion limit); any unexpected failure is reported as
    E_BEHTML_RENDER_FAILED, never as a raw traceback.
    """
    try:
        behtml_validator_validate_document(doc, policy=policy)
        elements = [behtml_core_row_to_dict(doc, row) for row in doc.get("Values", [])]
        by_parent: Dict[Optional[str], List[Dict[str, Any]]] = {}
        for el in elements:
            by_parent.setdefault(el.get("parent_id_fk"), []).append(el)

        def order_key(e: Dict[str, Any]):
            return (behtml_core_z_depth_px(e["z_layer"], e["z_half"]), e["y_start"], e["x_start"])

        def children_of(parent_id: Optional[str]) -> List[Dict[str, Any]]:
            return sorted(by_parent.get(parent_id, []), key=order_key)

        if flatten:
            parts: List[Any] = []
            stack: List[Any] = [(item, None) for item in reversed(children_of(None))]
            while stack:
                item, box = stack.pop()
                own_left = behtml_core_x_span_to_percent(item["x_start"]) if item["x_start"] else 0.0
                own_width = behtml_core_x_span_to_percent(item["x_span"])
                if box is None:
                    geom = {"left": own_left, "width": own_width, "top": item["y_start"] * BEHTML_RY_PX}
                else:
                    geom = {"left": box["left"] + own_left * box["width"] / 100.0,
                            "width": own_width * box["width"] / 100.0,
                            "top": box["top"] + item["y_start"] * BEHTML_RY_PX}
                parts.append((behtml_core_z_depth_px(item["z_layer"], item["z_half"]),
                              behtml_render_element_html(item, geom=geom)))
                for kid in reversed(children_of(item["element_id"])):
                    stack.append((kid, geom))
            body_html = "\n".join(h for _d, h in sorted(parts, key=lambda t: t[0]))
        else:
            preorder: List[Dict[str, Any]] = []
            stack2: List[Dict[str, Any]] = list(reversed(children_of(None)))
            while stack2:
                item = stack2.pop()
                preorder.append(item)
                stack2.extend(reversed(children_of(item["element_id"])))
            built: Dict[str, str] = {}
            for item in reversed(preorder):
                inner = "\n".join(built[k["element_id"]] for k in children_of(item["element_id"]))
                built[item["element_id"]] = behtml_render_element_html(item, inner)
            body_html = "\n".join(built[i["element_id"]] for i in children_of(None))
    except BEHTMLError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise BEHTMLError(E_BEHTML_RENDER_FAILED, f"render failed ({type(exc).__name__})") from exc
    safe_title = html.escape(str(title))
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\" />\n"
        f"<title>{safe_title}</title>\n<style>\n"
        f"body{{margin:0;background:{BEHTML_COLOR_BLACK};color:{BEHTML_COLOR_WHITE};font-family:monospace;}}\n"
        ".behtml-stage{position:relative;width:100vw;min-height:100vh;overflow-x:hidden;}\n"
        f".behtml-el--scrim{{background:rgba(0,0,0,0.72);}}\n"
        f".behtml-el--button{{background:{BEHTML_COLOR_ACCENT};color:{BEHTML_COLOR_WHITE};border:none;}}\n"
        "</style>\n</head>\n<body>\n"
        f"<main class=\"behtml-stage\">\n{body_html}\n</main>\n"
        "</body>\n</html>\n"
    )
