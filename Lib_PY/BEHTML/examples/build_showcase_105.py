"""
Library:         build_showcase_105.py
Family:          BEHTML
Module Purpose:  Build a layered dashboard page as a BEHTML 105 document, validate it, and render it with the library (flat stacking) to prove the Z layers end to end.
Architecture:    BEHTML on BEJSON 105: one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access via the Core field map.
Version:         1.0.1
Release_Version: 320
Date:            2026-12-07
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   c3b8e5a7-1f20-4d96-a4c1-7e9d0b2f5a68
Usage:           python3 build_showcase_105.py [output_dir]   (default: ./out beside this script)
"""
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lib_bejson_BEHTML_bootstrap  # noqa: F401,E402
import lib_bejson_BEHTML_core as core  # noqa: E402
import lib_bejson_BEHTML_render as render  # noqa: E402
import lib_bejson_BEHTML_validator as val  # noqa: E402
from lib_bejson_BEHTML_bejson_schema import behtml_schema_new_document  # noqa: E402


def build_document() -> dict:
    doc = behtml_schema_new_document()

    def add(eid, etype, y, x, xs, ys, **kw):
        core.behtml_core_add_element(doc, eid, etype, y_start=y, x_start=x, x_span=xs, y_span=ys, **kw)

    add("ground", "page", 0, 0, 8, 14)                                   # Z0
    add("hdr", "header", 0, 0, 8, 2, content_ref="BEHTML DASHBOARD")      # Z3 chrome
    add("nav", "sidebar", 2, 0, 2, 10, content_ref="NAV")                 # Z3 chrome
    add("card_a", "card", 3, 2, 3, 5, content_ref="LANES")                # Z1 surface
    add("card_b", "card", 3, 5, 3, 5, content_ref="ROWS")                 # Z1 surface
    add("btn_a", "button", 3, 0, 2, 1, parent_id_fk="card_a", content_ref="OPEN")   # Z2, lanes relative to card_a
    add("link_a", "link", 4, 0, 2, 1, parent_id_fk="card_a", content_ref="/docs")   # Z2
    add("scrim", "scrim", 0, 0, 8, 14, z_layer=3, z_half=True)            # 112px half-layer
    add("dlg", "dialog", 4, 2, 4, 6, content_ref="DIALOG Z4")             # Z4 overlay
    add("tip", "tooltip", 0, 0, 3, 1, parent_id_fk="card_b", z_layer=5, content_ref="TIP Z5")  # Z5 inside a Z1 card
    return doc


def main(out_dir: Path) -> None:
    doc = build_document()
    findings = val.behtml_validator_validate_document(doc)
    logging.info("validator: %s", val.behtml_validator_format_report(findings).splitlines()[-1])
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "behtml_showcase_105.105.bejson").write_text(json.dumps(doc, indent=1))
    page = render.behtml_render_document_html(doc, title="BEHTML Showcase (generated)")
    (out_dir / "behtml_showcase_105.html").write_text(page)
    logging.info("wrote %s", out_dir)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "out")
