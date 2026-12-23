"""
Library:         gen_parity_fixtures.py
Family:          BEHTML
Module Purpose:  Generate cross-language parity fixtures (documents, policies, policy errors) + the Python validator's findings, replayed by the JS test. Includes the 2026-12-12 and 2026-12-18 red-team inputs.
Architecture:    BEHTML on BEJSON 105; fixtures are plain JSON; field access via the Core field map.
Version:         1.1.1
Release_Version: 320
Date:            2026-12-18
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   bf5323d9-8c1f-4f60-941c-dfba80008bed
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

    # ---- red-team inputs (1.1.0) ----
    d = behtml_schema_new_document()
    for i, t in enumerate(("constructor", "__proto__", "toString", "hasOwnProperty", "valueOf", "__defineGetter__")):
        add(d, f"proto{i}", t, i, 0, 1, 1)
    docs["proto_names"] = d

    base = [("a", "header", 0, 0, 2, 1, {}), ("b", "card", 3, 0, 2, 1, {"parent_id_fk": "a"})]
    for tag, field, bad in (("id_list", "element_id", ["x"]), ("id_dict", "element_id", {"a": 1}), ("id_int", "element_id", 5),
                            ("type_list", "element_type", ["x"]), ("kind_dict", "content_kind", {"a": 1}),
                            ("parent_int", "parent_id_fk", 5), ("ref_list", "content_ref", ["x"]), ("bem_int", "bem_modifiers", 5),
                            ("active_str", "is_active", "yes"), ("y_list", "y_span", [1]), ("z_float", "z_layer", 1.5),
                            ("half_str", "z_half", "yes"), ("x_bool", "x_start", True)):
        d = behtml_schema_new_document()
        for eid, et, y, x, xs, ys, kw in base:
            add(d, eid, et, y, x, xs, ys, **kw)
        poke(d, "b", **{field: bad})
        docs["type_" + tag] = d
    d = behtml_schema_new_document(); add(d, "a", "card", 0, 0, 1, 1); d["Values"][0].append("junk")
    docs["type_row_long"] = d
    d = behtml_schema_new_document(); add(d, "a", "card", 0, 0, 1, 1); d["Values"].append("notarow")
    docs["type_row_not_list"] = d

    d = behtml_schema_new_document()
    for i, ref in enumerate(("javascript:alert(1)", "/\\evil.example", "\\\\evil.example", "//evil.example", "https://ok.example/a?b=1",
                             "mailto:a@b.c", "data:text/html,x", " Java\tScript:x", "&#106;avascript:x", "/ok/path")):
        add(d, f"l{i}", "link", i, 0, 1, 1, z_layer=2, content_ref=ref)
    docs["urls_text"] = d
    d = behtml_schema_new_document()
    for i, ref in enumerate(("/\\evil.example", "//evil.example", "https://ok.example", "/ok", "ftp://x", " /ok")):
        add(d, f"u{i}", "link", i, 0, 1, 1, z_layer=2, content_ref=ref, content_kind="url")
    docs["urls_kind_url"] = d

    d = behtml_schema_new_document()
    add(d, "big", "card", 0, 0, 8, 1); add(d, "huge", "card", 1, 0, 1, 1); add(d, "ok", "card", 2, 0, 1, 4)
    poke(d, "big", y_span=10 ** 13); poke(d, "huge", y_span=70000)
    docs["rows_limit"] = d
    d = behtml_schema_new_document(); add(d, "e0", "card", 0, 0, 1, 1)
    for i in range(1, 70):
        add(d, f"e{i}", "panel", 0, 0, 1, 1, parent_id_fk=f"e{i - 1}", z_layer=min(i + 1, 31))
    docs["deep_chain"] = d
    d = behtml_schema_new_document()
    for i in range(8):
        add(d, f"m{i}", "card", i, 0, 1, 1)
    docs["many_small"] = d

    d = behtml_schema_new_document()
    add(d, "cardA", "card", 4, 0, 4, 4); add(d, "btnIn", "button", 0, 0, 2, 1, parent_id_fk="cardA", z_layer=2)
    add(d, "btnRoot", "button", 4, 0, 1, 1, z_layer=2); add(d, "farRoot", "button", 4, 6, 1, 1, z_layer=2)
    docs["abs_collision"] = d
    d = behtml_schema_new_document()
    add(d, "p", "card", 0, 0, 2, 1); add(d, "k", "button", 5, 0, 8, 4, parent_id_fk="p", z_layer=2)
    add(d, "g", "card", 4, 4, 2, 2); add(d, "gk", "panel", 1, 1, 1, 1, parent_id_fk="g", z_layer=2)
    docs["containment"] = d
    d = behtml_schema_new_document()
    for i in range(30):
        add(d, f"o{i}", "card", 0, 0, 1, 1)
    docs["pairs_cap"] = d
    d = behtml_schema_new_document()
    add(d, "g1", "card", 0, 0, 4, 4); add(d, "k1", "button", 0, 0, 4, 1, parent_id_fk="g1", z_layer=2)
    add(d, "g2", "card", 4, 4, 2, 4); add(d, "k2", "button", 0, 0, 8, 1, parent_id_fk="g2", z_layer=2)
    add(d, "k3", "button", 1, 0, 1, 1, parent_id_fk="g2", z_layer=2); add(d, "k4", "button", 1, 1, 1, 1, parent_id_fk="g2", z_layer=2)
    docs["abs_nested"] = d
    d = behtml_schema_new_document()
    add(d, "a", "card", 0, 0, 1, 1); add(d, "b", "panel", 0, 4, 1, 1, z_layer=2, parent_id_fk="a"); add(d, "c", "button", 4, 4, 1, 1, z_layer=3, parent_id_fk="b")
    add(d, "x", "card", 5, 0, 1, 1); add(d, "y", "card", 6, 0, 1, 1, parent_id_fk="x"); poke(d, "x", parent_id_fk="y")
    poke(d, "a", parent_id_fk="c")
    docs["two_cycles"] = d

    # ---- red-team round 2 inputs (1.1.1) ----
    d = behtml_schema_new_document()
    add(d, "f1", "card", 0, 0, 2, 1); add(d, "f2", "button", 3, 1, 2, 1, z_layer=2); add(d, "f3", "card", 5, 2, 1, 1)
    poke(d, "f1", x_start=1.0, y_span=2.0, z_layer=1.0, x_span=3.0, y_start=0.0)
    poke(d, "f2", z_layer=2.0, y_start=4.0)
    poke(d, "f3", x_start=1.5)
    docs["numeric_floats"] = d
    d = behtml_schema_new_document()
    for i, ref in enumerate(("\ufeff", "\x1f", "\x85", "\u00a0", " \t\n", "\u3000", "\u2028", "\u200b", "x")):
        add(d, f"w{i}", "label", i, 0, 1, 1, content_kind="field_binding", content_ref=ref)
    for i, bem in enumerate(("scroll", "\u00a0scroll", "\ufeffscroll", "\x1fscroll", "a,\u3000scroll", "scrolly")):
        add(d, f"h{i}", "header", 20 + 2 * i, 0, 8, 1, z_layer=3, bem_modifiers=bem)
    docs["ws_semantics"] = d
    d = behtml_schema_new_document(); add(d, "a", "card", 0, 0, 1, 1); add(d, "b", "card", 1, 0, 1, 1)
    d["Fields"] += [{"name": "__proto__"}, {"name": "constructor"}, {"name": "toString"}]
    for row in d["Values"]:
        row += [{"element_id": "spoof", "z_layer": 99}, 7, "x"]
    docs["proto_fields"] = d
    base = behtml_schema_new_document(); add(base, "a", "card", 0, 0, 1, 1)
    d = copy.deepcopy(base); d["Fields"].append({"name": "element_id"})
    for row in d["Values"]:
        row.append("shadow")
    docs["fields_duplicate"] = d
    for tag, fields in (("empty_name", [{"name": ""}]), ("no_name", [{"x": 1}]), ("string_entry", ["element_id"]), ("empty_list", [])):
        d = copy.deepcopy(base); d["Fields"] = fields; docs["fields_" + tag] = d
    d = behtml_schema_new_document()
    cur = []
    for i in range(8):
        add(d, f"L0_{i}", "card", 0, i, 1, 1000, z_layer=1); cur.append(f"L0_{i}")
    for lvl in range(1, 3):
        nxt = []
        for pid in cur:
            for k in range(8):
                eid = f"L{lvl}_{pid}_{k}"
                add(d, eid, "button" if lvl == 2 else "panel", 0, k, 1, 900 if lvl == 2 else 1000, parent_id_fk=pid, z_layer=min(lvl + 1, 5))
                nxt.append(eid)
        cur = nxt
    docs["work_tree"] = d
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
    "untrusted": {"severity": {"absolute_collision": "hard", "containment": "hard", "nesting_not_above": "hard", "limits": "hard"},
                  "max_elements": 5000, "max_nesting_depth": 16, "max_rows": 1024},
    "tiny_limits_soft": {"max_elements": 3, "max_nesting_depth": 2, "max_rows": 8, "severity": {"limits": "soft"}},
    "tiny_limits_hard": {"max_elements": 5, "max_nesting_depth": 2, "max_rows": 8},
    "abs_off": {"severity": {"absolute_collision": "off", "containment": "off"}},
    "tiny_work": {"max_collision_work": 1000},
    "tiny_work_soft": {"max_collision_work": 1000, "severity": {"limits": "soft"}},
    "tiny_work_off": {"max_collision_work": 1000, "severity": {"limits": "off"}},
    "float_policy": {"crowd_limit": 2.0, "max_rows": 100.0},
}

POLICY_ERRORS = [
    {"half_types": "scrim"}, {"crowd_limit": -5}, {"crowd_limit": True}, {"crowd_limit": 0}, {"max_layer": 10 ** 9},
    {"max_rows": 0}, {"max_nesting_depth": 5000}, {"max_elements": 0}, {"type_rules": {"card": [9, 9]}},
    {"type_rules": {"card": [1, 5, 2]}}, {"type_rules": {"card": "abc"}}, {"severity": "soft"}, {"severity": {"limits": 1}},
    {"severity": {"constructor": "soft"}}, {"severity": {"toString": "soft"}}, {"severity": {"__proto__": "soft"}},
    {"severity": {"skipped_layer": "maybe"}}, {"bogus": 1}, {"half_types": [1, 2]},
    {"max_collision_work": 999}, {"max_collision_work": True}, {"max_collision_work": "5"}, {"max_collision_work": 10 ** 10},
    {"crowd_limit": 10.5}, {"crowd_limit": 10.0}, {"max_rows": 65535.0},
]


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
    for overrides in POLICY_ERRORS:
        try:
            core.behtml_core_build_z_policy(overrides)
            expected = "ACCEPTED"
        except ValueError:
            expected = "raises"
        cases.append({"doc_name": "(policy)", "policy_name": json.dumps(overrides), "strict_types": False, "doc": None,
                      "policy": overrides, "expected": {"policy_error": expected}})
    Path(out_path).write_text(json.dumps(cases, indent=1))
    logging.info("wrote %d parity cases to %s", len(cases), out_path)
    return len(cases)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    default = Path(__file__).resolve().parents[3] / "Lib_JS" / "BEHTML" / "tests" / "parity_fixtures.json"
    main(sys.argv[1] if len(sys.argv) > 1 else default)
