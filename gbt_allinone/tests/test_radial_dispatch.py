# -*- coding: utf-8 -*-
"""放射式分派判据（2026-11-26 主人令）。

守三条不变量：
  ① 拓扑是放射的：中心=万能插 run_task，域臂外环，能力节点沿臂
  ② 分派沿臂逐节伸出（中心→域臂→能力节），每节留痕
  ③ 伸不到如实停在某节；末梢执行仍走目标唯一门，不绕门
"""
import unittest
from unittest import mock

from gbt_allinone import radial_dispatch as RD


class TestRadialDispatch(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = RD.run("verify")
        self.assertTrue(r["ok"], "自检失败：%s" % r.get("failed"))
        self.assertGreaterEqual(r["checks"], 6)

    def test_topology_is_radial(self):
        t = RD.topology()
        self.assertTrue(t["ok"])
        self.assertEqual(t["center"], "run_task")
        self.assertGreater(len(t["arms"]), 0)
        self.assertGreater(int(t["member_edges"]), 0)
        self.assertTrue(all(len(v) > 0 for v in (t.get("by_arm") or {}).values()),
                        "每条域臂上都要有能力节点")

    def test_reach_three_joints(self):
        r = RD.reach("count_words")
        self.assertTrue(r["ok"])
        self.assertEqual(r["joints"], 3)
        self.assertEqual([j["joint"] for j in r["path"]], [0, 1, 2])
        self.assertEqual(r["path"][0]["node"], "run_task")
        self.assertTrue(r["path"][1]["node"].startswith("domain:"))
        self.assertEqual(r["path"][2]["node"], "cap:count_words")

    def test_reach_unknown_is_honest(self):
        r = RD.reach("cap_never_exists_xyz")
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "arm_not_found")
        # 停在前两节（能力节为 None），不冒充伸到了
        self.assertIsNone(r["path"][2]["node"])

    def test_dispatch_does_not_bypass_gate(self):
        # 末梢必须经 api.run_task 唯一门，本层不自己执行能力
        with mock.patch("gbt_allinone.api.run_task",
                        return_value={"status": "ok", "result": {"ok": True}}) as patched:
            r = RD.dispatch("count_words", {"text": "x"})
        self.assertTrue(r["ok"])
        self.assertEqual(patched.call_args[0][0], "count_words")
        self.assertEqual(patched.call_args[0][1], {"text": "x"})

    def test_universal_plug_capability_uses_radial_by_default(self):
        # 万能插主执行器：capability 默认放射，回执带 radial_path
        from gbt_allinone import api, universal_plug as UP
        with mock.patch.object(api, "run_task",
                               return_value={"status": "ok", "result": {"ok": True}}):
            out = UP.run("capability", kind="count_words", payload={"text": "x"})
        self.assertTrue(out.get("radial_path"), "capability 默认应沿臂伸出并留痕")
        self.assertEqual([j["node"] for j in out["radial_path"]][0], "run_task")

    def test_universal_plug_topology_and_radial_ops(self):
        from gbt_allinone import universal_plug as UP
        t = UP.run("topology")
        self.assertEqual(t.get("center"), "run_task")
        with mock.patch("gbt_allinone.api.run_task", return_value={"status": "ok"}):
            r = UP.run("radial", kind="count_words", payload={"text": "x"})
        self.assertTrue(r.get("ok"))

    def test_via_run_task(self):
        from gbt_allinone import api
        for op, p in (("status", {}), ("verify", {}), ("topology", {})):
            r = api.run_task("radial_dispatch", {"op": op, **p})
            body = r.get("gbt_result", r)
            self.assertEqual(body.get("status"), "ok", "%s 应 ok：%s" % (op, str(body)[:200]))


if __name__ == "__main__":
    unittest.main()
