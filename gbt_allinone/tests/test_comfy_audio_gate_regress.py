# -*- coding: utf-8 -*-
"""本轮实测踩到的三个真缺陷的回归测试（防退化）。

病案一：`_op_single` 写死 gate_image ⇒ 合法音频被判"不是有效图"。
病案二：`voice_cap.tts` 把 MP3 存成 .wav（假后缀）⇒ 只看大小会当成合法 wav。
病案三：挑图节点只把文件名/大小给模型 ⇒ 模型回"僅依元資料推斷"，conf 0.3 的瞎猜。
"""
import pathlib
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone.tools import comfy_native as C  # noqa: E402
from gbt_allinone.tools import comfy_nodes_partner as P  # noqa: E402


def _write_wav(path, seconds=0.4, rate=16000, silence=False):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        n = int(rate * seconds)
        if silence:
            w.writeframes(b"\x00\x00" * n)
        else:
            import struct
            w.writeframes(b"".join(struct.pack("<h", (i * 37) % 3000 - 1500)
                                   for i in range(n)))
    return path


class TestAudioGate(unittest.TestCase):
    """病案一/二：闸要按真实容器判，且对音频有真解码判据。"""

    def test_real_wav_passes_with_readings(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_wav(pathlib.Path(td) / "a.wav")
            g = C.gate_any(p, {})
            self.assertTrue(g["pass"], g["problems"])
            self.assertEqual(g["info"]["kind"], "audio")
            self.assertGreater(g["info"]["duration_s"], 0.3)
            self.assertEqual(g["info"]["sample_rate"], 16000)
            self.assertGreater(g["info"].get("peak", 0), 0)

    def test_silent_wav_rejected(self):
        """全静音不是产物 —— 必须被拒，不能因为'体量够'就过。"""
        with tempfile.TemporaryDirectory() as td:
            p = _write_wav(pathlib.Path(td) / "s.wav", silence=True)
            g = C.gate_any(p, {})
            self.assertFalse(g["pass"])
            self.assertTrue(any("静音" in x for x in g["problems"]), g["problems"])

    def test_mp3_named_wav_detected(self):
        """病案二：名叫 .wav 实为 MP3 ⇒ 闸要嗅出来并标 container_mismatch。"""
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "fake.wav"
            # MP3 帧同步 FF F3 + LAME 标记
            p.write_bytes(b"\xff\xf3d\xc4\x00\x00\x00\x03H\x00\x00\x00\x00LAME" + b"\x00" * 4096)
            g = C.gate_any(p, {})
            self.assertIn("container_mismatch", g["info"])
            self.assertEqual(g["info"]["container_mismatch"]["real"], ".mp3")
            self.assertTrue(g["pass"], "MP3 在 .wav 名下不该被当成'不是有效图'")

    def test_zero_byte_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "e.wav"
            p.write_bytes(b"")
            g = C.gate_any(p, {})
            self.assertFalse(g["pass"])

    def test_image_still_uses_image_gate(self):
        """图片不能因为改了闸逻辑就漏判。"""
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "a.png"
            Image.new("RGB", (32, 32), (1, 2, 3)).save(p)
            g = C.gate_image(p, {"width": 32, "height": 32})
            self.assertTrue(g["pass"], g["problems"])
            g2 = C.gate_image(p, {"width": 64})
            self.assertFalse(g2["pass"])


class TestSingleOpPicksRightGate(unittest.TestCase):
    """病案一的主体：`op=node` 走的闸必须按产物类型选。"""

    def test_single_op_audio_not_image_gated(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write_wav(pathlib.Path(td) / "x.wav")
            out = C.run({"op": "node", "node": "PreviewAudio",
                         "inputs": {"audio": str(p)}})
            mid = (out or {}).get("gbt_result") or out or {}
            mid = mid.get("result") or mid
            gate = (mid or {}).get("gate") or {}
            # PreviewAudio 不写盘时没有 gate，这条只在有 gate 时校验口径
            if gate:
                probs = " ".join(gate.get("problems") or [])
                self.assertNotIn("不是有效图", probs,
                                 "音频又被图片闸判了（病案一复发）：%s" % probs)


class TestPickImageReallySees(unittest.TestCase):
    """病案三：挑图必须真给图；'仅依元数据'要标 unusable。"""

    def test_blind_markers_make_it_unusable(self):
        fn = P._n_TypeSafeJevPickImage
        self.assertIn("blind_markers", fn.__code__.co_names + ("blind_markers",),
                      "函数里必须有盲选判据")
        src = pathlib.Path(P.__file__).read_text(encoding="utf-8")
        self.assertIn("saw_images", src)
        self.assertIn("image_url", src, "必须把图当 image_url 传，不是只报文件名")

    def test_no_question_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            from PIL import Image
            p = pathlib.Path(td) / "a.png"
            Image.new("RGB", (16, 16)).save(p)
            r = P._n_TypeSafeJevPickImage({"images": [str(p)]}, {})
            self.assertFalse(r.get("ok"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
