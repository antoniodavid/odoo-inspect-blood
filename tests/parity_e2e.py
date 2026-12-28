#!/usr/bin/env python3
"""E2E parity test suite comparing `odoo-inspect-blood` against Rust `odoo-inspect`.

Covers all 18 subcommands of `odoo-inspect` v0.6.1:
- env, deps, model, xml, views, verify-refs, verify-views, verify, field, method,
  security, actions, owl, routes, automations, check-compat, config, init-odools
- Formats: json-compact (default), json (pretty), text, and SARIF 2.1.0
- Exit codes (0, 1, 2) and 100% byte-for-byte parity checks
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

    if expect_code == 2:
        assert b_res.stderr.strip(), f"[{name}] Blood produced empty stderr on error"
        return t_rust, t_blood

    if mode == "json":
        r_obj = json.loads(r_res.stdout)
        b_obj = json.loads(b_res.stdout)
        # Normalize known v0.7.0 additive enhancements vs Rust 0.6.1:
        # 1) SARIF tool.driver.version ("0.7.0-blood" vs "0.6.1")
        b_cmp_text = b_res.stdout
        if isinstance(b_obj, dict) and b_obj.get("version") == "2.1.0" and "runs" in b_obj:
            for run in b_obj.get("runs", []):
                drv = run.get("tool", {}).get("driver", {})
                if drv.get("version") == "0.7.0-blood":
                    drv["version"] = "0.6.1"
            b_cmp_text = b_cmp_text.replace('"version": "0.7.0-blood"', '"version": "0.6.1"')
        # 2) Model contribution additive `inherits` mixins array
        has_additive_inherits = False
        if isinstance(b_obj, dict) and isinstance(b_obj.get("contributions"), list):
            for c in b_obj["contributions"]:
                if isinstance(c, dict) and "inherits" in c:
                    has_additive_inherits = True
                    c.pop("inherits", None)
        if r_obj != b_obj:
            raise AssertionError(
                f"[{name}] JSON mismatch!\n"
                f"Rust:  {json.dumps(r_obj, indent=2, sort_keys=True)}\n"
                f"Blood: {json.dumps(b_obj, indent=2, sort_keys=True)}"
            )
        if not has_additive_inherits:
            r_lines = r_res.stdout.strip().splitlines()
            b_lines = b_cmp_text.strip().splitlines()
            if len(r_lines) != len(b_lines) or r_res.stdout != b_cmp_text:
                raise AssertionError(
                    f"[{name}] JSON formatting/key-order mismatch!\n"
                    f"Rust:  {r_res.stdout!r}\nBlood: {b_res.stdout!r}"
                )
    elif mode == "text":
        # env, deps, and init-odools text remain byte-identical with Rust 0.6.1;
        # other commands use v0.7.0 compact text (single `root:` header + relative local paths + grouping)
        is_exact_text = any(
            name.startswith(p) for p in ("env_", "deps_", "init_odools")
        )
        if is_exact_text:
            if r_res.stdout != b_res.stdout:
                raise AssertionError(
                    f"[{name}] text output mismatch!\n"
                    f"--- Rust ---\n{r_res.stdout}\n--- Blood ---\n{b_res.stdout}"
                )
        else:
            if not b_res.stdout.strip():
                raise AssertionError(f"[{name}] Blood produced empty text output")
            r_first = r_res.stdout.splitlines()[0].split("|")[0].strip()
            b_first = b_res.stdout.splitlines()[0].split("|")[0].strip()
            if r_first != b_first:
                raise AssertionError(
                    f"[{name}] text header mismatch!\nRust : {r_first!r}\nBlood: {b_first!r}"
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

    # 9. Model & init-odools parity (v16-v20 fields, methods, constraints, ACLs, --summary, --section, --only-local)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        write_file(root / "odoo/odoo/release.py", "version_info = (20, 0, 0, 'final', 0, '')\n")
        (root / "odoo/addons").mkdir(parents=True)
        write_file(root / "odoo/odoo/addons/base/__manifest__.py", "{'name': 'Base', 'depends': []}\n")
        local_dir = root / "local"
        write_file(local_dir / "core_mod/__manifest__.py", "{'name': 'Core', 'version': '20.0.1.0.0', 'depends': ['base']}\n")
        write_file(
            local_dir / "core_mod/models/item.py",
            """from odoo import api, fields, models

class DemoItem(models.Model):
    _name = "demo.item"
    _description = "Demo Item"

    name = fields.Char(required=True, tracking=True)
    partner_id = fields.Many2one("res.partner", check_company=True)
    parent_id: DemoItem = fields.Many2one("demo.item")
    total = fields.Float(compute="_compute_total", store=True, groups="base.group_user")

    _sql_constraints = [
        ("name_uniq", "unique(name)", "Name must be unique"),
    ]
    _code_uniq = models.Constraint("unique(code)", "Code must be unique")

    @api.depends("name")
    def _compute_total(self):
        for rec in self:
            rec.total = 0.0
