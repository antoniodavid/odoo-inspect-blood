# `odoo-inspect-blood`

Complete rewrite of [`odoo-inspect`](../odoo-inspect) (`v0.6.1`) in [**Blood**](https://blood-lang.org/) ([`anomalyco/blood`](https://github.com/anomalyco/blood) `v0.0.25`) — implementing **all 18 subcommands** + **SARIF 2.1.0** with **byte-for-byte parity** against the Rust CLI, a **2× smaller binary**, **0 lint findings**, **lock-free work-stealing parallelism (`std.tasks.for_n_bounded`)**, **$O((V + E) \log V)$ binary min-heap topological sort**, and **2×–15× faster execution than Rust (`-j 4`)** on ~1,500-module Odoo 19 + Enterprise workspaces.

*(Note: the earlier experimental rewrite targeting the homonymous `jkindrix/blood` compiler is preserved on the local `jkindrix-blood` branch.)*

## Highlights

- **100% static & read-only**, capability-bounded in [`package.blood`](package.blood) (`caps: [.Fs, .Env, .Stdio, .Process, .Scheduler]` — no `.Net`, no `.Db`, no `ffi`), with testable in-memory `std.sys.MemFs` + `std.tasks.Tasks.Deterministic` unit tests.
- **Lock-free multi-core work-stealing**: parallel manifest discovery & parsing (`graph.blood`) plus parallel per-module scanning across all heavy commands (`model`, `xml`, `views`, `verify-refs`, `verify-views`, `field`, `method`, `security`, `actions`, `owl`, `routes`, `automations`, `config`, `verify`), honoring `-j/--jobs` and `ODOO_INSPECT_JOBS` with 100% deterministic output order.
- **$O((V + E) \log V)$ binary min-heap topological sort** over sorted module indices, zero-copy `read_text` fast-path for UTF-8 files, zero-alloc extension filtering, and `--opt 3 --lto full` release builds.
- **2.5 MB LTO release binary** vs **5.0 MB** for Rust (`2.0×` smaller), **`0 lint findings`** (`blood lint`), **`10/10` unit tests**, **`93/93` E2E parity tests**.
- **Per-subcommand CLI help & strict flag validation** (`odoo-inspect <cmd> --help`, `odoo-inspect help <cmd>`).

## Benchmarks vs Rust `odoo-inspect` (`v0.6.1`)

Measured on full **~1,500-module `Odoo/O19 + Enterprise`** (Intel i7-9750H, 6C/12T), median of 3 warm runs:

| Command (O19 + Enterprise, ~1,500 modules) | Rust (`-j 4`) | Blood 1T (prev) | Blood (`-j 4`) | **Blood (auto)** | Speedup vs Rust (`-j 4`) | Speedup vs Blood 1T |
|---|---:|---:|---:|---:|---:|---:|
| `deps sale_stock` | `78.6 ms` | `42.5 ms` | `17.5 ms` | **`12.3 ms`** | **6.4×** | **3.5×** |
| `model sale.order` | `380.2 ms` | `216.4 ms` | `79.7 ms` | **`52.4 ms`** | **7.3×** | **4.1×** |
| `model res.partner` | `1,195.3 ms` | `331.4 ms` | `126.5 ms` | **`81.6 ms`** | **14.6×** | **4.1×** |
| `field sale.order.partner_id` | `1,561.5 ms` | `878.5 ms` | `297.3 ms` | **`201.1 ms`** | **7.8×** | **4.4×** |
| `method sale.order.action_confirm` | `492.7 ms` | `439.5 ms` | `114.1 ms` | **`74.1 ms`** | **6.6×** | **5.9×** |
| `views sale.order` | `3,373.2 ms` | `1,876.4 ms` | `581.1 ms` | **`462.6 ms`** | **7.3×** | **4.1×** |
| `security sale.order` | `407.9 ms` | `327.3 ms` | `205.5 ms` | **`199.3 ms`** | **2.0×** | **1.6×** |
| `actions sale.order` | `585.2 ms` | `245.9 ms` | `91.6 ms` | **`68.6 ms`** | **8.5×** | **3.6×** |
| `verify sale_stock` | `852.2 ms` | `206.7 ms` | `85.6 ms` | **`78.7 ms`** | **10.8×** | **2.6×** |
| `owl --all` | `821.3 ms` | `609.6 ms` | `244.1 ms` | **`235.9 ms`** | **3.5×** | **2.6×** |
| `routes --all` | `659.9 ms` | `292.5 ms` | `99.1 ms` | **`81.2 ms`** | **8.1×** | **3.6×** |
| `automations --all` | `479.5 ms` | `336.8 ms` | `99.6 ms` | **`70.9 ms`** | **6.8×** | **4.7×** |
| `config --all` | `764.2 ms` | `346.3 ms` | `129.4 ms` | **`74.0 ms`** | **10.3×** | **4.7×** |

## All 18 Subcommands

`env`, `deps`, `model`, `xml`, `views`, `field`, `method`, `security`, `actions`, `owl`, `routes`, `automations`, `config`, `verify-refs`, `verify-views`, `check-compat`, `verify`, and `init-odools` — supporting `json-compact`, `json`, `text`, and `sarif` (SARIF 2.1.0).

## Build & Verify

```sh
make check        # blood check (~0.2s incremental)
make lint         # blood lint (0 findings)
make test-unit    # blood test (10 tests incl. MemFs + Deterministic tasks)
make build        # blood build --opt 3 --lto full odoo_inspect.main -o build/odoo-inspect-blood
make install      # build and install to ~/.local/bin/odoo-inspect
make test-parity  # 93-case byte-for-byte E2E parity suite vs Rust odoo-inspect
make test         # check + lint + unit + parity
```
