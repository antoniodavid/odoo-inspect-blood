#!/usr/bin/env python3
"""E2E parity test suite comparing `odoo-inspect-blood` against Rust `odoo-inspect`.

Covers all Slice 1 (`env`) and Slice 2 (`deps`) specifications:
- JSON-compact (default), JSON pretty (`--format json`), and text (`--format text`)
- Standard odoo.conf, Doodba `/opt/odoo/` container remapping, Doodba `addons.yaml`
  with inactive enterprise detection, `odools.toml`, and `fallback_local`
- `release_vs_manifest` (including >10 offenders truncation) and `release_vs_branch`
- Multi-line `__manifest__.py` (comments, tuples, concat strings, `installable: False`)
- Topological closure, fixed-point `auto_install` bridges (bool + list), missing deps,
  direct & transitive reverse deps, cycles, symlink canonicalization + `is_local`
- `--with-universe` toggle and CLI error exit codes
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def run_cli(binary: str, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [binary, *args],
        capture_output=True,
        text=True,
        check=False,
    )


def assert_parity(
    name: str,
    rust_bin: str,
    blood_bin: str,
    args: list[str],
    expect_code: int = 0,
    mode: str = "json",
) -> tuple[float, float]:
    t0 = time.perf_counter()
    r_res = run_cli(rust_bin, args)
    t_rust = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    b_res = run_cli(blood_bin, args)
    t_blood = (time.perf_counter() - t1) * 1000.0

    if r_res.returncode != expect_code:
        raise AssertionError(
            f"[{name}] Rust exit={r_res.returncode}, expected {expect_code}\nstderr={r_res.stderr}"
        )
    if b_res.returncode != expect_code:
        raise AssertionError(
            f"[{name}] Blood exit={b_res.returncode}, expected {expect_code}\nstderr={b_res.stderr}"
        )

    if expect_code != 0:
        assert b_res.stderr.strip(), f"[{name}] Blood produced empty stderr on error"
        return t_rust, t_blood

    if mode == "json":
        r_lines = r_res.stdout.strip().splitlines()
        b_lines = b_res.stdout.strip().splitlines()
        if len(r_lines) != len(b_lines):
            raise AssertionError(
                f"[{name}] line count differs (Rust={len(r_lines)} vs Blood={len(b_lines)})\n"
                f"Rust:\n{r_res.stdout}\nBlood:\n{b_res.stdout}"
            )
        r_obj = json.loads(r_res.stdout)
        b_obj = json.loads(b_res.stdout)
        if r_obj != b_obj:
            raise AssertionError(
                f"[{name}] JSON mismatch!\n"
                f"Rust:  {json.dumps(r_obj, indent=2, sort_keys=True)}\n"
                f"Blood: {json.dumps(b_obj, indent=2, sort_keys=True)}"
            )
        # Also verify exact byte-for-byte JSON parity!
        if r_res.stdout != b_res.stdout:
            raise AssertionError(
                f"[{name}] JSON formatting/key-order mismatch!\n"
                f"Rust:  {r_res.stdout!r}\nBlood: {b_res.stdout!r}"
            )
    elif mode == "text":
        if r_res.stdout != b_res.stdout:
            raise AssertionError(
                f"[{name}] text output mismatch!\n"
                f"--- Rust ---\n{r_res.stdout}\n--- Blood ---\n{b_res.stdout}"
            )

    return t_rust, t_blood


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--blood", required=True)
    parser.add_argument("--rust", required=True)
    opts = parser.parse_args()

    passed = 0
    timings: list[tuple[str, float, float]] = []

    def check(name: str, args: list[str], expect_code: int = 0, mode: str = "json") -> None:
        nonlocal passed
        tr, tb = assert_parity(name, opts.rust, opts.blood, args, expect_code, mode)
        passed += 1
        timings.append((name, tr, tb))
        print(f"  PASS {name} (rust={tr:.1f}ms, blood={tb:.1f}ms)")

    # 1. Standard odoo.conf host paths
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        addons = tmp / "custom_addons"
        odoo_src = tmp / "odoo"
        write_file(odoo_src / "odoo/release.py", "version_info = (18, 0, 0, 'final', 0, '')\n")
        write_file(addons / "my_mod/__manifest__.py", "{'name': 'My Mod', 'version': '18.0.1.0.0', 'depends': ['base']}\n")
        (odoo_src / "addons").mkdir(parents=True)
        write_file(tmp / "odoo.conf", f"[options]\naddons_path = {addons},{odoo_src / 'addons'}\n")

        check("env_odoo_conf_compact", ["--root", str(addons), "env"])
        check("env_odoo_conf_pretty", ["--root", str(addons), "--format", "json", "env"])
        check("env_odoo_conf_text", ["--root", str(addons), "--format", "text", "env"], mode="text")

    # 2. Doodba /opt/odoo/auto/addons container remapping + symlinks
    with tempfile.TemporaryDirectory() as td:
        dr = Path(td)
        auto_addons = dr / "odoo/auto/addons"
        auto_addons.mkdir(parents=True)
        core = dr / "odoo/custom/src/odoo"
        write_file(core / "odoo/release.py", "version_info = (20, 0, 0, 'final', 0, '')\n")
        write_file(core / "odoo/addons/base/__manifest__.py", "{'name': 'Base', 'version': '20.0.1.0.0', 'depends': []}\n")
        repo = dr / "odoo/custom/src/my-repo"
        write_file(repo / "agent_core/__manifest__.py", "{'name': 'Agent Core', 'version': '20.0.1.0.0', 'depends': ['base']}\n")
        os.symlink(repo / "agent_core", auto_addons / "agent_core")
        os.symlink(core / "odoo/addons/base", auto_addons / "base")
        write_file(dr / "odoo/auto/odoo.conf", "[options]\naddons_path = /opt/odoo/auto/addons\n")

        check("env_doodba_remap_json", ["--root", str(repo), "env"])
        check("env_doodba_remap_text", ["--root", str(repo), "--format", "text", "env"], mode="text")
        check("deps_doodba_symlink_universe", ["--root", str(repo), "deps", "agent_core", "--with-universe"])

    # 3. Doodba addons.yaml ignoring commented enterprise + enterprise_present_inactive
    with tempfile.TemporaryDirectory() as td:
        dr = Path(td)
        src = dr / "odoo/custom/src"
        write_file(src / "addons.yaml", '# enterprise:\n#   - "*"\nmy-addons:\n  - "*"\n')
        write_file(src / "my-addons/mod_a/__manifest__.py", "{'name': 'Mod A', 'version': '16.0.1.0.0'}\n")
        (src / "enterprise/ent_mod").mkdir(parents=True)
        write_file(src / "odoo/odoo/release.py", "version_info = (16, 0, 0, 'final', 0, '')\n")
        (src / "odoo/addons").mkdir(parents=True)

        check("env_doodba_addons_yaml_json", ["--root", str(src / "my-addons"), "env"])
        check("env_doodba_addons_yaml_text", ["--root", str(src / "my-addons"), "--format", "text", "env"], mode="text")

    # 4. Discrepancies: release_vs_manifest (>10 offenders) + release_vs_branch
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        odoo_src = tmp / "odoo"
        write_file(odoo_src / "odoo/release.py", "version_info = (20, 0, 0, 'final', 0, '')\n")
        repo = tmp / "repo"
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "18.0"], check=True)
        for idx in range(12):
            write_file(
                repo / f"old_{idx:02d}/__manifest__.py",
                f"{{'name': 'Old {idx}', 'version': '18.0.1.{idx}.0', 'depends': ['base']}}\n",
            )
        check("env_discrepancies_json", ["--root", str(repo), "--odoo-src", str(odoo_src), "env"])
        check("env_discrepancies_text", ["--root", str(repo), "--odoo-src", str(odoo_src), "--format", "text", "env"], mode="text")

    # 5. Missing release.py warning (fallback_local)
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td) / "lonely"
        write_file(repo / "demo_mod/__manifest__.py", "{'name': 'Demo', 'version': '19.0.1.0.0'}\n")
        check("env_fallback_missing_core", ["--root", str(repo), "env"])

    # 6. odools.toml discovery
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        odoo_src = tmp / "odoo_core"
        write_file(odoo_src / "odoo/release.py", "version_info = (19, 0, 0, 'final', 0, '')\n")
        (odoo_src / "addons").mkdir(parents=True)
        (odoo_src / "odoo/addons").mkdir(parents=True)
        extra = tmp / "extra_addons"
        write_file(extra / "x_mod/__manifest__.py", "{'name': 'X', 'version': '19.0.1.0.0'}\n")
        write_file(
            tmp / "odools.toml",
            '[[config]]\nname = "default"\nodoo_path = "odoo_core"\naddons_paths = [\n    "extra_addons",\n]\n',
        )
        check("env_odools_toml", ["--root", str(extra), "env"])

    # 7. Deps: topological closure, fixed-point bridges (bool + list), missing deps, reverse deps, installable: False
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        write_file(root / "base/__manifest__.py", "{'name': 'Base', 'version': '20.0.1.0.0', 'depends': []}\n")
        write_file(root / "sale/__manifest__.py", "{'name': 'Sale', 'version': '20.0.1.0.0', 'depends': ['base']}\n")
        write_file(root / "stock/__manifest__.py", "{'name': 'Stock', 'version': '20.0.1.0.0', 'depends': ['base']}\n")
        write_file(
            root / "sale_stock/__manifest__.py",
            "{'name': 'Sale Stock', 'version': '20.0.1.0.0', 'depends': ['sale', 'stock'], 'auto_install': True}\n",
        )
        write_file(
            root / "stock_bridge/__manifest__.py",
            "{'name': 'Stock Bridge', 'version': '20.0.1.0.0', 'depends': ['sale_stock'], 'auto_install': ['sale', 'sale_stock']}\n",
        )
        write_file(
            root / "custom_app/__manifest__.py",
            "# multi-line manifest\n{\n  'name': 'Custom ' 'App',\n  'version': '20.0.2.0.0',\n  'depends': ('sale', 'stock', 'ghost_mod'),\n}\n",
        )
        write_file(root / "custom_ext/__manifest__.py", "{'name': 'Ext', 'version': '20.0.1.0.0', 'depends': ['custom_app']}\n")
        write_file(root / "custom_leaf/__manifest__.py", "{'name': 'Leaf', 'version': '20.0.1.0.0', 'depends': ['custom_ext']}\n")
        write_file(root / "unrelated/__manifest__.py", "{'name': 'Unrelated', 'depends': ['base']}\n")
        write_file(root / "disabled_mod/__manifest__.py", "{'name': 'Disabled', 'depends': ['custom_app'], 'installable': False}\n")

        base_args = ["--root", str(root), "--addons-path", str(root)]
        check("deps_compact_default", [*base_args, "deps", "custom_app"])
        check("deps_pretty_with_universe", [*base_args, "--format", "json", "deps", "custom_app", "--with-universe"])
        check("deps_text", [*base_args, "--format", "text", "deps", "custom_app"], mode="text")
        check("deps_disabled_excluded", [*base_args, "deps", "disabled_mod"], expect_code=2)

    # 8. Dependency cycles without panicking
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        write_file(root / "mod_a/__manifest__.py", "{'name': 'A', 'depends': ['mod_b']}\n")
        write_file(root / "mod_b/__manifest__.py", "{'name': 'B', 'depends': ['mod_a']}\n")
        check("deps_cycle", ["--root", str(root), "--addons-path", str(root), "deps", "mod_a", "--with-universe"])

    # 9. CLI error handling & exit code parity
    check("cli_bad_subcommand", ["no-such-command"], expect_code=2)
    check("cli_bad_root", ["--root", "/nonexistent_odoo_inspect_root_xyz", "env"], expect_code=2)
    check("cli_sarif_rejected_on_env", ["--format", "sarif", "env"], expect_code=2)

    print(f"\nALL {passed} E2E PARITY CHECKS PASSED (100% byte-identical JSON & text output)!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
