# -*- coding: utf-8 -*-
"""本地主权接入判据（2026-11-26 主人令）。

守三条不变量：
  ① 本地：插不上就改（adapt）、改不了就按我们能操控的形状重接（rebuild）
  ② 云端：够不到本体就反向借算力（reverse_cloud）
  ③ 决策不等于免检：每步留痕、不绕门、不伪造
"""
import unittest

from gbt_allinone import local_sovereignty as LS


class TestLocalSovereignty(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = LS.run("verify")
        self.assertTrue(r["ok"], "自检失败：%s" % r.get("failed"))
        self.assertGreaterEqual(r["checks"], 8)

    def test_local_plug_when_native(self):
        r = LS.decide("本机工具", scope="local", native_interface=True)
        self.assertEqual(r["verdict"], "plug")
        self.assertIn("听调度", r["why"])

    def test_local_adapt_when_can_patch(self):
        r = LS.decide("本机工具", scope="local", native_interface=False, adaptable=True)
        self.assertEqual(r["verdict"], "adapt")
        self.assertIn("垫片", r["why"])

    def test_local_rebuild_when_cannot_patch(self):
        r = LS.decide("本机工具", scope="local", native_interface=False, adaptable=False)
        self.assertEqual(r["verdict"], "rebuild")
        self.assertIn("按我们能操控", r["why"])

    def test_local_unknown_defaults_to_rebuild(self):
        # 读数不足时不盲插，按最稳的重接走
        r = LS.decide("本机工具", scope="local")
        self.assertEqual(r["verdict"], "rebuild")

    def test_cloud_reverse_compute(self):
        r = LS.decide("云端大模型API", scope="cloud")
        self.assertEqual(r["verdict"], "reverse_cloud")
        self.assertIn("ai_control", r["endpoint"])
        self.assertIn("合理合规", r["why"])

    def test_every_decision_has_trace(self):
        for kw in ({"target": "x", "native_interface": True},
                   {"target": "y", "native_interface": False, "adaptable": True},
                   {"target": "z", "scope": "cloud"}):
            r = LS.decide(**kw)
            self.assertGreaterEqual(len(r.get("trail") or []), 2)
            self.assertTrue(all(("step" in s and "at" in s) for s in r["trail"]))

    def test_bad_inputs_refused(self):
        self.assertFalse(LS.decide("").get("ok"))
        self.assertEqual(LS.decide("").get("status"), "missing_target")
        self.assertFalse(LS.decide("x", scope="bogus").get("ok"))
        self.assertEqual(LS.decide("x", scope="bogus").get("status"), "bad_scope")

    def test_no_bypass_principle(self):
        # 决策口径里钉死"不绕门"，不许决策变成免检通道
        self.assertIn("唯一门", LS.PRINCIPLES["no_bypass"])

    def test_via_run_task(self):
        from gbt_allinone import api
        for op, p in (("status", {}), ("verify", {}), ("decide", {"target": "x"})):
            r = api.run_task("local_sovereignty", {"op": op, **p})
            body = r.get("gbt_result", r)
            self.assertEqual(body.get("status"), "ok", "%s 应 ok：%s" % (op, str(body)[:200]))


if __name__ == "__main__":
    unittest.main()
