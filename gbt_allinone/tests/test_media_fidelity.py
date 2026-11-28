# -*- coding: utf-8 -*-
"""媒体保真链判据（2026-11-26 主人令）。

守三条不变量：
  ① 采集保真：原版字节原封不动落盘，sha256 前后一致
  ② 转化保真：喂模型按魔数原字节直传，不丢 alpha、不无条件重编码；超限才降采样且标 degraded
  ③ 重生成回流：模型回的图落盘 + data URL 回前端，没图如实报 no_image
"""
import base64
import hashlib
import io
import os
import tempfile
import unittest

from gbt_allinone import media_fidelity as MF


def _png(alpha=False, size=(16, 16)):
    from PIL import Image
    im = Image.new("RGBA" if alpha else "RGB", size,
                   (200, 30, 40, 128) if alpha else (200, 30, 40))
    b = io.BytesIO()
    im.save(b, format="PNG")
    return b.getvalue()


class TestMediaFidelity(unittest.TestCase):
    def test_verify_selfcheck(self):
        r = MF.run("verify")
        self.assertTrue(r["ok"], "自检失败：%s" % r.get("failed"))
        self.assertGreaterEqual(r["checks"], 5)

    def test_capture_is_byte_identical(self):
        raw = _png()
        r = MF.run("capture", data=raw, name="test_cap")
        self.assertTrue(r["ok"])
        self.assertEqual(r["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(r["bytes"], len(raw))
        self.assertTrue(os.path.isfile(r["path"]))
        self.assertEqual(open(r["path"], "rb").read(), raw, "落盘必须逐字节等于原版")
        self.assertTrue(r["original"])

    def test_payload_lossless_no_reencode(self):
        raw = _png(alpha=True)
        r = MF.run("payload", source=raw)
        self.assertTrue(r["ok"])
        self.assertTrue(r["lossless"])
        self.assertFalse(r["degraded"])
        self.assertEqual(r["mime"], "image/png")
        self.assertEqual(r["sha256_sent"], hashlib.sha256(raw).hexdigest(),
                         "喂模型的字节必须就是原版（零重编码）")
        self.assertTrue(r["data_url"].startswith("data:image/png;base64,"))
        # 原版字节确实在 data URL 里
        sent = base64.b64decode(r["data_url"].split(",", 1)[1])
        self.assertEqual(sent, raw)

    def test_sniff_mime_by_magic(self):
        self.assertEqual(MF.sniff(_png()), ("image/png", "png"))
        # JPEG 魔数
        self.assertEqual(MF.sniff(b"\xff\xd8\xff\xe0" + b"\x00" * 20)[0], "image/jpeg")
        self.assertEqual(MF.sniff(b"")[0], "")

    def test_payload_downscale_is_honest(self):
        # 小图强制极小上限 + 允许降采样 ⇒ 必须如实标 degraded，不冒充原版
        raw = _png(size=(64, 64))
        r = MF.payload(raw, max_bytes=1, max_side=8, allow_downscale=True)
        self.assertTrue(r["ok"])
        self.assertTrue(r["degraded"])
        self.assertFalse(r["lossless"])
        self.assertNotEqual(r["sha256_sent"], r["sha256_original"])
        self.assertIn("降采样", r["why_degraded"])

    def test_payload_no_downscale_refuses(self):
        raw = _png(size=(64, 64))
        r = MF.payload(raw, max_bytes=1, allow_downscale=False)
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "too_large")

    def test_regenerate_b64_json_to_data_url(self):
        raw = _png()
        b64 = base64.b64encode(raw).decode()
        r = MF.run("regenerate", model_payload={"b64_json": b64})
        self.assertTrue(r["ok"])
        img = r["images"][0]
        self.assertEqual(img["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertTrue(os.path.isfile(img["path"]))
        self.assertTrue(img["data_url"].startswith("data:image/png;base64,"))
        self.assertEqual(open(img["path"], "rb").read(), raw, "重生成落盘必须逐字节等于模型吐的")

    def test_regenerate_chat_content_image_url(self):
        raw = _png()
        url = "data:image/png;base64," + base64.b64encode(raw).decode()
        payload = {"content": [{"type": "text", "text": "好"},
                               {"type": "image_url", "image_url": {"url": url}}]}
        r = MF.regenerate(payload)
        self.assertTrue(r["ok"])
        self.assertEqual(r["count"], 1)
        self.assertEqual(r["images"][0]["sha256"], hashlib.sha256(raw).hexdigest())

    def test_regenerate_no_image_is_honest(self):
        r = MF.regenerate({"text": "只有文字"})
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "no_image")
        self.assertIn("不伪造", r["note"])

    def test_via_run_task(self):
        from gbt_allinone import api
        for op, p in (("status", {}), ("verify", {})):
            r = api.run_task("media_fidelity", {"op": op, **p})
            body = r.get("gbt_result", r)
            self.assertEqual(body.get("status"), "ok", "%s 应 ok：%s" % (op, str(body)[:200]))


if __name__ == "__main__":
    unittest.main()
