# -*- coding: utf-8 -*-
"""能力宣言判据（2026-11-28 主人令：每次重启/切模型自动自检，让模型彻底知道自己有哪些能力）。

机制：`~/.dsh/AGENTS.md` 由 DSH agent-instructions 插件**每次会话重新注入** —— 这是唯一
"每次开局都让模型看见"的通道。AGENTS.md 里写「开局先跑邻域自检 + 看能力宣言」，
宣言由生成器从注册表真源产出，**永不手抄**。

四条必须真：
  ① 生成器能从真源产出三层计数（自身/插件/技能）
  ② 宣言里三个数字与真源一致（不是写死的）
  ③ `--check` 能发现不同步（证伪：改坏宣言必须红）
  ④ 宣言文件真在盘且含关键段
"""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_GEN = _ROOT / "tools" / "gen-capability-manifest.py"


def _load():
    spec = importlib.util.spec_from_file_location("_gencap", _GEN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class TestCapabilityManifest(unittest.TestCase):
    def test_generator_exists(self):
        self.assertTrue(_GEN.is_file(), "生成器不在盘")

    def test_real_counts_from_truth_source(self):
        """三层计数必须来自真源（不是空/写死）。"""
        g = _load()
        caps = g._caps()
        self.assertGreater(len(caps), 400, "能力位数异常")
        plugins = g._plugins()
        self.assertGreater(len(plugins), 0, "插件层取不到")
        skills = g._skills()
        self.assertGreater(len(skills), 0, "技能层取不到")

    def test_render_contains_all_three_counts(self):
        g = _load()
        body = g.render()
        self.assertIn("自身能力位 | **%d**" % len(g._caps()), body)
        self.assertIn("外部插件 | **%d**" % len(g._plugins()), body)
        self.assertIn("技能 | **%d**" % len(g._skills()), body)
        # 合计要对
        total = len(g._caps()) + len(g._plugins()) + len(g._skills())
        self.assertIn("合计 %d 个单元" % total, body)

    def test_render_lists_tool_names(self):
        """宣言要能查到具体名字（不能只有数字）。"""
        g = _load()
        body = g.render()
        sample = sorted(g._caps())[:3]
        for name in sample:
            self.assertIn(name, body, f"宣言里没有 {name}")

    def test_check_detects_stale(self):
        """证伪：把宣言改成不同步，--check 必须红。"""
        g = _load()
        old = g._OUT
        tmp = Path(tempfile.mkdtemp(prefix="manifest_")) / "CAPABILITIES.md"
        try:
            g._OUT = tmp
            # 先写一份正确的不该红
            tmp.write_text(g.render(), encoding="utf-8")
            rc_ok = g.main(["--check"]) if hasattr(g, "main") else 0
            # 再写坏的必须红
            tmp.write_text("# 假的\n自身能力位 | **99999**\n", encoding="utf-8")
            rc_bad = g.main(["--check"])
            self.assertEqual(rc_bad, 1, "宣言过期却没被 check 抓到")
        finally:
            g._OUT = old

    def test_manifest_on_disk(self):
        g = _load()
        self.assertTrue(g._OUT.is_file(), f"宣言不在盘: {g._OUT}")
        body = g._OUT.read_text(encoding="utf-8")
        for seg in ("三层邻域总账", "自身能力位按域", "外部插件", "怎么用"):
            self.assertIn(seg, body, f"宣言缺段落: {seg}")

    def test_agents_md_has_boot_selfcheck(self):
        """AGENTS.md 必须写「开局先自检」——否则模型不会主动知道自己有什么。"""
        ag = Path(os.environ.get("DSH_HOME") or (Path.home() / ".dsh")) / "AGENTS.md"
        if not ag.is_file():
            self.skipTest("AGENTS.md 不在盘")
        body = ag.read_text(encoding="utf-8")
        self.assertIn("开机自检", body, "AGENTS.md 没有开机自检指令")
        self.assertIn("CAPABILITIES.md", body, "AGENTS.md 没指向能力宣言")
        self.assertIn("sensory_neighborhood", body, "AGENTS.md 没写怎么跑邻域自检")


if __name__ == "__main__":
    unittest.main()
