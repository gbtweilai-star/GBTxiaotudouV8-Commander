# -*- coding: utf-8 -*-
"""传统面补齐件的行为测试（真实语义，不造假）。

判据原则：
· 能在本机独立干的（纯逻辑/本地文件）→ 必须真跑出结果；
· 需要云端凭据的 → 必须如实回 needs_dependency，**不许**假装成功；
· 本机没有的管线 → 必须回 not_wired + why，不许返回假数据。
"""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone.tools import comfy_native as C  # noqa: E402


class TestPartnerNodesWired(unittest.TestCase):
    """六个节点都必须在 NODES 里，并且有可调函数。"""

    NAMES = ("AgnesFromComfyImage", "AgnesImageGen", "GatewayImageGen",
             "BreezeTextToSpeech", "TypeSafeJevPickImage", "BatchCameras")

    def test_all_present(self):
        for n in self.NAMES:
            self.assertIn(n, C.NODES, "%s 没挂进 NODES" % n)

    def test_all_callable(self):
        for n in self.NAMES:
            spec = C.NODES[n]
            self.assertTrue(callable(spec.get("fn")), "%s 没有可调 fn" % n)
            self.assertIsInstance(spec.get("desc"), str)
            self.assertTrue(spec["desc"].strip(), "%s desc 是空的" % n)

    def test_no_contract_traditional_missing(self):
        """传统面必须清零（这是本补齐件的唯一来历）。

        口径 = coverage 自己的 `_cat()`（从源码抽出来跑，不另发明一套）：
        它把「纯 CPU 可补的传统算子」归 traditional，把厂商付费节点归 cloud。
        """
        con = C._contract_load()
        self.assertTrue(con, "契约快照读不到，不能判覆盖率")
        src = pathlib.Path(C.__file__).read_text(encoding="utf-8")
        seg = src[src.index("    def _cat(name: str) -> str:"):src.index('    by_cat = {"traditional"')]
        ns = {}
        exec("\n".join(ln[4:] for ln in seg.splitlines()), ns)  # noqa: S102 —— 与源码同源
        _cat = ns["_cat"]
        miss = sorted(set(con) - set(C.NODES))
        trad = [n for n in miss if _cat(n) == "traditional"]
        self.assertEqual(trad, [], "传统面还有漏：%s" % trad)


class TestBatchCameras(unittest.TestCase):
    _SPEC = staticmethod(C.NODES["BatchCameras"]["fn"])

    def test_no_input_is_not_wired(self):
        r = self._SPEC({}, {})
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("status"), "not_wired")
        self.assertIn("3D", r.get("why", ""))

    def test_normalizes_real_cameras(self):
        r = self._SPEC({"cameras": [{"position": [1, 2, 3], "target": [0, 0, 0], "fov": 60}]}, {})
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r["count"], 1)
        cam = r["LOAD3D_CAMERA"][0]
        self.assertEqual(cam["position"], [1, 2, 3])
        self.assertEqual(cam["fov"], 60.0)

    def test_bad_type_rejected(self):
        r = self._SPEC({"cameras": "notalist"}, {})
        self.assertFalse(r.get("ok"))
        self.assertIn("user_error", r.get("error", ""))


class TestTypeSafeJevPickImage(unittest.TestCase):
    _SPEC = staticmethod(C.NODES["TypeSafeJevPickImage"]["fn"])

    def test_missing_images(self):
        r = self._SPEC({"question": "哪张是猫"}, {})
        self.assertFalse(r.get("ok"))
        self.assertIn("images", r.get("error", ""))

    def test_missing_question(self):
        r = self._SPEC({"images": ["a.png"]}, {})
        self.assertFalse(r.get("ok"))
        self.assertIn("question", r.get("error", ""))

    def test_absent_files_rejected(self):
        r = self._SPEC({"images": ["/no/such/x.png"], "question": "挑一张"}, {})
        self.assertFalse(r.get("ok"))
        self.assertIn("不在", r.get("error", ""))

    def test_no_credential_fails_closed(self):
        """没凭据时必须是 needs_dependency / judge_unavailable，不许瞎猜下标。"""
        with tempfile.TemporaryDirectory() as td:
            from PIL import Image
            p1 = os.path.join(td, "a.png")
            p2 = os.path.join(td, "b.png")
            Image.new("RGB", (8, 8), (255, 0, 0)).save(p1)
            Image.new("RGB", (8, 8), (0, 0, 255)).save(p2)
            old = {k: os.environ.get(k) for k in
                   ("AGNES_BASE_URL", "AGNES_API_KEY", "GBT_AGNES_BASE", "GBT_AGNES_KEY")}
            try:
                for k in old:
                    os.environ.pop(k, None)
                # 屏蔽盘上配置候选，确保真的"没凭据"
                saved = C._AGNES_CONF_CANDIDATES
                C._AGNES_CONF_CANDIDATES = []
                try:
                    r = self._SPEC({"images": [p1, p2], "question": "哪张是红的"}, {})
                finally:
                    C._AGNES_CONF_CANDIDATES = saved
            finally:
                for k, v in old.items():
                    if v is not None:
                        os.environ[k] = v
            self.assertFalse(r.get("ok"), "没凭据却回了成功：%r" % r)
            self.assertIn(r.get("status"), ("needs_dependency", "judge_unavailable"))
            self.assertNotIn("INT", r)


