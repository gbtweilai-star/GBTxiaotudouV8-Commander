# -*- coding: utf-8 -*-
"""验收钢印判据（2026-11-27）：每条验收盖 GBT 钢印 + 证据 + 溯源，sha 可验真伪。

带证伪：篡改钢印内容必须被 verify_seal 抓出（不许只是"跑绿"）。
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

from gbt_allinone import verification_seal as VS


class TestVerificationSeal(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="vseal_")
        self._old = os.environ.get("GBT_STORE_DIR")
        # 进程若已绑定 GBT_STORE_DIR（api.run_task 的守卫会核这个），就别改它，
        # 否则 store 绑定不一致会 raise；只用名字唯一的临时台账避免串台。
        if self._old is None:
            os.environ["GBT_STORE_DIR"] = self._tmp.name

    def tearDown(self):
        if self._old is None:
            os.environ.pop("GBT_STORE_DIR", None)
        else:
            os.environ["GBT_STORE_DIR"] = self._old
        self._tmp.cleanup()

    def _seal(self, name=None, verdict="ok(红0)", **over):
        name = name or ("验收项-" + Path(self._tmp.name).name)  # 每条测试唯一，避免串台
        ev = {"cmd": "python -m unittest test_x", "exit_code": 0,
              "artifact": "tests/test_x.py"}
        ev.update(over.get("evidence") or {})
        return VS.seal(name, verdict, ev,
                       {"criterion": "tests/test_x.py::test_y", "data": "state/x.json"})

    def test_no_evidence_is_fail_closed(self):
        r = VS.seal("x", "ok", {}, {})
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "no_evidence")

    def test_seal_has_stamp_evidence_source_sha(self):
        r = self._seal()
        self.assertTrue(r["ok"], r)
        s = r["seal"]
        self.assertEqual(s["gbt_stamp"]["mark"], "GBT")
        self.assertEqual(s["gbt_stamp"]["developer"], "自由的风")
        self.assertEqual(s["evidence"]["exit_code"], 0)
        self.assertEqual(s["source"]["criterion"], "tests/test_x.py::test_y")
        self.assertEqual(len(s["sha256"]), 64)

    def test_verify_and_trace(self):
        s = self._seal()["seal"]
        v = VS.verify_seal(s["id"])
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["checked"], 1)
        t = VS.trace(s["name"])
        self.assertEqual(t["count"], 1)
        self.assertEqual(t["seals"][0]["id"], s["id"])

    def test_tamper_is_caught(self):
        """证伪：事后篡改台账里钢印的 verdict → verify 必须红。"""
        s = self._seal()["seal"]
        ledger = VS._ledger_path()
        rows = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()]
        for row in rows:  # 进程可能已绑定共享 store，按 id 精确找目标，别改到别人的钢印
            if row.get("id") == s["id"]:
                row["verdict"] = "TAMPERED"
                break
        ledger.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n",
                          encoding="utf-8")
        v = VS.verify_seal(s["id"])
        self.assertFalse(v["ok"])
        self.assertTrue(any("sha" in b["reason"] for b in v["tampered"]))

    def test_forged_stamp_is_caught(self):
        """证伪：伪造钢印字段（换 mark）也必须红。"""
        s = self._seal()["seal"]
        ledger = VS._ledger_path()
        rows = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()]
        target = next((x for x in rows if x.get("id") == s["id"]), None)
        self.assertIsNotNone(target)
        target["gbt_stamp"]["mark"] = "FAKE"
        # 重算 sha 让内容校验过，只靠钢印字段判伪造
        target["sha256"] = VS._content_sha(target)
        ledger.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n",
                          encoding="utf-8")
        v = VS.verify_seal(s["id"])
        self.assertFalse(v["ok"])
        self.assertTrue(any("钢印不符" in b["reason"] for b in v["tampered"]))

    def test_via_run_task(self):
        from gbt_allinone import api
        from gbt_allinone.soul import STAMP
        r = api.run_task("verification_seal", {"op": "seal", "name": "总闸",
                         "verdict": "ok", "evidence": {"exit_code": 0},
                         "source": {"criterion": "boot-selfcheck.py"}})
        b = r.get("gbt_result") if isinstance(r, dict) else None
        b = b if isinstance(b, dict) else r
        res = b.get("result") if isinstance(b, dict) else None
        res = res if isinstance(res, dict) else b
        self.assertTrue(res.get("ok"), str(res)[:200])
        self.assertEqual(res["seal"]["gbt_stamp"]["mark"], STAMP["mark"])


if __name__ == "__main__":
    unittest.main()
