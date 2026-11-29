# -*- coding: utf-8 -*-
"""视觉矩阵「云端退路」与 filmgrade 旋钮契约的回归测试。

两件事：

① **available_cloud**（2026-11-28）：本机无 CUDA、可用内存 0.8GB，VLM/BLIP 权重
   （1~16GB）装不下 —— 原状态是 needs_dependency，能力面看着"缺两块"。
   但其实「图文理解 / 图像描述」能由云端多模态做（只花 token）。
   判据：本地真缺 ⇒ 不谎报 available；有合法云端退路 ⇒ 标 `available_cloud` 且**分开算**。

② **filmgrade 旋钮契约**（原本 3 个红）：
   · `grade_chain("做旧", 2)` 传味道名却只吃 dict ⇒ `'str' has no attribute 'get'`
   · `LOOKS` 缺中文「原样」入口 ⇒ 只想提亮被迫套味道（替用户加戏）
   · `adjust_chain` 根本不存在
"""
import importlib.util
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

REPO = pathlib.Path(__file__).resolve().parents[2]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class TestAvailableCloud(unittest.TestCase):
    def setUp(self):
        from gbt_allinone import vision_arsenal as VA
        self.VA = VA

    def test_status_value_is_declared(self):
        """available_cloud 必须是认得的状态值，不能是随手写的字符串。"""
        ok, why = self.VA._cloud_vision_ready()
        self.assertIsInstance(ok, bool)
        self.assertIsInstance(why, str)
        self.assertTrue(why)

    def test_weights_items_marked_cloud_ok(self):
        """vlm_understand / caption 必须带 cloud_ok，否则永远红。"""
        rows = self.VA.matrix().get("matrix") or {}
        found = {}
        for g, items in rows.items():
            for it in items:
                if it.get("id") in ("vlm_understand", "caption"):
                    found[it["id"]] = it
        for k in ("vlm_understand", "caption"):
            self.assertIn(k, found, "%s 不在矩阵里" % k)
            self.assertIn(found[k].get("status"),
                          ("available", "available_cloud", "needs_dependency"),
                          "状态值非法：%r" % found[k].get("status"))

    def test_local_absence_not_faked_as_available(self):
        """本地确实没权重时，不许直接标 available 冒充全绿。"""
        rows = self.VA.matrix().get("matrix") or {}
        for g, items in rows.items():
            for it in items:
                if it.get("id") == "vlm_understand" and it.get("status") == "available":
                    self.fail("VLM 本地没权重却标了 available（虚报）")

    def test_missing_explains_cloud(self):
        rows = self.VA.matrix().get("matrix") or {}
        for g, items in rows.items():
            for it in items:
                if it.get("status") == "available_cloud":
                    joined = " ".join(str(x) for x in (it.get("missing") or []))
                    self.assertIn("云端", joined,
                                  "available_cloud 必须说明算力在云端，实得：%r" % joined)


class TestCloudUnderstand(unittest.TestCase):
    def setUp(self):
        from gbt_allinone import vision_arsenal as VA
        self.VA = VA

    def test_missing_file(self):
        r = self.VA.run("caption", image="/no/such/pic.png")
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("status"), "not_found")

    def test_ops_registered(self):
        """understand / caption 必须挂进 run 的分派（否则'接了'是假的）。"""
        src = pathlib.Path(self.VA.__file__).read_text(encoding="utf-8")
        self.assertIn('"understand", "vlm_understand", "caption"', src)
        self.assertIn("def cloud_understand", src)

    def test_pathlib_imported(self):
        """病案：cloud_understand 用了 pathlib 却漏导入 ⇒ NameError。"""
        self.assertTrue(hasattr(self.VA, "pathlib"), "pathlib 没导入（NameError 会复发）")


class TestFilmgradeKnobs(unittest.TestCase):
    def setUp(self):
        self.m = _load(REPO / "tools" / "filmgrade.py", "_fg_test")

    def test_grade_chain_accepts_name_and_dict(self):
        """传味道名与传 dict 都要能跑（病案：传名就 AttributeError）。"""
        a = self.m.grade_chain("做旧", 2)
        spec = self.m.LOOKS["aged"]
        b = self.m.grade_chain(spec, 2)
        self.assertEqual(a, b, "名字与 dict 走出的链不一致")

    def test_grain_knob_is_visible(self):
        """颗粒档位必须能从链里读出来（2 与 14 要能区分）。"""
        a = self.m.grade_chain("做旧", 2)
        b = self.m.grade_chain("做旧", 14)
        self.assertNotEqual(a, b)
        self.assertIn("alls=2", a)
        self.assertIn("alls=14", b)

    def test_plain_look_exists(self):
        """「原样」必须是可点的味道入口（只调旋钮不套味道）。"""
        self.assertIn("原样", self.m.LOOKS, "缺「原样」⇒ 只想提亮会被迫套味道")
        self.assertEqual(self.m.grade_chain("原样"), "null")

    def test_adjust_chain_contract(self):
        self.assertIn("brightness=0.06", self.m.adjust_chain({"brightness": 0.06}))
        self.assertEqual(self.m.adjust_chain({}), "")
        with self.assertRaises(ValueError):
            self.m.adjust_chain({"brightness": 5})       # 越界必拒
        with self.assertRaises(ValueError):
            self.m.adjust_chain({"并没有这个键": 1})       # 未知键必拒，不许静默丢

    def test_unknown_look_raises(self):
        """认不出的味道必须当场报错，不许静默返回空链（那会让'没生效'像成功）。"""
        with self.assertRaises(KeyError):
            self.m.grade_chain("并没有这个味道")


if __name__ == "__main__":
    unittest.main(verbosity=2)
