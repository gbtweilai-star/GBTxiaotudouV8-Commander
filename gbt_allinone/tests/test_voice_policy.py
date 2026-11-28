# -*- coding: utf-8 -*-
"""嘴的策略判据（2026-11-27 主人令）。

五场景写死：对话说 · **汇报说** · 故障必说 · 有趣必说 · 执行任务静默。
证伪要点：静默场景**真不调嘴**（不是"说了但没声音"）、空文本即便必说场景也不空说。
"""
import os
import tempfile
import unittest

from gbt_allinone import voice_policy as VP


class TestVoicePolicy(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="vp_")
        self._old = os.environ.get("GBT_STORE_DIR")
        if self._old is None:
            os.environ["GBT_STORE_DIR"] = self._tmp.name

    def tearDown(self):
        if self._old is None:
            os.environ.pop("GBT_STORE_DIR", None)
        else:
            os.environ["GBT_STORE_DIR"] = self._old
        self._tmp.cleanup()

    def test_verify_selfcheck(self):
        r = VP.verify()
        self.assertTrue(r["ok"], f"自检失败: {r.get('failed')}")
        self.assertGreaterEqual(r["checks"], 9)

    def test_five_scenes(self):
        self.assertEqual(set(VP.SCENES), {"dialogue", "report", "task", "fault", "fun"})

    def test_must_speak_scenes(self):
        for sc in ("dialogue", "report", "fault", "fun"):
            self.assertTrue(VP.should_speak(sc)["speak"], f"{sc} 应该说话")

    def test_task_is_silent(self):
        self.assertFalse(VP.should_speak("task")["speak"])

    def test_unknown_scene_silent(self):
        r = VP.should_speak("no_such_scene")
        self.assertFalse(r["speak"])
        self.assertIn("不认识的场景", r["why"])

    def test_task_narrate_truly_silent(self):
        """证伪：任务场景必须真的不调嘴（decided=silent），不是说了没声音。"""
        r = VP.narrate("task", "这句不该被念出来")
        self.assertEqual(r["decided"], "silent")
        self.assertNotIn("voice", r)      # 没调 TTS 就没有 voice 字段

    def test_force_overrides_silence(self):
        """force=True 才允许任务场景说（落盘模式，不真出声）。"""
        r = VP.narrate("task", "强制说一句", force=True, play=False)
        if r["decided"] == "failed" and "edge" in str(r.get("why", "")).lower():
            self.skipTest("edge-tts 不可用")
        self.assertEqual(r["decided"], "spoken")
        self.assertEqual(r.get("voice"), "zh-TW-HsiaoChenNeural")

    def test_empty_text_never_speaks(self):
        """即便故障场景，没内容也不空说。"""
        r = VP.narrate("fault", "")
        self.assertEqual(r["decided"], "silent")
        self.assertIn("没内容", r["why"])

    def test_report_speaks_taiwan_voice(self):
        """汇报场景真合成，校验台湾腔女声。"""
        r = VP.narrate("report", "報告：全部做完囉。", play=False)
        if r["decided"] == "failed" and "edge" in str(r.get("why", "")).lower():
            self.skipTest("edge-tts 不可用")
        self.assertEqual(r["decided"], "spoken")
        self.assertEqual(r.get("voice"), "zh-TW-HsiaoChenNeural")

    def test_via_run_task(self):
        from gbt_allinone import api
        for op in ("status", "verify"):
            r = api.run_task("voice_policy", {"op": op})
            b = r.get("gbt_result") if isinstance(r, dict) else None
            b = b if isinstance(b, dict) else r
            res = b.get("result") if isinstance(b, dict) else None
            res = res if isinstance(res, dict) else b
            self.assertTrue(res.get("ok"), f"{op} 应 ok: {str(res)[:160]}")


if __name__ == "__main__":
    unittest.main()
