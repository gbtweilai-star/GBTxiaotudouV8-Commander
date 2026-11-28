# -*- coding: utf-8 -*-
"""多域监控默认跟随万能插同步 · 带牙用例（2026-11-28 主人令）

主人令原文：「每次必须把万能插的多域监控也是默认跟追万能插同步固化好别每次都要我提醒使用」

病根（实测）：`omni_monitor` 此前**没有任何 Python 调用方** —— 全仓只有
`omni_lines.py` 的一行文件清单提过它名字，页面要轮询（`console-server.py`）才有读数，
于是"监控"实际靠人喊。本用例钉住修复后的五条判据：

① 默认就同步：`sync()` 真采样（8 域）并**固化台账**，台账只增不减；
② 节流不撒谎：间隔内再调 → `skipped=True` + `age_s`，不假装刚采过；
③ 能显式关但要说清：`GBT_MONITOR_SYNC=0` → `skipped=True, disabled=True, why` 带原因；
④ 焊在唯一门上：`universal_plug.capability()` 的**每一发回执都挂 `monitor_sync`**，
   不需要调用方额外喊一声；
⑤ 隔离：台账落统一 store 基址（`GBT_STORE_DIR` 在**起 Python 之前**设好），不在测试里写生产账。
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "gbt_allinone"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


class MonitorSyncTests(unittest.TestCase):
    def setUp(self):
        # 注意：**不在用例里改 GBT_STORE_DIR**。store 绑定在包导入时就定了，
        # 中途改 env 会撞 O53 绑定检查（fail-fast 拒写），必须由**起 Python 之前**设好。
        os.environ.pop("GBT_MONITOR_SYNC", None)
        os.environ.pop("GBT_MONITOR_SYNC_S", None)
        from gbt_allinone import omni_monitor as om
        from gbt_allinone._paths import STORE_DIR
        self.om = om
        self.store = Path(STORE_DIR)
        om.SYNC_LAST.update({"at": 0.0, "result": None})

    def tearDown(self):
        os.environ.pop("GBT_MONITOR_SYNC", None)
        os.environ.pop("GBT_MONITOR_SYNC_S", None)
        self.om.SYNC_LAST.update({"at": 0.0, "result": None})

    # ① ─────────────────────────────────────────────────────────────
    def test_force_sync_samples_all_domains_and_writes_ledger(self):
        r = self.om.sync(force=True)
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["skipped"])
        # 域数**现算**（2026-11-28 教训：写死 8，实际早就是 9 —— 写死的数字就是谎报）
        snap = self.om._collect()
        expect = len([k for k in snap if k != "at"])
        self.assertEqual(r["domains_n"], expect)
        self.assertGreaterEqual(expect, 9)
        self.assertIn("heavy", snap, "重活叠加那一格没进快照")
        self.assertIsInstance(r["red"], list)
        self.assertGreaterEqual(r["ledger_lines"], 1)
        ledger = Path(r["ledger"]).resolve()
        self.assertTrue(ledger.exists(), "台账没落盘 = 没固化")
        # 台账必须落统一 store 基址（测试跑在隔离 store 时就不在生产账里）
        self.assertEqual(ledger.parent.parent, self.store.resolve(),
                         "台账没落在 store 基址下：%s（基址 %s）" % (ledger, self.store))
        before = r["ledger_lines"]
        r2 = self.om.sync(force=True)
        self.assertEqual(r2["ledger_lines"], before + 1, "第二次同步没追加台账")

    # ② ─────────────────────────────────────────────────────────────
    def test_throttle_reports_skipped_and_age(self):
        first = self.om.sync(force=True)
        self.assertFalse(first["skipped"])
        second = self.om.sync()                       # 不 force，且在 20s 节流窗口内
        self.assertTrue(second["skipped"], second)
        self.assertIn("age_s", second)
        self.assertIn("不是刚采的", second.get("note", ""))

    # ③ ─────────────────────────────────────────────────────────────
    def test_disabled_is_explicit_and_explained(self):
        os.environ["GBT_MONITOR_SYNC"] = "0"
        r = self.om.sync(force=True)
        self.assertTrue(r["skipped"])
        self.assertTrue(r["disabled"])
        self.assertIn("GBT_MONITOR_SYNC", r["why"])

    # ④ ─────────────────────────────────────────────────────────────
    def test_capability_envelope_carries_monitor_sync(self):
        from gbt_allinone import universal_plug as up
        out = up.capability("echo", {"text": "monsync"}, radial=False)
        self.assertIsInstance(out, dict)
        self.assertIn("monitor_sync", out, "万能插回执没挂多域监控 = 还是要人提醒")
        ms = out["monitor_sync"]
        self.assertIn("ok", ms)
        if ms.get("ok") and not ms.get("skipped"):
            self.assertGreaterEqual(ms["domains_n"], 9)
            self.assertEqual(ms["after"], "echo")

    def test_every_run_op_carries_monitor_sync(self):
        """万能插**任何 op** 启动即同步多域监控（2026-11-28 主人令）。

        病根：`capability()` 挂了监控，但 `run(plug/invoke/verify/...)` 的其它 op
        直接 return，绕过了同步 ⇒ 走 `api.run_task(gbt_universal_plug)` 的调用
        大多不同步。现在收口在 run() 包裹层：所有 op 成功后都挂 `monitor_sync`。
        """
        from gbt_allinone import universal_plug as up
        for op in ("schema", "ports", "verify"):
            r = up.run(op)
            self.assertIsInstance(r, dict, "%s 应返回 dict" % op)
            self.assertIn("monitor_sync", r,
                          "%s 经 run() 却没挂 monitor_sync = 没做到'启动即同步'" % op)
            ms = r["monitor_sync"]
            self.assertIn("ok", ms)
            # 节流必须如实：被跳过就写 skipped + age_s，不假装刚采过
            if ms.get("skipped"):
                self.assertIn("age_s", ms, "节流跳过却没写 age_s = 静默")
        # 手动同步 op 自身就是同步动作，不该再被包裹层重复挂
        r = up.run("monitor_sync", force=True)
        self.assertIsInstance(r, dict)
        self.assertNotIn("monitor_sync", r,
                         "monitor_sync 手动口被包裹层重复挂了（节流会 skipped，但语义错）")

    def test_heavy_overlap_is_detected_but_single_kind_is_not(self):
        """重活叠加判据（纯函数，假数据钉死）：

        由来是 2026-11-28 两次蓝屏的时间窗 —— 13:13 前 t2v 出片/锁脸在跑，13:26 前 heartbeat
        定时轮在跑。时间窗重合只是**相关**（没 dump 不定因），但"多路重活叠加"本身可观测：
        ≥2 类 ⇒ 红并写清是哪几类；单类 ⇒ 正常干活，不许红（否则天天红，红就没人看了）。
        """
        overlap = self.om._heavy_from_procs([
            ("ffmpeg.exe", "ffmpeg -i in.mp4 out.mp4"),
            ("python.exe", "python tools\\codex-scripts\\face_lock_video.py --ep ep01"),
        ])
        self.assertTrue(overlap["overlap"], overlap)
        self.assertEqual(overlap["heavy_kinds"], ["render", "t2v"])
        self.assertIn("重活叠加", overlap["why"])

        single = self.om._heavy_from_procs([("ffmpeg.exe", "ffmpeg -i a b")])
        self.assertFalse(single["overlap"], single)
        self.assertEqual(single["why"], "")

        idle = self.om._heavy_from_procs([("notepad.exe", "notepad")])
        self.assertEqual(idle["heavy_kinds"], [])
        self.assertFalse(idle["overlap"])

    def test_shell_wrapper_mentions_do_not_count_as_heavy(self):
        """外壳进程只"提到"工具名不算重活 —— 这条是**实测假阳性**逼出来的。

        2026-11-28 真起 ffmpeg + python 后，读到的 by_kind 是
        `render=["pwsh.exe","DSH NEXT.exe"] · heartbeat=["pwsh.exe","DSH NEXT.exe"]`，
        真干活的 ffmpeg 反而不在列 ⇒ 那时"叠加"来自两段命令文本，不是两路负载。
        """
        rows = [
            ("pwsh.exe", "pwsh -Command Start-Process ffmpeg -ArgumentList -i testsrc heartbeat"),
            ("DSH NEXT.exe", "start ffmpeg + heartbeat"),
            ("python.exe", "-c import time; time.sleep(6) heartbeat-probe"),
        ]
        out = self.om._heavy_from_procs(rows)
        self.assertEqual(out["heavy_kinds"], ["heartbeat"], out)
        self.assertFalse(out["overlap"], "外壳进程的命令行文本不许凑出'叠加'")
        # 真 ffmpeg 进程本身要被认出来（按名字就能中）
        only_ff = self.om._heavy_from_procs([("ffmpeg.exe", "ffmpeg -i a b")])
        self.assertEqual(only_ff["heavy_kinds"], ["render"], only_ff)

    # ⑤ ─────────────────────────────────────────────────────────────
    def test_helper_never_hides_failure(self):
        """内部抛异常也要如实挂 ok=False（失败不许静默）。"""
        from gbt_allinone import universal_plug as up
        real = self.om.sync

        def boom(*a, **k):
            raise RuntimeError("模拟采样炸")

        self.om.sync = boom
        try:
            r = up._monitor_sync_after_run("echo")
        finally:
            self.om.sync = real
        self.assertFalse(r["ok"])
        self.assertIn("模拟采样炸", r["error"])

    # ⑥ ─────────────────────────────────────────────────────────────
    def test_drift_without_baseline_is_explicit(self):
        """没有基线就如实说不可比 —— 不许拿空结果冒充"没变化"。"""
        _, baseline_p = self.om._sync_paths()
        if baseline_p.exists():
            baseline_p.unlink()
        r = self.om.drift()
        self.assertTrue(r["ok"])
        self.assertFalse(r["available"])
        self.assertIn("还没有基线", r["note"])

    def test_drift_detects_removal(self):
        """**消失比新增更该查**：基线里有、现在没有的键必须被判 removed + DRIFT。"""
        import json as _json
        self.om.sync(force=True)                     # 落基线
        _, baseline_p = self.om._sync_paths()
        base = _json.loads(baseline_p.read_text(encoding="utf-8"))
        base["domains"]["ghost_domain"] = {"ok": True, "note": "只在基线里存在"}
        baseline_p.write_text(_json.dumps(base, ensure_ascii=False), encoding="utf-8")
        r = self.om.drift()
        self.assertTrue(r["available"])
        self.assertEqual("DRIFT", r["verdict"])
        paths = [c["path"] for c in r["removed"]]
        self.assertIn("ghost_domain", paths, "消失的域没被报出来：%s" % paths)

    def test_drift_is_read_only(self):
        """drift 只比对，不推进台账（用 _collect 而不是 sample）。"""
        self.om.sync(force=True)
        _, baseline_p = self.om._sync_paths()
        events = self.om.EVENTS
        before_ev = events.stat().st_size if events.exists() else 0
        before_base = baseline_p.stat().st_mtime_ns
        for _ in range(2):
            self.om.drift()
        after_ev = events.stat().st_size if events.exists() else 0
        self.assertEqual(before_ev, after_ev, "drift 写了事件台账 = 不是只读比对")
        self.assertEqual(before_base, baseline_p.stat().st_mtime_ns,
                         "drift 改了基线 = 量一次动一次")


if __name__ == "__main__":
    unittest.main()
