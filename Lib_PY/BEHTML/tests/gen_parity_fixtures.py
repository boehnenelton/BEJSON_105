"""
Library:         gen_parity_fixtures.py
Family:          BEHTML
Module Purpose:  Generate cross-language parity fixtures: documents + policies + the Python validator's findings, replayed by the JS test.
Architecture:    BEHTML on BEJSON 105; fixtures are plain JSON; field access via the Core field map.
Version:         1.0.1
Release_Version: 311
Date:            2026-12-07
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   a2f6d0c1-5b7e-4c39-8e14-9d3b6a7f2c05
Usage:           python3 gen_parity_fixtures.py [output.json]   (output defaults to <libraries_105 root>/Lib_JS/BEHTML/tests/parity_fixtures.json)
"""
import copy
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lib_bejson_BEHTML_bootstrap  # noqa: F401,E402
import lib_bejson_BEHTML_core as core  # noqa: E402
import lib_bejson_BEHTML_validator as val  # noqa: E402
from lib_bejson_BEHTML_bejson_schema import behtml_schema_new_document  # noqa: E402
from lib_bejson_Core_bejson_core import bejson_core_get_field_map  # noqa: E402


def add(doc, eid, etype, y, x, xs=1, ys=1, **kw):
    kw.setdefault("check_collision", False)
    return core.behtml_core_add_element(doc, eid, etype, y_start=y, x_start=x, x_span=xs, y_span=ys, **kw)


def poke(doc, eid, **vals):
    fm = bejson_core_get_field_map(doc)
    for row in doc["Values"]:
        if row[fm["element_id"]] == eid:
            for k, v in vals.items():
                row[fm[k]] = v


def build():
    docs = {}
    d = behtml_schema_new_document()
    add(d, "bg", "page", 0, 0, 8, 12); add(d, "card", "card", 2, 1, 6, 5)
    add(d, "btn", "button", 3, 2, 2, 1, parent_id_fk="card", z_layer=2)
    add(d, "scrim", "scrim", 0, 0, 8, 12, z_layer=3, z_half=True); add(d, "dlg", "dialog", 3, 1, 6, 5)
    docs["clean"] = d

    d = behtml_schema_new_document()
    add(d, "card", "card", 0, 0, 8, 6); add(d, "btn", "button", 0, 0, 1, 1, z_layer=0)
    add(d, "tip", "tooltip", 1, 0, 1, 1, z_layer=5, parent_id_fk="card")
    add(d, "hdr", "header", 8, 0, 8, 1, bem_modifiers="fixed,scroll"); add(d, "dlg", "dialog", 9, 1, 6, 6)
    add(d, "ghost", "card", 20, 0, 1, 1, z_half=True, z_layer=1)
    add(d, "inner", "button", 30, 0, 1, 1, z_layer=1, parent_id_fk="card"); add(d, "scr", "scrim", 40, 0, 1, 1, z_layer=2)
    docs["soft_mix"] = d

    d = behtml_schema_new_document()
    add(d, "a", "card", 0, 0, 4, 4); add(d, "b", "card", 2, 2, 4, 4); add(d, "c", "card", 3, 3, 3, 3)
    add(d, "k1", "button", 0, 0, 2, 2, z_layer=2, parent_id_fk="a"); add(d, "k2", "button", 1, 1, 2, 2, z_layer=2, parent_id_fk="a")
    add(d, "k3", "button", 1, 1, 2, 2, z_layer=2, parent_id_fk="b")
    docs["collisions"] = d

    d = behtml_schema_new_document()
    add(d, "a", "card", 0, 0, 2, 2); add(d, "b", "panel", 0, 4, 2, 2, z_layer=2, parent_id_fk="a")
    add(d, "c", "button", 4, 4, 1, 1, z_layer=3, parent_id_fk="b")
    poke(d, "a", parent_id_fk="c")
    docs["cycle"] = d

    d = behtml_schema_new_document()
    add(d, "ok", "card", 0, 0, 1, 1); add(d, "dup", "card", 5, 0, 1, 1); add(d, "dup", "card", 6, 0, 1, 1)
    add(d, "nox", "card", 0, 3, 1, 1); poke(d, "nox", x_start=9)
    add(d, "noy", "card", 0, 4, 1, 1); poke(d, "noy", y_span=0)
    add(d, "negy", "card", 0, 5, 1, 1); poke(d, "negy", y_start=-1)
    add(d, "badz", "card", 0, 6, 1, 1); poke(d, "badz", z_layer=-3)
    add(d, "badh", "card", 0, 7, 1, 1); poke(d, "badh", z_half="yes")
    add(d, "weird", "frobnicator", 3, 0, 1, 1)
    add(d, "k1", "card", 9, 0, 1, 1, content_kind="bogus")
    add(d, "k2", "link", 9, 1, 1, 1, content_kind="url", content_ref="ftp://x"); add(d, "k3", "label", 9, 2, 1, 1, content_kind="field_binding", content_ref=" ")
    add(d, "xss1", "link", 10, 0, 1, 1, z_layer=2, content_ref="javascript:alert(1)")
    add(d, "xss2", "image", 10, 1, 1, 1, content_ref=" Java\tScript:x"); add(d, "okurl", "link", 10, 2, 1, 1, z_layer=2, content_ref="https://x.example")
    add(d, "orphan", "card", 11, 0, 1, 1, parent_id_fk="nope")
    docs["structure_faults"] = d

    d = behtml_schema_new_document()
    for i in range(5):
        add(d, f"c{i}", "card", i, 0, 1, 1)
    docs["crowd"] = d
    return docs


POLICIES = {
    "default": {},
    "collision_soft": {"severity": {"layer_collision": "soft"}},
    "semantic_hard": {"severity": {"semantic_mismatch": "hard", "missing_scrim": "off"}},
    "all_off": {"severity": {k: "off" for k in ("invalid_depth", "layer_collision", "nesting_not_above", "semantic_mismatch",
                                                "skipped_layer", "missing_scrim", "layer_crowded", "half_content_mismatch", "chrome_scrolls")}},
    "crowd2": {"crowd_limit": 2},
    "relaxed_types": {"type_rules": {"button": [2, 0, 5], "tooltip": [5, 1, 6]}, "half_types": ["scrim", "shadow"]},
    "max_layer_3": {"max_layer": 3},
}


def main(out_path):
    cases = []
    for dname, doc in build().items():
        for pname, overrides in POLICIES.items():
            for strict in (False, True):
                policy = core.behtml_core_build_z_policy(overrides)
                try:
                    findings = val.behtml_validator_audit_document(copy.deepcopy(doc), strict_types=strict, policy=policy, core_check=False)
                    expected = [[f.code, f.rule, f.severity, f.element_id] for f in findings]
                except core.BEHTMLError as exc:
                    expected = {"raises": exc.code}
                cases.append({"doc_name": dname, "policy_name": pname, "strict_types": strict, "doc": doc, "policy": overrides, "expected": expected})
    Path(out_path).write_text(json.dumps(cases, indent=1))
    logging.info("wrote %d parity cases to %s", len(cases), out_path)
    return len(cases)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    default = Path(__file__).resolve().parents[3] / "Lib_JS" / "BEHTML" / "tests" / "parity_fixtures.json"
    main(sys.argv[1] if len(sys.argv) > 1 else default)