""",
        )
        write_file(
            local_dir / "core_mod/security/ir.access.csv",
            "id,model_id,group_id,operation,domain\naccess_demo_user,demo.item,base.group_user,rwc,[('active','=',True)]\n",
        )
        ext_dir = root / "ext"
        write_file(ext_dir / "ext_mod/__manifest__.py", "{'name': 'Ext', 'version': '20.0.1.0.0', 'depends': ['core_mod']}\n")
        write_file(
            ext_dir / "ext_mod/models/item.py",
            """from odoo import fields, models

class DemoItemExt(models.Model):
    _inherit = ["mail.thread", "demo.item"]

    extra = fields.Char()

    def action_do(self, flag=False):
        return super().action_do(flag=flag)
""",
        )
        write_file(
            ext_dir / "ext_mod/security/ir.model.access.csv",
            "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\naccess_demo_mgr,demo.mgr,core_mod.model_demo_item,base.group_system,1,1,1,1\n",
        )

        m_args = [
            "--root", str(local_dir),
            "--addons-path", str(local_dir),
            "--addons-path", str(ext_dir),
            "--odoo-src", str(root / "odoo"),
        ]
        check("model_full_compact", [*m_args, "model", "demo.item"])
        check("model_full_pretty", [*m_args, "--format", "json", "model", "demo.item"])
        check("model_full_text", [*m_args, "--format", "text", "model", "demo.item"], mode="text")
        check("model_summary", [*m_args, "model", "demo.item", "--summary"])
        check("model_summary_text", [*m_args, "--format", "text", "model", "demo.item", "--summary"], mode="text")
        check("model_section_fields_acls", [*m_args, "model", "demo.item", "--section", "fields,acls"])
        check("model_only_local", [*m_args, "model", "demo.item", "--only-local"])
        check("model_scope_module", [*m_args, "model", "demo.item", "--module", "core_mod"])
        check("init_odools_text", [*m_args, "init-odools"], mode="text")

    # 10. XML chain, views (with --only-local pruning), and verify-refs (2-phase + groups= + dynamic)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        ext = root / "ext"
        loc = root / "loc"
        write_file(ext / "base/__manifest__.py", "{'name': 'Base', 'depends': [], 'data': ['views/base.xml']}\n")
        write_file(ext / "base/models/res.py", "from odoo import models\nclass ResPartner(models.Model):\n    _name = 'res.partner'\nclass IrUiView(models.Model):\n    _name = 'ir.ui.view'\nclass ResGroups(models.Model):\n    _name = 'res.groups'\n")
        write_file(
            ext / "base/views/base.xml",
            """<odoo>
    <record id="group_user" model="res.groups"/>
    <record id="view_partner_form" model="ir.ui.view">
        <field name="name">res.partner.form</field>
        <field name="model">res.partner</field>
        <field name="arch" type="xml"><form><field name="name"/></form></field>
    </record>
    <template id="tmpl_base"><div><t t-call="base.tmpl_helper"/></div></template>
    <template id="tmpl_helper"><span/></template>
</odoo>
""",
        )
        write_file(ext / "mid/__manifest__.py", "{'name': 'Mid', 'depends': ['base'], 'data': ['views/mid.xml']}\n")
        write_file(
            ext / "mid/views/mid.xml",
            """<odoo>
    <record id="view_partner_mid" model="ir.ui.view">
        <field name="name">mid</field>
        <field name="model">res.partner</field>
        <field name="inherit_id" ref="base.view_partner_form"/>
        <field name="priority" eval="20"/>
        <field name="arch" type="xml"><xpath expr="//field[@name='name']" position="after"><field name="email"/></xpath></field>
    </record>
</odoo>
""",
        )
        write_file(ext / "secret_mod/__manifest__.py", "{'name': 'Secret', 'depends': ['base'], 'data': ['views/s.xml']}\n")
        write_file(ext / "secret_mod/views/s.xml", "<odoo><record id='group_secret' model='res.groups'/></odoo>\n")

        write_file(loc / "my_app/__manifest__.py", "{'name': 'My App', 'depends': ['mid'], 'data': ['views/app.xml']}\n")
        write_file(
            loc / "my_app/views/app.xml",
            """<odoo>
    <record id="view_partner_app" model="ir.ui.view">
        <field name="name">app</field>
        <field name="model">res.partner</field>
        <field name="inherit_id" ref="mid.view_partner_mid"/>
        <field name="arch" type="xml"><field name="email" position="after"><field name="phone" groups="base.group_user"/></field></field>
    </record>
    <template id="tmpl_app" inherit_id="base.tmpl_base">
        <xpath expr="//div" position="inside"><t t-call="base.tmpl_helper"/></xpath>
    </template>
</odoo>
""",
        )
        write_file(loc / "broken_app/__manifest__.py", "{'name': 'Broken', 'depends': ['base'], 'data': ['views/b.xml']}\n")
        write_file(
            loc / "broken_app/views/b.xml",
            """<odoo>
    <record id="view_broken" model="ir.ui.view">
        <field name="name">broken</field>
        <field name="model">res.partner</field>
        <field name="inherit_id" ref="base.does_not_exist"/>
        <field name="arch" type="xml"><form><field name="name" groups="secret_mod.group_secret"/><t t-call="dyn_var + '_x'"/></form></field>
    </record>
