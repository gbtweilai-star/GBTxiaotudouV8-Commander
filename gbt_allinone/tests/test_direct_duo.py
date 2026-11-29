# -*- coding: utf-8 -*-
"""direct_duo（男女主同框保脸）的回归测试。

病案（2026-11-29 实测）：双人图贴完左脸后，face_lock 用「最大脸」算相似度，
把右边男主的脸拿去比左边女主锚脸，cos=0.05 误判失败。修法：
① 按左/右选脸（face_order）；② 相似度按「本次被换那张脸」的中心认人，不取最大脸。
这两个测试锁住节点编排，不依赖网络/模型。
"""
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone.tools import comfy_native as C  # noqa: E402


class TestDirectDuo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.base = self.root / "base.png"
        self.base.write_bytes(b"base")
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    def _anchor(self, role="", name="", file_=""):
        return {"ok": True, "file": {"女主": "nv.png", "男主": "nan.png"}.get(role, "x.png"),
                "path": str(self.root / "anchor.png"), "spec": {"role": role, "name": name}}

    def test_two_faces_swaps_left_then_right(self):
        def fake_face_lock(base, face, out, blend=1.0, min_cos=0.6, face_order="largest"):
            self.calls.append(face_order)
            pathlib.Path(out).write_bytes(b"x")
            return {"ok": True, "out": out, "faces_in_base": 2, "cos": 0.8,
                    "face_order": face_order}

        with mock.patch.object(C, "_resolve_anchor_path", side_effect=self._anchor), \
                mock.patch.object(C, "_n_direct", return_value={"ok": True}), \
                mock.patch.object(C, "_run_face_lock", side_effect=fake_face_lock):
            r = C._n_direct_duo({"intent": "two", "out": str(self.root / "out.png"),
                                 "role_a": "女主", "role_b": "男主"}, {})
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(self.calls, ["left", "right"])

    def test_single_face_is_reported_not_forced(self):
        def fake_face_lock(base, face, out, blend=1.0, min_cos=0.6, face_order="largest"):
            pathlib.Path(out).write_bytes(b"x")
            return {"ok": True, "out": out, "faces_in_base": 1, "cos": 0.9}

        with mock.patch.object(C, "_resolve_anchor_path", side_effect=self._anchor), \
                mock.patch.object(C, "_n_direct", return_value={"ok": True}), \
                mock.patch.object(C, "_run_face_lock", side_effect=fake_face_lock):
            r = C._n_direct_duo({"intent": "two", "out": str(self.root / "out.png"),
                                 "role_a": "女主", "role_b": "男主"}, {})
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("status"), "need_two_faces")


if __name__ == "__main__":
    unittest.main(verbosity=2)
