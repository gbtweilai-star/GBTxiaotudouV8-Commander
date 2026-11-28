# -*- coding: utf-8 -*-
"""coding_judges 判据测试（含反向证伪 + 原版不被削弱保护）。

每条判据都必须能被**证伪**：造一个该被拒的输入，看它真的拒。
只测"通过的路径"等于没测闸 —— 闸的价值全在被拒的那一半。
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from gbt_allinone import coding_judges as cj  # noqa: E402


CLEAN_DIFF = """diff --git a/gbt_allinone/tools/action_gate.py b/gbt_allinone/tools/action_gate.py
index 1111111..2222222 100644
--- a/gbt_allinone/tools/action_gate.py
+++ b/gbt_allinone/tools/action_gate.py
@@ -10,3 +10,3 @@ def preflight():
     a = 1
-    old_line = "keep"
+    new_line = "changed"
     b = 2
"""

# 只改缩进：去掉空白后与原来完全一致 ⇒ 纯格式化
FORMAT_ONLY_DIFF = """diff --git a/gbt_allinone/tools/action_gate.py b/gbt_allinone/tools/action_gate.py
--- a/gbt_allinone/tools/action_gate.py
+++ b/gbt_allinone/tools/action_gate.py
@@ -20,2 +20,2 @@
-    x = 1
-    y = 2
+        x = 1
+        y = 2
"""

# 语义变了但只差一个字符 ⇒ 绝不能被当格式化误杀
ONE_CHAR_DIFF = """diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -1,1 +1,1 @@
-    limit = 10
+    limit = 11
"""

# 顺手改了旁边另一个文件
SCOPE_BREAK_DIFF = CLEAN_DIFF + """diff --git a/gbt_allinone/other_module.py b/gbt_allinone/other_module.py
--- a/gbt_allinone/other_module.py
+++ b/gbt_allinone/other_module.py
@@ -5,1 +5,1 @@
-    return 1
+    return 2
"""


class TestLayering(unittest.TestCase):
    """本模块是判据层：不许重复定义原则文本，也不许假装它是提示词层。"""

    def test_two_judged_principles(self):
        self.assertEqual(set(cj.PRINCIPLES_BUILT_ON),
                         {"K3_surgical_changes", "K4_goal_driven_execution"})

    def test_points_back_to_prompt_layer(self):
        st = cj.status()
        self.assertIn("coding_discipline", st["principles_layer"])
        self.assertIn("不重复定义原则文本", st["does_not"])

    def test_does_not_redefine_principle_text(self):
        # 反向保护：原则文本只在 coding_discipline 一处，本模块不许再存一份（两处必漂移）
        self.assertFalse(hasattr(cj, "DISCIPLINE"))
        self.assertFalse(hasattr(cj, "PHASES"))
        self.assertFalse(hasattr(cj, "INVARIANTS"))


class TestLegacyModuleIntact(unittest.TestCase):
    """**原版 coding_discipline 必须完好** —— 这是本次改动的反向保护。

    血账：2026-11-28 我曾用 write 直接覆盖这个模块（它在 git 里已存在、296 行、
    被 18 个文件引用），只因没先查文件是否存在。恢复后才落成现在的判据层。
    这几条断言就是为了让同样的事再发生时**测试先红**。
    """

    def test_prompt_layer_still_has_its_parts(self):
        from gbt_allinone import coding_discipline as cd
        for name in ("detect", "build", "system_prompt", "augment_system",
                     "prepare_payload", "apply_llm", "charter_drift", "status"):
            self.assertTrue(hasattr(cd, name), f"原版丢了 {name} —— 有人又覆盖了它？")

    def test_eight_phases_and_invariants(self):
        from gbt_allinone import coding_discipline as cd
        self.assertEqual(len(cd.PHASES), 8, "原版 8 阶段被改了")
        self.assertEqual(set(cd.PHASE_ORDER), set(cd.PHASES))
        self.assertGreaterEqual(len(cd.INVARIANTS), 9, "原版不变量被删了")
        self.assertGreaterEqual(len(cd.VERIFICATION_ORDER), 10, "原版验证阶梯被删了")

    def test_charter_summary_present(self):
        from gbt_allinone import coding_discipline as cd
        self.assertIn("第二十六章", cd.CHARTER_SUMMARY)
        self.assertLessEqual(len(cd.CHARTER_SUMMARY), 600 + 120, "章目摘要块超预算")

    def test_judges_and_prompt_layer_are_distinct_modules(self):
        from gbt_allinone import coding_discipline as cd
        self.assertIsNot(cd, cj)
        self.assertFalse(hasattr(cd, "gate_surgical"))
        self.assertFalse(hasattr(cj, "apply_llm"))


class TestParseDiff(unittest.TestCase):
    def test_parses_files_and_hunks(self):
        files = cj.parse_diff(SCOPE_BREAK_DIFF)
        self.assertEqual([f["file"] for f in files],
                         ["gbt_allinone/tools/action_gate.py",
                          "gbt_allinone/other_module.py"])

    def test_bad_input_does_not_raise(self):
        self.assertEqual(cj.parse_diff(""), [])
        self.assertEqual(cj.parse_diff("not a diff at all\n@@oops"), [])


class TestK3Surgical(unittest.TestCase):
    def test_clean_change_passes(self):
        r = cj.gate_surgical(CLEAN_DIFF, ["gbt_allinone/tools/action_gate.py"])
        self.assertTrue(r["ok"], r.get("refuses"))
        self.assertEqual(r["orphans"], [])
        self.assertEqual(r["formatting_noise"], [])

    def test_out_of_scope_file_is_refused(self):
        r = cj.gate_surgical(SCOPE_BREAK_DIFF, ["gbt_allinone/tools/action_gate.py"])
        self.assertFalse(r["ok"])
        self.assertIn("gbt_allinone/other_module.py", r["orphans"])

    def test_formatting_only_hunk_is_refused(self):
        r = cj.gate_surgical(FORMAT_ONLY_DIFF, ["gbt_allinone/tools/action_gate.py"])
        self.assertFalse(r["ok"])
        self.assertEqual(len(r["formatting_noise"]), 1)

    def test_one_char_semantic_change_not_misjudged(self):
        # 反向保护：语义改动哪怕只差一个字符，绝不许被当格式化噪声
        r = cj.gate_surgical(ONE_CHAR_DIFF, ["a.py"])
        self.assertTrue(r["ok"], r.get("refuses"))
        self.assertEqual(r["formatting_noise"], [])

    def test_no_declaration_reports_facts_only(self):
        r = cj.gate_surgical(SCOPE_BREAK_DIFF, None)
        self.assertTrue(r["ok"])
        self.assertFalse(r["declared"])
        self.assertEqual(len(r["files_seen"]), 2)

    def test_touched_files_accepts_basename(self):
        r = cj.gate_surgical(CLEAN_DIFF, "action_gate.py")
        self.assertTrue(r["ok"], r.get("refuses"))


class TestK4Goal(unittest.TestCase):
    def test_strong_verify_passes(self):
        r = cj.gate_goal([
            {"step": "给 action_gate 加 K4 判据", "verify": "python -m unittest gbt_allinone.tests.test_coding_judges"},
            {"step": "跑全量语法", "verify": "python -m compileall -q gbt_allinone"},
        ])
        self.assertTrue(r["ok"], r.get("missing"))
        self.assertEqual(r["count"], 2)

    def test_weak_verify_is_refused(self):
        for weak in ("能跑", "看起来对", "make it work", "works", "ok"):
            r = cj.gate_goal([{"step": "改代码", "verify": weak}])
            self.assertFalse(r["ok"], f"弱判据 '{weak}' 居然过了")

    def test_missing_verify_is_refused(self):
        r = cj.gate_goal([{"step": "改代码"}])
        self.assertFalse(r["ok"])
        self.assertTrue(any("verify" in m for m in r["missing"]))

    def test_empty_is_refused(self):
        for empty in (None, [], ""):
            self.assertFalse(cj.gate_goal(empty)["ok"])

    def test_arrow_string_form(self):
        r = cj.gate_goal(["改 action_gate → python -m unittest gbt_allinone.tests.test_coding_judges"])
        self.assertTrue(r["ok"], r.get("missing"))


class TestWiredIntoActionGate(unittest.TestCase):
    """判据必须真接进闸 —— 只在模块里能跑不算落地。"""

    def _ag(self):
        from gbt_allinone.tools import action_gate as ag
        return ag

    def test_preflight_refuses_weak_verify(self):
        ag = self._ag()
        r = ag.preflight(action="改 action_gate 加判据", evidence="AGENTS.md", stale_ok=True,
                         hypothesis="加完判据后弱 verify 会被拒",
                         verify_steps=[{"step": "改代码", "verify": "能跑"}])
        self.assertFalse(r["ok"], "弱 verify_steps 居然过了 preflight")
        self.assertTrue(any("成功判据" in x["rule"] for x in r["refuses"]))

    def test_preflight_accepts_strong_verify(self):
        ag = self._ag()
        r = ag.preflight(action="改 action_gate 加判据", evidence="AGENTS.md", stale_ok=True,
                         hypothesis="加完判据后强 verify 会放行",
                         verify_steps=[{"step": "改代码",
                                        "verify": "python -m unittest gbt_allinone.tests.test_coding_judges"}])
        self.assertTrue(r["ok"], r.get("refuses"))

    def test_preflight_without_verify_steps_unchanged(self):
        # 兼容保护：不传 verify_steps 时行为与旧版一致，不切断既有能力测试的链路
        ag = self._ag()
        r = ag.preflight(action="读一个文件", evidence="AGENTS.md", stale_ok=True,
                         hypothesis="不传 verify_steps 应当照旧放行")
        self.assertTrue(r["ok"], r.get("refuses"))
        self.assertFalse(any("成功判据" in x["rule"] for x in r["refuses"]))

    def test_close_refuses_out_of_scope_diff(self):
        ag = self._ag()
        r = ag.close(gate_id="deadbeef0001", result="改完了", saw="diff 里多了一个文件",
                     diff=SCOPE_BREAK_DIFF, touched_files=["gbt_allinone/tools/action_gate.py"])
        self.assertFalse(r["ok"], "越界改动居然 close 成功了")
        self.assertIn("K3", r["error"])

    def test_close_accepts_clean_diff(self):
        ag = self._ag()
        r = ag.close(gate_id="deadbeef0002", result="改完了", saw="只有目标文件变化",
                     diff=CLEAN_DIFF, touched_files=["gbt_allinone/tools/action_gate.py"])
        self.assertTrue(r["ok"], r.get("error"))
        self.assertTrue(r["surgical"]["ok"])

    def test_close_without_diff_unchanged(self):
        ag = self._ag()
        r = ag.close(gate_id="deadbeef0003", result="读完了", saw="文件就那样")
        self.assertTrue(r["ok"])
        self.assertNotIn("surgical", r)

    def test_where_documents_new_params(self):
        blob = str(self._ag().where())
        self.assertIn("verify_steps", blob)
        self.assertIn("touched_files", blob)
        self.assertIn("K3_surgical_changes", blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
