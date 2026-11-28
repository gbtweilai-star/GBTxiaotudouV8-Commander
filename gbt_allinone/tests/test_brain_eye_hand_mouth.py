# -*- coding: utf-8 -*-
"""脑眼手嘴同拍判据（2026-11-27 主人令）。

三条硬口径：
  ① 同拍闭环：loop 一次跑完 眼→脑→嘴→手→验，不出现「截图→我看→再操作」的割裂
  ② 禁截图传统动作：眼走持续帧流（eye-stream 的 latest()），不是每次动作现截一张
  ③ 嘴 = 台湾腔女声 zh-TW-HsiaoChenNeural，且有 say_on 开关；说话 best-effort 不阻断动作
"""
import inspect
import os
import tempfile
import unittest

from gbt_allinone import vision_loop as V


class TestBrainEyeHandMouth(unittest.TestCase):
    def test_loop_signature_has_mouth(self):
        sig = inspect.signature(V.loop)
        self.assertIn("speak", sig.parameters, "loop 没有 speak 参数 ⇒ 嘴没接进同拍")
        self.assertIn("say_on", sig.parameters, "loop 没有 say_on ⇒ 说不清何时说话")
        self.assertIn("expect", sig.parameters, "真操作必须明确预期")

    def test_loop_is_same_beat_chain(self):
        """同拍链条四个钩子都在同一函数里，不许分成截图/看/动三段。"""
        src = inspect.getsource(V.loop)
        for step in ("look()", "think(", "act(", "verify("):
            self.assertIn(step, src, f"同拍链缺 {step}")
        # 嘴在闭环内部（动前/动后），不是外部补一句
        self.assertIn("_say(", src, "嘴没在闭环里")

    def test_eye_is_continuous_stream_not_screenshot(self):
        """眼必须走持续帧流（eye-stream），不许退回按需截图。"""
        src = inspect.getsource(V._eye)
        self.assertIn("eye-stream", src)
        eye = V._eye()
        if eye is None:
            self.skipTest("eye-stream 不在盘（本轮只验代码口径）")
        self.assertTrue(hasattr(eye, "latest") or any(
            hasattr(x, "latest") for x in vars(eye).values()),
            "eye-stream 没暴露 latest() ⇒ 不是持续帧流")

    def test_mouth_is_taiwan_female_voice(self):
        """嘴默认台湾腔女声——真合成一段，校验 voice 字段。"""
        tmp = tempfile.mkdtemp(prefix="mouth_")
        old = os.environ.get("GBT_STORE_DIR")
        os.environ["GBT_STORE_DIR"] = tmp
        try:
            r = V._say("腦眼手嘴同步，我邊看邊動手。", play=False)
        finally:
            if old is None:
                os.environ.pop("GBT_STORE_DIR", None)
            else:
                os.environ["GBT_STORE_DIR"] = old
        if not r.get("ok") and "edge" in str(r.get("why", "")).lower():
            self.skipTest("edge-tts 不可用：%s" % r.get("why"))
        self.assertTrue(r.get("ok"), f"嘴说不出：{r}")
        self.assertEqual(r.get("voice"), "zh-TW-HsiaoChenNeural",
                         "嘴不是台湾腔女声（曉臻）")

    def test_empty_text_refuses_to_speak(self):
        r = V._say("")
        self.assertFalse(r.get("ok"))
        self.assertIn("没内容", r.get("why", ""))

    def test_speak_op_wired(self):
        """speak 是屏幕闭环的嘴口（走 voice 位），不许空说。"""
        r = V.run("speak", text="")
        self.assertFalse(r.get("ok"))


if __name__ == "__main__":
    unittest.main()