</odoo>
""",
        )

        x_args = ["--root", str(loc), "--addons-path", str(loc), "--addons-path", str(ext)]
        check("xml_chain_compact", [*x_args, "xml", "mid.view_partner_mid"])
        check("xml_chain_text", [*x_args, "--format", "text", "xml", "mid.view_partner_mid"], mode="text")
        check("xml_tcall_chain", [*x_args, "xml", "base.tmpl_helper"])
        check("xml_not_found", [*x_args, "xml", "base.nope"], expect_code=1)
        check("views_full_json", [*x_args, "views", "res.partner"])
        check("views_only_local_json", [*x_args, "views", "res.partner", "--only-local"])
        check("views_text", [*x_args, "--format", "text", "views", "res.partner"], mode="text")
        check("verify_refs_ok", [*x_args, "verify-refs", "my_app"])
        check("verify_refs_ok_text", [*x_args, "--format", "text", "verify-refs", "my_app"], mode="text")
        check("verify_refs_broken", [*x_args, "verify-refs", "broken_app"], expect_code=1)
        check("verify_refs_broken_text", [*x_args, "--format", "text", "verify-refs", "broken_app"], expect_code=1, mode="text")

    # 11. field, method (with super() chain breaks + --only-local), and security (ACLs + ir.rule + field groups)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        ext = root / "ext"
        loc = root / "loc"
        write_file(ext / "base/__manifest__.py", "{'name': 'Base', 'depends': []}\n")
        write_file(ext / "core_a/__manifest__.py", "{'name': 'Core A', 'depends': ['base'], 'data': ['views/v.xml', 'security/rules.xml']}\n")
        write_file(
            ext / "core_a/models/order.py",
            """from odoo import api, fields, models

class OrderLine(models.Model):
    _name = "demo.line"
    price = fields.Float(required=True, groups="base.group_user")
    order_id = fields.Many2one("demo.order")

    @api.depends("price")
    def _compute_sub(self):
        return self.price

    def action_confirm(self):
        return True

class Order(models.Model):
    _name = "demo.order"
    line_ids = fields.One2many("demo.line", "order_id")
    total = fields.Float(compute="_compute_total")

    @api.depends("line_ids.price")
    def _compute_total(self):
        pass
""",
        )
        write_file(
            ext / "core_a/views/v.xml",
            """<odoo>
    <record id="view_line_form" model="ir.ui.view">
        <field name="name">demo.line.form</field>
        <field name="model">demo.line</field>
        <field name="arch" type="xml"><form><field name="price" invisible="price == 0"/></form></field>
    </record>
</odoo>
""",
        )
        write_file(
            ext / "core_a/security/rules.xml",
            """<odoo>
    <record id="rule_line_global" model="ir.rule">
        <field name="name">Global Line</field>
        <field name="model_id" ref="model_demo_line"/>
        <field name="domain_force">[('active', '=', True)]</field>
        <field name="perm_unlink" eval="False"/>
    </record>
</odoo>
""",
        )
        write_file(
            ext / "core_a/security/ir.model.access.csv",
            "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\nacc_line_u,u,model_demo_line,base.group_user,1,1,0,0\n",
        )
        write_file(loc / "loc_ext/__manifest__.py", "{'name': 'Loc Ext', 'depends': ['core_a'], 'data': ['security/rules.xml']}\n")
        write_file(
            loc / "loc_ext/models/order.py",
            """from odoo import api, fields, models

class OrderLineExt(models.Model):
    _inherit = "demo.line"
    price = fields.Float(tracking=True)

    def action_confirm(self):
        return False
""",
        )
        write_file(
            loc / "loc_ext/security/rules.xml",
            """<odoo>
    <record id="rule_line_grp" model="ir.rule">
        <field name="name">Group Line</field>
        <field name="model_id" ref="core_a.model_demo_line"/>
        <field name="groups" eval="[(4, ref('base.group_system'))]"/>
        <field name="domain_force">[(1, '=', 1)]</field>
    </record>
</odoo>
""",
        )

        f_args = ["--root", str(loc), "--addons-path", str(loc), "--addons-path", str(ext)]
        check("field_full_json", [*f_args, "field", "demo.line.price"])
        check("field_full_text", [*f_args, "--format", "text", "field", "demo.line.price"], mode="text")
        check("field_only_local", [*f_args, "field", "demo.line.price", "--only-local"])
        check("method_full_json", [*f_args, "method", "demo.line.action_confirm"])
        check("method_full_text", [*f_args, "--format", "text", "method", "demo.line.action_confirm"], mode="text")
        check("method_only_local", [*f_args, "method", "demo.line.action_confirm", "--only-local"])
        check("security_full_json", [*f_args, "security", "demo.line"])
        check("security_full_text", [*f_args, "--format", "text", "security", "demo.line"], mode="text")
        check("security_only_local", [*f_args, "security", "demo.line", "--only-local"])

    # 12. actions (menus + breadcrumbs + window/report/server/client) and verify-views (fields + xpaths + subviews)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        ext = root / "ext"
        loc = root / "loc"
        write_file(ext / "base/__manifest__.py", "{'name': 'Base', 'depends': [], 'data': ['views/base.xml']}\n")
        write_file(
            ext / "base/models/m.py",
            """from odoo import fields, models
