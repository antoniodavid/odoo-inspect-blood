# `odoo-inspect-blood`

Vertical-slice rewrite of [`odoo-inspect`](../odoo-inspect) in [**Blood**](https://blood-lang.org/) (`jkindrix/blood`), implementing **Slice 1 (`env`)** and **Slice 2 (`deps`)** with **100% byte-for-byte JSON and text output parity** against the Rust `v0.6.1` CLI.

## Features Implemented (Slice 1–2)

- **100% static & read-only**, tracked at the type level via Blood's algebraic effect `effects.ReadOnlyAudit` (`fn ... / {effects.ReadOnlyAudit}`) and handled by `effects.CountingAudit`.
- **Zero external parser crates**:
  - `src/manifest.blood`: pure Blood Python lexer + recursive-descent AST parser for `__manifest__.py` (comments, single/double/triple-quoted strings, raw/unicode prefixes, escapes, implicit adjacent string concatenation, tuples/lists/sets, nested `assets` dicts, `installable: False`).
  - `src/posix.blood`: safe wrappers over `libc` via Blood `bridge "C"` (`stat`, `realpath`, `opendir`/`readdir`/`closedir`, `popen`/`fgets`/`pclose`).
  - `src/json.blood`: deterministic JSON serializer (`json-compact` single-line default + `json` 2-space pretty output, omitting `None` and empty lists).
- **`env`**: full `addons_path` resolution cascade (`--addons-path`, `odoo.conf` + Doodba `/opt/odoo/` remapping, `odools.toml`, Doodba `auto/addons` & `addons.yaml`, `fallback_local`), `odoo/release.py` parsing, `git` branch detection, `community`/`enterprise` + `enterprise_present_inactive`, local addons sample (up to 50), and named discrepancies (`release_vs_manifest`, `release_vs_branch`).
- **`deps <module>`**: active `ModuleGraph` (`installable: False` excluded), symlink canonicalization + `is_local`, deterministic Kahn topological load order (implicit `base` dependency + cycle-safe fallback), fixed-point `auto_install` bridges (`True` and module lists), missing deps, direct & transitive reverse dependents, and `--with-universe`.

## Architecture

| File | Responsibility |
|---|---|
| `src/effects.blood` | `ReadOnlyAudit` algebraic effect & `CountingAudit` deep handler |
| `src/posix.blood` | Read-only POSIX `libc` FFI (`bridge "C"`) wrappers |
| `src/str_util.blood` | String, POSIX path, sorting, and integer helpers |
| `src/json.blood` | Compact & pretty JSON writer with RFC 8259 string escaping |
| `src/manifest.blood` | Python lexer + recursive-descent AST parser for `__manifest__.py` |
| `src/workspace.blood` | 5-level `addons_path` & `odoo_src` resolution cascade |
| `src/env_cmd.blood` | `env` report builder, JSON & text renderers |
| `src/graph.blood` | `ModuleGraph`, topological sort, `deps` report & renderers |
| `src/main.blood` | CLI parser, effect handler setup, exit codes (`0` / `2`) |
| `src/unit_tests.blood` | Native Blood unit test suite |
| `tests/parity_e2e.py` | 20-case E2E parity suite comparing Blood vs Rust output byte-for-byte |

## Build & Test

Requires the Blood compiler (`blood`) in `PATH` (installed via `~/.blood/bin/blood` using `LLC=llc` and `CLANG=clang`):

```bash
make check        # blood check src/main.blood (0 errors, 0 warnings)
make build        # debug build -> build/odoo-inspect-blood
make release      # optimized stripped build (-O2, ~475 KB)
make test-unit    # run native Blood unit tests
make test-parity  # run 20-case byte-for-byte E2E parity suite vs Rust odoo-inspect
make test         # check + unit + parity
```

## Blood Compiler Learnings & Caveats Encountered

Working with Blood's pre-alpha self-hosted compiler (`0.1.0`) surfaced several concrete engineering takeaways:

1. **LLVM version flexibility**: While Blood defaults to `llc-18`/`clang-18`, setting `LLC=llc` and `CLANG=clang` compiled and linked cleanly on LLVM 23.1.7.
2. **Algebraic effect payload width (`GAP-15`)**: Values wider than 8 bytes cannot cross `perform`/`resume`. Modeling `ReadOnlyAudit` with `i32 -> ()` keeps the effect boundary clean and type-checked.
3. **Tuple-inside-`Option`/`Result` codegen ICE**: Destructuring `Option<(String, String)>` or `Result<(Option<String>, Vec<String>), String>` triggers a field-GEP codegen ICE in Blood `0.1.0`. Using named structs (`ReleaseInfo`, `OdoolsConfig`) compiles cleanly.
4. **Literal patterns inside enum variants**: Matching `&AutoInstall.Bool(true)` matched `Bool(false)` as well; binding `&AutoInstall.Bool(is_auto)` and branching on `if is_auto` works reliably.
5. **Reserved keywords**: `module` and `raw` are keywords in Blood and cannot be used as variable/field identifiers.
6. **Multi-file `blood test`**: `blood test` extracts each `#[test]` into `/tmp/`, breaking relative `mod` imports; using a standalone `main()` test runner in `src/unit_tests.blood` works seamlessly.

## Scope Remaining for Full Rewrite (Slices 3–25)

Porting the remaining 16 subcommands (`model`, `field`, `method`, `views`, `security`, `xml`, `actions`, `owl`, `routes`, `automations`, `config`, `verify-refs`, `verify-views`, `check-compat`, `verify`, `init-odools`) would additionally require:
- Full Python AST parser (or C FFI bindings to `libtree-sitter` + `tree-sitter-python`)
- XML/QWeb parser with byte-offset/line tracking (replacing `roxmltree`)
- SARIF 2.1.0 renderer and optional multithreading once Blood's concurrency runtime stabilizes
