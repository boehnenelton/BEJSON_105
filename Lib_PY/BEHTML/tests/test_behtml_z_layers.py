"""
Library:         test_behtml_z_layers.py
Family:          BEHTML
Module Purpose:  Unit tests for BEHTML 105 Z math, layer rules, policy overrides and Core 105 compatibility.
Architecture:    BEHTML on BEJSON 105: one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access via the Core field map.
Version:         1.1.1
Release_Version: 320
Date:            2026-12-18
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   c8564a81-c084-4f4a-aeac-d255bf5b7ef5
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import lib_bejson_BEHTML_bootstrap  # noqa: F401,E402
from lib_bejson_BEHTML_bejson_errors import (  # noqa: E402
    E_BEHTML_Z_INVALID_DEPTH, E_BEHTML_Z_LAYER_COLLISION, E_BEHTML_PARENT_NOT_FOUND,
    W_BEHTML_Z_CHROME_SCROLLS, W_BEHTML_Z_HALF_CONTENT_MISMATCH, W_BEHTML_Z_MISSING_SCRIM,
    W_BEHTML_Z_NESTING_NOT_ABOVE, W_BEHTML_Z_SEMANTIC_MISMATCH, W_BEHTML_Z_SKIPPED_LAYER,
    W_BEHTML_Z_LAYER_CROWDED, E_BEHTML_SCHEMA_MISMATCH, E_BEHTML_INVALID_URL, E_BEHTML_PARENT_CYCLE,
    E_BEHTML_DUPLICATE_ELEMENT_ID, E_BEHTML_LIMIT_EXCEEDED, E_BEHTML_INVALID_Y_SPAN, E_BEHTML_MISSING_FIELD_BINDING,
)
from lib_bejson_BEHTML_bejson_schema import behtml_schema_new_document  # noqa: E402
import lib_bejson_BEHTML_core as core  # noqa: E402
import lib_bejson_BEHTML_validator as val  # noqa: E402


def make_doc():
    return behtml_schema_new_document()


def add(doc, eid, etype, y, x, xs=1, ys=1, **kw):
    return core.behtml_core_add_element(doc, eid, etype, y_start=y, x_start=x, x_span=xs, y_span=ys, **kw)


def codes(findings):
    return {f.code for f in findings}


class ZMath(unittest.TestCase):
    def test_depths(self):
        self.assertEqual(core.behtml_core_z_depth_px(0), 0)
        self.assertEqual(core.behtml_core_z_depth_px(4), 128)
        self.assertEqual(core.behtml_core_z_depth_px(3, True), 112)
        self.assertEqual(core.behtml_core_z_index(1, True), 48)

    def test_round_trip(self):
        for depth in (0, 16, 32, 48, 64, 112, 128):
            layer, half = core.behtml_core_z_from_depth_px(depth)
            self.assertEqual(core.behtml_core_z_depth_px(layer, half), depth)

    def test_off_grid_and_bad_values(self):
        for bad in (-1, 8, 17, True, 1.5):
            with self.assertRaises(core.BEHTMLError) as ctx:
                core.behtml_core_z_from_depth_px(bad)
            self.assertEqual(ctx.exception.code, E_BEHTML_Z_INVALID_DEPTH)
        for layer, half in ((-1, False), (True, False), (1.5, False), (2, 1), (32, False)):
            with self.assertRaises(core.BEHTMLError):
                core.behtml_core_z_validate(layer, half)

    def test_css_and_scrim(self):
        self.assertEqual(core.behtml_core_z_css(2), "z-index:64;")
        self.assertIn("translateZ(64px)", core.behtml_core_z_css(2, three_d=True))
        self.assertEqual(core.behtml_core_z_scrim_slot(4), (3, True))
        with self.assertRaises(core.BEHTMLError):
            core.behtml_core_z_scrim_slot(0)

    def test_default_layers(self):
        self.assertEqual(core.behtml_core_default_layer("button"), 2)
        self.assertEqual(core.behtml_core_default_layer("dialog"), 4)
        self.assertEqual(core.behtml_core_default_layer("mystery"), 1)


class Documents(unittest.TestCase):
    def test_default_layer_applied_and_core_accepts(self):
        doc = make_doc()
        add(doc, "bg", "page", 0, 0, 8, 20)
        add(doc, "card1", "card", 2, 1, 6, 6, parent_id_fk=None)
        add(doc, "btn", "button", 3, 2, 2, 1, parent_id_fk="card1", z_layer=2)
        findings = val.behtml_validator_validate_document(doc)
        self.assertEqual(findings, [])

    def test_layers_overlap_freely_same_layer_collides(self):
        doc = make_doc()
        add(doc, "card", "card", 0, 0, 4, 4)
        add(doc, "btn", "button", 1, 1, 2, 1, z_layer=2)  # overlaps card in X/Y, different layer
        with self.assertRaises(core.BEHTMLError) as ctx:
            add(doc, "card2", "card", 1, 1, 2, 1)  # same layer, same scope, overlaps
        self.assertEqual(ctx.exception.code, E_BEHTML_Z_LAYER_COLLISION)

    def test_validator_catches_collision_when_written_bypassing_helper(self):
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 4, 4)
        add(doc, "b", "card", 2, 2, 4, 4, check_collision=False)
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc)
        self.assertEqual(ctx.exception.code, E_BEHTML_Z_LAYER_COLLISION)

    def test_different_scope_does_not_collide(self):
        doc = make_doc()
        add(doc, "p1", "card", 0, 0, 4, 4)
        add(doc, "p2", "card", 0, 4, 4, 4)
        add(doc, "c1", "button", 0, 0, 1, 1, parent_id_fk="p1", z_layer=2)
        add(doc, "c2", "button", 0, 0, 1, 1, parent_id_fk="p2", z_layer=2)
        self.assertEqual(val.behtml_validator_validate_document(doc), [])

    def test_soft_rules(self):
        doc = make_doc()
        add(doc, "card", "card", 0, 0, 8, 6)
        add(doc, "btn", "button", 0, 0, 1, 1, z_layer=0)                      # semantic: control on ground
        add(doc, "tip", "tooltip", 1, 0, 1, 1, z_layer=5, parent_id_fk="card")  # skipped layers
        add(doc, "hdr", "header", 8, 0, 8, 1, bem_modifiers="fixed,scroll")      # chrome scrolls
        add(doc, "dlg", "dialog", 9, 1, 6, 6)                                    # no scrim
        add(doc, "ghost", "card", 20, 0, 1, 1, z_half=True, z_layer=1)           # half holds a card
        add(doc, "inner", "button", 30, 0, 1, 1, z_layer=1, parent_id_fk="card")  # not above parent
        found = codes(val.behtml_validator_validate_document(doc))
        for expected in (W_BEHTML_Z_SEMANTIC_MISMATCH, W_BEHTML_Z_SKIPPED_LAYER, W_BEHTML_Z_CHROME_SCROLLS,
                         W_BEHTML_Z_MISSING_SCRIM, W_BEHTML_Z_HALF_CONTENT_MISMATCH, W_BEHTML_Z_NESTING_NOT_ABOVE):
            self.assertIn(expected, found)

    def test_scrim_satisfies_modal(self):
        doc = make_doc()
        add(doc, "scrim", "scrim", 0, 0, 8, 20, z_layer=3, z_half=True)   # 112px
        add(doc, "dlg", "dialog", 4, 2, 4, 6)                              # 128px
        self.assertEqual(val.behtml_validator_validate_document(doc), [])

    def test_crowd_limit(self):
        doc = make_doc()
        policy = core.behtml_core_build_z_policy({"crowd_limit": 2})
        for i in range(3):
            add(doc, f"c{i}", "card", i, 0, 1, 1, policy=policy)
        findings = val.behtml_validator_validate_document(doc, policy=policy)
        self.assertIn(W_BEHTML_Z_LAYER_CROWDED, codes(findings))

    def test_structure_hard_faults(self):
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 1, 1)
        add(doc, "b", "button", 0, 3, 1, 1, parent_id_fk="nope")
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc)
        self.assertEqual(ctx.exception.code, E_BEHTML_PARENT_NOT_FOUND)
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document({"Format_Version": "104"})
        self.assertEqual(ctx.exception.code, E_BEHTML_SCHEMA_MISMATCH)

    def test_invalid_depth_in_file_is_hard_and_skips_other_z_rules(self):
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 1, 1)
        from lib_bejson_Core_bejson_core import bejson_core_get_field_map
        fm = bejson_core_get_field_map(doc)
        doc["Values"][0][fm["z_layer"]] = -3
        findings = val.behtml_validator_audit_document(doc, core_check=False)
        self.assertEqual([f.code for f in findings], [E_BEHTML_Z_INVALID_DEPTH])


class Policy(unittest.TestCase):
    def _bad_doc(self):
        doc = make_doc()
        add(doc, "btn", "button", 0, 0, 1, 1, z_layer=0)
        return doc

    def test_soft_can_become_hard_or_off(self):
        doc = self._bad_doc()
        hard = core.behtml_core_build_z_policy({"severity": {"semantic_mismatch": "hard"}})
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc, policy=hard)
        self.assertEqual(ctx.exception.code, W_BEHTML_Z_SEMANTIC_MISMATCH)
        off = core.behtml_core_build_z_policy({"severity": {"semantic_mismatch": "off"}})
        self.assertEqual(val.behtml_validator_validate_document(doc, policy=off), [])

    def test_hard_can_become_soft(self):
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 4, 4)
        add(doc, "b", "card", 2, 2, 4, 4, check_collision=False)
        soft = core.behtml_core_build_z_policy({"severity": {"layer_collision": "soft"}})
        findings = val.behtml_validator_validate_document(doc, policy=soft)
        self.assertIn(E_BEHTML_Z_LAYER_COLLISION, codes(findings))

    def test_type_rule_override_and_typos_rejected(self):
        doc = self._bad_doc()
        relaxed = core.behtml_core_build_z_policy({"type_rules": {"button": [2, 0, 5]}})
        self.assertEqual(val.behtml_validator_validate_document(doc, policy=relaxed), [])
        for bad in ({"severity": {"nonsense": "soft"}}, {"severity": {"skipped_layer": "maybe"}}, {"bogus": 1}):
            with self.assertRaises(ValueError):
                core.behtml_core_build_z_policy(bad)

    def test_report_format(self):
        text = val.behtml_validator_format_report(val.behtml_validator_validate_document(self._bad_doc()))
        self.assertIn("SOFT W_BEHTML_Z_SEMANTIC_MISMATCH", text)
        self.assertTrue(text.endswith("0 hard, 1 soft"))


class CrudAndRender(unittest.TestCase):
    def test_get_list_update_delete(self):
        doc = make_doc()
        add(doc, "card1", "card", 0, 0, 4, 4, content_ref="Card")
        add(doc, "btn1", "button", 1, 1, 2, 1, parent_id_fk="card1", z_layer=2, content_ref="Save")
        self.assertEqual(core.behtml_core_get_element(doc, "btn1")["content_ref"], "Save")
        self.assertEqual(len(core.behtml_core_list_elements(doc, parent_id_fk="card1", filter_parent=True)), 1)
        core.behtml_core_update_element(doc, "btn1", content_ref="Submit", x_span=3)
        self.assertEqual(core.behtml_core_get_element(doc, "btn1")["x_span"], 3)
        deleted = core.behtml_core_delete_element(doc, "card1", cascade=True)
        self.assertEqual(deleted, 2)
        self.assertEqual(len(doc["Values"]), 0)

    def test_content_kind_and_url_validation(self):
        from lib_bejson_BEHTML_bejson_errors import (
            E_BEHTML_INVALID_CONTENT_KIND,
            E_BEHTML_INVALID_URL,
            E_BEHTML_MISSING_FIELD_BINDING,
        )
        doc = make_doc()
        add(doc, "bad_kind", "card", 0, 0, 2, 1, content_kind="bogus")
        add(doc, "bad_url", "link", 1, 0, 2, 1, content_kind="url", content_ref="javascript:alert(1)")
        add(doc, "bad_bind", "label", 2, 0, 2, 1, content_kind="field_binding", content_ref="")
        found = codes(val.behtml_validator_audit_document(doc))
        self.assertIn(E_BEHTML_INVALID_CONTENT_KIND, found)
        self.assertIn(E_BEHTML_INVALID_URL, found)
        self.assertIn(E_BEHTML_MISSING_FIELD_BINDING, found)

    def test_render_document_html(self):
        import lib_bejson_BEHTML_render as render
        doc = make_doc()
        add(doc, "card1", "card", 0, 0, 4, 4, content_ref="Panel")
        add(doc, "btn1", "button", 1, 1, 2, 1, parent_id_fk="card1", z_layer=2, content_ref="Action")
        out = render.behtml_render_document_html(doc, title="Test Page")
        self.assertIn("<!DOCTYPE html>", out)
        self.assertIn('id="btn1"', out)
        self.assertIn("z-index:64;", out)


class Hardening(unittest.TestCase):
    """Fixes from the integration check (1.0.1)."""
    def _render(self, doc, **kw):
        import lib_bejson_BEHTML_render as render
        return render.behtml_render_document_html(doc, **kw)

    def test_text_kind_javascript_url_rejected_and_neutralised(self):
        doc = make_doc()
        add(doc, "l", "link", 0, 0, 2, 1, content_ref="javascript:alert(1)", z_layer=2)
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc)
        self.assertEqual(ctx.exception.code, E_BEHTML_INVALID_URL)
        # even if the validator is bypassed, render emits no dangerous href/src
        import lib_bejson_BEHTML_render as render
        for bad in ("javascript:alert(1)", " JaVa\tScRiPt:alert(1)", "data:text/html,x", "vbscript:x", "//evil.example/x", "file:///etc/passwd"):
            self.assertEqual(render.behtml_render_safe_url(bad), "#", bad)
        for ok in ("https://a.example/x?y=1&z=2", "/docs", "../up", "#frag", "mailto:a@b.c"):
            self.assertNotEqual(render.behtml_render_safe_url(ok), "#", ok)

    def test_rendered_page_has_no_dangerous_urls(self):
        doc = make_doc()
        add(doc, "i", "image", 0, 0, 2, 1, content_ref="javascript:alert(2)")
        with self.assertRaises(core.BEHTMLError):
            self._render(doc)

    def test_flat_render_keeps_layers_global(self):
        doc = make_doc()
        add(doc, "card", "card", 5, 0, 4, 4)
        add(doc, "tip", "tooltip", 0, 0, 1, 1, parent_id_fk="card", z_layer=5)
        add(doc, "hdr", "header", 0, 0, 8, 1)
        out = self._render(doc)
        main = out.split("<main", 1)[1]
        self.assertNotIn("</div></div>", main.replace("\n", ""))
        self.assertEqual(main.count("<div"), 2)  # card and tip are siblings, not nested
        self.assertIn('data-parent="card"', main)
        # child box is parent-relative: card left 0% width 50% -> tip width 12.5% of 50% = 6.25%
        self.assertIn("width:6.25%", main)
        self.assertIn("top:160px", main)  # card top 160 + tip y 0
        nested = self._render(doc, flatten=False).split("<main", 1)[1]
        self.assertIn("</div></div>", nested.replace("\n", ""))

    def test_parent_cycle_detected(self):
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 2, 2)
        add(doc, "b", "panel", 0, 4, 2, 2, z_layer=2, parent_id_fk="a")
        from lib_bejson_Core_bejson_core import bejson_core_get_field_map
        fm = bejson_core_get_field_map(doc)
        doc["Values"][0][fm["parent_id_fk"]] = "b"  # bypass helper: a -> b -> a
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc)
        self.assertEqual(ctx.exception.code, E_BEHTML_PARENT_CYCLE)

    def test_update_element_integrity(self):
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 2, 2)
        add(doc, "b", "card", 0, 4, 2, 2)
        add(doc, "kid", "button", 0, 0, 1, 1, z_layer=2, parent_id_fk="b")
        for kw, code in (({"parent_id_fk": "nope"}, E_BEHTML_PARENT_NOT_FOUND),
                         ({"parent_id_fk": "b"}, E_BEHTML_PARENT_CYCLE),
                         ({"element_id": "a"}, E_BEHTML_DUPLICATE_ELEMENT_ID)):
            with self.assertRaises(core.BEHTMLError) as ctx:
                core.behtml_core_update_element(doc, "b", **kw)
            self.assertEqual(ctx.exception.code, code, kw)
        with self.assertRaises(core.BEHTMLError) as ctx:  # kid -> b -> kid
            core.behtml_core_update_element(doc, "b", parent_id_fk="kid")
        self.assertEqual(ctx.exception.code, E_BEHTML_PARENT_CYCLE)
        core.behtml_core_update_element(doc, "b", element_id="b2")  # rename works, child follows
        self.assertEqual(core.behtml_core_get_element(doc, "kid")["parent_id_fk"], "b2")
        self.assertEqual(val.behtml_validator_validate_document(doc), [])


class RedTeam(unittest.TestCase):
    """Red-team audit 2026-12-12 (RT-01..RT-09), fixed in 1.1.0."""

    def _off(self, **extra):
        sev = {k: "off" for k in core.BEHTML_Z_RULES}
        sev.update(extra.pop("severity", {}))
        return core.behtml_core_build_z_policy({"severity": sev, **extra})

    def test_rt01_huge_y_span_rejected_fast_and_sweep_is_cheap(self):
        import time
        doc = make_doc()
        # authoring helper refuses it
        with self.assertRaises(core.BEHTMLError) as ctx:
            add(doc, "big", "card", 0, 0, 8, 10 ** 13)
        self.assertEqual(ctx.exception.code, E_BEHTML_INVALID_Y_SPAN)
        # a hostile document that bypasses the helper: hard finding, returns immediately
        add(doc, "ok", "card", 0, 0, 1, 1)
        from lib_bejson_Core_bejson_core import bejson_core_get_field_map
        fm = bejson_core_get_field_map(doc)
        doc["Values"][0][fm["y_span"]] = 10 ** 13
        t = time.time()
        findings = val.behtml_validator_audit_document(doc, core_check=False)
        self.assertLess(time.time() - t, 1.0)
        self.assertTrue(any(f.code == E_BEHTML_INVALID_Y_SPAN and f.severity == "hard" for f in findings))
        # even with the row limit off, the sweep never loops over cells
        t = time.time()
        val.behtml_validator_audit_document(doc, core_check=False, policy=self._off())
        self.assertLess(time.time() - t, 1.0)

    def test_rt02_rt03_deep_chain_is_linear_and_render_has_no_recursion_limit(self):
        import time
        doc = make_doc()
        add(doc, "e0", "card", 0, 0, 1, 1)
        for i in range(1, 3000):
            add(doc, f"e{i}", "panel", 0, 0, 1, 1, parent_id_fk=f"e{i - 1}", z_layer=min(i + 1, 31), check_collision=False)
        t = time.time()
        findings = val.behtml_validator_audit_document(doc, core_check=False)
        self.assertLess(time.time() - t, 3.0)
        self.assertTrue(any(f.code == E_BEHTML_LIMIT_EXCEEDED and f.severity == "hard" for f in findings))
        loose = self._off(max_nesting_depth=1024, max_elements=100000)
        loose.severity["limits"] = "off"
        import lib_bejson_BEHTML_render as render
        for flat in (True, False):
            out = render.behtml_render_document_html(doc, policy=loose, flatten=flat)
            self.assertIn('id="e2999"', out)

    def test_rt02_long_cycle_is_linear(self):
        import time
        from lib_bejson_Core_bejson_core import bejson_core_get_field_map
        doc = make_doc()
        n = 5000
        for i in range(n):
            add(doc, f"c{i}", "card", 0, 0, 1, 1, check_collision=False)
        fm = bejson_core_get_field_map(doc)
        for i, row in enumerate(doc["Values"]):
            row[fm["parent_id_fk"]] = f"c{(i + 1) % n}"
        t = time.time()
        findings = val.behtml_validator_audit_document(doc, core_check=False, policy=self._off(max_elements=100000))
        self.assertLess(time.time() - t, 3.0)
        self.assertEqual([f.code for f in findings].count(E_BEHTML_PARENT_CYCLE), 1)

    def test_rt04_hostile_field_types_never_crash(self):
        from lib_bejson_Core_bejson_core import bejson_core_get_field_map
        fields = ["element_id", "element_type", "y_start", "y_span", "x_start", "x_span", "z_layer", "z_half",
                  "bem_modifiers", "content_ref", "parent_id_fk", "is_active", "content_kind"]
        for fld in fields:
            for bad in (["x"], {"a": 1}, 1.5, True, -1, "", None, 10 ** 30, "x" * 10, 5):
                doc = make_doc()
                add(doc, "a", "header", 0, 0, 2, 1)
                add(doc, "b", "card", 3, 0, 2, 1, parent_id_fk="a")
                fm = bejson_core_get_field_map(doc)
                doc["Values"][1][fm[fld]] = bad
                try:
                    val.behtml_validator_audit_document(doc, core_check=False)
                except core.BEHTMLError:
                    pass  # a hard BEHTMLError is the contract; anything else fails the test
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 1, 1)
        from lib_bejson_Core_bejson_core import bejson_core_get_field_map as g
        doc["Values"][0][g(doc)["element_id"]] = ["x"]
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc, core_check=False)
        self.assertEqual(ctx.exception.code, E_BEHTML_SCHEMA_MISMATCH)
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 1, 1)
        doc["Values"][0].append("junk")  # short/long row
        with self.assertRaises(core.BEHTMLError):
            val.behtml_validator_validate_document(doc, core_check=False)

    def test_rt05_backslash_urls(self):
        import lib_bejson_BEHTML_render as render
        for bad in ("/\\evil.example", "\\\\evil.example", "//evil.example", "https://a.example\\@b.example", " / \\evil"):
            self.assertEqual(render.behtml_render_safe_url(bad), "#", bad)
            doc = make_doc()
            add(doc, "l", "link", 0, 0, 2, 1, z_layer=2, content_ref=bad)
            with self.assertRaises(core.BEHTMLError) as ctx:
                val.behtml_validator_validate_document(doc)
            self.assertEqual(ctx.exception.code, E_BEHTML_INVALID_URL, bad)
        for kind_bad in ("/\\evil.example", "//evil.example"):
            doc = make_doc()
            add(doc, "l", "link", 0, 0, 2, 1, z_layer=2, content_ref=kind_bad, content_kind="url")
            with self.assertRaises(core.BEHTMLError):
                val.behtml_validator_validate_document(doc)
        doc = make_doc()
        add(doc, "l", "link", 0, 0, 2, 1, z_layer=2, content_ref="/docs/a?b=1", content_kind="url")
        self.assertEqual(val.behtml_validator_validate_document(doc), [])

    def test_rt07_policy_validation(self):
        for bad in ({"half_types": "scrim"}, {"crowd_limit": -5}, {"crowd_limit": True}, {"max_layer": 10 ** 9},
                    {"type_rules": {"card": [9, 9]}}, {"type_rules": {"card": [1, 5, 2]}}, {"type_rules": {"card": "abc"}},
                    {"max_rows": 0}, {"max_nesting_depth": 5000}, {"severity": "soft"}, {"severity": {"limits": 1}}):
            with self.assertRaises(ValueError, msg=bad):
                core.behtml_core_build_z_policy(bad)

    def test_rt09_absolute_collision_and_containment(self):
        doc = make_doc()
        add(doc, "cardA", "card", 4, 0, 4, 4)
        add(doc, "btnIn", "button", 0, 0, 2, 1, parent_id_fk="cardA", z_layer=2)
        add(doc, "btnRoot", "button", 4, 0, 1, 1, z_layer=2)
        soft = val.behtml_validator_validate_document(doc)
        self.assertIn(E_BEHTML_Z_LAYER_COLLISION, codes(soft))
        self.assertEqual([f.rule for f in soft], ["absolute_collision"])
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc, policy=core.behtml_core_untrusted_policy())
        self.assertEqual(ctx.exception.code, E_BEHTML_Z_LAYER_COLLISION)
        doc = make_doc()
        add(doc, "p", "card", 0, 0, 2, 1)
        add(doc, "k", "button", 5, 0, 8, 4, parent_id_fk="p", z_layer=2)
        soft = val.behtml_validator_validate_document(doc)
        self.assertEqual([f.rule for f in soft], ["containment"])
        self.assertEqual(soft[0].code, E_BEHTML_INVALID_Y_SPAN)
        with self.assertRaises(core.BEHTMLError):
            val.behtml_validator_validate_document(doc, policy=core.behtml_core_untrusted_policy())
        # same scope, different depth, children inside their parent: clean
        doc = make_doc()
        add(doc, "p", "card", 0, 0, 4, 4)
        add(doc, "k", "button", 1, 1, 2, 1, parent_id_fk="p", z_layer=2)
        self.assertEqual(val.behtml_validator_validate_document(doc), [])

    def test_collision_reports_every_pair_and_caps(self):
        doc = make_doc()
        for name, y, x in (("a", 0, 0), ("b", 2, 2), ("c", 3, 3)):
            add(doc, name, "card", y, x, 4 if name != "c" else 3, 4 if name != "c" else 3, check_collision=False)
        pairs = [f for f in val.behtml_validator_audit_document(doc, core_check=False) if f.code == E_BEHTML_Z_LAYER_COLLISION]
        self.assertEqual(len(pairs), 3)
        doc = make_doc()
        for i in range(60):
            add(doc, f"o{i}", "card", 0, 0, 1, 1, check_collision=False)
        pol = core.behtml_core_build_z_policy({"crowd_limit": 1000})
        findings = [f for f in val.behtml_validator_audit_document(doc, core_check=False, policy=pol) if f.code == E_BEHTML_Z_LAYER_COLLISION]
        self.assertEqual(len(findings), core.BEHTML_COLLISION_REPORT_CAP + 1)
        self.assertIsNone(findings[-1].element_id)

    def test_element_limit(self):
        doc = make_doc()
        for i in range(5):
            add(doc, f"e{i}", "card", i, 0, 1, 1)
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc, policy=core.behtml_core_build_z_policy({"max_elements": 3}))
        self.assertEqual(ctx.exception.code, E_BEHTML_LIMIT_EXCEEDED)
        soft = core.behtml_core_build_z_policy({"max_elements": 3, "severity": {"limits": "soft"}})
        self.assertEqual([f.code for f in val.behtml_validator_validate_document(doc, policy=soft)], [E_BEHTML_LIMIT_EXCEEDED])

    def test_untrusted_preset_values(self):
        p = core.behtml_core_untrusted_policy({"max_elements": 10})
        self.assertEqual((p.max_elements, p.max_nesting_depth, p.max_rows), (10, 16, 1024))
        self.assertEqual(p.level("absolute_collision"), "hard")


class RedTeamRound2(unittest.TestCase):
    """Red-team round 2 (2026-12-18, BEHTML 1.1.1): numerics, whitespace, fields, budget, authoring."""

    def _tree(self, levels):
        doc = make_doc()
        cur = []
        for i in range(8):
            add(doc, f"L0_{i}", "card", 0, i, 1, 1000, z_layer=1)
            cur.append(f"L0_{i}")
        for lvl in range(1, levels):
            nxt = []
            for p in cur:
                for k in range(8):
                    eid = f"L{lvl}_{p}_{k}"
                    add(doc, eid, "button" if lvl == levels - 1 else "panel", 0, k, 1, 900 if lvl == levels - 1 else 1000,
                        parent_id_fk=p, z_layer=min(lvl + 1, 5), check_collision=False)
                    nxt.append(eid)
            cur = nxt
        return doc

    def _quiet(self, **extra):
        sev = {k: "off" for k in ("nesting_not_above", "skipped_layer", "semantic_mismatch", "layer_crowded")}
        sev.update(extra.pop("severity", {}))
        return core.behtml_core_build_z_policy({"severity": sev, **extra})

    def test_rt2_01_collision_work_budget_is_hard_and_fast(self):
        import time
        doc = self._tree(3)  # 512 x-disjoint, y-overlapping leaves in 64 scopes
        pol = self._quiet(max_collision_work=1000)
        t = time.time()
        findings = val.behtml_validator_audit_document(doc, core_check=False, policy=pol)
        self.assertLess(time.time() - t, 2.0)
        over = [f for f in findings if f.code == E_BEHTML_LIMIT_EXCEEDED and f.rule == "limits"]
        self.assertEqual(len(over), 1)
        self.assertEqual(over[0].severity, "hard")
        with self.assertRaises(core.BEHTMLError) as ctx:
            val.behtml_validator_validate_document(doc, core_check=False, policy=pol)
        self.assertEqual(ctx.exception.code, E_BEHTML_LIMIT_EXCEEDED)
        ok = val.behtml_validator_audit_document(doc, core_check=False, policy=self._quiet())
        self.assertEqual([f for f in ok if f.severity == "hard"], [])
        off = val.behtml_validator_audit_document(doc, core_check=False,
                                                  policy=self._quiet(max_collision_work=1000, severity={"limits": "off"}))
        self.assertEqual([f for f in off if f.code == E_BEHTML_LIMIT_EXCEEDED], [])

    def test_rt2_02_integral_floats_are_integers(self):
        import lib_bejson_BEHTML_render as render
        from lib_bejson_Core_bejson_core import bejson_core_get_field_map
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 2, 1)
        fm = bejson_core_get_field_map(doc)
        for fld, val_ in (("x_start", 1.0), ("y_span", 2.0), ("z_layer", 1.0), ("x_span", 3.0), ("y_start", 4.0)):
            doc["Values"][0][fm[fld]] = val_
        self.assertEqual(val.behtml_validator_audit_document(doc, core_check=False), [])
        # The Core 105 validator (immutable) separately requires integer-typed cells, so the full render path
        # (core_check on) still rejects a 2.0 document; the BEHTML layer itself treats 2 and 2.0 alike.
        with self.assertRaises(core.BEHTMLError) as ctx:
            render.behtml_render_document_html(doc, policy=self._quiet())
        self.assertEqual(ctx.exception.code, E_BEHTML_SCHEMA_MISMATCH)
        el = core.behtml_core_row_to_dict(doc, doc["Values"][0])
        self.assertTrue(all(type(el[n]) is int for n in core.BEHTML_INT_FIELDS))
        out = render.behtml_render_element_html(el)
        self.assertIn("z-index:32;", out)
        self.assertNotIn(".0px", out)
        for bad in (1.5, float("inf"), float("nan"), True, "2"):
            d2 = make_doc()
            add(d2, "a", "card", 0, 0, 2, 1)
            d2["Values"][0][fm["x_start"]] = bad
            self.assertTrue(any(f.severity == "hard" for f in val.behtml_validator_audit_document(d2, core_check=False)), bad)
        self.assertEqual(core.behtml_core_build_z_policy({"crowd_limit": 10.0}).crowd_limit, 10)
        with self.assertRaises(ValueError):
            core.behtml_core_build_z_policy({"crowd_limit": 10.5})

    def test_rt2_03_whitespace_is_identical_in_both_languages(self):
        for ref, expect_empty in (("\ufeff", False), ("\x1f", False), ("\x85", False), ("\u00a0", True), (" \t\n", True),
                                  ("\u3000", True), ("\u2028", True), ("x", False)):
            doc = make_doc()
            add(doc, "a", "label", 0, 0, 1, 1, content_kind="field_binding", content_ref=ref)
            got = any(f.code == E_BEHTML_MISSING_FIELD_BINDING for f in val.behtml_validator_audit_document(doc, core_check=False))
            self.assertEqual(got, expect_empty, repr(ref))

    def test_rt2_04_field_list_is_validated(self):
        import copy
        base = make_doc()
        add(base, "a", "card", 0, 0, 1, 1)
        dup = copy.deepcopy(base)
        dup["Fields"].append({"name": "element_id"})
        for row in dup["Values"]:
            row.append("shadow")
        for bad_fields in (dup["Fields"], [{"name": ""}], [{"x": 1}], ["element_id"], [], None):
            d = copy.deepcopy(base)
            d["Fields"] = bad_fields
            with self.assertRaises(core.BEHTMLError) as ctx:
                val.behtml_validator_audit_document(d, core_check=False)
            self.assertEqual(ctx.exception.code, E_BEHTML_SCHEMA_MISMATCH)
        ok = copy.deepcopy(base)
        ok["Fields"] += [{"name": "__proto__"}, {"name": "constructor"}]
        for row in ok["Values"]:
            row += [{"x": 1}, 2]
        self.assertEqual(val.behtml_validator_audit_document(ok, core_check=False), [])

    def test_rt2_05_authoring_paths_share_the_validator_checks(self):
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 1, 1)
        for kw, code in (({"y_span": 10 ** 13}, E_BEHTML_INVALID_Y_SPAN), ({"element_type": ["x"]}, E_BEHTML_SCHEMA_MISMATCH),
                         ({"is_active": "yes"}, E_BEHTML_SCHEMA_MISMATCH), ({"content_ref": 5}, E_BEHTML_SCHEMA_MISMATCH),
                         ({"x_start": 9}, 305), ({"z_layer": -1}, E_BEHTML_Z_INVALID_DEPTH)):
            with self.assertRaises(core.BEHTMLError) as ctx:
                core.behtml_core_update_element(doc, "a", **kw)
            self.assertEqual(ctx.exception.code, code, kw)
        with self.assertRaises(core.BEHTMLError):
            add(doc, "b", "card", 1, 0, 1, 1, content_ref=["x"])
        core.behtml_core_update_element(doc, "a", x_start=2.0, z_layer=1.0)
        stored = core.behtml_core_get_element(doc, "a")
        self.assertIsInstance(stored["x_start"], int)

    def test_rt2_06_wrong_shape_inputs_fail_clearly(self):
        import lib_bejson_BEHTML_render as render
        doc = make_doc()
        add(doc, "a", "card", 0, 0, 1, 1)
        self.assertIn("<title>None</title>", render.behtml_render_document_html(doc, title=None))
        for bad_policy in ({"severity": {}}, "strict", 5):
            with self.assertRaises(core.BEHTMLError) as ctx:
                val.behtml_validator_audit_document(doc, core_check=False, policy=bad_policy)
            self.assertEqual(ctx.exception.code, E_BEHTML_SCHEMA_MISMATCH)

    def test_rt2_07_work_budget_policy_validation(self):
        for bad in ({"max_collision_work": 999}, {"max_collision_work": True}, {"max_collision_work": 10 ** 10}, {"max_collision_work": "5"}):
            with self.assertRaises(ValueError):
                core.behtml_core_build_z_policy(bad)
        self.assertEqual(core.behtml_core_untrusted_policy().max_collision_work, 5_000_000)


if __name__ == "__main__":
    unittest.main()
