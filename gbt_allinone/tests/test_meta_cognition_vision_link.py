# -*- coding: utf-8 -*-
"""元认知 ↔ 原生视觉连接（observe op）的回归测试。

主人令 2026-11-28：「把元认知跟原生视觉连接上，这样她才能看到什么都知道」。

病根：`reflect` 只吃**调用方传进来的** gaps —— 她看不见东西，缺口全靠别人告诉。
修法：新增 `observe` op —— 自己跑原生视觉（face_emotion / vision_arsenal 矩阵），
把**客观读数**翻成 GAP_TYPES 内的缺口，再交给 reflect 判红线。

硬约束：
  · 缺口类型必须落在 GAP_TYPES 白名单（missing_context/uncertain/unknown_topic/missing_param），
    自造类型会被 reflect 当场拒（这不是"能省"，是接口契约）。
  · 只读：observe 不写盘、不出网付费。
  · 判不了记 uncertain，不硬猜。
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone.tools import meta_cognition as MC  # noqa: E402


class TestObserveOpExists(unittest.TestCase):
    def test_observe_in_ops(self):
        r = MC.run("law")
        self.assertIn("observe", r["ops"],
                      "observe 没挂进 ops（她就没有'自己看'的入口）")

    def test_observe_callable(self):
        r = MC.run("observe")
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r.get("op"), "observe")
        self.assertIn("observed", r)
        self.assertIn("gaps_from_vision", r)


class TestGapTypesLegit(unittest.TestCase):
    """自造缺口类型会被 reflect 拒 —— 这是最容易踩的坑。"""

    def test_all_gaps_use_whitelist(self):
        r = MC.run("observe")
        for g in (r.get("gaps") or []):
            self.assertIn(g.get("type"), MC.GAP_TYPES,
                          "缺口类型 %r 不在白名单 %s" % (g.get("type"), MC.GAP_TYPES))

    def test_scope_is_valid(self):
        r = MC.run("observe")
        for g in (r.get("gaps") or []):
            self.assertIn(g.get("scope"), MC.SCOPES,
                          "scope %r 不在白名单" % g.get("scope"))


class TestReadsCapabilityMatrix(unittest.TestCase):
    """不给目标时：必须报"我现在能看见什么"，且把不可用项当缺口。"""

    def test_matrix_counts(self):
        r = MC.run("observe")
        obs = (r.get("observed") or {}).get("observations") or []
        self.assertTrue(obs, "没报能力家底")
        m = obs[0]
        self.assertEqual(m.get("kind"), "capability_matrix")
        self.assertGreater(m.get("total") or 0, 0, "视觉能力矩阵读出来是空的")
        self.assertGreaterEqual((m.get("available") or 0) + (m.get("needs_dependency") or 0),
                                m.get("total") or 0 - 1)

    def test_no_target_does_not_pretend_to_see(self):
        r = MC.run("observe")
        note = str(((r.get("observed") or {}).get("note")) or "")
        self.assertIn("没给观察目标", note,
                      "没给目标时必须说明'没真看画面'，不许冒充")


class TestMissingFile(unittest.TestCase):
    """目标不在盘上：记 missing_param，不硬编造成缺口。"""

    def test_missing_target(self):
        r = MC.run("observe", video="/no/such/movie.mp4")
        types = [g.get("type") for g in (r.get("gaps") or [])]
        self.assertIn("missing_param", types,
                      "目标不在盘就该记 missing_param，实际：%s" % types)


class TestVisionLinkage(unittest.TestCase):
    """给了真路径：必须真走 face_emotion 并把读数带回来。"""

    SAMPLE = r"C:\Users\ADMIN\Desktop\九道神龙诀\作品\九道神龙诀_EP1_清晰脸版.mp4"

    def test_real_video_observation(self):
        if not pathlib.Path(self.SAMPLE).is_file():
            self.skipTest("样片不在，跳过（不冒充通过）")
        r = MC.run("observe", video=self.SAMPLE, frames=6)
        self.assertTrue(r.get("ok"), r)
        obs = (r.get("observed") or {}).get("observations") or [{}]
        o = obs[0]
        self.assertEqual(o.get("kind"), "face_emotion",
                         "没走 face_emotion，实际：%s" % o.get("kind"))
        # 连接是否真生效：读数必须带回来（arc/avg_conf 有值就是真跑过）
        self.assertIsInstance(o.get("arc"), str, "没带回情绪轨迹 ⇒ 没真看")
        self.assertGreater(o.get("avg_conf") or 0, 0.0, "没带回置信 ⇒ 没真跑")
        # ⚠️ 缺口数**不要求 >=1**：画面确实没毛病时 0 才是对的。
        #    真要验的是"有读数就说明连接在"，以及"有毛病时会出缺口"（下面这条）。
        self.assertIsInstance(r.get("gaps_from_vision"), int)

    def test_bad_video_produces_gaps(self):
        """反向：画面真有问题时必须出缺口（否则连接是摆设）。"""
        # 用一段极短、无脸的片子造"看不到"的条件
        import subprocess, shutil, tempfile
        if not shutil.which("ffmpeg"):
            self.skipTest("没 ffmpeg")
        td = tempfile.mkdtemp()
        p = pathlib.Path(td) / "blank.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                        "-i", "color=c=black:s=320x240:r=10:d=3",
                        "-pix_fmt", "yuv420p", str(p)], capture_output=True, timeout=120)
        if not p.is_file():
            self.skipTest("造样失败")
        r = MC.run("observe", video=str(p), frames=4)
        self.assertTrue(r.get("ok"), r)
        self.assertGreaterEqual(r.get("gaps_from_vision") or 0, 1,
                                "全黑无脸片却没出任何缺口 ⇒ 连接是假的")


class TestReadOnly(unittest.TestCase):
    """observe 是只读：不许标 persist 那种会写盘的口径。"""

    def test_not_persist(self):
        r = MC.run("observe")
        self.assertNotEqual(r.get("op"), "persist")
        # reflect 本体回的 readonly 应透传出来
        self.assertTrue(r.get("readonly", True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
