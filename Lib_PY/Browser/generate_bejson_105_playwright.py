#!/usr/bin/env python3
"""
Script:        generate_bejson_105_playwright.py
Family:        Browser / Playwright
Description:   Generates an automated Playwright action playbook line-by-line,
               row-by-row, record-by-record using BEJSON Format 105a schemas,
               validates against the Two-Tier Barrier Validator, and executes
               with Playwright Live Monitor auto-attachment.
Version:       1.1.0
Release_Version: 320
Date:          2026-12-28
Author:        Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID: e1f2a3b4-5c6d-4789-a012-202612280219
Domains:       [global, libraries_105, python]
License:       PolyForm-Noncommercial-1.0.0
Runtime:       Python >= 3.10
"""

from __future__ import annotations

VERSION = "1.1.0"

import argparse
import logging
import sys
from pathlib import Path

# Self-locating relative import
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

# Sibling Core library resolution
CORE_DIR = SCRIPT_DIR.parent / "Core"
if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))

from lib_bejson_Core_bejson_core import bejson_core_get_field_map
from lib_bejson_Browser_browser_core import PlaywrightActionList
from lib_bejson_Browser_browser_validator import validate_playwright_barrier

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("generate_bejson_105_playwright")


def build_exemplar_playwright_action_script(
    target_url: str = "",
    screenshot_path: str = "",
    output_dir: Path | None = None,
) -> tuple[PlaywrightActionList, Path]:
    """
    Builds an automated Playwright action script line-by-line, row-by-row,
    record-by-record adhering strictly to BEJSON Format 105a schema standards.
    """
    if output_dir is None:
        output_dir = SCRIPT_DIR / "exports"
    output_dir.mkdir(parents=True, exist_ok=True)

    # If no URL specified, create a self-contained local test fixture
    if not target_url:
        fixture_file = output_dir / "playwright_showcase_stage.html"
        fixture_html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>BEJSON 105 Playwright Automation Stage</title>
  <style>
    body { background-color: #0C0C10; color: #FFFFFF; font-family: system-ui, sans-serif; padding: 32px; }
    .card { background: #181820; border: 1px solid #2A2A38; border-radius: 8px; padding: 24px; max-width: 600px; margin: 0 auto; }
    h1 { color: #FFFFFF; font-size: 24px; border-bottom: 2px solid #DE2626; padding-bottom: 8px; }
    input[type="text"] { width: 100%; padding: 10px; box-sizing: border-box; background: #0C0C10; border: 1px solid #2A2A38; color: #FFFFFF; border-radius: 4px; margin-top: 12px; }
    button { background: #DE2626; color: #FFFFFF; border: none; padding: 10px 20px; font-weight: bold; border-radius: 4px; cursor: pointer; margin-top: 16px; }
    button:hover { background: #B91C1C; }
    #status-display { margin-top: 20px; padding: 12px; background: #22222E; border-left: 3px solid #DE2626; font-family: monospace; }
  </style>
</head>
<body>
  <div class="card">
    <h1>BEJSON 105 Playwright Stage</h1>
    <p>Automated row-by-row action script execution test fixture.</p>
    <label for="action-input">Action Input Field:</label>
    <input type="text" id="action-input" placeholder="Type automated command here..." />
    <button id="execute-btn" onclick="document.getElementById('status-display').innerText = 'Processed: ' + document.getElementById('action-input').value;">Submit Action</button>
    <div id="status-display">Status: Standing by for automated actions...</div>
    <div id="metric-counter" data-count="105">Verified Format 105a Integration</div>
  </div>
</body>
</html>"""
        fixture_file.write_text(fixture_html, encoding="utf-8")
        target_url = fixture_file.as_uri()

    if not screenshot_path:
        screenshot_path = str(output_dir / "playwright_showcase_snap.png")

    # -------------------------------------------------------------------------
    # Fluent line-by-line, row-by-row automated action composition
    # -------------------------------------------------------------------------
    script = (
        PlaywrightActionList(
            name="BEJSON_105_Automated_Playwright_Flow",
            headless=True,
            viewport_width=1280,
            viewport_height=720,
            default_timeout_ms=30000,
            auto_attach_monitor=True,
        )
        # Line 1: Navigate to target URL
        .goto(target_url, timeout_ms=15000, wait_after_ms=500)
        # Line 2: Wait for main stage container
        .wait_for(".card", strategy="css", timeout_ms=10000)
        # Line 3: Fill the input box with test command
        .fill("#action-input", "BEJSON 105a Action Verified", strategy="css", wait_after_ms=300)
        # Line 4: Click the submit button
        .click("#execute-btn", strategy="css", wait_after_ms=500)
        # Line 5: Extract processed status text into session variable
        .extract_text("#status-display", strategy="css", save_var_key="processed_result")
        # Line 6: Extract data-count attribute into session variable
        .extract_attr("#metric-counter", "data-count", strategy="css", save_var_key="format_era")
        # Line 7: Evaluate custom JS to assert document state
        .eval_js("document.title + ' | ' + window.location.protocol", save_var_key="page_summary")
        # Line 8: Capture high-resolution verification screenshot
        .screenshot(screenshot_path, timeout_ms=10000)
    )

    playbook_file = output_dir / "playwright_automated_actions.105a.bejson"
    return script, playbook_file


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate and execute BEJSON 105a Playwright action scripts."
    )
    parser.add_argument(
        "--url",
        type=str,
        default="",
        help="Optional target URL (defaults to built-in local stage fixture)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="",
        help="Target output directory for artifacts and playbooks",
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Execute the generated playbook live via Playwright driver",
    )
    parser.add_argument(
        "--screenshot",
        type=str,
        default="",
        help="Custom destination path for verification screenshot",
    )
    args = parser.parse_args()

    out_dir = Path(args.output_dir).resolve() if args.output_dir else SCRIPT_DIR / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)

    divider = "=" * 49
    logger.info(divider)
    logger.info("BEJSON 105 PLAYWRIGHT SCRIPT GENERATOR")
    logger.info(divider)

    # 1. Build action list line-by-line
    script, playbook_path = build_exemplar_playwright_action_script(
        target_url=args.url,
        screenshot_path=args.screenshot,
        output_dir=out_dir,
    )
    logger.info("Action Count: %d steps declared line-by-line", len(script.actions))

    # 2. Save document atomically
    saved_path = script.save(playbook_path, validate_first=False)
    logger.info("Saved Playbook: %s", saved_path)

    # 3. Two-Tier Barrier Validation Gate
    validation_res = validate_playwright_barrier(str(saved_path), is_file=True)
    if validation_res.valid:
        logger.info("Two-Tier Barrier Gate PASSED (BEJSON 105a compliant)")
    else:
        logger.error("Validation FAILED: %s", validation_res.errors)
        sys.exit(30)

    # 4. Optional Live Execution
    if args.run:
        logger.info("-" * 49)
        logger.info("Executing automated action list live...")
        logger.info("Playwright Live Feed Monitor: AUTO-ATTACHED")
        logger.info("-" * 49)
        try:
            executed_doc = script.run(playbook_path=saved_path)
            field_map = bejson_core_get_field_map(executed_doc)
            is_completed_col = field_map["is_completed"]
            completed_steps = sum(
                1 for row in executed_doc.get("Values", []) if row[is_completed_col] is True
            )
            logger.info("Execution Finished: %d/%d steps completed.", completed_steps, len(script.actions))
        except Exception as run_err:
            logger.error("Execution encountered error: %s", run_err)
            sys.exit(1)

    logger.info(divider)
    logger.info("Done.")


if __name__ == "__main__":
    main()
