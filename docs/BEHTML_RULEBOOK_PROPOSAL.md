# BEHTML Rulebook: PROPOSAL v0.3.1

| | |
|---|---|
| **Status** | **PROPOSED. Not enacted.** |
| **Date** | 2026-12-19 |
| **Drafted for** | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton |
| **Applies to** | BEHTML family (Lib_PY/BEHTML 1.1.1, Lib_JS/BEHTML 1.1.1), Format 105, Release 320 |
| **Working rules until enacted** | Section 12 ("Rules as currently shipped"): the behaviour of BEHTML 1.1.1 is the rulebook as far as the drafter knows. v0.2.0 folded in the first red-team fixes (RT-01..RT-09) and implemented P-1 and P-2; v0.3.0 folds in round 2 (RT2-01..RT2-06) and resolves P-10. |

## 0. How to read this

- **MUST / SHOULD / MAY** carry their usual meaning.
- Every rule has an ID (`BHR-<area><n>`), a **default severity** (`HARD` = reject, `SOFT` = warn, `OFF`), and a status:
  - **IMPL**: implemented and tested (since 1.0.1, or 1.1.0 where marked).
  - **PROP**: proposed; not implemented. Needs an owner decision.
- Any rule's severity may be overridden per project (BHR-P1). Default severities are what ships if nothing is overridden.
- "Scope" means the container an element lives in (`parent_id_fk`; `null` = the page root).

## 1. Foundations

| ID | Rule | Default | Status |
|---|---|---|---|
| BHR-F1 | The page is a quantized grid: **8 X lanes** (12.5% each), **Ry = 32px** rows, **Rz = 32px** layers. | HARD | IMPL |
| BHR-F2 | All coordinates (`x_start`, `x_span`, `y_start`, `y_span`, `z_layer`) are integers. No fractions, no negatives. | HARD | IMPL |
| BHR-F3 | An element's position is its address (x_start, y_start, z). Nothing reflows: a viewport change never moves an element. | HARD | IMPL |
| BHR-F4 | A child's X lanes and Y rows are **relative to its parent's box**; its **Z layer is absolute** (global depth). | HARD | IMPL |
| BHR-F5 | Space exists whether or not it is defined. Undefined space is **transparent, non-interactive and pass-through**. | HARD | IMPL |
| BHR-F6 | BEHTML is **intentionally non-responsive**. Fitting a different viewport means a different plot (see BHR-R6), never fluid reflow. | HARD | IMPL |

## 2. X axis

| ID | Rule | Default | Code | Status |
|---|---|---|---|---|
| BHR-X1 | `x_start` is 0 to 7. | HARD | E305 | IMPL |
| BHR-X2 | `x_span` is a positive integer and `x_start + x_span <= 8`. | HARD | E306 | IMPL |

## 3. Y axis

| ID | Rule | Default | Code | Status |
|---|---|---|---|---|
| BHR-Y1 | `y_start` is a non-negative integer. | HARD | E304 | IMPL |
| BHR-Y2 | `y_span` is a positive integer; rendered height is exactly `y_span x 32px`. | HARD | E307 | IMPL |
| BHR-Y3 | A control shorter than its row is padded symmetrically to fill the footprint; it never exceeds it. | HARD | E308 | IMPL (helper) |

## 4. Z axis: depth, layers, half-layers

### 4.1 Depth model
- **Depth (px)** = `z_layer x 32`, plus **16** when `z_half` is true.
- CSS `z-index` **equals the depth in px**. Optional true 3D uses `translateZ(depth px)` (BHR-E3).
- `z_layer` is an integer 0 to `max_layer` (default **31**, 992px); `z_half` is a boolean.

| ID | Rule | Default | Code | Status |
|---|---|---|---|---|
| BHR-Z1 | `z_layer` is an integer in 0..max_layer and `z_half` is a boolean. | HARD | E319 (`invalid_depth`) | IMPL |
| BHR-Z2 | Two elements in the **same scope**, at the **same depth**, MUST NOT overlap in X/Y. Different depths may overlap freely. **Every** overlapping pair is reported (1.1.0; before, a pair could be hidden behind a third element), capped at 1000 pairs per audit followed by one truncation finding. Detection is a sort-and-sweep, never a per-cell map. | HARD | E320 (`layer_collision`) | IMPL (1.1.0) |

### 4.2 Standard layers

