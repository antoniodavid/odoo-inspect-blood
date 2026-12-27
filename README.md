# `odoo-inspect-blood`

Complete rewrite of [`odoo-inspect`](../odoo-inspect) (`v0.6.1`) in [**Blood**](https://blood-lang.org/) (`jkindrix/blood`) — implementing **all 18 subcommands** with **100% byte-for-byte JSON, text, and SARIF 2.1.0 parity** against the Rust CLI.

## Highlights

- **100% static & read-only**, tracked at the type level via Blood's algebraic effect `effects.ReadOnlyAudit` (`fn ... / {effects.ReadOnlyAudit}`) and handled by `effects.CountingAudit`.
- **Zero external parser crates**:
  - `src/manifest.blood`: pure Blood Python lexer + recursive-descent AST parser for `__manifest__.py` (comments, single/double/triple-quoted strings, raw/unicode prefixes, implicit adjacent concatenation, tuples/lists/sets, nested `assets` dicts, `installable: False`).
  - `src/py_ast.blood`: pure Blood indentation-aware Python lexer + structural AST parser (top-level classes, base classes, decorators, class assignments including PEP 526 type-annotated fields `field: Type = fields.Many2one(...)`, methods, normalized parameters, `super()` detection, call argument parsing).
  - `src/xml_parser.blood`: pure Blood arena-based XML/QWeb DOM parser with exact 1-based line numbers, comments, CDATA, PIs, DOCTYPE, and entity decoding.
  - `src/posix.blood`: safe read-only wrappers over `libc` via Blood `bridge "C"` (`stat`, `lstat`, `realpath`, `opendir`/`readdir`/`closedir`, `popen`/`fgets`/`pclose`).
  - `src/json.blood`: deterministic JSON serializer (`json-compact`, `json` 2-space pretty, and SARIF 2.1.0 with alphabetical key order matching `serde_json::json!`).
- **2.2 MB release binary** (`blood build --release --no-cache`), vs **5.0 MB** for the Rust release binary (`2.27x` smaller).

## All 18 Subcommands Implemented

| Subcommand | Description | Formats |
|---|---|---|
| `env` | Odoo version, edition, `addons_path` 5-level cascade, Doodba `/opt/odoo/` remaps, discrepancies | `json-compact`, `json`, `text` |
| `deps <MODULE>` | Transitive depends, fixed-point `auto_install` bridges, reverse dependents, `--with-universe` | `json-compact`, `json`, `text` |
| `model <MODEL>` | Inheritance chain, fields, methods, constraints (v16–20), ACLs (v16–20), `--section`, `--summary`, `--only-local` | `json-compact`, `json`, `text` |
| `xml <XMLID>` | Full view/QWeb template inheritance tree (ancestors, descendants, xpaths, `t-call`) | `json-compact`, `json`, `text` |
| `views <MODEL>` | Views grouped by view type with inheritance trees and parent-preserving `--only-local` | `json-compact`, `json`, `text` |
| `field <MODEL.FIELD>` | Definitions, reactive `@api.depends`/`constrains`/`onchange`, cross-model reactives, view usages | `json-compact`, `json`, `text` |
| `method <MODEL.METHOD>` | Topological override chain + full-chain `super()` break detection before `--only-local` | `json-compact`, `json`, `text` |
| `security <MODEL>` | ACL rows (`ir.model.access.csv` + Odoo 20 `ir.access.csv`), `ir.rule`, field `groups=` | `json-compact`, `json`, `text` |
| `actions <MODEL>` | Menus with breadcrumbs, `act_window`, `report`, `server`, and `client` actions | `json-compact`, `json`, `text` |
| `owl` | Manifest assets, OWL components, registries, `patch()`, client QWeb templates (local-by-default + `--all`) | `json-compact`, `json`, `text` |
| `routes` | `@http.route` inventory, security flags, full-set collision detection before `--only-local` | `json-compact`, `json`, `text` |
| `automations` | `ir.cron`, `mail.template`, `base.automation`, and `TransientModel` wizards | `json-compact`, `json`, `text` |
| `config` | `ir.config_parameter` XML (with secret `<redacted>`), `res.config.settings`, `get_param`/`set_param` | `json-compact`, `json`, `text` |
| `verify-refs <MOD>` | 2-phase static validation of `ref`, `inherit_id`, `t-call`, `groups=`, models, and ACLs (exit `0`/`1`) | `json-compact`, `json`, `text`, `sarif` |
| `verify-views <MOD>` | Static `<field>` and simple `<xpath>`/shorthand validation with cross-model chains & subviews (exit `0`/`1`) | `json-compact`, `json`, `text`, `sarif` |
| `check-compat <MOD>` | Odoo 16–20 compatibility rules, grouped JSON/text findings vs per-line SARIF, `migrations/` inventory | `json-compact`, `json`, `text`, `sarif` |
| `verify <MOD>` | Unified CI gate (`verify-refs` + `verify-views` + optional `check-compat --target`) | `json-compact`, `json`, `text`, `sarif` |
| `init-odools` | Print ready-to-use `odools.toml` resolved from the current workspace | `text` |

## Architecture

| File | Responsibility |
|---|---|
| `src/effects.blood` | `ReadOnlyAudit` algebraic effect & `CountingAudit` deep handler |
| `src/posix.blood` | Read-only POSIX `libc` FFI (`bridge "C"`) wrappers + fast recursive walker |
| `src/str_util.blood` | String, POSIX path, sorting, and integer helpers |
| `src/json.blood` | Compact & pretty JSON writer with RFC 8259 string escaping |
| `src/manifest.blood` | Python lexer + recursive-descent AST parser for `__manifest__.py` |
| `src/xml_parser.blood` | Arena-based XML/QWeb DOM parser with 1-based line numbers |
| `src/py_ast.blood` | Indentation-aware Python lexer + structural AST parser (incl. PEP 526 annotations) |
| `src/workspace.blood` | 5-level `addons_path` / `odoo_src` resolution cascade + `init-odools` renderer |
| `src/env_cmd.blood` | `env` report builder, JSON & text renderers |
| `src/graph.blood` | `ModuleGraph`, Kahn topological sort, `deps` report & renderers |
| `src/model_cmd.blood` | `model` subcommand + shared model schema & cross-model resolution helpers |
| `src/xml_index.blood` | `xml`, `views`, and `verify-refs` subcommands |
| `src/symbol_cmd.blood` | `field` and `method` subcommands |
| `src/security_cmd.blood` | `security` subcommand (ACLs v16–20, `ir.rule`, field `groups=`) |
| `src/actions_cmd.blood` | `actions` subcommand (menus + breadcrumbs, actions, reports) |
| `src/verify_views_cmd.blood` | `verify-views` static view validator |
| `src/owl_cmd.blood` | `owl` frontend/assets inspector |
| `src/routes_cmd.blood` | `routes` HTTP/JSON-RPC controller inspector + collision detector |
| `src/automations_cmd.blood` | `automations` inspector (`ir.cron`, `mail.template`, `base.automation`, wizards) |
| `src/compat_cmd.blood` | `check-compat` Odoo 16–20 rule engine + grouped findings + `migrations/` |
| `src/config_cmd.blood` | `config` parameter inspector with automatic secret redaction |
| `src/verify_cmd.blood` | `verify` meta-command + SARIF 2.1.0 renderers |
| `src/main.blood` | CLI parser, effect handler entry point, exit codes (`0` / `1` / `2`) |
| `src/unit_tests.blood` | Native Blood unit test suite (10 unit tests) |
| `tests/parity_e2e.py` | 88-case E2E byte-for-byte parity suite vs Rust `odoo-inspect` |

## Build & Verification

Requires the Blood compiler (`blood`) in `PATH` (installed via `~/.blood/bin/blood` with `LLC=llc` and `CLANG=clang`):

```bash
make check        # blood check src/main.blood (0 errors, 0 warnings)
make build        # debug build -> build/odoo-inspect-blood
make release      # optimized build (-O2, 2.2 MB) -> build/odoo-inspect-blood
make test-unit    # build & run 10 native Blood unit tests
make test-parity  # run 88-case byte-for-byte E2E parity suite vs Rust odoo-inspect
make test         # check + unit + parity
```

### Verified Parity Results

- **`blood check src/main.blood`**: `0` errors, `0` warnings across 461 compiled functions (~19.6k LOC of Blood).
- **Native Blood unit tests (`make test-unit`)**: `10/10` passing.
- **Synthetic E2E parity suite (`tests/parity_e2e.py`)**: `88/88` passing — **100% byte-for-byte identical** JSON-compact, JSON-pretty, text, SARIF 2.1.0, and exit codes across all 18 subcommands.
- **Real-world Odoo 16–20 & Doodba checkouts**: `20/20` passing **100% byte-for-byte identical** against live local Doodba (`O16`, `O18`, `O20`) and Odoo core (`base` — e.g. `res.partner` `32,284` bytes, `field` `10,078` bytes, `verify --format sarif` `11,199` bytes).

## Blood Compiler (`0.1.0`) Learnings & Caveats Encountered

1. **LLVM version flexibility**: Blood defaults to `llc-18`/`clang-18`; wrapping with `LLC=llc CLANG=clang` compiles and links cleanly on LLVM 23.1.7.
2. **Algebraic effect payload width (`GAP-15`)**: Values wider than 8 bytes cannot cross `perform`/`resume`; modeling `ReadOnlyAudit` with `i32 -> ()` keeps the effect boundary sound.
3. **Effect handler return value under parallel codegen (>200 fns)**: Directly returning a value from `with Handler { ... } handle { ... }` returned `0` once the binary exceeded 200 functions; capturing via an outer `let mut exit_code: i32 = 0;` inside the handled block is reliable.
4. **Tuple-inside-`Option`/`Result` codegen ICE**: Destructuring `Option<(A, B)>` or `Result<(A, B), E>` triggers a field-GEP codegen ICE in Blood `0.1.0`; named structs (`ReleaseInfo`, `OdoolsConfig`, `SeriesVer`) compile cleanly.
5. **Literal patterns inside enum variants**: Matching `&AutoInstall.Bool(true)` also matched `Bool(false)`; binding `&AutoInstall.Bool(is_auto)` and branching with `if is_auto` works reliably.
6. **Silent type-mismatch warnings (`GAP-16`)**: `&mut T` does not auto-coerce to `&T` and surfaces as a warning during `blood check`; maintaining `0 warnings` prevented runtime miscompilations.
7. **Reserved keywords**: `module` and `raw` are keywords in Blood and cannot be used as identifiers.
8. **Multi-file `blood test`**: `blood test` extracts each `#[test]` into `/tmp/`, breaking relative `mod` imports; using a standalone `main()` runner in `src/unit_tests.blood` avoids this limitation.
