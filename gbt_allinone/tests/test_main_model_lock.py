# -*- coding: utf-8 -*-
"""主模型同步锁定（主人令 2026-11-28「跟主模型同步使用」）的回归测试。

病案：天真导演自己去挑免费小档 `nvidia/...:free`，撞 `rate limit for free users`、
偶发空回答，还把"仅依元数据推断"当真裁判。主人明确：要跟当前会话主模型同一个。

口径（越靠前越优先）：
  ① 调用方显式点名（model/provider/env）⇒ 一字不改；
  ② 没点名 ⇒ 读 model_sync 真源当主模型并使用；
  ③ 真源取不到 / 过期 ⇒ 不硬改选路，如实标 main_sync="none"。

这些测试**只读不调远端**：用 monkeypatch 拦在选路之前，或直接验证纯逻辑。
"""
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone import model_sync as MS  # noqa: E402
from gbt_allinone.llm import cloud_llm as CL  # noqa: E402


class TestModelSyncSource(unittest.TestCase):
    """真源本身：no_auto 必须能只读、不触发远端刷新（否则 cloud_llm 里会递归）。"""

    def test_get_no_auto_does_not_call_remote(self):
        with mock.patch("gbt_allinone.api.run_task",
                        side_effect=AssertionError("no_auto 不许发起远端调用")):
            r = MS.run("get", no_auto=True)
        self.assertTrue(r.get("ok"))
        self.assertIn("model", r)
        self.assertFalse(r.get("refreshed"), "no_auto 下不该出现 refreshed")

    def test_source_file_exists_in_production_store(self):
        """真源必须落在生产 store 里可回读（不是临时目录）。"""
        self.assertTrue(MS.CURRENT.is_file(), "真源不在：%s" % MS.CURRENT)
        self.assertNotIn("Temp", str(MS.CURRENT), "真源不该落在临时目录：%s" % MS.CURRENT)


class TestMainModelLock(unittest.TestCase):
    """锁定逻辑：在选路前插桩，验证 params 被改成主模型 / 不被改。"""

    def _capture(self, **call_kw):
        """跑一次 run(chat)，在 _call_once 处截住，拿到最终用的 provider/model。"""
        seen = {}

        def fake_call_once(wire, url, model, key, body, system, prompt,
                           timeout, prov):
            seen["model"] = model
            seen["provider"] = prov
            raise RuntimeError("stop-here")          # 立刻中止，不外发

        with mock.patch.object(CL, "_call_once", side_effect=fake_call_once):
            try:
                CL.run(action="chat", prompt="只回 OK", purpose="json",
                       temperature=0, **call_kw)
            except Exception:                        # noqa: BLE001
                pass
        return seen

    def test_no_explicit_model_follows_main(self):
        cur = MS.run("get", no_auto=True)
        main_model = str(cur.get("model") or "")
        if not main_model:
            self.skipTest("真源里没有主模型，跳过（不冒充通过）")
        seen = self._capture()
        # 只要真的走到了调用，就该是主模型
        if seen.get("model"):
            self.assertEqual(seen["model"], main_model,
                             "没点名时没跟随主模型：%s != %s" % (seen.get("model"), main_model))

    def test_explicit_model_not_overridden(self):
        seen = self._capture(model="agnes-2.5-flash", provider="agnes")
        if seen.get("model"):
            self.assertEqual(seen["model"], "agnes-2.5-flash", "显式点名被主模型覆盖了")

    def test_explicit_provider_blocks_sync(self):
        """点名 provider 时，不该再读 model_sync 去改（那会顶掉主人的选择）。"""
        with mock.patch.object(MS, "run",
                               side_effect=AssertionError("点名了就不该读 model_sync")) as m:
            try:
                CL.run(action="chat", prompt="只回 OK", purpose="json",
                       model="x-model", provider="x-prov")
            except AssertionError:
                self.fail("点名 provider 后仍去读 model_sync（覆盖风险）")
            except Exception:                        # noqa: BLE001
                pass
            self.assertEqual(m.call_count, 0)


class TestNoRecursion(unittest.TestCase):
    """cloud_llm 读 model_sync 时必须带 no_auto —— 否则 model_sync 过期会反向
    调 cloud_llm chat 刷新，形成 cloud_llm → model_sync → cloud_llm 递归。"""

    def test_reads_with_no_auto(self):
        calls = []
        real_run = MS.run

        def spy(op="status", **kw):
            calls.append((op, dict(kw)))
            return real_run(op, **kw)

        with mock.patch.object(MS, "run", side_effect=spy):
            try:
                CL.run(action="chat", prompt="只回 OK", purpose="json")
            except Exception:                        # noqa: BLE001
                pass
        sync_reads = [c for c in calls if c[0] == "get"]
        if not sync_reads:
            self.skipTest("本次没触发同步读取（例如已点名），跳过")
        for op, kw in sync_reads:
            self.assertTrue(kw.get("no_auto"), "读 model_sync 没带 no_auto，有递归风险：%r" % kw)


