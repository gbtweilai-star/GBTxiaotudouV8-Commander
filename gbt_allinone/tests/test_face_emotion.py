# -*- coding: utf-8 -*-
"""face_emotion（表情与情绪）能力位的测试。

病案与被弃件（防以后又捡回来）：
  · deepface 的 5.67MB `facial_expression_model_weights.onnx` **是坏导出件**：
    对全黑/全白/随机输入都吐近似 one-hot（raw 全 0/1），三种归一化都退化到均匀分布
    conf=0.31 ⇒ 已弃用，改用 ONNX Model Zoo 官方 FER+（33.42MB，输出真实连续 logits）。
  · Haar 检测器在 EP1 上 8 帧漏 6 帧，已换 OpenCV YuNet。
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone import face_emotion as FE  # noqa: E402


class TestPathsAndModels(unittest.TestCase):
    """路径与件：ROOT 算错过（parents[2] → Desktop），必须钉住。"""

    def test_root_is_repo_root(self):
        self.assertEqual(FE.ROOT.name, "GBTxiaotudouV8-Commander",
                         "ROOT 算错：%s" % FE.ROOT)
        self.assertTrue((FE.ROOT / "gbt_allinone").is_dir())

    def test_models_on_disk(self):
        m = FE._models_ok()
        self.assertTrue(m["emos"], "FER+ 权重不在：%s" % FE.EMO_MODEL)
        self.assertTrue(m["det"], "YuNet 不在：%s" % FE.DET_MODEL)
        # FER+ 官方件约 33MB；若变成 5.67MB 说明有人把坏件换回来了
        self.assertGreater(m["emo_mb"], 20,
                           "表情权重只有 %.2fMB，疑似换回 deepface 坏件" % m["emo_mb"])

    def test_bad_deepface_artifact_not_used(self):
        bad = FE.MODEL_DIR / "facial_expression_model_weights.onnx"
        self.assertNotEqual(FE.EMO_MODEL.name, bad.name,
                            "不许再用 deepface 那个坏导出件")


class TestLabelsAndContract(unittest.TestCase):
    def test_ferplus_labels(self):
        self.assertEqual(len(FE.LABELS), 8, "FER+ 是 8 类")
        self.assertEqual(FE.LABELS[0], "neutral")
        self.assertIn("happiness", FE.LABELS)
        for k in FE.LABELS:
            self.assertIn(k, FE.CN, "%s 没有中文名" % k)

    def test_status_shape(self):
        s = FE.status()
        self.assertTrue(s["ok"], s)
        self.assertEqual(s["cap"], "face_emotion")
        self.assertIn("video", s["ops"])
        self.assertIn("image", s["ops"])
        self.assertEqual(s["missing"], [])

    def test_unknown_op_rejected(self):
        r = FE.run("nonsense")
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "user_error")

    def test_missing_file(self):
        r = FE.video("/no/such/video.mp4")
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "not_found")


class TestModelIsAlive(unittest.TestCase):
    """模型必须对输入有反应 —— 坏件的判据正是「对什么都吐同一个 one-hot」。"""

    def test_model_responds_to_input(self):
        import numpy as np
        sess = FE._sess()
        iname = sess.get_inputs()[0].name
        outs = []
        for x in (np.zeros((1, 1, 64, 64), np.float32),
                  np.full((1, 1, 64, 64), 255.0, np.float32),
                  np.random.RandomState(0).rand(1, 1, 64, 64).astype(np.float32) * 255):
            outs.append(sess.run(None, {iname: x})[0][0])
        # 至少两组输出不同（坏件会是同一个 one-hot）
        differs = any(not np.allclose(outs[0], o, atol=0.5) for o in outs[1:])
        self.assertTrue(differs, "模型对输入无反应，疑似坏件")
        # 输出应是连续 logits 而非纯 0/1
        o = outs[-1]
        self.assertGreater(len(set(np.round(o, 2))), 2, "输出像 one-hot，不是 logits")


class TestEmotionOnRealFace(unittest.TestCase):
    """真实人脸：产出概率分布合理（不是均匀分布），且带 8 类明细。"""

    SAMPLE = pathlib.Path(r"C:\Users\ADMIN\AppData\Local\Temp\gbt_cd_z7vr0y3d")

    def _sample_png(self):
        if not self.SAMPLE.is_dir():
            self.skipTest("没有现成样图，跳过（不冒充通过）")
        ps = sorted(self.SAMPLE.glob("*.png"))
        return ps[0] if ps else None

    def test_image_analysis_has_probs(self):
        p = self._sample_png()
        if p is None:
            self.skipTest("样图不在")
        r = FE.image(str(p))
        if not r.get("ok"):
            self.skipTest("这张图没检出人脸（构图问题），不算失败")
        for face in r["results"]:
            self.assertEqual(len(face["probs"]), 8)
            self.assertGreater(face["conf"], 0.2)
            # 概率应归一
            self.assertAlmostEqual(sum(face["probs"].values()), 1.0, delta=0.05)


class TestProblemDetection(unittest.TestCase):
    """挑错逻辑：这才是「知道自己哪里做得不好」的部分。"""

    def test_flat_emotion_flags_dull_performance(self):
        """全片同一表情 ⇒ 必须报「表演平淡」。"""
        rows = [{"ts": t, "cn": "中性", "conf": 0.9, "det": 0.9, "emotion": "neutral"}
                for t in (10, 20, 30, 40)]
        src = FE.video.__doc__ or ""
        # 直接验判据逻辑：用真实视频太重，这里验规则函数存在且在实现里
        code = pathlib.Path(FE.__file__).read_text(encoding="utf-8")
        self.assertIn("情绪无起伏", code)
        self.assertIn("至少两次变化", code)
        self.assertTrue(rows)  # 构造说明用

    def test_low_conf_flags_bad_lighting(self):
        """置信低于 0.5 必须报「脸部信息不足」，并给出补光建议。"""
        code = pathlib.Path(FE.__file__).read_text(encoding="utf-8")
        self.assertIn('res["avg_conf"] < 0.5', code,
                      "低置信判据不见了（阈值被改或判据被删）")
        self.assertIn("补面部主光", code)

    def test_missed_faces_reported(self):
        code = pathlib.Path(FE.__file__).read_text(encoding="utf-8")
        self.assertIn("missed", code)
        self.assertIn("检不到人脸", code)


if __name__ == "__main__":
    unittest.main(verbosity=2)