| Layer | px | Name | Holds |
|---|---|---|---|
| Z0 | 0 | ground | Page background, canvas |
| Z1 | 32 | surface | Cards, sections, panels, tables, media |
| Z2 | 64 | control | Buttons, inputs, tabs, toggles, links |
| Z3 | 96 | chrome | Docked header, sidebar, toolbar, footer |
| Z4 | 128 | overlay | Dialogs, drawers, dropdowns, popovers |
| Z5 | 160 | transient | Toasts, tooltips, context menus |
| Z6 | 192 | system | Reserved (system alerts, debug) |

### 4.3 Half-layers (attachment layers, depth n x 32 + 16)
- Allowed content: `scrim`, `shadow`, `focus_ring`, `resize_handle`, `reveal_control`, `ide_control`, `drag_handle`.
- A half-layer belongs to the full layer **below** it and travels with it.
- A modal at depth D has its scrim at **D - 16** (BHR-Z6).

### 4.4 Placement and nesting

| ID | Rule | Default | Code | Status |
|---|---|---|---|---|
| BHR-Z3 | Each element type has an allowed layer range (table in `BEHTML_Z_TYPE_RULES`). Outside it is a mismatch. Containers and controls may rise inside overlays (cards 1-5, controls 2-5). | SOFT | W322 (`semantic_mismatch`) | IMPL |
| BHR-Z4 | A child sits **above** its container's depth. | SOFT | W321 (`nesting_not_above`) | IMPL |
| BHR-Z5 | A child SHOULD NOT skip layers: no more than one full layer (32px) above its container. | SOFT | W323 (`skipped_layer`) | IMPL |
| BHR-Z6 | A modal (`dialog`, `modal`, `drawer`) at z >= 1 has a `scrim` at depth - 16 in the **same scope**. | SOFT | W324 (`missing_scrim`) | IMPL |
| BHR-Z7 | A half-layer holds attachments only; an attachment type on a full layer is also a mismatch. | SOFT | W326 / W322 | IMPL |
| BHR-Z8 | No more than **64** elements per scope and depth. | SOFT | W325 (`layer_crowded`) | IMPL |
| BHR-Z9 | Docked chrome (`header`, `sidebar`, `toolbar`, `footer`, `hamburger_menu`) does not scroll with content. Detected today through the `scroll` BEM modifier. | SOFT | W327 (`chrome_scrolls`) | IMPL (weak) |
| BHR-Z10 | Chrome is always Z3 (range 3-3). | SOFT | W322 | IMPL |
| BHR-Z11 | **Absolute collision.** Two elements at the same depth in **different scopes** MUST NOT occupy overlapping absolute boxes (exact rational geometry: a child's lanes are fractions of its parent's box). | SOFT (HARD in the untrusted preset) | E320 (`absolute_collision`) | IMPL (1.1.0) |
| BHR-Z12 | **Containment.** A child's rows (`y_start + y_span`) MUST fit inside its parent's `y_span`. (Lanes always fit: they are fractions of the parent.) | SOFT (HARD in the untrusted preset) | E307 (`containment`) | IMPL (1.1.0) |

## 5. Document model (Format 105)