class TestAgnesImageGen(unittest.TestCase):
    _SPEC = staticmethod(C.NODES["AgnesImageGen"]["fn"])

    def test_missing_prompt(self):
        r = self._SPEC({"output_dir": "."}, {})
        self.assertFalse(r.get("ok"))
        self.assertIn("prompt", r.get("error", ""))

    def test_no_credential_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            old = {k: os.environ.get(k) for k in
                   ("AGNES_BASE_URL", "AGNES_API_KEY", "GBT_AGNES_BASE", "GBT_AGNES_KEY")}
            saved = C._AGNES_CONF_CANDIDATES
            try:
                for k in old:
                    os.environ.pop(k, None)
                C._AGNES_CONF_CANDIDATES = []
                r = self._SPEC({"prompt": "一只猫", "output_dir": td}, {})
            finally:
                C._AGNES_CONF_CANDIDATES = saved
                for k, v in old.items():
                    if v is not None:
                        os.environ[k] = v
            self.assertFalse(r.get("ok"))
            self.assertEqual(r.get("status"), "needs_dependency")
            self.assertEqual(list(pathlib.Path(td).glob("*.png")), [], "没凭据却落了图")


class TestGatewayImageGen(unittest.TestCase):
    _SPEC = staticmethod(C.NODES["GatewayImageGen"]["fn"])

    def test_no_config_is_needs_dependency(self):
        old = {k: os.environ.get(k) for k in ("GBT_GATEWAY_BASE", "GBT_GATEWAY_KEY")}
        try:
            for k in old:
                os.environ.pop(k, None)
            r = self._SPEC({"prompt": "x"}, {})
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("status"), "needs_dependency")


class TestAgnesFromComfyImage(unittest.TestCase):
    _SPEC = staticmethod(C.NODES["AgnesFromComfyImage"]["fn"])

    def test_missing_image(self):
        r = self._SPEC({}, {})
        self.assertFalse(r.get("ok"))
        self.assertIn("image", r.get("error", ""))

    def test_absent_file(self):
        r = self._SPEC({"image": "/no/such/a.png"}, {})
        self.assertFalse(r.get("ok"))

    def test_no_credential_fails_closed(self):
        """没凭据时必须如实 needs_dependency，不许假装上传成功。"""
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "a.png")
            Image.new("RGB", (4, 4), (0, 255, 0)).save(p)
            old = {k: os.environ.get(k) for k in
                   ("AGNES_BASE_URL", "AGNES_API_KEY", "GBT_AGNES_BASE", "GBT_AGNES_KEY")}
            saved = C._AGNES_CONF_CANDIDATES
            try:
                for k in old:
                    os.environ.pop(k, None)
                C._AGNES_CONF_CANDIDATES = []
                r = self._SPEC({"image": p}, {})
            finally:
                C._AGNES_CONF_CANDIDATES = saved
                for k, v in old.items():
                    if v is not None:
                        os.environ[k] = v
            self.assertFalse(r.get("ok"), "没凭据却报桥接成功")
            self.assertIn(r.get("status"),
                          ("needs_dependency", "bridge_unavailable"))


class TestBreezeTextToSpeech(unittest.TestCase):
    _SPEC = staticmethod(C.NODES["BreezeTextToSpeech"]["fn"])

    def test_missing_text(self):
        r = self._SPEC({}, {})
        self.assertFalse(r.get("ok"))
        self.assertIn("text", r.get("error", ""))

    def test_voice_cap_importable(self):
        from gbt_allinone import voice_cap
        self.assertTrue(callable(voice_cap.tts))


if __name__ == "__main__":
    unittest.main(verbosity=2)





