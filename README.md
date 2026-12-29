# `odoo-inspect-blood`

[![CI](https://github.com/antoniodavid/odoo-inspect-blood/actions/workflows/ci.yml/badge.svg)](https://github.com/antoniodavid/odoo-inspect-blood/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-8b1e24.svg)](https://antoniodavid.github.io/odoo-inspect-blood/)
[![Release](https://img.shields.io/github/v/release/antoniodavid/odoo-inspect-blood)](https://github.com/antoniodavid/odoo-inspect-blood/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Blood 0.0.25](https://img.shields.io/badge/Blood-0.0.25-8b1e24.svg)
![Odoo 16-20](https://img.shields.io/badge/Odoo-16%20--%2020-714B67.svg)

Fast, **100% static**, read-only CLI for deterministic inspection of **Odoo 16–20** codebases — written in [**Blood**](https://github.com/anomalyco/blood) (`v0.0.25`). Successor to the archived Rust [`antoniodavid/odoo-inspect`](https://github.com/antoniodavid/odoo-inspect).

Zero PostgreSQL, zero daemon, zero FFI, zero network access. Capabilities are bounded in [`package.blood`](package.blood):

```blood
Package {
    name: "odoo_inspect"
    version: "0.7.0"
    src: "src"
    entry: "odoo_inspect.main"
    caps: [.Fs, .Env, .Stdio, .Process, .Scheduler]
    deps: [Dep { name: "xml", source: .Blood }]
}
```

## Why Blood?

- **Capability-bounded static analysis**: only `.Fs`, `.Env`, `.Stdio`, `.Process`, and `.Scheduler` — no `.Net`, no `.Db`, no `ffi`.
- **2×–15× faster than Rust (`-j 4`)** on ~1,500-module Odoo 19 + Enterprise workspaces, using lock-free work-stealing (`std.tasks.for_n_bounded`) and an $O((V + E) \log V)$ binary min-heap topological sort with 100% deterministic output order.
- **2.5 MB LTO binary** vs 5.0 MB for Rust (`--opt 3 --lto full`).
- **Deterministic in-memory tests**: unit tests run under `provide { std.sys.MemFs, std.tasks.Tasks.Deterministic }`, alongside `0 lint findings` (`blood lint`) and `0 dead definitions` (`blood lint --dead`).

## Install & Build

### Prebuilt Binary (Linux `x86_64` / macOS `arm64`)

```sh
curl -fsSL https://antoniodavid.github.io/odoo-inspect-blood/install.sh | sh
```

Verifies `SHA256SUMS.txt` and installs to `~/.local/bin/odoo-inspect` (falls back to building from source if `blood` is installed).

Docs & machine-readable guides: [Documentation Site](https://antoniodavid.github.io/odoo-inspect-blood/) · [`llms.txt`](https://antoniodavid.github.io/odoo-inspect-blood/llms.txt) · [`llms-full.txt`](https://antoniodavid.github.io/odoo-inspect-blood/llms-full.txt) · [`SKILL.md`](https://antoniodavid.github.io/odoo-inspect-blood/SKILL.md)

### From Source (Blood `0.0.25` + Clang 16+)

Install Blood from [`anomalyco/blood` releases](https://github.com/anomalyco/blood/releases), then fetch locked packages and build:

```sh
git clone https://github.com/antoniodavid/odoo-inspect-blood.git
cd odoo-inspect-blood
blood pkg fetch
make install
odoo-inspect --version
```

## Quick Start

Run directly inside any Odoo addon repository (`--root .` auto-detects `odoo.conf` with Doodba `/opt/odoo/` remaps, `odools.toml`, `addons.yaml`, and `odoo/release.py`):

```sh
# 1. Version, edition, Doodba remaps, and manifest/branch discrepancies
odoo-inspect --format text env

# 2. Active resolved path, topological depends, reverse deps, and auto_install bridges
odoo-inspect --format text deps sale_stock

# 3. Model inheritance chain, mixins, fields, methods, constraints, and ACLs
odoo-inspect --format text model sale.order --only-local --summary

# 4. Static CI gate: refs + views (incl. @id, hasclass, bare tags, /..) + compat
odoo-inspect --format text verify my_module --target 20.0

# 5. Token-compact JSON for AI agents
odoo-inspect --format llm model sale.order --only-local --section fields,methods
```

## Subcommands (18)

| Command | Key Flags | Purpose / Exit Code |
|---|---|---|
| `env` | — | `odoo/release.py` series, edition, `addons_path`, Doodba `/opt/odoo/` remaps, `odools.toml`, and named discrepancies. |
| `deps <module>` | `--with-universe` | Resolved active `Path:`, transitive `depends` (topological order), reverse dependents, satisfied `auto_install` bridges, missing deps. |
| `model <model>` | `--module <m> --limit <n> --include-tests --only-local --summary --section <s>` | `_name`/`_inherit` (incl. mixins)/`_inherits` chain, fields, methods, constraints, and ACLs (`--section`: `fields,methods,constraints,acls`). |
| `field <model.field>` | `--module <m> --only-local` | Field overrides, same-model & cross-model reactive decorators (`<rel>.<field>`), and dependency-subgraph view/QWeb usages. |
| `method <model.method>` | `--module <m> --only-local` | Topological override chain, signatures, decorators, `path:line`, and full-chain `super()` break detection. |
| `views <model>` | `--module <m> --only-local --summary` | Base views grouped by type with recursive inheritance trees and `<xpath>` (keeps required parent chains). |
| `security <model>` | `--module <m> --only-local` | ACLs (`ir.model.access.csv` + Odoo 20 `ir.access.csv` `operation`/`domain`), `ir.rule`, and field `groups=`. |
| `actions <model>` | `--module <m> --only-local` | `menuitem` breadcrumbs to `act_window` / `report` / `server` / `client` actions. |
| `owl` | `--module <m> --bundle <b> --symbol <s> --only-local --all --summary --section <s>` | `manifest['assets']` directives, OWL `Component` + `template_path`, registries, `patch()`, client QWeb (local by default). |
| `routes` | `--module <m> --path <p> --only-local --all --summary` | `@http.route` inventory (resolving relative constants like `API_PREFIX`), security flags, and cross-addon collisions (local by default). |
| `automations` | `--model <m> --module <m> --only-local --all --summary --section <s>` | `ir.cron`, `mail.template`, `base.automation`, and `TransientModel` wizards (local by default). |
| `config` | `--module <m> --key <k> --only-local --all --summary` | `ir.config_parameter` XML (secrets redacted), `res.config.settings` fields, and `get_param`/`set_param` + Odoo 20 `get_{bool,int,float,str}`/`set_*` calls. |
| `xml <mod.xmlid>` | `--module <m>` | View/QWeb template inheritance tree (`<record>`, `<template inherit_id>`, `<t t-call>`, `<xpath>`). **Exits 1 if missing.** |
| `check-compat <module>` | `--target <series>` (default `20.0`) | Odoo 16–20 breaking-change audit (incl. `py_config_param_removed`) + `migrations/` inventory. **Exits 1 on errors.** |
| `verify-refs <module>` | — | 2-phase XML/CSV reference & undeclared-dep validator (incl. `groups=`, `t-groups=`, and `ir.model.data._update_xmlids`). **Exits 1 on errors.** |
| `verify-views <module>` | — | Static `<field>` (mixins, `_inherits`, subviews) and `<xpath>` (`@name`, `@id`, `hasclass()`, bare structural tags, trailing `/..`) validator. **Exits 1 on errors.** |
| `verify <module>` | `--target <series>` | Single CI gate running `verify-refs` + `verify-views` (+ optional `check-compat`). **Exits 1 on errors.** |
| `init-odools` | — | Print a ready-to-use `odools.toml` resolved from the workspace. |

## Output Formats & Workspace Resolution

| Flag | Behavior |
|---|---|
| `--format json-compact` | *(default)* Single-line JSON omitting `null` fields and empty collections. |
| `--format llm` / `compact` | Token-minimized JSON: strips shared `root` prefix, redundant `file`/`manifest_path`, and default `false` flags. |
| `--format json` | Pretty-printed JSON. |
| `--format text` | Compact human/agent summary with a single `root:` header and relative local `path:line` entries. |
| `--format sarif` | SARIF 2.1.0 for GitHub Code Scanning (`verify`, `verify-refs`, `verify-views`, `check-compat`). |
| `-j`, `--jobs <N>` | Worker thread cap (default `min(CPUs, 4)`; overrides `ODOO_INSPECT_JOBS`). |

**Workspace cascade:** explicit CLI flags (`--addons-path`, `--odoo-src`, `--config`) → `odoo.conf` / `odoo/auto/odoo.conf` (with Doodba `/opt/odoo/` container remap) → `odools.toml` → `addons.yaml` / local fallback. In multi-repo Doodba workspaces, pass `--root <sibling-repo>` to mark that repo's addons as `[local]`.

## Benchmarks vs Archived Rust `odoo-inspect` (`v0.6.1`)

Measured on **~1,500-module Odoo 19 + Enterprise** (Intel i7-9750H, 6C/12T, median of 3 warm runs):

| Command | Rust (`-j 4`) | Blood (`-j 4`) | **Blood (auto)** | Speedup vs Rust (`-j 4`) |
|---|---:|---:|---:|---:|
| `deps sale_stock` | `78.6 ms` | `17.5 ms` | **`12.3 ms`** | **6.4×** |
| `model sale.order` | `380.2 ms` | `79.7 ms` | **`52.4 ms`** | **7.3×** |
| `model res.partner` | `1,195.3 ms` | `126.5 ms` | **`81.6 ms`** | **14.6×** |
| `field sale.order.partner_id` | `1,561.5 ms` | `297.3 ms` | **`201.1 ms`** | **7.8×** |
| `method sale.order.action_confirm` | `492.7 ms` | `114.1 ms` | **`74.1 ms`** | **6.6×** |
| `views sale.order` | `3,373.2 ms` | `581.1 ms` | **`462.6 ms`** | **7.3×** |
| `security sale.order` | `407.9 ms` | `205.5 ms` | **`199.3 ms`** | **2.0×** |
| `actions sale.order` | `585.2 ms` | `91.6 ms` | **`68.6 ms`** | **8.5×** |
| `verify sale_stock` | `852.2 ms` | `85.6 ms` | **`78.7 ms`** | **10.8×** |
| `owl --all` | `821.3 ms` | `244.1 ms` | **`235.9 ms`** | **3.5×** |
| `routes --all` | `659.9 ms` | `99.1 ms` | **`81.2 ms`** | **8.1×** |
| `automations --all` | `479.5 ms` | `99.6 ms` | **`70.9 ms`** | **6.8×** |
| `config --all` | `764.2 ms` | `129.4 ms` | **`74.0 ms`** | **10.3×** |

## AI Coding Agents

Install the bundled skill ([`skills/odoo-inspect/SKILL.md`](skills/odoo-inspect/SKILL.md)):

```sh
npx skills add antoniodavid/odoo-inspect-blood
```

Or drop a short pointer into your project's `AGENTS.md` / `CLAUDE.md`:

```markdown
When `odoo-inspect` is in `PATH`, run it before broad `grep` loops:
- `odoo-inspect --format text env` — version, edition, Doodba remaps, discrepancies
- `odoo-inspect --format text deps <module>` — active resolved `Path:`, depends, `auto_install` bridges
- `odoo-inspect --format text model|field|method|views|security|actions <target> --only-local`
- `odoo-inspect --format text owl|routes|automations|config`
- `odoo-inspect --format text verify <module> [--target 20.0]` — refs, views, and compat gate
Trust returned `path:line` entries (relative to `root:` for local addons) and open only those lines.
```

## Development

Inner loop: edit and run `blood test`. Finish gate once at the end:

```sh
make fetch        # blood pkg fetch (required once on a fresh clone)
make check        # blood check
make lint         # blood lint (0 findings)
blood lint --dead --entry odoo_inspect.main
make test-unit    # blood test (22 MemFs + Deterministic unit tests)
make build        # blood build --opt 3 --lto full odoo_inspect.main -o build/odoo-inspect-blood
make install      # build and copy binary to ~/.local/bin/odoo-inspect
```

*(Optional parity regression against a local archived Rust binary: `make test-parity` runs the 104-case suite in [`tests/parity_e2e.py`](tests/parity_e2e.py).)*

*(Note: an earlier prototype targeting the homonymous `jkindrix/blood` compiler is kept locally on branch `jkindrix-blood`.)*
