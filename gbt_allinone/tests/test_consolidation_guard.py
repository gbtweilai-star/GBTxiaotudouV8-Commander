# -*- coding: utf-8 -*-
"""固化与进化守卫判据（2026-11-26 主人令）。

守三条：
  ① 跑通即固化：带外部验证证据落账，台账只增不减
  ② 可进化即加强：进化要通过对账，丢东西就拦
  ③ 绝不丢失：能力位/固化条目/判据文件进化前后都不减
"""
import os
import tempfile
import unittest
from pathlib import Path

from gbt_allinone import consolidation_guard as CG


class TestConsolidationGuard(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = CG.run("verify")
        self.assertTrue(r["ok"], "自检失败：%s" % r.get("failed"))
        self.assertGreaterEqual(r["checks"], 8)

    def test_consolidate_requires_name(self):
        self.assertFalse(CG.consolidate("").get("ok"))
        self.assertEqual(CG.consolidate("").get("status"), "missing_name")

    def test_consolidate_records_evidence(self):
        r = CG.consolidate("test-cap", evidence={"cmd": "true", "exit_code": 0},
                           artifact="x.py")
        self.assertTrue(r["ok"])
        self.assertTrue(r["record"]["has_verify"])
        self.assertTrue(r["record"]["sha"])

    def test_ledger_append_only(self):
        with tempfile.TemporaryDirectory() as d:
            old = CG._LEDGER
            CG._LEDGER = Path(d) / "ledger.jsonl"
            try:
                CG.consolidate("one", evidence={"exit_code": 0})
                CG.consolidate("two", evidence={"exit_code": 0})
                rows = CG._read_jsonl(CG._LEDGER)
                self.assertEqual(len(rows), 2)
                self.assertEqual([r["name"] for r in rows], ["one", "two"])
            finally:
                CG._LEDGER = old

    def test_snapshot_and_no_loss(self):
        s = CG.snapshot()
        self.assertGreater(len(s["capabilities"]), 0)
        loss = CG.check_loss({"capabilities": s["capabilities"],
                              "consolidation_sha": s["consolidation_sha"]})
        self.assertTrue(loss["ok"], loss.get("lost"))

    def test_loss_detection_caps(self):
        loss = CG.check_loss({"capabilities": ["cap_never_existed_xyz"]})
        self.assertFalse(loss["ok"])
        self.assertTrue(any("能力位丢了" in x for x in loss["lost"]))

    def test_loss_detection_ledger_and_paths(self):
        loss = CG.check_loss({"consolidation_sha": ["deadbeef"],
                              "paths": ["no/such/file.py"]})
        self.assertFalse(loss["ok"])
        self.assertTrue(any("台账条目丢了" in x for x in loss["lost"]))
        self.assertTrue(any("判据文件不在了" in x for x in loss["lost"]))

    def test_evolve_blocked_on_loss(self):
        ev = CG.evolve("probe", change="x", reason="y",
                       before={"capabilities": ["cap_never_existed_xyz"]})
        self.assertFalse(ev["ok"])
        self.assertEqual(ev["status"], "blocked_loss")

    def test_evolve_ok_when_no_loss(self):
        with tempfile.TemporaryDirectory() as d:
            old = CG._EVOLVE
            CG._EVOLVE = Path(d) / "evolutions.jsonl"
            try:
                ev = CG.evolve("probe", change="x", reason="y", before={})
                self.assertTrue(ev["ok"])
                self.assertEqual(len(CG._read_jsonl(CG._EVOLVE)), 1)
            finally:
                CG._EVOLVE = old

    def test_consolidate_marks_deploy_status_honestly(self):
        # 默认不冒充已部署：UNREHEARSED；声明 rehearsed 才 REHEARSED
        a = CG.consolidate("x", evidence={"exit_code": 0})
        self.assertEqual(a["record"]["deploy_status"], "UNREHEARSED")
        b = CG.consolidate("y", evidence={"exit_code": 0}, rehearsed=True,
                           deploy_note="mirror 全绿")
        self.assertEqual(b["record"]["deploy_status"], "REHEARSED")
        self.assertTrue(b["record"]["rehearsed"])

    def test_action_gate_look_before_act_wired(self):
        # 「先看再动、严禁无脑」的机器闸是 action_gate：证据/新鲜度/hypothesis/票四查
        from gbt_allinone.tools import action_gate as AG
        src = Path(AG.__file__).read_text(encoding="utf-8")
        self.assertIn("先看", src)
        self.assertIn("hypothesis", src)
        self.assertIn("gate_id", src)

    def test_via_run_task(self):
        from gbt_allinone import api
        for op, p in (("status", {}), ("verify", {}), ("snapshot", {}), ("check_loss", {})):
            r = api.run_task("consolidation_guard", {"op": op, **p})
            body = r.get("gbt_result", r)
            self.assertEqual(body.get("status"), "ok", "%s 应 ok：%s" % (op, str(body)[:200]))


if __name__ == "__main__":
    unittest.main()