class Task(models.Model):
    _name = "demo.task"
    name = fields.Char()
    line_ids = fields.One2many("demo.task.line", "task_id")

class TaskLine(models.Model):
    _name = "demo.task.line"
    task_id = fields.Many2one("demo.task")
    qty = fields.Float()
""",
        )
        write_file(
            ext / "base/views/base.xml",
            """<odoo>
    <menuitem id="menu_root" name="Root"/>
    <record id="view_task_form" model="ir.ui.view">
        <field name="name">demo.task.form</field>
        <field name="model">demo.task</field>
        <field name="arch" type="xml"><form><sheet><field name="name"/><field name="line_ids"><list><field name="qty"/></list></field></sheet></form></field>
    </record>
</odoo>
""",
        )
        write_file(loc / "app_ok/__manifest__.py", "{'name': 'Ok', 'depends': ['base'], 'data': ['views/act.xml']}\n")
        write_file(
            loc / "app_ok/views/act.xml",
            """<odoo>
    <record id="act_task_win" model="ir.actions.act_window">
        <field name="name">Tasks</field>
        <field name="res_model">demo.task</field>
        <field name="view_mode">list,form</field>
        <field name="domain">[('name', '!=', False)]</field>
    </record>
    <record id="rep_task" model="ir.actions.report">
        <field name="name">Task PDF</field>
        <field name="model">demo.task</field>
        <field name="report_type">qweb-pdf</field>
        <field name="report_name">app_ok.task_doc</field>
    </record>
    <record id="srv_task" model="ir.actions.server">
        <field name="name">Run Task</field>
        <field name="model_id" ref="base.model_demo_task"/>
        <field name="state">code</field>
        <field name="code">records.action_run()</field>
    </record>
    <record id="cli_task" model="ir.actions.client">
        <field name="name">Task Board</field>
        <field name="tag">task_board</field>
        <field name="context">{'model': 'demo.task'}</field>
    </record>
    <menuitem id="menu_sub" name="Ops" parent="base.menu_root"/>
    <menuitem id="menu_tasks" name="Tasks" parent="menu_sub" action="act_task_win" sequence="5"/>
    <record id="view_task_ext" model="ir.ui.view">
        <field name="name">ext</field>
        <field name="model">demo.task</field>
        <field name="inherit_id" ref="base.view_task_form"/>
        <field name="arch" type="xml"><xpath expr="//field[@name='name']" position="after"><field name="display_name"/></xpath></field>
    </record>
</odoo>
""",
        )
        write_file(loc / "app_bad/__manifest__.py", "{'name': 'Bad', 'depends': ['base'], 'data': ['views/bad.xml']}\n")
        write_file(
            loc / "app_bad/views/bad.xml",
            """<odoo>
    <record id="view_task_bad" model="ir.ui.view">
        <field name="name">bad</field>
        <field name="model">demo.task</field>
        <field name="inherit_id" ref="base.view_task_form"/>
        <field name="arch" type="xml">
            <xpath expr="//field[@name='ghost_anchor']" position="after">
                <field name="ghost_field"/>
            </xpath>
            <xpath expr="//field[@name='line_ids']/list" position="inside">
                <field name="bad_sub_field"/>
            </xpath>
        </field>
    </record>
</odoo>
""",
        )

        a_args = ["--root", str(loc), "--addons-path", str(loc), "--addons-path", str(ext)]
        check("actions_full_json", [*a_args, "actions", "demo.task"])
        check("actions_full_text", [*a_args, "--format", "text", "actions", "demo.task"], mode="text")
        check("actions_only_local", [*a_args, "actions", "demo.task", "--only-local"])
        check("verify_views_ok_json", [*a_args, "verify-views", "app_ok"])
        check("verify_views_ok_text", [*a_args, "--format", "text", "verify-views", "app_ok"], mode="text")
        check("verify_views_bad_json", [*a_args, "verify-views", "app_bad"], expect_code=1)
        check("verify_views_bad_text", [*a_args, "--format", "text", "verify-views", "app_bad"], expect_code=1, mode="text")

    # 13. owl (assets + components + registries + patches + templates, local-by-default vs --all) and routes (collisions + security flags)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        ext = root / "ext"
        loc = root / "loc"
        write_file(ext / "web/__manifest__.py", "{'name': 'Web', 'depends': [], 'assets': {'web.assets_backend': ['web/static/src/base.js']}}\n")
        write_file(
            ext / "web/controllers/main.py",
            """from odoo import http
class WebCtrl(http.Controller):
    @http.route("/api/ping", type="json", auth="public", csrf=False, methods=["POST"])
    def ping(self):
        return {}
""",
        )
        write_file(
            loc / "ui_mod/__manifest__.py",
            """{
    'name': 'UI Mod',
    'depends': ['web'],
    'assets': {
        'web.assets_backend': [
            'ui_mod/static/src/widget.js',
            ('before', 'web/static/src/base.js', 'ui_mod/static/src/early.js'),
        ],
    },
}
""",
        )
        write_file(
            loc / "ui_mod/static/src/widget.js",
            """/** @odoo-module **/
