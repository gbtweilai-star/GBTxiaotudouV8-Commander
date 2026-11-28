# -*- coding: utf-8 -*-
"""pro_director（职业导演）接入判据 —— 七步法第七步挂点。

为什么有：接外部件最容易的失败不是「接不上」，而是**接上了、后来悄悄坏了没人知道**。
本仓原话「判据不抓错，就是装饰」—— 本件带真植入负控。

判据五条（镜像 test_vlx_flow_intake.py 模板）：
  1. **钢印**：pro_director.py 文档字符串里写清接自哪个上游
     （HBAI-Ltd/Toonflow-app · MIT · 22,906★，只蒸思想不搬代码）
  2. **三处齐**：caps_registry.py 登记 + api.py 分派分支
  3. **真跑闭环**：走唯一门（api._run_benign）真调
     plan（带 idea 出 8 步计划）→ check（规则五条 + 上游文件存在性）
  4. **负控**：未列出的 op 必须 fail-closed（unknown_op + known 列表）
  5. **触手登记**：gateway-llm 四件资产必须登记在 asset_bindings.json
     且 tentacle-links.json 里 gateway_llm 触手在位（主人令「所有连接使用触手实现」）
"""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MOD = ROOT / "gbt_allinone" / "pro_director.py"
REG = ROOT / "gbt_allinone" / "caps_registry.py"
API = ROOT / "gbt_allinone" / "api.py"
BINDINGS = ROOT / "state" / "asset_bindings.json"
LINKS = ROOT / "state" / "tentacle-links.json"

GATEWAY_FILES = [
    "external/comfyui/custom_nodes/gateway-llm/__init__.py",
    "external/comfyui/custom_nodes/gateway-llm/nodes.py",
    "external/comfyui/custom_nodes/gateway-llm/gateway_client.py",
    "external/comfyui/custom_nodes/gateway-llm/gateway_config.json",
]


class TestProDirectorIntake(unittest.TestCase):
    def test_stamp_says_upstream(self):
        """① 钢印：必须写清接自哪个上游、什么许可、热度读数、走七步法。"""
        self.assertTrue(MOD.is_file(), "能力本体不在位：%s" % MOD)
        src = MOD.read_text(encoding="utf-8")
        self.assertIn("HBAI-Ltd/Toonflow-app", src, "必须写清接自哪个上游（钢印）")
        self.assertIn("MIT", src, "必须写清上游许可")
        self.assertIn("22,906", src, "必须写清热度读数（热度榜第一的凭据）")
        self.assertIn("只蒸思想", src, "MIT ⇒ 只蒸思想不搬代码的口径必须写明")

    def test_wired_three_places(self):
        """② 三处齐：注册表 + 分派 + 能力本体同叫 pro_director。"""
        for p, name in ((REG, "caps_registry.py"), (API, "api.py")):
            self.assertIn("pro_director", p.read_text(encoding="utf-8"),
                          "%s 里没有 pro_director ⇒ 登记≠接线" % name)

    def test_real_loop_through_unique_gate(self):
        """③ 真跑闭环：走唯一门 api._run_benign 真调 plan → check。"""
        from gbt_allinone.api import _run_benign  # 导入即证明 api 可载、分派可达

        plan = _run_benign("pro_director", {
            "op": "plan",
            "idea": "公司年会上她被当众质疑数据造假",
            "model": "2.0",
        })
        self.assertTrue(plan.get("ok"), "plan 没跑通：%s" % plan)
        self.assertEqual(plan.get("kind"), "pro_director")
        self.assertIn("steps", plan, "plan 必须出步骤计划")
        self.assertGreaterEqual(len(plan["steps"]), 5, "导演链至少五步（A0/A3/A4/A5/A6…）")

        chk = _run_benign("pro_director", {"op": "check"})
        self.assertTrue(chk.get("ok"), "check 没跑通：%s" % chk)
        self.assertIn("rules", chk, "check 必须出规则")
        self.assertIn("verify", chk, "check 必须出上游存在性验证")
        self.assertIn("SKILL.md=", chk["verify"], "check 必须如实核对上游 SKILL.md 在不在")

    def test_fail_closed_on_unknown_op(self):
        """④ 负控：未列出的 op 必须 fail-closed，不许静默放行。"""
        from gbt_allinone.api import _run_benign

        r = _run_benign("pro_director", {"op": "zz_not_an_op"})
        self.assertFalse(r.get("ok"), "未列出的 op 竟然放行了 ⇒ 判据没牙")
        self.assertEqual(r.get("reason"), "unknown_op", "必须显式 unknown_op")
        self.assertIn("known", r, "必须把可用 op 列出来")
        self.assertIn("plan", r["known"])
        self.assertIn("route", r["known"])

    def test_need_idea_contract(self):
        """plan 不给 idea 必须如实 need_idea（保真锁：不脑补剧情）。"""
        from gbt_allinone.api import _run_benign

        r = _run_benign("pro_director", {"op": "plan"})
        self.assertFalse(r.get("ok"), "没给 idea 不该出计划")
        self.assertEqual(r.get("reason"), "need_idea", "必须如实要输入，不许编剧情")

    def test_gateway_tentacle_registered(self):
        """⑤ 触手登记：gateway-llm 四件资产在 asset_bindings.json 且触手名 gateway_llm，
        tentacle-links.json 的触手账里 gateway_llm 在位（主人令「所有连接使用触手实现」）。"""
        bindings = json.loads(BINDINGS.read_text(encoding="utf-8"))
        for key in GATEWAY_FILES:
            entry = bindings.get(key)
            self.assertTrue(entry, "资产未登记触手：%s" % key)
            self.assertEqual(entry.get("note"), "autobind", "%s 必须自动绑定" % key)
            self.assertIn("gateway_llm", entry.get("tentacles") or [],
                          "%s 的触手不是 gateway_llm" % key)
            self.assertTrue(entry.get("bound_at"), "%s 缺 bound_at（L3 可追）" % key)

        links = json.loads(LINKS.read_text(encoding="utf-8"))
        tentacle_ledger = links.get("links") or {}
        self.assertIn("gateway_llm", tentacle_ledger,
                      "触手账里没有 gateway_llm ⇒ 断连（L5）")
        self.assertGreaterEqual(tentacle_ledger["gateway_llm"].get("bind", 0), 4,
                                "gateway_llm 绑定数应至少 4 件资产（L7）")


if __name__ == "__main__":
    unittest.main(verbosity=2)