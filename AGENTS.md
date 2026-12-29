# AGENTS.md — `odoo-inspect-blood`

Static, read-only **Blood** (`v0.0.25`) CLI (`odoo-inspect`) for deterministic inspection of **Odoo 16–20** codebases.

## Package & Capabilities

- Manifest: [`package.blood`](package.blood) (`name: "odoo_inspect"`, `entry: "odoo_inspect.main"`).
- Keep capabilities strictly bounded to `[.Fs, .Env, .Stdio, .Process, .Scheduler]` — never add `.Net`, `.Db`, or `ffi`.
- Analysis stays **100% static and read-only**: zero PostgreSQL connections, zero mutations to inspected Odoo repos, zero daemon state.

## Blood Style & Architecture

- Follow `blood guide style`: `pub` exports, `priv` internals, `@derive(Copy)` on copyable value types, plain `let` (omit inferred types/semicolons), leading-dot variants (`.Some(v)`, `.None`), `if x is .Some(v)`, `get_view`/`get_cloned`, `std.tasks.for_n_bounded` with deterministic output ordering.
- Keep parsers deterministic and comment-aware (`src/py_ast.blood`, `src/xml_dom.blood`, `pkg/xml`) — avoid fragile regexes for Python dicts/ASTs or XML trees.
- Write unit tests in `src/unit_tests.blood` under `provide { std.sys.MemFs, std.tasks.Tasks.Deterministic }` so they run hermetically with zero disk side effects.

## Verification

- **Inner loop:** `blood test`
- **Finish gate:**

```sh
blood pkg fetch   # required once on a fresh clone
blood check
blood lint
blood lint --dead --entry odoo_inspect.main
blood test
make build
```

- When editing `verify-views`, `verify-refs`, `config`, `routes`, `model`, or `check-compat`, smoke-test the built binary read-only against a real local Odoo checkout (Odoo 17 and/or Odoo 20) to confirm zero false positives.
- Never push or publish releases without explicit user instruction.
