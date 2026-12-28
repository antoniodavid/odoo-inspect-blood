# Changelog

All notable changes to `odoo-inspect-blood` are documented in this file.

## [0.7.0] — 2026-12-28

### Added
- **Full AnomalyCo Blood `v0.0.25` implementation** of all 18 `odoo-inspect` subcommands (`env`, `deps`, `model`, `xml`, `views`, `field`, `method`, `security`, `actions`, `owl`, `routes`, `automations`, `config`, `verify-refs`, `verify-views`, `check-compat`, `verify`, `init-odools`) with SARIF 2.1.0 output and per-subcommand CLI help.
- **Odoo 20 version-aware inspection**:
  - Typed `ir.config_parameter` getters/setters (`get_{bool,int,float,str}` / `set_*`) in `config` + `py_config_param_removed` rule in `check-compat`.
  - Static extraction of XML IDs registered via `<function model="ir.model.data" name="_update_xmlids">` in `verify-refs`.
  - `manifest.security_files` + Odoo 20 `ir.access.csv` support with quoted BOM CSV headers.
  - Model `_inherit` mixins surfaced in `model` contributions.
  - Relative Python constant resolution for `@http.route(f"{API_PREFIX}/...")` in `routes`.
  - Dependency-subgraph filtering for QWeb usages in `field`.
- **Expanded `verify-views` XPath validation**:
  - Validates `@id='...'` (including `<setting>` in Odoo 17–20), `hasclass('cls')` (including `<kanban><templates>`), single-step bare structural tags (`//form`, `//header`, `//sheet`, `//notebook`, `//footer`, `//kanban`, `//list`, `//tree`, `//search`, `//calendar`, `//pivot`, `//graph`), and trailing parent-axis anchors (`/..`).
  - Fixes `extract_xpath_field_hops` so `/..` no longer aborts field validation inside parent-axis XPaths.
- **Token-efficient output & progressive disclosure**:
  - `--format llm` (alias `compact`) stripping shared `root` prefixes, redundant paths, and default `false` flags.
  - Compact `--format text` with a single `root:` header and relative local `path:line` entries.
  - `--summary` on `model`, `views`, `owl`, `routes`, `automations`, `config` and `--section` on `model`, `owl`, `automations`.
- **Performance & concurrency**:
  - Lock-free multi-core work-stealing (`std.tasks.for_n_bounded`) capped at `min(CPUs, 4)` by default (`-j/--jobs`, `ODOO_INSPECT_JOBS`) with deterministic output ordering.
  - $O((V + E) \log V)$ binary min-heap topological sort and `--opt 3 --lto full` release builds (2.5 MB binary, 2×–15× faster than archived Rust `v0.6.1`).
- **Hermetic test suite**: 22 `MemFs` + `Tasks.Deterministic` unit tests, `0 lint findings`, `0 dead definitions`, and 104 E2E parity + v0.7.0 checks.
