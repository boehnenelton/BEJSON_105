> A fuller rulebook is proposed in `BEHTML_RULEBOOK_PROPOSAL.md` (status: proposed, not enacted). This file describes the Z rules as shipped in BEHTML 1.0.1.

# BEHTML Z-Axis Rules (Standard Set) v1.0.0

Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton

## Foundations
- Z quantum is 32px (Rz), matching X lanes / Y rows. Full layer Zn sits at n*32px.
- Half-layers sit at n*32+16px (16, 48, 80...) and belong to the layer below.
- The void between layers is transparent, non-interactive, pass-through. Space exists whether or not it is defined.
- Layers may overlap in X/Y. Only elements in the same container scope on the same depth collide.
- CSS z-index equals the depth in px. Optional real 3D: `translateZ(depth px)`.
- Table fields: `z_layer` (int n) and `z_half` (bool).

## Standard layers
| Layer | px | Contents |
|---|---|---|
| Z0 ground | 0 | page background, canvas |
| Z1 surface | 32 | cards, sections, panels, tables, media |
| Z2 control | 64 | buttons, inputs, tabs, toggles, links |
| Z3 chrome | 96 | header, sidebar, toolbar, footer |
| Z4 overlay | 128 | dialogs, drawers, dropdowns, popovers |
| Z5 transient | 160 | toasts, tooltips, context menus |
| Z6 system | 192 | reserved |

Controls and containers may rise above their default when nested in an overlay (allowed ranges live in `BEHTML_Z_TYPE_RULES`).

## Half-layer (attachment) content
scrim, shadow, focus_ring, resize_handle, reveal_control, ide_control, drag_handle.
A dialog at 128px takes its scrim at 112px (z_layer=3, z_half=true).

## Rules and default severity
| Rule id | Code | Default | Meaning |
|---|---|---|---|
| invalid_depth | E319 | hard | z_layer not int 0..max, z_half not bool |
| layer_collision | E320 | hard | same scope + same depth + overlapping cells |
| nesting_not_above | W321 | soft | child depth <= container depth |
| semantic_mismatch | W322 | soft | element_type outside its allowed layer range |
| skipped_layer | W323 | soft | child more than one full layer above container |
| missing_scrim | W324 | soft | modal without scrim one half-layer below |
| layer_crowded | W325 | soft | more than crowd_limit (64) per scope/depth |
| half_content_mismatch | W326 | soft | non-attachment on a half-layer |
| chrome_scrolls | W327 | soft | chrome element has the `scroll` modifier |

Every rule can be set to `hard`, `soft` or `off`; type ranges, half types, crowd limit and max layer are overridable. See `docs/BEHTML_z_policy.example.json` and `behtml_core_build_z_policy()` / `behtml_core_load_z_policy(path)` (JS: `behtml_core_build_z_policy`).

## Extended set (optional, not implemented)
Circumference/central-point anchors, wall fills (void as solid faces), true 3D rendering, nested-cube grouping. Intended as an external library that attaches to Standard layers and never changes them. Error codes 328-329 are reserved.


## 1.1.0 additions (red-team hardening)
| Rule id | Code | Default | Meaning |
|---|---|---|---|
| absolute_collision | E320 | soft | same depth, different scope, overlapping absolute boxes |
| containment | E307 | soft | child rows overflow the parent's rows |
| limits | E329 / E307 | hard | element count, nesting depth (E329), rows (E307) |

New policy keys: `max_rows` (4096), `max_nesting_depth` (64), `max_elements` (20000). `behtml_core_untrusted_policy()` makes absolute_collision, containment, nesting_not_above and limits hard with tighter limits. Collision now reports every overlapping pair (cap 1000). Full text: `BEHTML_RULEBOOK_PROPOSAL.md` (proposed, not enacted).

## 1.1.1 additions (red-team round 2)
`max_collision_work` (default 20,000,000): comparisons the two collision rules may spend per audit; exceeding it is a hard `limits` finding (E329). `2` and `2.0` are the same number; `Fields` must have unique non-empty string names; one explicit whitespace set is used for `field_binding` and modifier tokens. Full text: `BEHTML_RULEBOOK_PROPOSAL.md` v0.3.0 (proposed, not enacted).
