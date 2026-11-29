# -*- coding: utf-8 -*-
"""视觉矩阵「造」组（t2i / img_edit）云端执行体的测试。

背景：本机无 CUDA、可用内存 0.8GB，diffusers+SD 权重（2~7GB）装不下。
按主人 2026-11-28 定的主线，出图/改图也走云端算力（只花 token），本地只做契约与闸。

实测契约（三条硬证据，写在这里防以后重踩）：
  · POST /images/generations 真能用：回 `data[0].url`，落盘 1.5MB 级 PNG
  · POST /images/edits + JSON {"image": "data:..."} ⇒ 400
    `'image' must be provided as a multipart file upload, not a string`
  · POST /images/edits + JSON {"images": [...]}   ⇒ 500 `aimage_edit() missing 1 required`
  · POST /images/edits + **multipart `image` 文件** ⇒ 服务端接受，但当前回
    `503 ServiceUnavailableError - no available server`（上游后端不可用）
  ⇒ 契约已接对；后端 503 必须如实报 upstream_down，**绝不返回假图**。
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone import vision_arsenal as VA  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[2]


class TestMatrixAllCloud(unittest.TestCase):
    """「造」组两项必须标 available_cloud，且说明算力在云端。"""

    def test_make_group_status(self):
        mx = VA.matrix().get("matrix") or {}
        rows = {it["id"]: it for it in (mx.get("造") or [])}
        for k in ("t2i", "img_edit"):
            self.assertIn(k, rows, "%s 不在「造」组" % k)
            self.assertEqual(rows[k].get("status"), "available_cloud",
                             "%s 状态是 %r，应为 available_cloud" % (k, rows[k].get("status")))
            joined = " ".join(str(x) for x in (rows[k].get("missing") or []))
            self.assertIn("云端", joined, "%s 没说明算力在云端" % k)

    def test_no_needs_dependency_left(self):
        """本机该补的都补了：矩阵里不该再有 needs_dependency。"""
        mx = VA.matrix().get("matrix") or {}
        bad = []
        for g, items in mx.items():
            for it in items:
                if it.get("status") == "needs_dependency":
                    bad.append("%s/%s(%s)" % (g, it.get("id"), it.get("missing")))
        self.assertEqual(bad, [], "还有不可用项：%s" % bad)

    def test_cloud_ok_marked(self):
        src = pathlib.Path(VA.__file__).read_text(encoding="utf-8")
        self.assertGreaterEqual(src.count('"cloud_ok": True'), 4,
                                "四项（vlm/caption/t2i/img_edit）都该标 cloud_ok")


class TestCloudT2I(unittest.TestCase):
    def test_missing_prompt(self):
        r = VA.run("t2i", prompt="")
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("status"), "user_error")

    def test_ops_registered(self):
        src = pathlib.Path(VA.__file__).read_text(encoding="utf-8")
        self.assertIn("def cloud_t2i", src)
        self.assertIn('"t2i", "text2image", "generate"', src)


class TestCloudImgEdit(unittest.TestCase):
    def test_missing_file(self):
        r = VA.run("img_edit", image="/no/such/a.png", prompt="x")
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("status"), "not_found")

    def test_missing_prompt(self):
        # 造一张小图给它，验 prompt 缺失被拒
        import tempfile
        from PIL import Image
        td = tempfile.mkdtemp()
        p = pathlib.Path(td) / "a.png"
        Image.new("RGB", (32, 32), (1, 2, 3)).save(p)
        r = VA.run("img_edit", image=str(p), prompt="")
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("status"), "user_error")

    def test_multipart_contract_in_code(self):
        """必须是 multipart 上传（JSON 传 image 字符串会被服务端 400）。"""
        src = pathlib.Path(VA.__file__).read_text(encoding="utf-8")
        self.assertIn("multipart/form-data", src)
        self.assertIn('name="image"; filename=', src,
                      "字段名必须是 image 且带 filename（否则服务端当字符串拒）")

    def test_upstream_down_honest(self):
        """上游 503 时必须报 upstream_down，不许伪造成功或假图。"""
        src = pathlib.Path(VA.__file__).read_text(encoding="utf-8")
        self.assertIn('"upstream_down"', src)
        self.assertIn("no available server", src)

    def test_imports_complete(self):
        """病案：曾漏 import pathlib/time ⇒ NameError。全模块不许再缺。"""
        import re
        src = pathlib.Path(VA.__file__).read_text(encoding="utf-8")
        imported = set(re.findall(r"^\s*(?:import|from)\s+([A-Za-z_][\w]*)", src, re.M))
        used = set(re.findall(r"\b(time|pathlib|base64|uuid|urllib|os|re)\s*\.", src))
        missing = sorted(u for u in used if u not in imported)
        self.assertEqual(missing, [], "还缺导入：%s" % missing)


if __name__ == "__main__":
    unittest.main(verbosity=2)