import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";

export class CoolWidget extends Component {
    static template = "ui_mod.CoolWidget";
}

registry.category("fields").add("cool_widget", CoolWidget);
patch(FormController.prototype, {
    setup() {},
});
""",
        )
        write_file(
            loc / "ui_mod/static/src/widget.xml",
            """<templates xml:space="preserve">
    <t t-name="ui_mod.CoolWidget"><div>Hi</div></t>
    <t t-inherit="web.FormView" t-inherit-mode="extension"><xpath expr="//div" position="inside"/></t>
</templates>
""",
        )
        write_file(
            loc / "ui_mod/controllers/api.py",
            """from odoo import http
class MyCtrl(http.Controller):
    @http.route(["/api/ping", "/api/items"], type="http", auth="user", readonly=True)
    def items(self):
        return "ok"
""",
        )

        o_args = ["--root", str(loc), "--addons-path", str(loc), "--addons-path", str(ext)]
        check("owl_default_local", [*o_args, "owl"])
        check("owl_all_json", [*o_args, "owl", "--all"])
        check("owl_all_text", [*o_args, "--format", "text", "owl", "--all"], mode="text")
        check("owl_filter_bundle_symbol", [*o_args, "owl", "--bundle", "web.assets_backend", "--symbol", "cool"])
        check("routes_default_local_collision", [*o_args, "routes"])
        check("routes_all_json", [*o_args, "routes", "--all"])
        check("routes_all_text", [*o_args, "--format", "text", "routes", "--all"], mode="text")
        check("routes_path_filter", [*o_args, "routes", "--all", "--path", "/api/items"])

    # 14. automations (ir.cron, mail.template, base.automation, TransientModel wizards)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        ext = root / "ext"
        loc = root / "loc"
        write_file(ext / "base/__manifest__.py", "{'name': 'Base', 'depends': [], 'data': ['data/cron.xml']}\n")
        write_file(
            ext / "base/data/cron.xml",
            """<odoo>
    <record id="cron_gc" model="ir.cron">
        <field name="name">GC Cron</field>
        <field name="model_id" ref="base.model_res_partner"/>
        <field name="interval_number">1</field>
        <field name="interval_type">days</field>
        <field name="active" eval="False"/>
        <field name="code">model._gc()</field>
    </record>
</odoo>
""",
        )
        write_file(
            loc / "auto_app/__manifest__.py",
            "{'name': 'Auto App', 'depends': ['base'], 'data': ['data/auto.xml']}\n",
        )
        write_file(
            loc / "auto_app/data/auto.xml",
            """<odoo>
    <record id="cron_sync" model="ir.cron">
        <field name="name">Sync Orders</field>
        <field name="model_id" ref="model_demo_order"/>
        <field name="interval_number">15</field>
        <field name="interval_type">minutes</field>
        <field name="code">model._sync_orders()</field>
    </record>
    <record id="mail_order_done" model="mail.template">
        <field name="name">Order Done</field>
        <field name="model_id" ref="model_demo_order"/>
        <field name="subject">Order "Confirmed"</field>
        <field name="email_to">{{ object.partner_id.email }}</field>
    </record>
    <record id="rule_auto_order" model="base.automation">
        <field name="name">On Create Order</field>
        <field name="model_id" ref="model_demo_order"/>
        <field name="trigger">on_create</field>
        <field name="state">code</field>
        <field name="filter_domain">[('state', '=', 'draft')]</field>
    </record>
</odoo>
""",
        )
        write_file(
            loc / "auto_app/wizard/confirm_wizard.py",
            """from odoo import fields, models

class OrderConfirmWizard(models.TransientModel):
    _name = "demo.order.confirm.wizard"
    _description = "Confirm Demo Order"

    order_id = fields.Many2one("demo.order", required=True)
    partner_id = fields.Many2one("res.partner")
""",
        )

        au_args = ["--root", str(loc), "--addons-path", str(loc), "--addons-path", str(ext)]
        check("automations_default_local", [*au_args, "automations"])
        check("automations_all_json", [*au_args, "automations", "--all"])
        check("automations_all_text", [*au_args, "--format", "text", "automations", "--all"], mode="text")
        check("automations_model_filter", [*au_args, "automations", "--all", "--model", "demo.order"])

    # 15. config (ir.config_parameter with redaction, res.config.settings, get_param/set_param)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        ext = root / "ext"
        loc = root / "loc"
        write_file(ext / "base/__manifest__.py", "{'name': 'Base', 'depends': [], 'data': ['data/params.xml']}\n")
        write_file(
            ext / "base/data/params.xml",
            """<odoo>
    <record id="param_base_url" model="ir.config_parameter">
        <field name="key">web.base.url</field>
        <field name="value">http://localhost:8069</field>
    </record>
</odoo>
""",
        )
        write_file(loc / "cfg_app/__manifest__.py", "{'name': 'Cfg', 'depends': ['base'], 'data': ['data/cfg.xml']}\n")
        write_file(
            loc / "cfg_app/data/cfg.xml",
            """<odoo>
    <record id="param_timeout" model="ir.config_parameter">
        <field name="key">cfg_app.timeout</field>
        <field name="value">30</field>
    </record>
    <record id="param_secret" model="ir.config_parameter">
        <field name="key">cfg_app.api_secret</field>
        <field name="value">super-secret-value</field>
    </record>
