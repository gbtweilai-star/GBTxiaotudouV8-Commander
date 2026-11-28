# -*- coding: utf-8 -*-
"""情绪语音判据（2026-11-27 主人令）。

三条硬口径：
  ① 七情六欲都在（喜/怒/哀/惧/爱/恶/欲）+ 现代四档（惊讶/兴奋/认真/戏谑）
  ② 情绪真改韵律：喜升调、哀降调，不是"说了但一个调"
  ③ 播放**在 APP 内**（ffplay/winsound），不弹外部播放器（主人：「每次都要开，麻烦也讨厌」）
"""
import os
import tempfile
import unittest

from gbt_allinone import voice_cap as VC
from gbt_allinone import voice_emotion as VE


class TestVoiceEmotion(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = VE.verify()
        self.assertTrue(r["ok"], f"自检失败: {r.get('failed')}")
        self.assertGreaterEqual(r["checks"], 10)

    def test_seven_emotions(self):
        for k in ("happy", "angry", "sad", "fear", "love", "disgust", "desire"):
            self.assertIn(k, VE.EMOTIONS, f"七情缺 {k}")

    def test_modern_four(self):
        for k in ("surprised", "excited", "serious", "playful"):
            self.assertIn(k, VE.EMOTIONS, f"现代档缺 {k}")

    def test_emotions_change_prosody(self):
        """证伪：不同情绪必须给出不同韵律，否则就是一根平线。"""
        seen = set()
        for k in VE.EMOTIONS:
            p = VE.prosody(k)
            seen.add((p["rate"], p["pitch"], p["volume"]))
        self.assertGreaterEqual(len(seen), 8, "情绪韵律重复太多 ⇒ 听起来还是一个调")

    def test_happy_up_sad_down(self):
        h = VE.prosody("happy")
        s = VE.prosody("sad")
        self.assertTrue(h["pitch"].startswith("+"), h)
        self.assertTrue(s["pitch"].startswith("-"), s)
        self.assertNotEqual(h["rate"], s["rate"])

    def test_chinese_alias(self):
        self.assertEqual(VE.normalize("生气"), "angry")
        self.assertEqual(VE.normalize("难过"), "sad")
        self.assertEqual(VE.normalize("开心"), "happy")

    def test_auto_detect(self):
        self.assertIn(VE.detect("太好了！！全部跑通了")["emotion"], ("excited", "happy"))
        self.assertIn(VE.detect("唉，又坏掉了")["emotion"], ("sad", "angry"))

    def test_explicit_beats_detect(self):
        p = VE.prosody("serious", "太好了！！")
        self.assertEqual(p["emotion"], "serious")
        self.assertEqual(p["source"], "explicit")

    def test_empty_refuses(self):
        self.assertFalse(VE.speak("", "happy")["ok"])


class TestInAppPlayback(unittest.TestCase):
    """播放必须在 APP 内（不弹外部播放器）。"""

    def test_play_inside_has_no_external_window(self):
        """真合成一句再播——必须 ffplay/winsound，不许落到 startfile。"""
        tmp = tempfile.mkdtemp(prefix="play_")
        old = os.environ.get("GBT_STORE_DIR")
        os.environ["GBT_STORE_DIR"] = tmp
        try:
            r = VE.speak("這是 APP 內播放測試。", "neutral", play=False)
            if not r.get("ok"):
                self.skipTest("合成不可用：%s" % r.get("why"))
            pi = VC._play_inside(r["file"])
        finally:
            if old is None:
                os.environ.pop("GBT_STORE_DIR", None)
            else:
                os.environ["GBT_STORE_DIR"] = old
        self.assertTrue(pi.get("ok"), pi)
        self.assertIn(pi.get("how"), ("ffplay", "winsound"), 
                      f"播放落到外部播放器了: {pi.get('how')}")
        self.assertFalse(pi.get("external_window"), "不该弹外部播放器窗口")

    def test_missing_file_reports_honestly(self):
        pi = VC._play_inside("Z:\\no\\such\\file.mp3")
        self.assertFalse(pi.get("ok"))
        self.assertIn("不在", pi.get("why", ""))


if __name__ == "__main__":
    unittest.main()
