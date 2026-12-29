---
name: odoo-inspect
description: "Use when inspecting, auditing, or verifying an Odoo 16-20 codebase before broad grep loops: detects version/edition/discrepancies, traces _inherit chains, fields, cross-model reactives, method super() breaks, views, XML IDs, security, actions, OWL assets, HTTP routes, automations, config parameters, and Odoo 16-20 compatibility."
license: MIT
metadata:
  author: antoniodavid
  version: "0.7.0"
---

# `odoo-inspect`

Deterministic, 100% static, read-only **Blood** CLI for **Odoo 16–20** codebases (zero PostgreSQL, zero daemon, zero network). Use it as your structural map before broad `grep`/`find` loops.

## 1. Ensure Installed

Check availability first:

```sh
command -v odoo-inspect && odoo-inspect --version
```

If missing, install the prebuilt binary (Linux `x86_64` / macOS `arm64`, SHA-256 verified, with Blood source fallback):

```sh
curl -fsSL https://antoniodavid.github.io/odoo-inspect-blood/install.sh | sh
```

Or build from source with **Blood `0.0.25`** + Clang 16+:

```sh
git clone https://github.com/antoniodavid/odoo-inspect-blood.git
cd odoo-inspect-blood && blood pkg fetch && make install
```

Done when `odoo-inspect --version` prints `0.7.0-blood` (or newer).

## 2. Invocation Rules

- **Run directly from the addon repository working directory.** `--root .` auto-detects `odoo.conf` (remapping Doodba `/opt/odoo/` container paths), `odools.toml`, `addons.yaml`, and core `odoo/release.py`.
- **Multi-repo Doodba workspaces:** pass `--root <sibling-repo>` so `[local]` marks that repo's addons, or omit `--only-local` to trace symbols across every active `addons_path` repo. Use `deps <module>` to confirm the active resolved `Path:` instead of manually checking `auto/addons` symlinks.
- **Prefer `--format text`** (compact, emits a single `root:` header with relative local `path:line` — join with `root:` when opening files) or **`--format llm`** for token-compact JSON. Default JSON is `--format json-compact`; use `--format sarif` for CI gates.
- **Local-by-default inventories:** `owl`, `routes`, `automations`, and `config` default to local addons (pass `--all` for full workspace; `routes` still detects external collisions). Pass `--only-local` on `model`, `field`, `method`, `views`, `security`, and `actions`.
- **Start large inventories with `--summary`** (`model`, `views`, `owl`, `routes`, `automations`, `config`) and drill down with `--section` (`model`, `owl`, `automations`).

## 3. Command Reference (18 Subcommands)

| Command | Flags | Purpose / Exit Code |
|---|---|---|
| `env` | — | `odoo/release.py` series, edition, `addons_path`, Doodba remaps, `odools.toml`, and named discrepancies. |
| `deps <module>` | `--with-universe` | Resolved active `Path:`, transitive `depends` (topological order), reverse dependents, `auto_install` bridges, missing deps. |
| `model <model>` | `--module <m> --limit <n> --include-tests --only-local --summary --section <s>` | `_name`/`_inherit` (incl. mixins)/`_inherits` chain, fields, methods, constraints, ACLs (`--section`: `fields,methods,constraints,acls`). |
| `field <model.field>` | `--module <m> --only-local` | Field overrides, same-model & cross-model reactive decorators (`<rel>.<field>`), and dependency-subgraph view/QWeb usages. |
| `method <model.method>` | `--module <m> --only-local` | Topological override chain, signatures, decorators, `path:line`, and full-chain `super()` break check. |
| `views <model>` | `--module <m> --only-local --summary` | Base views grouped by type with recursive inheritance trees and `<xpath>`. |
| `security <model>` | `--module <m> --only-local` | ACLs (`ir.model.access.csv` + Odoo 20 `ir.access.csv`), `ir.rule`, and field `groups=`. |
| `actions <model>` | `--module <m> --only-local` | `menuitem` breadcrumbs to `act_window` / `report` / `server` / `client` actions. |
| `owl` | `--module <m> --bundle <b> --symbol <s> --only-local --all --summary --section <s>` | `manifest['assets']` bundles, OWL `Component` + `template_path`, registries, `patch()`, client QWeb. |
| `routes` | `--module <m> --path <p> --only-local --all --summary` | `@http.route` inventory (resolving relative constants), security flags, and cross-addon collisions. |
| `automations` | `--model <m> --module <m> --only-local --all --summary --section <s>` | `ir.cron`, `mail.template`, `base.automation`, and `TransientModel` wizards. |
| `config` | `--module <m> --key <k> --only-local --all --summary` | `ir.config_parameter` XML (redacted), `res.config.settings` fields, `get_param`/`set_param` + Odoo 20 `get_{bool,int,float,str}`/`set_*`. |
| `xml <mod.xmlid>` | `--module <m>` | View/QWeb template inheritance tree (`<record>`, `<template inherit_id>`, `<t t-call>`, `<xpath>`). **Exits 1 if missing.** |
| `check-compat <module>` | `--target <series>` (default `20.0`) | Odoo 16–20 breaking-change audit + `migrations/` inventory. **Exits 1 on errors.** |
| `verify-refs <module>` | — | 2-phase XML/CSV reference & undeclared-dep validator (incl. `groups=`, `t-groups=`, `_update_xmlids`). **Exits 1 on errors.** |
| `verify-views <module>` | — | Static `<field>` and `<xpath>` (`@name`, `@id`, `hasclass()`, bare structural tags, trailing `/..`) validator. **Exits 1 on errors.** |
| `verify <module>` | `--target <series>` | CI gate running `verify-refs` + `verify-views` (+ optional `check-compat`). **Exits 1 on errors.** |
| `init-odools` | — | Print a ready-to-use `odools.toml` resolved from the workspace. |

## 4. Recipes

- **Bug / field trace:** `env` → `deps <module>` → `field <model.field>` → `method <model.method>`
- **Feature discovery:** `env` → `deps <module>` → `model <model> --only-local --summary` → `views <model> --only-local --summary`
- **Security & HTTP review:** `security <model> --only-local` + `routes --module <module>` + `config --module <module>`
- **Pre-review static gate:** `odoo-inspect --format text verify <module> --target <series>` (`exit 0`)

## 5. Trust & Efficiency Rule

Trust returned `path:line` entries (join relative local paths with the `root:` header) and open **only** those lines to inspect business logic. Fall back to `CodeGraph` or a targeted `rg`/`grep` only for lookups outside `odoo-inspect`'s static scope (e.g., `context` keys, error messages, internal Python/JS helpers, CSS classes).

Full agent docs: <https://antoniodavid.github.io/odoo-inspect-blood/llms-full.txt>