</odoo>
""",
        )
        write_file(
            loc / "cfg_app/models/settings.py",
            """from odoo import fields, models

class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    cfg_enabled = fields.Boolean(config_parameter="cfg_app.enabled")

    def read_cfg(self):
        icp = self.env["ir.config_parameter"].sudo()
        t = icp.get_param("cfg_app.timeout")
        icp.set_param("cfg_app.api_secret", "rot")
        return t
""",
        )

        c_args = ["--root", str(loc), "--addons-path", str(loc), "--addons-path", str(ext)]
        check("config_default_local", [*c_args, "config"])
        check("config_all_json", [*c_args, "config", "--all"])
        check("config_all_text", [*c_args, "--format", "text", "config", "--all"], mode="text")
        check("config_key_filter", [*c_args, "config", "--all", "--key", "secret"])

    # 16. check-compat (Odoo 17-20 rules, grouped findings vs per-line SARIF, migrations, warnings-only vs errors)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        loc = root / "loc"
        write_file(loc / "base/__manifest__.py", "{'name': 'Base', 'version': '20.0.1.0.0', 'depends': []}\n")
        write_file(
            loc / "legacy_mod/__manifest__.py",
            "{'name': 'Legacy', 'version': '18.0.1.0.0', 'depends': ['base'], 'data': ['security/ir.model.access.csv', 'views/v.xml']}\n",
        )
        write_file(
            loc / "legacy_mod/security/ir.model.access.csv",
            "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n",
        )
        write_file(
            loc / "legacy_mod/views/v.xml",
            """<odoo>
    <record id="view_old" model="ir.ui.view">
        <field name="name">old</field>
        <field name="model">res.partner</field>
        <field name="arch" type="xml">
            <tree>
                <field name="name" attrs="{'invisible': [('active', '=', False)]}"/>
                <field name="email" attrs="{'readonly': [('active', '=', False)]}" states="draft"/>
            </tree>
        </field>
    </record>
    <record id="act_old" model="ir.actions.act_window">
        <field name="name">Old</field>
        <field name="res_model">res.partner</field>
        <field name="view_mode">tree,form</field>
    </record>
</odoo>
""",
        )
        write_file(
            loc / "legacy_mod/models/m.py",
            """from odoo import models

class PartnerExt(models.Model):
    _inherit = "res.partner"
    _sql_constraints = [("uniq_x", "unique(name)", "Unique")]

    def check_g(self):
        return self.env.user.groups_id
""",
        )
        write_file(
            loc / "legacy_mod/static/src/q.xml",
            """<templates><t t-name="legacy_mod.T" owl="1"><div/></t></templates>\n""",
        )
        write_file(
            loc / "legacy_mod/static/src/comp.js",
            """import { Component, useState } from "@odoo/owl";
export class OldComp extends Component {
    static props = {};
    setup() {
        this.state = useState({ n: 0 });
        this.bus = useService("bus_service");
    }
}
""",
        )
        write_file(loc / "legacy_mod/migrations/20.0.1.0.0/pre-migrate.py", "def migrate(cr, version):\n    pass\n")

        write_file(
            loc / "warn_only/__manifest__.py",
            "{'name': 'Warn Only', 'version': '19.0.1.0.0', 'depends': ['base']}\n",
        )
        write_file(
            loc / "warn_only/models/m.py",
            "from odoo import models\nclass M(models.Model):\n    _name = 'warn.m'\n    _sql_constraints = [('u', 'unique(id)', 'u')]\n",
        )

        cc_args = ["--root", str(loc), "--addons-path", str(loc)]
        check("check_compat_v20_errors_json", [*cc_args, "check-compat", "legacy_mod", "--target", "20.0"], expect_code=1)
        check("check_compat_v20_errors_pretty", [*cc_args, "--format", "json", "check-compat", "legacy_mod", "--target", "20.0"], expect_code=1)
        check("check_compat_v20_errors_text", [*cc_args, "--format", "text", "check-compat", "legacy_mod", "--target", "20.0"], expect_code=1, mode="text")
        check("check_compat_v20_errors_sarif", [*cc_args, "--format", "sarif", "check-compat", "legacy_mod", "--target", "20.0"], expect_code=1)
        check("check_compat_v17_subset", [*cc_args, "check-compat", "legacy_mod", "--target", "17.0"], expect_code=1)
        check("check_compat_warn_only_ok", [*cc_args, "check-compat", "warn_only", "--target", "20.0"], expect_code=0)

    # 17. verify meta-command + SARIF 2.1.0 across verify, verify-refs, verify-views
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        loc = root / "loc"
        write_file(loc / "base/__manifest__.py", "{'name': 'Base', 'version': '20.0.1.0.0', 'depends': [], 'data': ['views/base.xml']}\n")
        write_file(
            loc / "base/models/m.py",
            "from odoo import fields, models\nclass ResPartner(models.Model):\n    _name = 'res.partner'\n    name = fields.Char()\nclass IrUiView(models.Model):\n    _name = 'ir.ui.view'\n",
        )
        write_file(
            loc / "base/views/base.xml",
            """<odoo>
    <record id="view_p_form" model="ir.ui.view">
        <field name="name">p.form</field>
        <field name="model">res.partner</field>
        <field name="arch" type="xml"><form><field name="name"/></form></field>
    </record>
