# -*- coding: utf-8 -*-
"""触手军作战条令判据（2026-11-26 主人令）。

守四条口径：
  D1 每根触手有脑接口（共享脑池：默认本地快脑，判不出升云）
  D2 视觉默认人类角度读整屏，原版全帧喂大模型
  D3 操控只用前台真实键鼠，后台点击/UIA 直写默认拒
  D4 定点聚焦是例外（显式 focus 才裁局部）
"""
import unittest
from unittest import mock

from gbt_allinone import tentacle_doctrine as TD


class TestTentacleDoctrine(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = TD.run("verify")
        self.assertTrue(r["ok"], "自检失败：%s" % r.get("failed"))
        self.assertGreaterEqual(r["checks"], 9)

    def test_d1_brain_interface_shared_pool(self):
        # 默认本地快脑：给个 route 返回 heuristic，脑接口应标 local_fast + 不升级
        with mock.patch("gbt_allinone.brain_exec.route",
                        return_value={"ok": True, "path": "heuristic", "best": {"kind": "x"}}):
            r = TD.brain_decision("点一下")
        self.assertTrue(r["ok"])
        self.assertEqual(r["pool"], "shared")
        self.assertEqual(r["brain"], "local_fast")
        self.assertFalse(r["escalated"])
        # 云主路（semantic）才标升级
        with mock.patch("gbt_allinone.brain_exec.route",
                        return_value={"ok": True, "path": "semantic", "best": {"kind": "x"}}):
            r2 = TD.brain_decision("点一下")
        self.assertEqual(r2["brain"], "cloud_semantic")
        self.assertTrue(r2["escalated"])
        # 空意图拒
        self.assertFalse(TD.brain_decision("")["ok"])

    def test_d1_every_tentacle_gets_brain_decision(self):
        # 桥的统一入口：带 intent 的调用回执里必须有 brain_decision（每根触手都取脑）
        from gbt_allinone.tentacle import bridge as B
        with mock.patch.object(B, "_invoke_core", return_value={"ok": True, "x": 1}):
            r = B.invoke("click", intent="点一下")
        self.assertTrue(r.get("ok"))
        bd = r.get("brain_decision")
        self.assertTrue(bd, "带 intent 的触手调用必须带回脑决策")
        self.assertEqual(bd.get("pool"), "shared")

    def test_d3_legacy_input_denied_by_default(self):
        from gbt_allinone.tentacle import bridge as B
        for m in ("click_window_occluded", "type_to_window", "domain_type"):
            r = B.invoke(m)
            self.assertFalse(r.get("ok"), "%s 默认应拒" % m)
            self.assertEqual(r.get("status"), "legacy_input_denied")
            self.assertEqual(r.get("doctrine"), "D3_human_style_input")
        # 显式 opt-in 放行且标 legacy（不真执行动作，mock 掉核心）
        with mock.patch.object(B, "_invoke_core", return_value={"ok": True}):
            r2 = B.invoke("click_window_occluded", allow_legacy=True)
        self.assertTrue(r2.get("ok"))
        self.assertTrue(r2.get("legacy_input"))

    def test_d3_human_style_passes(self):
        from gbt_allinone.tentacle import bridge as B
        with mock.patch.object(B, "_invoke_core", return_value={"ok": True}):
            r = B.invoke("click")
        self.assertTrue(r.get("ok"))
        self.assertNotEqual(r.get("status"), "legacy_input_denied")

    def test_d2_d4_vision_full_screen_default(self):
        from gbt_allinone import vision_loop as V
        with (mock.patch.object(V, "_plug", return_value={"ok": False}),
              mock.patch.object(V, "_see", return_value={"ok": True, "at": 0, "why": "看到了",
                                                         "raw": {}})):
            r = V.look()
        self.assertEqual(r.get("vision_mode"), "full_screen")
        self.assertFalse(r.get("focused"))

    def test_d4_focus_is_exception(self):
        from gbt_allinone import vision_loop as V
        with (mock.patch.object(V, "_plug", return_value={"ok": False}),
              mock.patch.object(V, "_see", return_value={"ok": True, "at": 0, "why": "看到了",
                                                         "raw": {}})):
            r = V.look(focus={"x": 10, "y": 20, "w": 100, "h": 80})
        self.assertEqual(r.get("vision_mode"), "focused")
        self.assertTrue(r.get("focused"))
        # 坏 focus 在派单前就拒
        bad = V.look(focus={"x": -1, "y": 0, "w": 10, "h": 10})
        self.assertFalse(bad.get("ok"))
        self.assertEqual(bad.get("status"), "bad_focus")

    def test_via_run_task(self):
        from gbt_allinone import api
        for op, p in (("status", {}), ("verify", {}), ("check_input", {"method": "click"}),
                      ("check_vision", {})):
            r = api.run_task("tentacle_doctrine", {"op": op, **p})
            body = r.get("gbt_result", r)
            self.assertEqual(body.get("status"), "ok", "%s 应 ok：%s" % (op, str(body)[:200]))


if __name__ == "__main__":
    unittest.main()
