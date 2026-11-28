# -*- coding: utf-8 -*-
"""声称闸判据（2026-11-28 铁律）。

防的是我自己犯过的两类低级错误：
  ① 数字说错（我说判据 13 条，实跑 11 条）
  ② 固化落错区（我说 sha=xxx，真账 0 条 —— 落在临时 GBT_STORE_DIR）

四条硬判据：错数字必抓 · 假 sha 必抓 · 假文件必抓 · 隔离区固化不算生产落地。
"""
import os
import tempfile
import unittest

from gbt_allinone import claim_gate as CG


class TestClaimGate(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = CG.verify()
        self.assertTrue(r["ok"], f"自检失败: {r.get('failed')}")
        self.assertGreaterEqual(r["checks"], 8)

    def test_wrong_number_is_caught(self):
        """证伪①：声称的条数与实测不符必须红。"""
        real = CG.cap_count()["count"]
        bad = CG.precheck([{"kind": "count", "name": "假数字",
                            "claimed": real + 9999}])
        self.assertFalse(bad["ok"])
        self.assertTrue(any("≠" in str(x.get("why")) for x in bad["failed"]))

    def test_real_number_passes(self):
        real = CG.cap_count()["count"]
        good = CG.precheck([{"kind": "count", "name": "真数字", "claimed": real}])
        self.assertTrue(good["ok"], good)

    def test_fake_sha_is_caught(self):
        """证伪②：台账里没有的 sha 必须红（这就是"固化落错区"的照妖镜）。"""
        bad = CG.precheck([{"kind": "sha", "name": "假sha",
                            "claimed": "deadbeefdeadbeef"}])
        self.assertFalse(bad["ok"])
        self.assertIn("没有", str(bad["failed"][0].get("why")))

    def test_fake_file_is_caught(self):
        bad = CG.precheck([{"kind": "file", "name": "假文件",
                            "claimed": "no/such/file_xyz.py"}])
        self.assertFalse(bad["ok"])

    def test_isolated_store_is_not_production(self):
        """证伪③：在临时 GBT_STORE_DIR 里时，ledger_prod 必须判"不算落地"。"""
        old = os.environ.get("GBT_STORE_DIR")
        os.environ["GBT_STORE_DIR"] = tempfile.mkdtemp(prefix="fakeiso_")
        try:
            iso = CG.is_isolated()
            self.assertTrue(iso["isolated"], "设了 GBT_STORE_DIR 却没判成隔离区")
            r = CG.precheck([{"kind": "ledger_prod", "name": "固化落生产",
                              "claimed": True}])
            self.assertFalse(r["ok"], "隔离区里的固化竟被判成生产落地")
        finally:
            if old is None:
                os.environ.pop("GBT_STORE_DIR", None)
            else:
                os.environ["GBT_STORE_DIR"] = old

    def test_unknown_kind_fail_closed(self):
        self.assertFalse(CG.precheck([{"kind": "nope"}])["ok"])

    def test_empty_claims_ok(self):
        """没有声称就没有可骗的，空表应当绿（不是漏检）。"""
        self.assertTrue(CG.precheck([])["ok"])

    def test_test_count_runs_in_isolation(self):
        """数判据必须在隔离区子进程跑（生产 store 有守卫拒绝跑测试）。"""
        r = CG.test_count("gbt_allinone.tests.test_pentest_knowledge")
        self.assertTrue(r["ok"], r)
        self.assertGreater(r["count"], 0)

    def test_via_run_task(self):
        from gbt_allinone import api
        for op in ("status", "verify"):
            r = api.run_task("claim_gate", {"op": op})
            b = r.get("gbt_result") if isinstance(r, dict) else None
            b = b if isinstance(b, dict) else r
            res = b.get("result") if isinstance(b, dict) else None
            res = res if isinstance(res, dict) else b
            self.assertTrue(res.get("ok"), f"{op} 应 ok: {str(res)[:160]}")


if __name__ == "__main__":
    unittest.main()
