# -*- coding: utf-8 -*-
"""collab_flow 生产接入判据：走生产唯一门 run_task，含 8 负控 + 信封层级对账。

注意信封层级：run_task 把能力返回值放进 result，再套 gbt_result；
业务数据在 env["result"]["result"]（见 _normalize_envelope / _verify_result）。
直调 _run_benign 得到的是干净业务 dict。两种口径都测。
"""
import os, sys, time, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from gbt_allinone import api
from gbt_allinone import collab_flow as cf


def _ev():
    d = tempfile.mkdtemp(prefix="cf-prod-ev-")
    p = os.path.join(d, "ev")
    with open(p, "w", encoding="utf-8") as f:
        f.write("ev")
    return d, p


def _task(tid, domains=None, text="查一个读数"):
    d, ev = _ev()
    return d, {
        "task_id": tid, "text": text, "domains": domains or ["侦察员"],
        "evidence": ev, "ts": int(time.time()),
        "hypothesis": "先取证再判断这个读数的真伪", "action": "read",
        "ticket": None, "risk_flags": [],
    }


def _gate(op, store, **kw):
    """走生产唯一门，返回(外信封, 业务dict)。"""
    p = {"op": op, "store_dir": store}
    p.update(kw)
    env = api.run_task("collab_flow", p, probe=True)
    biz = env.get("result", {})
    if isinstance(biz, dict) and "result" in biz and isinstance(biz["result"], dict):
        biz = biz["result"]
    return env, biz


class TestProdGate(unittest.TestCase):
    def test_01_registered_in_caps(self):
        """能力位真在册：门看得见，不报 unknown capability。"""
        from gbt_allinone.caps_registry import BENIGN_CAPS
        self.assertIn("collab_flow", BENIGN_CAPS)

    def test_02_classify_via_gate(self):
        env, biz = _gate("classify", tempfile.mkdtemp(prefix="cf-prod-"), task=_task("G-C")[1])
        self.assertTrue(env.get("ok"))
        self.assertEqual(biz.get("level"), "fast")

    def test_03_run_fast_via_gate(self):
        store, task = _task("G-FAST")
        env, biz = _gate("run", store, task=task)
        self.assertTrue(env.get("ok"))
        self.assertEqual(biz["result"]["level"], "fast")
        self.assertTrue(biz["result"]["accepted"]["ok"])

    def test_04_run_full_via_gate(self):
        store, task = _task("G-FULL", domains=["侦察员", "创作大师", "视频师", "安全官"])
        env, biz = _gate("run", store, task=task,
                         departments=["侦察员", "创作大师", "视频师", "安全官"])
        self.assertTrue(env.get("ok"))
        self.assertEqual(biz["result"]["level"], "full")
        self.assertTrue(biz["result"]["accepted"]["ok"])

    def test_05_separation_via_gate(self):
        env, biz = _gate("separation", tempfile.mkdtemp(prefix="cf-prod-"))
        self.assertTrue(env.get("ok"))
        self.assertTrue(biz.get("result"))

    def test_06_negative_entry_cannot_decide(self):
        wf = cf.Workflow(tempfile.mkdtemp(prefix="cf-prod-"))
        with self.assertRaises(cf.AuthorityError):
            wf.router.unified_entry(_task("G-N1")[1], want_decide=True)

    def test_07_negative_no_second_boss(self):
        wf = cf.Workflow(tempfile.mkdtemp(prefix="cf-prod-"))
        with self.assertRaises(cf.AuthorityError):
            wf.register_agent("副指挥官", can_decide=True)

    def test_08_negative_fastlane_gate(self):
        wf = cf.Workflow(tempfile.mkdtemp(prefix="cf-prod-"))
        task = _task("G-N2")[1]
        task["evidence"] = "/no/such/path"
        self.assertFalse(wf.run(task)["ok"])

    def test_09_negative_scope(self):
        wf = cf.Workflow(tempfile.mkdtemp(prefix="cf-prod-"))
        with self.assertRaises(cf.BoundaryError):
            cf.check_scope(_task("G-N3")[1], "金融师")

    def test_10_negative_risk_never_fastlane(self):
        wf = cf.Workflow(tempfile.mkdtemp(prefix="cf-prod-"))
        for tok in ("花钱", "对外发布", "不可逆"):
            self.assertEqual(wf.router.classify(_task("G-N4-"+tok, text="要"+tok)[1]), "full")

    def test_11_envelope_has_stamp(self):
        env, _ = _gate("classify", tempfile.mkdtemp(prefix="cf-prod-"), task=_task("G-S")[1])
        self.assertIn("gbt_stamp", env)
        self.assertTrue(env["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