class TestExplicitCallDoesNotPolluteSource(unittest.TestCase):
    """病案：显式点名 `model=agnes-2.5-flash` 的调用成功后，把主模型真源改成了 agnes。

    真源该记的是「当前会话主模型」，不是「上一次谁成功过」。
    判据：点名调用一律**不回写**真源（`_main_sync == "synced"` 才写）。
    """

    def test_explicit_call_does_not_write_source(self):
        writes = []

        def spy(op="status", **kw):
            if op == "set":
                writes.append(dict(kw))
                return {"ok": True, "op": "set", "current": dict(kw)}
            return {"ok": True, "op": op, "model": "kilo-auto/free", "provider": "kilo"}

        with mock.patch.object(MS, "run", side_effect=spy):
            with mock.patch.object(CL, "_call_once", return_value="OK"):
                try:
                    CL.run(action="chat", prompt="只回 OK", purpose="json",
                           model="agnes-2.5-flash", provider="agnes")
                except Exception:                    # noqa: BLE001
                    pass
        self.assertEqual(writes, [], "显式点名却回写了主模型真源：%r" % writes)

    def test_synced_call_may_write_source(self):
        """反向：跟随主模型的调用允许回写（保证真源能自更新）。"""
        writes = []

        def spy(op="status", **kw):
            if op == "set":
                writes.append(dict(kw))
                return {"ok": True, "op": "set", "current": dict(kw)}
            return {"ok": True, "op": op, "model": "kilo-auto/free", "provider": "kilo"}

        with mock.patch.object(MS, "run", side_effect=spy):
            with mock.patch.object(CL, "_call_once", return_value="OK"):
                try:
                    CL.run(action="chat", prompt="只回 OK", purpose="json")
                except Exception:                    # noqa: BLE001
                    pass
        # 不强制断言一定写（选路可能没走到），但若写了，来源必须是 cloud_llm_live
        for w in writes:
            self.assertEqual(w.get("source"), "cloud_llm_live")


class TestDialogFollow(unittest.TestCase):
    """2026-11-29 主人令：对话框切模型，天真立即跟随。

    真源不是猜「最新写盘的文件」——子代理/笔记会话也在写盘，会把主模型认错
    （实测：note-taker 子会话 deepseek-flash 抢在真对话框前面）。判据：
    用 DSH `read-receipts.readAt` 锁定「UI 真正打开过的会话」，再读它的
    modelSelection.pending → lastUsed。
    """

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.sessions = root / "sessions"
        self.sessions.mkdir()
        self.current = root / "current.json"
        self.ledger = root / "ledger.jsonl"
        self.rr = root / "read-receipts.json"
        self._orig = (MS.DSH_PROJCACHE, MS.DSH_READ_RECEIPTS, MS.CURRENT, MS.LEDGER)
        MS.DSH_PROJCACHE = self.sessions
        MS.DSH_READ_RECEIPTS = self.rr
        MS.CURRENT = self.current
        MS.LEDGER = self.ledger
        MS._DIALOG_CACHE.update({"key": "", "sel": None})

    def tearDown(self):
        MS.DSH_PROJCACHE, MS.DSH_READ_RECEIPTS, MS.CURRENT, MS.LEDGER = self._orig
        MS._DIALOG_CACHE.update({"key": "", "sel": None})
        self.tmp.cleanup()

    def _write_session(self, sid, model, provider, ts):
        import json
        row = {"record": {"identity": {"cwd": "X"}, "rows": {
            "modelSelection": {"val": {"lastUsed": {"provider": provider, "model": model},
                                       "pending": None}},
            "title": {"val": sid},
        }}}
        (self.sessions / ("%s.json" % sid)).write_text(
            json.dumps(row, ensure_ascii=False), encoding="utf-8")
        import os
        os.utime(self.sessions / ("%s.json" % sid), (ts, ts))

    def test_reads_ui_opened_session_not_newest_file(self):
        """子代理会话写盘更晚，也不能抢走主模型。"""
        import json
        import time
        now = time.time()
        self._write_session("session-dialog", "main-model", "main-prov", now - 60)
        self._write_session("session-subagent", "note-model", "note-prov", now)
        self.rr.write_text(json.dumps(
            {"readAt": {"session-dialog": int((now - 10) * 1000),
                        "session-subagent": int((now - 500) * 1000)}}), encoding="utf-8")
        sel = MS._dsh_dialog_selection()
        self.assertEqual(sel.get("model"), "main-model",
                         "选到了非对话框会话：%r" % sel)

    def test_follow_writes_dialog_value_without_remote_call(self):
        import json
        import time
        now = time.time()
        self._write_session("session-dialog", "new-main", "new-prov", now)
        self.rr.write_text(json.dumps(
            {"readAt": {"session-dialog": int(now * 1000)}}), encoding="utf-8")
        with mock.patch("gbt_allinone.api.run_task",
                        side_effect=AssertionError("follow 不该调 LLM")):
            r = MS.run("follow")
        self.assertTrue(r.get("followed_dialog"))
        self.assertEqual(r.get("model"), "new-main")
        self.assertEqual(r.get("source"), "dsh_dialog")
        saved = json.loads(self.current.read_text(encoding="utf-8"))
        self.assertEqual(saved.get("model"), "new-main")


if __name__ == "__main__":
    unittest.main(verbosity=2)
