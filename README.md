# `odoo-inspect-blood`

Complete rewrite of [`odoo-inspect`](../odoo-inspect) (`v0.6.1`) in [**Blood**](https://blood-lang.org/) ([`anomalyco/blood`](https://github.com/anomalyco/blood) `v0.0.25`) — implementing **all 18 subcommands** + **SARIF 2.1.0** with **100% byte-for-byte parity** against the Rust CLI, a **2.45× smaller binary**, **fewer lines of code**, **constant `<15 MB` RAM**, and **up to 16× faster execution than Rust** on real Odoo 19/20 core & Enterprise workspaces.

*(Note: the earlier experimental rewrite targeting the homonymous `jkindrix/blood` compiler is preserved on the local `jkindrix-blood` branch.)*

## Highlights

- **100% static & read-only**, capability-bounded in [`package.blood`](package.blood) (`caps: [.Fs, .Env, .Stdio, .Process]` — no `.Net`, no `.Db`, no `ffi`), with testable in-memory `std.sys.MemFs` unit tests.
- **Zero-RC ownership & zero-copy views**: compile-time memory safety with automatic deallocation, inline 23-byte SSO `str`, `Map`/`Set` in prelude, and Blood's official pure-Blood first-party [`xml`](https://github.com/anomalyco/blood/tree/dev/pkg/xml) scanner.
- **2.02 MB release binary** (`blood build`), vs **4.95 MB** for Rust (`2.45×` smaller), in **10,943 LOC** vs **11,123 LOC** in Rust.
- **100% byte-for-byte parity**: `88/88` synthetic E2E cases + `22/22` live real-world Odoo 16–20 / Doodba / Enterprise checks (`110/110` exact matches).

## Benchmarks vs Rust `odoo-inspect` (`v0.6.1`)

Measured on live checkouts (`Doodba_ENV/O18`, `Doodba_ENV/O20`, `Odoo/O19` `base`, and full ~1,500-module `Odoo/O19 + Enterprise`), median latency after warmup, verifying 100% byte-for-byte identical output on every command:

| Scenario | Rust (`-j 4`) | Rust (`-j 1`) | **Blood (`v0.0.25`)** | Speedup vs Rust (`-j 4`) | Peak RSS (`Rust / Blood`) | Parity |
|---|---:|---:|---:|---:|---:|:---:|
| `O19 base: deps` | `15.4 ms` | `13.7 ms` | **`1.7 ms`** | **9.1×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: owl` | `14.6 ms` | `13.6 ms` | **`1.9 ms`** | **7.7×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: routes` | `29.6 ms` | `34.7 ms` | **`5.6 ms`** | **5.3×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: config` | `104.1 ms` | `102.7 ms` | **`6.7 ms`** | **15.5×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: automations` | `119.6 ms` | `79.0 ms` | **`7.3 ms`** | **16.4×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: model res.partner` | `77.9 ms` | `101.4 ms` | **`10.2 ms`** | **7.6×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: views res.partner` | `75.2 ms` | `80.6 ms` | **`29.9 ms`** | **2.5×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: field partner.name` | `392.1 ms` | `415.0 ms` | **`29.3 ms`** | **13.4×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: verify-views` | `316.9 ms` | `323.6 ms` | **`21.7 ms`** | **14.6×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: verify-refs` | `341.5 ms` | `339.7 ms` | **`28.3 ms`** | **12.1×** | `<15 / <15 MB` | 100% `==` |
| `O19 base: verify (sarif)` | `433.4 ms` | `411.2 ms` | **`44.0 ms`** | **9.9×** | `<15 / <15 MB` | 100% `==` |
| **Full O19+Ent (~1,500 mods): `deps sale`** | `24.5 ms` | `27.5 ms` | **`19.1 ms`** | **1.3×** | `<15 / <15 MB` | 100% `==` |
| **Full O19+Ent (~1,500 mods): `model sale.order`** | `77.0 ms` | `156.5 ms` | **`45.9 ms`** | **1.7×** | `15.4 / <15 MB` | 100% `==` |
| **Full O19+Ent (~1,500 mods): `verify sale_stock`** | `596.4 ms` | `1,542.0 ms` | **`125.6 ms`** | **4.7×** | `19.3 / <15 MB` | 100% `==` |

## All 18 Subcommands

`env`, `deps`, `model`, `xml`, `views`, `field`, `method`, `security`, `actions`, `owl`, `routes`, `automations`, `config`, `verify-refs`, `verify-views`, `check-compat`, `verify`, and `init-odools` — supporting `json-compact`, `json`, `text`, and `sarif` (SARIF 2.1.0).

## Build & Verify

```sh
make check        # blood check (~0.2s incremental)
make lint         # blood lint
make test-unit    # blood test (includes MemFs in-memory tests)
make build        # blood build odoo_inspect.main -o build/odoo-inspect-blood
make test-parity  # 88-case byte-for-byte E2E parity suite vs Rust odoo-inspect
make test         # check + lint + unit + parity
```
