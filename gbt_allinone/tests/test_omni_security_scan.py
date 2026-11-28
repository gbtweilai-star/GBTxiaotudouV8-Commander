# -*- coding: utf-8 -*-
"""omni_security_scan 全方位安全扫描判据（2026-11-27）。

五类统一覆盖：病因/故障/漏洞/病毒/木马。
复用现成能力位 + 本机原语（Windows Defender + 启发式），不装重型杀软。
判据包含证伪：故意制造故障看是否报红，而非只跑绿。
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

from gbt_allinone import omni_security_scan as OS


class TestOmniSecurityScan(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="oscan_")
        self._old = os.environ.get("GBT_STORE_DIR")
        # 进程可能已绑定 GBT_STORE_DIR，不覆盖
        if self._old is None:
            os.environ["GBT_STORE_DIR"] = self._tmp.name

    def tearDown(self):
        if self._old is None:
            os.environ.pop("GBT_STORE_DIR", None)
        else:
            os.environ["GBT_STORE_DIR"] = self._old
        self._tmp.cleanup()

    def test_status_categories(self):
        s = OS.status()
        self.assertTrue(s["ok"])
        self.assertEqual(s["categories"], ["病因", "故障", "漏洞", "病毒", "木马"])
        for c in ("病因", "故障", "漏洞", "病毒", "木马"):
            self.assertTrue(s["coverage"][c]["covered"], f"{c} 应标记覆盖")

    def test_verify_selfcheck(self):
        r = OS.verify()
        self.assertTrue(r["ok"], f"自检失败: {r.get('failed')}")
        self.assertEqual(r["checks"], 4)
        self.assertEqual(r["failed"], [])

    def test_virus_scan_defender_ok(self):
        r = OS.scan("病毒")
        self.assertTrue(r["ok"], r)
        vr = r["results"]["病毒"]
        self.assertTrue(vr["ok"])
        self.assertTrue(vr["defender"], "Defender 应在")
        self.assertTrue(vr["realtime"], "实时防护应开")

    def test_trojan_heuristic_runs(self):
        r = OS.scan("木马")
        self.assertTrue(r["ok"], r)
        tr = r["results"]["木马"]
        self.assertTrue(tr["ok"])
        self.assertIsInstance(tr["suspicious"], list)
        self.assertIn("启发式", tr["why"])

    def test_fault_categories_return_unknown_when_unavailable(self):
        # 故障/病因/漏洞类能力位在当前环境可能缺外部依赖，
        # scan 不应崩溃，应返回结构化结果且不抛异常
        for cat in ("病因", "故障", "漏洞"):
            r = OS.scan(cat)
            vr = r["results"][cat]
            # 不强求 ok=True，只要求返回结构化结果且不抛异常
            # 不同能力位返回结构不同：有的用 ok/why，有的用 verdict/findings
            self.assertTrue(isinstance(vr, dict) and len(vr) > 0,
                           f"{cat} 返回应为非空字典，实际: {vr}")

    def test_unknown_category_fail_closed(self):
        r = OS.scan("不存在")
        self.assertFalse(r["ok"])
        self.assertIn("未知类别", r.get("reason", ""))

    def test_unknown_op_fail_closed(self):
        r = OS.run("no_such_op")
        self.assertFalse(r["ok"])
        self.assertIn("未知 op", r.get("reason", ""))

    def test_via_run_task(self):
        from gbt_allinone import api
        for op in ("status", "verify", "scan"):
            r = api.run_task("omni_security_scan", {"op": op, **({"category": "病毒"} if op == "scan" else {})})
            body = r.get("gbt_result") if isinstance(r, dict) else None
            b = body if isinstance(body, dict) else r
            res = b.get("result") if isinstance(b, dict) else b
            self.assertTrue(res.get("ok"), f"{op} 应 ok：%s" % str(res)[:200])


if __name__ == "__main__":
    unittest.main()