# -*- coding: utf-8 -*-
"""感知邻域判据（2026-11-28 主人令：覆盖所有能力，自检神经邻域、感知邻域）。

四件事必须真：
  ① 三层都能取到**真源**（自身注册表 / 插件登记 / 技能图鉴），取不到要如实报，不把空集当"没有"
  ② 单点神经检查准（已知能力位/插件/技能各能定位到对的层；假名报无）
  ③ 全邻域总账 = 三层之和
  ④ 漂移能看出**消失**（消失比新增更危险）
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

from gbt_allinone import sensory_neighborhood as SN


class TestSensoryNeighborhood(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = SN.verify()
        self.assertTrue(r["ok"], f"自检失败: {r.get('failed')}")
        self.assertGreaterEqual(r["checks"], 9)

    def test_three_layers_have_real_source(self):
        """三层都必须取到真源且有内容（不是空集冒充"没有"）。"""
        for name, fn in SN.LAYERS.items():
            r = fn()
            self.assertTrue(r["ok"], f"{name} 层取不到真源: {r.get('why')}")
            self.assertGreater(r["count"], 0, f"{name} 层是空的")

    def test_self_layer_is_registry(self):
        r = SN.layer_self()
        self.assertIn("BENIGN_CAPS", r["source"])

    def test_plugin_layer_reads_cordis(self):
        r = SN.layer_plugin()
        self.assertIn("cordis.patch.yml", r["source"])
        self.assertIn("**已登记**", r.get("note", ""), "要说明这不是 node_modules 全量")

    def test_skill_layer_reads_atlas(self):
        r = SN.layer_skill()
        self.assertIn("skill_atlas.json", r["source"])

    def test_nerve_locates_each_layer(self):
        """单点神经检查：三层各取一个真实单元，必须定位到对的层。"""
        cases = []
        s = SN.layer_self()
        if s["ok"] and s["units"]:
            cases.append(("self", s["units"][0]))
        p = SN.layer_plugin()
        if p["ok"] and p["units"]:
            cases.append(("plugin", p["units"][0]))
        k = SN.layer_skill()
        if k["ok"] and k["units"]:
            cases.append(("skill", k["units"][0]))
        self.assertGreaterEqual(len(cases), 2, "至少要有两层能取样")
        for layer, unit in cases:
            r = SN.nerve(unit)
            self.assertTrue(r["ok"], f"{unit} 应能感知到")
            self.assertIn(layer, r["found_in"], f"{unit} 应定位到 {layer} 层")

    def test_unknown_unit_reports_absent(self):
        r = SN.nerve("no_such_unit_xyz_123")
        self.assertFalse(r["ok"])
        self.assertEqual(r["found_in"], [])

    def test_empty_unit_fail_closed(self):
        self.assertFalse(SN.nerve("")["ok"])

    def test_scan_total_equals_sum(self):
        sc = SN.scan()
        self.assertTrue(sc["ok"], sc.get("verdict"))
        self.assertEqual(sc["total_units"],
                         sum(v["count"] or 0 for v in sc["layers"].values()))

    def test_drift_detects_removal(self):
        """证伪：伪造一个"上次有、这次没有"的单元，drift 必须报消失。"""
        old_snap = SN._SNAP
        tmp = Path(tempfile.mkdtemp(prefix="snap_")) / "snap.json"
        try:
            # 造一份含假单元的旧快照
            fake = {name: {"count": 1, "units": ["ghost_unit_xyz"], "ok": True}
                    for name in SN.LAYERS}
            fake["_at"] = "2026-01-01T00:00:00"
            tmp.write_text(json.dumps(fake), encoding="utf-8")
            SN._SNAP = tmp
            d = SN.drift()
            self.assertFalse(d["ok"], "有单元消失却没报")
            self.assertTrue(any(v["gone_n"] > 0 for v in d["layers"].values()))
        finally:
            SN._SNAP = old_snap

    def test_snapshot_writes_counts(self):
        old_snap = SN._SNAP
        tmp = Path(tempfile.mkdtemp(prefix="snap2_")) / "snap.json"
        try:
            SN._SNAP = tmp
            r = SN.snapshot()
            self.assertTrue(r["ok"])
            self.assertTrue(tmp.is_file())
            self.assertIn("self", r["counts"])
        finally:
            SN._SNAP = old_snap

    def test_via_run_task(self):
        from gbt_allinone import api
        for op in ("status", "scan", "verify"):
            r = api.run_task("sensory_neighborhood", {"op": op})
            b = r.get("gbt_result") if isinstance(r, dict) else None
            b = b if isinstance(b, dict) else r
            res = b.get("result") if isinstance(b, dict) else None
            res = res if isinstance(res, dict) else b
            self.assertTrue(res.get("ok"), f"{op} 应 ok: {str(res)[:160]}")


if __name__ == "__main__":
    unittest.main()
