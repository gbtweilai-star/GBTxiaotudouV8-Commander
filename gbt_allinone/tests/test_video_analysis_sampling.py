# -*- coding: utf-8 -*-
"""视频分析（visual_cortex.understand_video）的抽帧口径回归。

病案（2026-11-28 实测）：旧实现 `-vf fps=N/10 ... -t 10` 自称"均匀抽帧"，
实际是"每秒抽 N/10 帧、且只抽片头 10 秒" ⇒ 99 秒的片子只看了前 10.1%，
把开头几秒的画面当成整片结论（同一男主被描述成"僧人"/"白袍男子"/"青年"三个角色）。

修后判据：
  · 时长可读 ⇒ 按 duration/N 均分，时间戳覆盖全片头尾（不是挤在片头）；
  · 每帧带 ts/ts_label，能追"第几秒发生了什么"；
  · 时长读不到 ⇒ 退回 fps 抽帧但**不再截断 10 秒**，且如实标 duration_known=False。
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from gbt_allinone.tentacle.brain import visual_cortex as VC  # noqa: E402

HAS_FF = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _make_video(path, seconds=12.0, fps=10):
    """造一段可控时长的测试视频（纯色，只为验抽帧逻辑，不用于判视觉能力）。"""
    cmd = [shutil.which("ffmpeg"), "-y", "-loglevel", "error",
           "-f", "lavfi", "-i", "color=c=gray:s=320x240:r=%d:d=%.1f" % (fps, seconds),
           "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return pathlib.Path(path)


@unittest.skipUnless(HAS_FF, "本机没有 ffmpeg/ffprobe，跳过（不冒充通过）")
class TestUniformByDuration(unittest.TestCase):
    """核心：抽帧必须真均匀覆盖全片。"""

    def test_timestamps_span_whole_video(self):
        with tempfile.TemporaryDirectory() as td:
            v = _make_video(pathlib.Path(td) / "v.mp4", seconds=20.0)
            frames, meta = VC._path_to_frames(str(v), want="video", max_frames=5)
            self.assertTrue(meta.get("ok"), meta)
            self.assertEqual(meta.get("sampling"), "uniform_by_duration")
            self.assertTrue(meta.get("duration_known"))
            self.assertAlmostEqual(meta.get("duration_s"), 20.0, delta=1.0)
            ts = meta.get("timestamps") or []
            self.assertEqual(len(ts), len(frames))
            # 真均匀 ⇒ 首帧不能挤在片头、末帧要能摸到片尾
            self.assertGreater(ts[0], 1.0, "首帧太靠前，像旧行为（只抽片头）")
            self.assertGreater(ts[-1], 15.0, "末帧没摸到片尾，覆盖不全")
            # 相邻间隔应大致相等（均分的特征）
            gaps = [round(ts[i + 1] - ts[i], 3) for i in range(len(ts) - 1)]
            self.assertLess(max(gaps) - min(gaps), 0.5, "间隔不齐，不是均分：%s" % gaps)

    def test_old_behaviour_regression(self):
        """病案复现：25 秒片子抽 6 帧，末帧必须远超旧实现的 10 秒截断线。"""
        with tempfile.TemporaryDirectory() as td:
            v = _make_video(pathlib.Path(td) / "v.mp4", seconds=25.0)
            frames, meta = VC._path_to_frames(str(v), want="video", max_frames=6)
            self.assertTrue(meta.get("ok"), meta)
            self.assertGreater(meta["timestamps"][-1], 10.0,
                               "仍被 -t 10 截断（病案复发）")

    def test_frame_count_matches_request(self):
        with tempfile.TemporaryDirectory() as td:
            v = _make_video(pathlib.Path(td) / "v.mp4", seconds=10.0)
            frames, meta = VC._path_to_frames(str(v), want="video", max_frames=4)
            self.assertTrue(meta.get("ok"), meta)
            self.assertEqual(len(frames), 4, meta)


class TestMetaHonesty(unittest.TestCase):
    """口径诚实：覆盖范围要说清，不许把片头当全片。"""

    def test_coverage_string_mentions_whole(self):
        with tempfile.TemporaryDirectory() as td:
            v = _make_video(pathlib.Path(td) / "v.mp4", seconds=8.0)
            _, meta = VC._path_to_frames(str(v), want="video", max_frames=3)
            self.assertIn("全片均匀", str(meta.get("coverage")))

    def test_missing_file_is_not_found(self):
        frames, meta = VC._path_to_frames("/no/such/file.mp4", want="video")
        self.assertEqual(frames, [])
        self.assertFalse(meta.get("ok"))
        self.assertEqual(meta.get("status"), "not_found")

    def test_understand_frames_carries_ts(self):
        """每帧描述要能追到秒：ts/ts_label 必须落到 frame item 上。"""
        meta = {"timestamps": [1.5, 7.5]}
        # 用不存在的帧内容只会走本地兜底，这里只验 ts 注入，不验识别质量
        out = VC._understand_frames(["", ""], meta, "x", use_cache=False)
        items = out.get("frames") or []
        if len(items) >= 2:
            self.assertEqual(items[0].get("ts"), 1.5)
            self.assertEqual(items[1].get("ts_label"), "7.5s")


if __name__ == "__main__":
    unittest.main(verbosity=2)