| ID | Rule | Default | Code | Status |
|---|---|---|---|---|
| BHR-D1 | The document is Format 105 (or 105a) with `Records_Type = ["BEHTMLElement"]` and passes the Core 105 validator. | HARD | E301 | IMPL (PY); JS checks the container only |
| BHR-D2 | Every element has a non-empty, document-unique **string** `element_id`. A non-string id is a hard type error and the element is skipped. | HARD | E302 / E303 / E301 | IMPL (types 1.1.0) |
| BHR-D3 | `parent_id_fk` is `null` or an existing `element_id`. | HARD | E310 | IMPL |
| BHR-D4 | The parent chain has **no cycles**. | HARD | E328 | IMPL (1.0.1) |
| BHR-D5 | `element_type` is a known type; unknown types warn (error in strict mode). | SOFT | E309 | IMPL |
| BHR-D6 | `content_kind` is one of `text`, `url`, `field_binding`, `asset`. | HARD | E314 | IMPL |
| BHR-D7 | `content_kind="url"` requires `http://`, `https://` or a `/` path. | HARD | E315 | IMPL |
| BHR-D8 | `field_binding` requires a non-empty `content_ref`. | HARD | E316 | IMPL |
| BHR-D9 | **URL safety.** `link`, `image`, `media` MUST NOT carry `javascript:`, `vbscript:`, `data:` or `file:`, a leading `//`, or **any backslash** in `content_ref` at ANY content kind (whitespace and control characters inside the scheme are ignored; browsers read `\` as `/`). With `content_kind="url"` only `http(s)://` or a single-slash path is accepted. | HARD | E315 | IMPL (backslash and `//` since 1.1.0) |
| BHR-D11 | **Field types.** `element_type`, `content_kind`, `parent_id_fk`, `content_ref`, `bem_modifiers` are strings (or null where allowed); `is_active` is a boolean; every row has exactly one cell per field. Violations are hard findings, never crashes. Any unexpected internal failure on a hostile document surfaces as a hard `BEHTMLError`. | HARD | E301 | IMPL (1.1.0) |
| BHR-D12 | **Limits.** `max_elements` (default 20,000), `max_rows` (`y_start + y_span`, default 4,096), `max_nesting_depth` (default 64), `max_collision_work` (default 20,000,000 candidate comparisons shared by both collision rules; exceeding it stops the analysis with a hard finding because a document that cannot be verified is not accepted). All configurable; `limits` off also disables the budget. | HARD | E329 (elements, depth, collision work) / E307 (rows) | IMPL (1.1.0; collision work 1.1.1) |
| BHR-D13 | **Field list.** `Fields` is a non-empty list of unique, non-empty string names. A duplicate column is rejected (it could hide a second value from another reader). Names such as `__proto__` and `constructor` are ordinary data in every language. | HARD | E301 | IMPL (1.1.1) |
| BHR-D14 | **Numbers.** JSON has one number type: `2` and `2.0` are the same value for coordinates, layers and policy integers, and integral floats are normalised to integers so no `64.0` reaches CSS. Non-integral, non-finite, boolean and string values stay invalid. | HARD | E304-E307 / E319 | IMPL (1.1.1) |
| BHR-D15 | **Whitespace.** `field_binding` emptiness and modifier tokens use one explicit set: Unicode Zs, tab, newline, VT, FF, CR, U+2028 and U+2029 (not `\x1c`-`\x1f`, `\x85` or U+FEFF), so every language agrees. | HARD | E316 | IMPL (1.1.1) |
| BHR-D10 | Renaming an element updates every child's `parent_id_fk`; a new parent MUST exist and MUST NOT create a cycle. | HARD | E310 / E328 / E303 | IMPL (1.0.1) |

## 6. Rendering

| ID | Rule | Default | Status |
|---|---|---|---|
| BHR-R1 | **Flat stacking.** Every element is a direct child of the stage at absolute coordinates, so `z-index` is global. A nested element MUST NOT be trapped inside its parent's stacking context. | HARD | IMPL (1.0.1) |
| BHR-R2 | Each element carries `data-depth` (px) and, if it has a parent, `data-parent`. | HARD | IMPL |
| BHR-R3 | Output is ordered by depth; ties keep tree order (siblings sorted by row, then lane), so equal documents render identically. | HARD | IMPL |
| BHR-R4 | **URL allow-list.** `href`/`src` accept only `http`, `https`, `mailto` or a relative path/fragment; anything else, protocol-relative `//host` and any value containing a backslash becomes `#`. The renderer enforces this even if validation was bypassed. | HARD | IMPL (backslash since 1.1.0) |
| BHR-R7 | Traversal is iterative: no recursion limit applies and any render failure is `E318`, never a raw traceback. | HARD | IMPL (1.1.0) |
| BHR-R5 | All text and attributes are HTML-escaped. | HARD | IMPL |
| BHR-R6 | Different viewports are served by **separate documents (viewport profiles)**, each its own plot of the 8-lane grid. The renderer never reflows one document. | SOFT | PROP |

## 7. Palette and naming

| ID | Rule | Default | Status |
|---|---|---|---|
| BHR-V1 | Palette: background `#FFFFFF` or `#000000`, text `#000000` or `#FFFFFF`, active/hover accent `#DE2626`. | SOFT | IMPL (helper) |
| BHR-V2 | **First Law:** black text on `#DE2626` is prohibited. | HARD | IMPL (helper, E312) |
| BHR-V3 | CSS classes are BEM with the `behtml-` prefix (`behtml-block__element--modifier`); tokens are lowercase letters, digits and hyphens. | HARD | IMPL (helper, E311) |

## 8. Policy and overrides

| ID | Rule | Status |
|---|---|---|
| BHR-P1 | Every rule in sections 2-6 has a severity of `hard`, `soft` or `off`, overridable per project. Type ranges, half-layer types, `crowd_limit`, `max_layer`, `max_rows`, `max_nesting_depth` and `max_elements` are overridable too. | IMPL |
| BHR-P5 | A policy must be built by the library (`behtml_core_build_z_policy` / `behtml_core_untrusted_policy`); a hand-made object is refused. Policy **values** are validated, not just keys: integers within range (booleans rejected), `half_types` a list of strings (a bare string is rejected), `type_rules` triples `[default, min, max]` with `min <= max`. In JS, rule ids and element types are looked up on null-prototype tables so names such as `constructor` and `__proto__` are ordinary data. | IMPL (1.1.0) |
| BHR-P6 | **Untrusted preset** (`behtml_core_untrusted_policy`): `absolute_collision`, `containment`, `nesting_not_above` and `limits` hard; 5,000 elements, nesting 16, 1,024 rows. Use it for documents from untrusted authors. | IMPL (1.1.0) |
| BHR-P2 | An unknown rule id, severity or policy key is an **error** (never a silent no-op). | IMPL |
| BHR-P3 | When a rule's severity is `off`, no finding is produced and dependent checks are skipped, not guessed. | IMPL |
| BHR-P4 | The override file is supplied by the caller (never a hardcoded path) and SHOULD be kept in version control beside the document it governs. | PROP |

## 9. Error code registry (BEHTML owns 300-329; BEHTML_IDE owns 330-359)

`300` NOT_BEJSON · `301` SCHEMA_MISMATCH (also: field types, malformed rows) · `302` MISSING_ELEMENT_ID · `303` DUPLICATE_ELEMENT_ID · `304` INVALID_Y_INDEX · `305` INVALID_X_ADDRESS · `306` X_SPAN_OVERFLOW · `307` INVALID_Y_SPAN (also: row limit, containment) · `308` MATRIX_SHATTERED · `309` INVALID_ELEMENT_TYPE · `310` PARENT_NOT_FOUND · `311` INVALID_BEM_MODIFIER · `312` PALETTE_VIOLATION · `313` ELEMENT_NOT_FOUND · `314` INVALID_CONTENT_KIND · `315` INVALID_URL · `316` MISSING_FIELD_BINDING · `317` OVERLAP_DETECTED (legacy 104 overlap code; Z collision uses 320) · `318` RENDER_FAILED · `319` Z_INVALID_DEPTH · `320` Z_LAYER_COLLISION (also: absolute collision) · `321` W Z_NESTING_NOT_ABOVE · `322` W Z_SEMANTIC_MISMATCH · `323` W Z_SKIPPED_LAYER · `324` W Z_MISSING_SCRIM · `325` W Z_LAYER_CROWDED · `326` W Z_HALF_CONTENT_MISMATCH · `327` W Z_CHROME_SCROLLS · `328` PARENT_CYCLE · `329` LIMIT_EXCEEDED (element count, nesting depth, collision work budget). **300-329 is now fully allocated; the next BEHTML code needs a range decision.**

Rule: code constants are named and uppercase; raw integers are never raised.

## 10. Extended set (optional; NOT part of the Standard set)

An external library may add: central-point and circumference anchors (BHR-E1), wall fills so the void between layers becomes solid faces and layers form cubes (BHR-E2), true 3D rendering with `translateZ` and `preserve-3d` (BHR-E3), nested-cube grouping (BHR-E4). Extended rules **attach to** Standard layers and MUST NOT change them. A page with no extended library behaves exactly as sections 1-9 say. Code 329 is reserved for it. Status: PROP, not implemented.

## 11. Conformance

| ID | Rule | Status |
|---|---|---|
| BHR-C1 | The Python implementation is the reference. | IMPL |
| BHR-C2 | Another language conforms when it reproduces the reference's findings (code, rule, severity, element) on the **parity fixtures** (1,256 cases incl. 23 policy-error cases: `Lib_PY/BEHTML/tests/gen_parity_fixtures.py`, replayed by `Lib_JS/BEHTML/tests/test_parity.js`). JS: 1,270/1,270 tests. TS: 1,269/1,269 tests (strict `tsc`, zero dependencies). SH: not built. Known, intentional difference: Python's Core 105 check (`core_check=True`, immutable Core) additionally requires integer-typed cells, so a `2.0` document passes the BEHTML layer in both languages but fails the Core check in Python. TS and SH: not built (language gap). | IMPL (JS) |
| BHR-C3 | Any rule change MUST update the reference, the fixtures, the error registry, the `BEJSON/` ledger and the change log in the same package. | PROP |

## 12. Rules as currently shipped (working rules until enactment)

Every row marked **IMPL** above is exactly what BEHTML 1.1.1 enforces today. Rows marked **PROP** are not enforced.

## 13. Proposed changes (need an owner decision)

| # | Proposal | Why | Suggested default |
|---|---|---|---|
| P-1 | **IMPLEMENTED in 1.1.0 as BHR-Z11 (soft; hard in the untrusted preset).** Absolute collision rule. Collision is checked per scope using relative coordinates; after flat rendering, two elements in different scopes at the same depth can overlap visually. Add a check on absolute rectangles. | **Verified gap:** a `button` inside a card and a root `button` at the same depth both render at `left:0%; top:128px; width:12.5%` and the validator reports nothing. | SOFT |
| P-2 | **IMPLEMENTED in 1.1.0 as BHR-Z12 (soft; hard in the untrusted preset).** Containment rule. A child's box (x_start+x_span, y_start+y_span) should fit inside its parent's box. Nothing enforces this today. | **Verified gap:** an 8-lane x 4-row child inside a 2-lane x 1-row parent validates clean. | SOFT |
| P-3 | **Explicit half-layer owner.** Today a scrim is tied to its modal only by equal scope and depth - 16. Add an `owner_fk` or keep the convention. | Removes ambiguity when two modals share a scope. | Keep convention |
| P-4 | **Scrim coverage.** A scrim SHOULD cover the full stage (8 lanes, full height). | A partial scrim leaves content interactive behind a modal. | SOFT |
| P-5 | **Explicit `is_fixed` field** (schema v3) instead of detecting docked chrome by the `scroll` modifier. | The BEM-token check is fragile. | SOFT |
| P-6 | **Enforce BEM modifiers at document level** (`bem_modifiers` tokens), not only in helpers (E311). | Closes a helper-only rule. | SOFT |
| P-7 | **Viewport profiles** (BHR-R6): one document per profile, selected by min-width. | Policy requires mobile support while BHR-F6 forbids reflow. | PROP |
| P-8 | **Lower default `max_layer`** from 31 to 15 (480px). | 31 layers is far beyond any listed use. | 15 |
| P-9 | **Move this rulebook into the Standards family** once enacted, with its own ledger entry. | Single canonical home. | Standards |
| P-10 | **RESOLVED in 1.1.1 (BHR-D14).** Numeric literal parity. Resolved by treating `2` and `2.0` as the same value in the BEHTML layer of both languages; the Core 105 integer-typed-cell check stays stricter by design. | Found while extending the red-team fixtures; no fixture can express it because JS cannot see the difference. | Document as a known divergence, or accept floats with `is_integer()` in Python |
| P-11 | **Allocate more error codes.** 300-329 is full. Needed for new rules (e.g. a dedicated containment or field-type code). | Reusing codes (307, 320, 301) is workable but blurs the registry. | Extend to 300-349 and shift BEHTML_IDE |
| P-12 | **TS and SH ports** of core and validator, replaying the same fixtures. **TS IMPLEMENTED in 1.1.1 (PKG168).** SH remains (needs `jq` plus big-integer arithmetic). | Language gap. | SH after enactment |

## 14. Enactment

1. **To enact as written:** reply "enacted v0.1.0". The drafter then changes the status to ENACTED, bumps the rulebook to 1.0.0, records it in the ledger and change log, and removes this proposal banner.
2. **To enact with changes:** reply with a counter-proposal (any rule ID, e.g. "BHR-Z5 -> HARD, drop P-8"). The drafter produces v0.2.0 with your edits and a changelog.
3. **Until then**, section 12 stands: the shipped behaviour is the rulebook.
4. Enacting any **PROP** row means an implementation change (reference, fixtures, registry, ledger) before it can be called IMPL.

### Revision log
| Version | Date | Note |
|---|---|---|
| 0.1.0 | 2026-12-07 | First proposal. Mirrors BEHTML 1.0.1 (Python 26/26, JS parity 87/87) plus nine proposed changes. |
| 0.2.0 | 2026-12-12 | Folds in the red-team fixes (RT-01..RT-09): D11 field types, D12 limits, D9/R4 backslash and `//`, R7 iterative render, P5/P6 policy validation and untrusted preset, Z2 every-pair collision, Z11 absolute collision, Z12 containment. P-1 and P-2 implemented. New proposals P-10..P-12. Mirrors BEHTML 1.1.0 (Python 36/36, JS 732/732). |
| 0.3.0 | 2026-12-18 | Folds in red-team round 2 (RT2-01..RT2-06): collision work budget (D12), field list (D13), numbers (D14), whitespace (D15), library-built policies (P5). P-10 resolved. Mirrors BEHTML 1.1.1 (Python 43/43, JS 1,270/1,270). |
| 0.3.1 | 2026-12-19 | TS port added to conformance (BHR-C2) and P-12 (TS done). No rule changes. |