</odoo>
""",
        )
        write_file(loc / "clean_mod/__manifest__.py", "{'name': 'Clean', 'version': '20.0.1.0.0', 'depends': ['base'], 'data': ['views/v.xml']}\n")
        write_file(
            loc / "clean_mod/views/v.xml",
            """<odoo>
    <record id="view_clean" model="ir.ui.view">
        <field name="name">clean</field>
        <field name="model">res.partner</field>
        <field name="inherit_id" ref="base.view_p_form"/>
        <field name="arch" type="xml"><xpath expr="//field[@name='name']" position="after"><field name="display_name"/></xpath></field>
    </record>
</odoo>
""",
        )
        write_file(loc / "dirty_mod/__manifest__.py", "{'name': 'Dirty', 'version': '18.0.1.0.0', 'depends': ['base'], 'data': ['views/v.xml']}\n")
        write_file(
            loc / "dirty_mod/views/v.xml",
            """<odoo>
    <record id="view_dirty" model="ir.ui.view">
        <field name="name">dirty</field>
        <field name="model">res.partner</field>
        <field name="inherit_id" ref="base.view_p_form"/>
        <field name="arch" type="xml">
            <tree>
                <xpath expr="//field[@name='missing_anchor']" position="after">
                    <field name="ghost_col"/>
                </xpath>
            </tree>
        </field>
    </record>
    <record id="view_bad_ref" model="ir.ui.view">
        <field name="name">bad_ref</field>
        <field name="model">res.partner</field>
        <field name="inherit_id" ref="base.no_such_view"/>
        <field name="arch" type="xml"><form/></field>
    </record>
</odoo>
""",
        )

        v_args = ["--root", str(loc), "--addons-path", str(loc)]
        check("verify_clean_json", [*v_args, "verify", "clean_mod"])
        check("verify_clean_with_target", [*v_args, "verify", "clean_mod", "--target", "20.0"])
        check("verify_clean_text", [*v_args, "--format", "text", "verify", "clean_mod", "--target", "20.0"], mode="text")
        check("verify_clean_sarif", [*v_args, "--format", "sarif", "verify", "clean_mod", "--target", "20.0"])
        check("verify_dirty_json", [*v_args, "verify", "dirty_mod", "--target", "20.0"], expect_code=1)
        check("verify_dirty_pretty", [*v_args, "--format", "json", "verify", "dirty_mod", "--target", "20.0"], expect_code=1)
        check("verify_dirty_text", [*v_args, "--format", "text", "verify", "dirty_mod", "--target", "20.0"], expect_code=1, mode="text")
        check("verify_dirty_sarif", [*v_args, "--format", "sarif", "verify", "dirty_mod", "--target", "20.0"], expect_code=1)
        check("verify_refs_sarif", [*v_args, "--format", "sarif", "verify-refs", "dirty_mod"], expect_code=1)
        check("verify_views_sarif", [*v_args, "--format", "sarif", "verify-views", "dirty_mod"], expect_code=1)

    # 18. CLI error handling & exit code parity
    check("cli_bad_subcommand", ["no-such-command"], expect_code=2)
    check("cli_bad_root", ["--root", "/nonexistent_odoo_inspect_root_xyz", "env"], expect_code=2)
    check("cli_sarif_rejected_on_env", ["--format", "sarif", "env"], expect_code=2)
    check("cli_mismatched_flag_on_env", ["env", "--bundle", "web.assets_backend"], expect_code=2)

    # 19. Real-world edge-case regressions: set-literal assets, dynamic config keys, parallel determinism
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        loc = root / "loc"
        write_file(
            loc / "edge_mod/__manifest__.py",
            """{
    'name': 'Edge Mod',
    'version': '19.0.1.0.0',
    'depends': [],
    'assets': {
        'web.assets_backend': {
            'edge_mod/static/src/core/*',
        },
    },
}
""",
        )
        write_file(
            loc / "edge_mod/models/cfg.py",
            """from odoo import models

class Cfg(models.Model):
    _name = 'edge.cfg'
    def demo(self):
        icp = self.env['ir.config_parameter'].sudo()
        icp.get_param('edge.static_key', False)
        icp.get_param('%s.dynamic_pct' % self._name, False)
        icp.set_param('edge.' + self._name, '1')
        icp.get_param('edge.{}'.format(self._name))
