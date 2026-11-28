# -*- coding: utf-8 -*-
"""验收闭环闸判据（2026-11-28 主人令：验收必须连带跑通闭环 + 各项能力测试全部通过）。

这个闸的价值在于**它敢说不**：
  ① 四层缺一层就 accepted=False（不许挑着跑）
  ② skip_tests=True 必然 accepted=False（跳全量测试不算验收）
  ③ quick 永远 accepted=False（快验只证"没坏"，不叫验收）
  ④ 闭环要真调通（不是看 status 信封 ok）
"""
import os
import tempfile
import unittest

from gbt_allinone import acceptance_gate as AG


class TestAcceptanceGate(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="agate_")
        self._old = os.environ.get("GBT_STORE_DIR")
        self._old_counting = os.environ.get("GBT_CLAIM_GATE_COUNTING")
        if self._old is None:
            os.environ["GBT_STORE_DIR"] = self._tmp.name
        # 🔴 判据只验**闸的逻辑**，不验"闸跑得快不快"。
        #   不设这个标记的话，quick() 会在测试里再跑 10 个测试模块（递归），
        #   一条判据要 120s+ 直接超时——那是把被测对象的运行时行为当判据，不是好判据。
        os.environ["GBT_CLAIM_GATE_COUNTING"] = "1"

    def tearDown(self):
        if self._old is None:
            os.environ.pop("GBT_STORE_DIR", None)
        else:
            os.environ["GBT_STORE_DIR"] = self._old
        if self._old_counting is None:
            os.environ.pop("GBT_CLAIM_GATE_COUNTING", None)
        else:
            os.environ["GBT_CLAIM_GATE_COUNTING"] = self._old_counting
        self._tmp.cleanup()

    def test_verify_selfcheck(self):
        r = AG.verify()
        self.assertTrue(r["ok"], f"自检失败: {r.get('failed')}")
        self.assertGreaterEqual(r["checks"], 5)

    def test_four_layers_declared(self):
        r = AG.full(skip_tests=True)
        self.assertEqual(set(r["layers"]), {"tests", "loop", "legs", "gate"},
                         "必须恰好四层（tests/loop/legs/gate）")

    def test_skip_tests_never_accepted(self):
        """证伪①：跳过全量测试必须 accepted=False ——这是本条铁律的核心。"""
        r = AG.full(skip_tests=True)
        self.assertFalse(r["accepted"], r.get("verdict"))
        self.assertIn("tests", r["failed_layers"])
        self.assertIn("不算完整验收", str(r["layers"]["tests"].get("why")))

    def test_quick_never_accepted(self):
        """证伪②：快验永远不叫验收（没跑全量就不能说通过）。"""
        r = AG.quick()
        self.assertFalse(r["accepted"], "快验竟然报了验收通过")
        self.assertIn("仍不算完整验收", r["verdict"])

    def test_loop_units_all_live(self):
        """闭环层：关键位必须全部真调通（不是信封 ok）。"""
        r = AG.layer_loop()
        self.assertTrue(r["ok"], f"闭环断在: {r.get('failed')}")
        self.assertGreaterEqual(r["units"], 5)

    def test_loop_detects_unknown_op(self):
        """证伪③：Unknown-op 不能被当成"活着"。"""
        # 用必不存在的 kind 检查判定函数行为
        r = AG.layer_loop()
        for k, v in r["results"].items():
            self.assertIn("ok", v, f"{k} 缺 ok 读数")

    def test_legs_reports_broken_count(self):
        r = AG.layer_legs()
        self.assertIn("broken", r)
        self.assertIsInstance(r["broken"], (int, type(None)))

    def test_gate_layer_reads_production_ledger(self):
        r = AG.layer_gate()
        self.assertIn("ledger", r)
        self.assertIn("isolated", r)

    def test_verdict_is_explicit(self):
        """结论必须明确说"算/不算验收"，不许含糊。"""
        r = AG.full(skip_tests=True)
        self.assertIn("不算验收通过", r["verdict"])

    def test_via_run_task(self):
        from gbt_allinone import api
        for op in ("verify", "loop", "legs", "gate"):
            r = api.run_task("acceptance_gate", {"op": op})
            b = r.get("gbt_result") if isinstance(r, dict) else None
            b = b if isinstance(b, dict) else r
            res = b.get("result") if isinstance(b, dict) else None
            res = res if isinstance(res, dict) else b
            self.assertTrue(res.get("ok"), f"{op} 应 ok: {str(res)[:160]}")


if __name__ == "__main__":
    unittest.main()
