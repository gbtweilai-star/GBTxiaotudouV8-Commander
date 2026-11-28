# -*- coding: utf-8 -*-
"""AntiCAP 验证码专用视觉接入判据（2026-11-27）。

接法：gbt-vendor-intake 招三「纯逻辑直取 + 手用我们自己的」——
零 torch，用 onnxruntime 跑 AntiCAP 模型，检测类走我们自己的 yolo。
判据既验「接线在位」，也如实标注「准确率边界」（不造绿）。
"""
import os
import tempfile
import unittest
from pathlib import Path

from gbt_allinone.tools import anticap_cap as AC


class TestAntiCapCap(unittest.TestCase):
    def test_status_models_in_place(self):
        s = AC.status()
        self.assertTrue(s["ok"], "AntiCAP 模型目录不在位")
        self.assertGreaterEqual(len(s.get("models") or []), 7,
                                "应有 7 个 AntiCAP 模型")
        self.assertIn("math_solver", s.get("modules", []))

    def test_verify_selfcheck(self):
        r = AC.verify()
        self.assertTrue(r["ok"], "自检失败：%s" % r.get("failed"))
        self.assertEqual(r["checks"], 4)

    def test_math_real_recognition(self):
        """真造一张 3+5=? 图，AntiCAP 应认出 8（加法是它擅长的）。"""
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ImportError:
            self.skipTest("无 PIL")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "math.png"
            img = Image.new("RGB", (200, 70), "white")
            dr = ImageDraw.Draw(img)
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 40)
            except Exception:
                font = ImageFont.load_default()
            dr.text((20, 10), "3+5=?", fill="black", font=font)
            img.save(p)
            r = AC.math(str(p))
            self.assertIn(str(r).strip(), ("8", "8.0"),
                          "3+5 应得 8，实测 %r（准确率边界如实记录）" % r)

    def test_similarity_identical_is_one(self):
        """同一张图相似度应为 1.0。"""
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("无 PIL")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.png"
            Image.new("RGB", (64, 64), "blue").save(p)
            r = AC.similarity(str(p), str(p))
            self.assertAlmostEqual(float(r), 1.0, places=2,
                                   msg="同图相似度应≈1.0，实测 %r" % r)

    def test_unknown_op_fail_closed(self):
        r = AC.run("no_such_op")
        self.assertFalse(r["ok"])
        self.assertIn("未知 op", r.get("reason", ""))

    def test_via_run_task(self):
        from gbt_allinone import api
        for payload in ({"op": "status"}, {"op": "verify"}):
            r = api.run_task("anticap_captcha", payload)
            b = r.get("gbt_result") if isinstance(r, dict) else None
            b = b if isinstance(b, dict) else r
            res = b.get("result") if isinstance(b, dict) else None
            res = res if isinstance(res, dict) else b
            self.assertTrue(res.get("ok"), "%s 应 ok：%s" % (payload["op"], str(res)[:200]))


if __name__ == "__main__":
    unittest.main()