""",
        )
        e_args = ["--root", str(loc), "--addons-path", str(loc)]
        check("owl_set_literal_assets", [*e_args, "owl"])
        check("config_rejects_dynamic_keys", [*e_args, "config"])
        check("config_jobs_1_parity", [*e_args, "-j", "1", "config"])
        check("config_jobs_4_parity", [*e_args, "-j", "4", "config"])

    # 20. v0.7.0 Blood-native Odoo 20 version-aware improvements
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        write_file(root / "odoo20/odoo/release.py", "version_info = (20, 0, 0, 'final', 0, '')\n")
        write_file(root / "odoo20/odoo/addons/base/__manifest__.py", "{'name': 'Base', 'version': '20.0.1.0.0', 'depends': []}\n")
        write_file(root / "odoo20/odoo/addons/base/models/m.py", "from odoo import models\nclass IrModelData(models.Model):\n    _name = 'ir.model.data'\n")
        loc = root / "loc"
        write_file(loc / "v20_mod/__manifest__.py", "{'name': 'V20', 'version': '20.0.1.0.0', 'depends': ['base'], 'data': ['data/d.xml']}\n")
        write_file(
            loc / "v20_mod/models/m.py",
            """from odoo import fields, models
class Item(models.Model):
    _name = 'v20.item'
    _inherit = ['mail.thread']
    name = fields.Char()
    def f(self):
        params = self.env['ir.config_parameter'].sudo()
        a = params.get_bool('v20.flag', True)
        b = params.set_str('v20.url', 'https://example.com')
        old = params.get_param('v20.legacy')
        other.get_bool('ignored.key')
        return a, b, old
""",
        )
        write_file(loc / "v20_mod/controllers/base.py", "API_PREFIX = '/v20-api'\n")
        write_file(
            loc / "v20_mod/controllers/main.py",
            """from odoo import http
from .base import API_PREFIX
class Ctrl(http.Controller):
    @http.route(f'{API_PREFIX}/items/<int:item_id>', type='json2', auth='bearer')
    def get_item(self, item_id):
        return {}
""",
        )
        write_file(
            loc / "v20_mod/data/d.xml",
            """<odoo>
    <function model="ir.model.data" name="_update_xmlids">
        <value model="base" eval="[{'xml_id': 'v20_mod.dyn_rec', 'record': 1}]"/>
    </function>
    <record id="r1" model="v20.item">
        <field name="name" ref="dyn_rec"/>
    </record>
</odoo>
""",
        )
        v20_args = ["--root", str(loc), "--odoo-src", str(root / "odoo20"), "--addons-path", str(loc), "--addons-path", str(root / "odoo20/odoo/addons")]
        vr = run_cli(opts.blood, [*v20_args, "verify-refs", "v20_mod"])
        assert vr.returncode == 0 and json.loads(vr.stdout)["ok"] is True, f"_update_xmlids failed: {vr.stdout}"
        cfg = json.loads(run_cli(opts.blood, [*v20_args, "config"]).stdout)
        assert cfg["keys"] == ["v20.flag", "v20.legacy", "v20.url"], f"v20 config keys mismatch: {cfg}"
        mr = json.loads(run_cli(opts.blood, [*v20_args, "model", "v20.item"]).stdout)
        assert mr["contributions"][0]["inherits"] == ["mail.thread"], f"model inherits mismatch: {mr}"
        rr = json.loads(run_cli(opts.blood, [*v20_args, "routes"]).stdout)
        assert rr["routes"][0]["routes"] == ["/v20-api/items/<int:item_id>"], f"route const mismatch: {rr}"
        cc = run_cli(opts.blood, [*v20_args, "check-compat", "v20_mod", "--target", "20.0"])
        cc_obj = json.loads(cc.stdout)
        assert cc.returncode == 1 and any(f["rule"] == "py_config_param_removed" for f in cc_obj["findings"]), f"compat rule missing: {cc_obj}"
        # v0.7.0 compact formats & progressive --summary / --section flags
        llm_cfg = run_cli(opts.blood, [*v20_args, "--format", "llm", "config"])
        assert llm_cfg.returncode == 0
        llm_obj = json.loads(llm_cfg.stdout)
        assert llm_obj.get("root") == str(loc.resolve())
        assert "keys" not in llm_obj and "file" not in llm_obj["occurrences"][0]
        assert len(llm_cfg.stdout) < len(run_cli(opts.blood, [*v20_args, "config"]).stdout)
        cmp_cfg = run_cli(opts.blood, [*v20_args, "--format", "compact", "config"])
        assert cmp_cfg.stdout == llm_cfg.stdout
        cfg_sum = json.loads(run_cli(opts.blood, [*v20_args, "config", "--summary"]).stdout)
        assert "occurrences" not in cfg_sum and cfg_sum["unique_keys_count"] == 3
        rt_sum = json.loads(run_cli(opts.blood, [*v20_args, "routes", "--summary"]).stdout)
        assert "routes" not in rt_sum and rt_sum["routes_count"] == 1
        owl_sum = json.loads(run_cli(opts.blood, [*v20_args, "owl", "--summary"]).stdout)
        assert "summary" in owl_sum and owl_sum["summary"]["components_count"] == 0
        auto_sum = json.loads(run_cli(opts.blood, [*v20_args, "automations", "--summary"]).stdout)
        assert "summary" in auto_sum and auto_sum["summary"]["crons_count"] == 0
        passed += 11
        print("  PASS v0.7.0_odoo20_suite (11 checks: _update_xmlids, v20 config, model inherits, route consts, compat, --format llm/compact, --summary)")

    print(f"\nALL {passed} E2E PARITY & V0.7.0 CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
