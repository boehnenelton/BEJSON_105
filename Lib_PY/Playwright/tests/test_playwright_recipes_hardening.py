"""Offline hardening tests covering all 6 Playwright recipe system gap fixes."""
from __future__ import annotations

import asyncio
import inspect
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

_LIB_DIR = Path(__file__).resolve().parent.parent
_BROWSER_DIR = _LIB_DIR.parent / "Browser"
_CORE_DIR = _LIB_DIR.parent / "Core"
for _p in (_LIB_DIR, _BROWSER_DIR, _CORE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_Browser_browser_core import (
    PlaywrightActionList,
    _execute_with_locator_fallback,
    _resolve_page_locator,
    parse_role_locator,
    validate_navigation_url_ssrf,
)
from lib_bejson_Browser_browser_errors import BrowserLibraryError
from lib_bejson_Browser_browser_validator import (
    ALLOWED_ACTION_VERBS,
    ALLOWED_LOCATOR_STRATEGIES,
    validate_browser_playbook,
)
from lib_bejson_Core_bejson_core import bejson_core_get_field_map
from lib_bejson_Playwright_playwright_recipes import (
    SELECTOR_PRIORITY_ORDER,
    build_recipe_from_recon,
    dry_run_playwright_recipe,
    extract_required_recipe_vars,
    resolve_element_selector_chain,
    run_playwright_recipe,
    run_playwright_recipe_async,
    validate_recipe_vars,
)
from lib_bejson_Playwright_recon_schemas import build_recon_blueprint_from_scan


class TestPlaywrightRecipesHardening(unittest.TestCase):
    def test_gap1_fallback_chain_preserved_from_recon(self) -> None:
        bp = build_recon_blueprint_from_scan(
            [
                {
                    "url": "https://example.com/login",
                    "final_url": "https://example.com/login",
                    "route_name": "/login",
                    "http_status": 200,
                    "page_title": "Login",
                    "elements": [
                        {
                            "element_key": "email",
                            "tag_name": "input",
                            "input_type": "email",
                            "accessible_name": "Email",
                            "locator_strategy": "css",
                            "locator_value": "#email",
                            "fallback_strategy": "testid",
                            "fallback_value": "email-field",
                            "is_visible": True,
                            "is_interactive": True,
                        }
                    ],
                }
            ],
            browser_engine="offline_html",
        )
        recipe = build_recipe_from_recon(bp, recipe_name="FallbackTest")
        res = validate_browser_playbook(recipe)
        self.assertTrue(res.valid, res.errors)

        fm = bejson_core_get_field_map(recipe)
        self.assertIn("fallback_locators", fm)
        self.assertIn("is_optional", fm)

        fill_rows = [r for r in recipe["Values"] if r[fm["action_verb"]] == "fill"]
        self.assertEqual(len(fill_rows), 1)
        self.assertEqual(fill_rows[0][fm["locator_strategy"]], "testid")
        self.assertEqual(fill_rows[0][fm["locator_value"]], "email-field")
        fb_list = json.loads(fill_rows[0][fm["fallback_locators"]])
        self.assertEqual([e["strategy"] for e in fb_list], ["label", "css"])

    def test_gap1_runtime_fallback_executes_next_candidate(self) -> None:
        attempts: list[str] = []

        async def _action(loc: str, timeout_ms: int) -> str:
            attempts.append(loc)
            if loc == "primary_loc":
                raise TimeoutError("primary missing")
            return f"ok:{loc}:{timeout_ms}"

        candidates = [
            ("testid", "missing-id", "primary_loc"),
            ("label", "Email", "secondary_loc"),
            ("css", "#email", "tertiary_loc"),
        ]
        out = asyncio.run(
            _execute_with_locator_fallback(candidates, 3000, 1, "click", _action)
        )
        self.assertEqual(attempts, ["primary_loc", "secondary_loc"])
        self.assertEqual(out, "ok:secondary_loc:1000")

    def test_gap2_priority_order_and_native_label_placeholder(self) -> None:
        self.assertEqual(
            SELECTOR_PRIORITY_ORDER,
            ("testid", "label", "role", "placeholder", "text", "css", "xpath"),
        )
        self.assertIn("label", ALLOWED_LOCATOR_STRATEGIES)
        self.assertIn("placeholder", ALLOWED_LOCATOR_STRATEGIES)

        chain = resolve_element_selector_chain(
            {
                "tag_name": "input",
                "accessible_name": "Username",
                "locator_strategy": "css",
                "locator_value": "#user",
                "fallback_strategy": "placeholder",
                "fallback_value": "Enter username",
            }
        )
        self.assertEqual(chain["strategy"], "label")
        self.assertEqual(
            [c["strategy"] for c in chain["fallback_chain"]],
            ["placeholder", "css"],
        )

        mock_page = MagicMock()
        _resolve_page_locator(mock_page, "label", "Username")
        mock_page.get_by_label.assert_called_once_with("Username")
        _resolve_page_locator(mock_page, "placeholder", "Enter username")
        mock_page.get_by_placeholder.assert_called_once_with("Enter username")

    def test_gap3_role_accessible_name_parsing(self) -> None:
        self.assertEqual(parse_role_locator("button:Submit"), ("button", "Submit"))
        self.assertEqual(parse_role_locator("link|Sign In"), ("link", "Sign In"))
        self.assertEqual(
            parse_role_locator('{"role":"textbox","name":"Email"}'),
            ("textbox", "Email"),
        )
        self.assertEqual(parse_role_locator("button"), ("button", None))

        mock_page = MagicMock()
        _resolve_page_locator(mock_page, "role", "button:Submit")
        mock_page.get_by_role.assert_called_with("button", name="Submit")

        mock_page.reset_mock()
        _resolve_page_locator(mock_page, "role", "navigation")
        mock_page.get_by_role.assert_called_with("navigation")

    def test_gap4_new_verbs_and_optional_step_validation(self) -> None:
        for verb in ("aria_snapshot", "assert_visible", "assert_text", "scroll", "save_storage_state"):
            self.assertIn(verb, ALLOWED_ACTION_VERBS)

        script = (
            PlaywrightActionList("HardeningVerbs")
            .goto("https://example.com")
            .click("button:Accept", strategy="role", is_optional=True)
            .scroll(delta_y=450)
            .assert_visible("h1", strategy="css")
            .assert_text("h1", "Example", strategy="css", save_var_key="heading")
            .aria_snapshot(save_var_key="a11y_tree")
            .save_storage_state("state.json")
        )
        doc = script.to_bejson_105a()
        res = validate_browser_playbook(doc)
        self.assertTrue(res.valid, res.errors)

        # Invalid fallback_locators JSON must fail validation
        fm = bejson_core_get_field_map(doc)
        doc["Values"][1][fm["fallback_locators"]] = "{not-json"
        bad_res = validate_browser_playbook(doc)
        self.assertFalse(bad_res.valid)

        # Default 12-field action list remains exactly 12 declared fields
        plain_doc = PlaywrightActionList("Plain12").goto("https://example.com").to_bejson_105a()
        self.assertEqual(len(plain_doc["Fields"]), 12)

    def test_gap5_vars_validation_and_dry_run(self) -> None:
        script = (
            PlaywrightActionList("DryRunTest")
            .goto("https://example.com")
            .fill("Email", "{{user_email}}", strategy="label")
            .extract_text("h1", save_var_key="page_title")
            .fill("Notes", "{{page_title}}", strategy="label")
            .eval_js("1 + 1")
        )
        doc = script.to_bejson_105a()

        # page_title is produced by an earlier step, so only user_email is required
        self.assertEqual(extract_required_recipe_vars(doc), ["user_email"])
        missing_check = validate_recipe_vars(doc, vars_override={})
        self.assertFalse(missing_check["valid"])
        self.assertEqual(missing_check["missing_vars"], ["user_email"])

        ok_check = validate_recipe_vars(doc, vars_override={"user_email": "test@example.com"})
        self.assertTrue(ok_check["valid"])

        dry = dry_run_playwright_recipe(
            doc,
            vars_override={"user_email": "test@example.com"},
            allow_private_ips=True,
            allow_eval_js=False,
        )
        self.assertFalse(dry["valid"])
        self.assertTrue(any("eval_js" in e for e in dry["errors"]))

        dry_ok = dry_run_playwright_recipe(
            doc,
            vars_override={"user_email": "test@example.com"},
            allow_private_ips=True,
            allow_eval_js=True,
        )
        self.assertTrue(dry_ok["valid"], dry_ok["errors"])
        self.assertEqual(len(dry_ok["steps"]), 5)

    def test_gap6_ssrf_guard_and_safe_recipe_defaults(self) -> None:
        for blocked in (
            "http://127.0.0.1:8080/admin",
            "http://10.0.0.5/",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost/secret",
            "file:///etc/passwd",
            "javascript:alert(1)",
        ):
            with self.assertRaises(BrowserLibraryError, msg=f"Should block {blocked}"):
                validate_navigation_url_ssrf(blocked, allow_private_ips=False)

        # Allowed when allow_private_ips=True
        validate_navigation_url_ssrf("http://127.0.0.1:5050/login", allow_private_ips=True)
        validate_navigation_url_ssrf("file:///tmp/fixture.html", allow_private_ips=True)

        # Safe defaults on recipe runners
        sync_sig = inspect.signature(run_playwright_recipe)
        async_sig = inspect.signature(run_playwright_recipe_async)
        for sig in (sync_sig, async_sig):
            self.assertIs(sig.parameters["auto_attach_monitor"].default, False)
            self.assertIs(sig.parameters["allow_private_ips"].default, False)
            self.assertIs(sig.parameters["allow_eval_js"].default, False)



    def test_redteam_ssrf_bypasses_blocked(self) -> None:
        bypasses = (
            "http://[::ffff:127.0.0.1]/",
            "http://[::ffff:169.254.169.254]/latest/meta-data/",
            "http://100.64.0.1/",
            "http://198.18.0.1/",
            "http://0.0.0.0/",
            "http://localhost./",
            "http://sub.localhost/",
            "http://example.com@127.0.0.1/",
            "https://example.com\x00.evil/",
            "https://example.com\r\nInjected: 1",
        )
        for url in bypasses:
            with self.assertRaises(BrowserLibraryError, msg=f"SSRF bypass NOT blocked: {url!r}"):
                validate_navigation_url_ssrf(url, allow_private_ips=False)

    def test_redteam_validator_rejects_bad_scroll_assert_storage_and_nulls(self) -> None:
        # Invalid scroll offset
        bad_scroll = PlaywrightActionList("BadScroll").add_action("scroll", input_payload="abc").to_bejson_105a()
        self.assertFalse(validate_browser_playbook(bad_scroll).valid)

        # Too many scroll coords
        bad_scroll2 = PlaywrightActionList("BadScroll2").add_action("scroll", input_payload="1,2,3").to_bejson_105a()
        self.assertFalse(validate_browser_playbook(bad_scroll2).valid)

        # Missing save_storage_state path
        bad_state = PlaywrightActionList("BadState").add_action("save_storage_state").to_bejson_105a()
        self.assertFalse(validate_browser_playbook(bad_state).valid)

        # Empty assert_text expected string
        bad_assert = PlaywrightActionList("BadAssert").assert_text("h1", "").to_bejson_105a()
        self.assertFalse(validate_browser_playbook(bad_assert).valid)

        # Null byte in artifact_path
        bad_null = PlaywrightActionList("BadNull").screenshot("out\x00.png").to_bejson_105a()
        self.assertFalse(validate_browser_playbook(bad_null).valid)

    def test_redteam_fallback_does_not_swallow_schema_error_or_inflate_timeout(self) -> None:
        from lib_bejson_Browser_browser_errors import ERR_BROWSER_SCHEMA_INVALID

        seen_timeouts: list[int] = []

        async def _schema_fail(loc: str, t_ms: int) -> None:
            seen_timeouts.append(t_ms)
            raise BrowserLibraryError(ERR_BROWSER_SCHEMA_INVALID, "policy blocked")

        with self.assertRaises(BrowserLibraryError) as ctx:
            asyncio.run(
                _execute_with_locator_fallback(
                    [("css", "#a", "a"), ("css", "#b", "b"), ("css", "#c", "c")],
                    900,
                    1,
                    "click",
                    _schema_fail,
                )
            )
        self.assertEqual(ctx.exception.code, ERR_BROWSER_SCHEMA_INVALID)
        self.assertEqual(len(seen_timeouts), 1)
        self.assertLessEqual(seen_timeouts[0], 300)

    def test_redteam_spaced_vars_and_none_override(self) -> None:
        doc = PlaywrightActionList("SpacedVar").fill("Email", "{{ user_email }}", strategy="label").to_bejson_105a()
        self.assertEqual(extract_required_recipe_vars(doc), ["user_email"])
        res_none = validate_recipe_vars(doc, vars_override={"user_email": None})
        self.assertFalse(res_none["valid"])
        self.assertEqual(res_none["missing_vars"], ["user_email"])

    def test_redteam_action_list_forwards_safety_kwargs(self) -> None:
        for meth_name in ("run", "run_async"):
            sig = inspect.signature(getattr(PlaywrightActionList, meth_name))
            for kw in ("auto_attach_monitor", "allow_private_ips", "allow_eval_js"):
                self.assertIn(kw, sig.parameters, f"{meth_name} missing {kw}")



    def test_deep_audit_playwright_validator_parity(self) -> None:
        from lib_bejson_Playwright_playwright_validator import validate_playwright_action_list

        # Invalid scroll offset must now be rejected by Playwright validator too (not just Browser)
        bad_scroll = PlaywrightActionList("BadScrollPW").add_action("scroll", input_payload="oops").to_bejson_105a()
        self.assertFalse(validate_playwright_action_list(bad_scroll).valid)

        # Invalid fallback_locators JSON must be rejected by Playwright validator
        doc = PlaywrightActionList("BadFbPW").click("a", fallback_locators=[{"strategy": "css", "value": "b"}]).to_bejson_105a()
        fm = bejson_core_get_field_map(doc)
        doc["Values"][0][fm["fallback_locators"]] = "not-json"
        self.assertFalse(validate_playwright_action_list(doc).valid)

        # Empty assert_text and missing save_storage_state path rejected by Playwright validator
        self.assertFalse(
            validate_playwright_action_list(
                PlaywrightActionList("BadAssertPW").assert_text("h1", "").to_bejson_105a()
            ).valid
        )
        self.assertFalse(
            validate_playwright_action_list(
                PlaywrightActionList("BadStatePW").add_action("save_storage_state").to_bejson_105a()
            ).valid
        )

    def test_deep_audit_package_exports_present(self) -> None:
        import importlib

        lib_py = str(_LIB_DIR.parent)
        if lib_py not in sys.path:
            sys.path.insert(0, lib_py)
        browser_pkg = importlib.import_module("Browser")
        pw_pkg = importlib.import_module("Playwright")
        for sym in ("BROWSER_ACTION_OPTIONAL_FIELDS", "validate_playbook_rows", "parse_role_locator", "validate_navigation_url_ssrf"):
            self.assertTrue(hasattr(browser_pkg, sym), f"Browser missing export {sym}")
        for sym in ("dry_run_playwright_recipe", "extract_required_recipe_vars", "validate_recipe_vars"):
            self.assertTrue(hasattr(pw_pkg, sym), f"Playwright missing export {sym}")


if __name__ == "__main__":
    unittest.main()
