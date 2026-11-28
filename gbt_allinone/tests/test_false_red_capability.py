# -*- coding: utf-8 -*-
"""假红识别能力判据（2026-11-28）。

## 为什么需要这份判据

上一轮挖到验收器最大的假红根因：**仓里测试有两种写法**——
  · unittest：`class XxxTest(unittest.TestCase)`
  · pytest 函数式：`import pytest` + `def test_xxx(fixture)`

`unittest discover` **只认前者**：对函数式文件回 `NO TESTS RAN (rc=5)`（没装 pytest 时是
ImportError）。旧验收器一律记账成"红" ⇒ 那批文件**永久假红**，`accepted` 永远不可能 True。

修法是给扫描器/验收器加**双 runner**（unittest 跑不到就转 pytest）。

**但"我修好了"不是保证**：如果没人守着，下次谁把双 runner 删了、或者把 skip 又记成红，
假红会悄悄回来，而且不会有任何东西响。所以这份判据把三件事钉死：

  A 双 runner 真的在跑（pytest 风格文件必须 runner=pytest 且 ran>0，不是记红）
  B skip 与 failed **分开记**（全 skip = 未验，既不算红也不算通过）
  C 验收闸 `acceptance_gate` 也是双 runner（否则全量验收照样假红）

判据红了怎么修：**不要把断言删掉**，去看 `suite-scan.py` / `acceptance_gate.py` 的 runner 逻辑。
"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "gbt_allinone" / "tests"
SCAN = ROOT / "tools" / "codex-scripts" / "suite-scan.py"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _scan_mod():
    spec = importlib.util.spec_from_file_location("_ss", SCAN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _pytest_style_files() -> list:
    """找出仓里真是 pytest 函数式写法的测试文件（真样本，不编）。"""
    out = []
    for p in sorted(TESTS.glob("test_*.py")):
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:4000]
        except Exception:                                        # noqa: BLE001
            continue
        if "import pytest" in head and "unittest.TestCase" not in head:
            out.append(p)
    return out


def _unittest_style_files() -> list:
    out = []
    for p in sorted(TESTS.glob("test_*.py")):
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:4000]
        except Exception:                                        # noqa: BLE001
            continue
        if "unittest.TestCase" in head:
            out.append(p)
    return out


class TestFalseRedCapability(unittest.TestCase):
    """A · 双 runner 真的在跑。"""

    @classmethod
    def setUpClass(cls):
        cls.store = tempfile.mkdtemp(prefix="fakered_")

    def test_scan_module_exists(self):
        self.assertTrue(SCAN.is_file(), "suite-scan.py 不在盘")

    def test_pytest_style_samples_exist(self):
        """仓里**确有** pytest 函数式文件（否则本判据失去意义，要另行核对）。"""
        n = len(_pytest_style_files())
        self.assertGreater(n, 0,
                           "一个 pytest 函数式测试文件都没找到 —— 若真没有了，"
                           "说明双 runner 的动机消失了，应改本判据而不是让它空转")

    def test_pytest_style_file_runs_not_red(self):
        """🔴 核心证伪：pytest 风格文件必须**真跑出用例**，不许判成红。

        旧扫描器对它回 rc=5 / ImportError 记红 —— 那就是假红。
        """
        samples = _pytest_style_files()
        if not samples:
            self.skipTest("仓里没有 pytest 风格样本")
        m = _scan_mod()
        p = samples[0]
        r = m.scan_one(p, 180, self.store)
        self.assertEqual(r.get("runner"), "pytest",
                         f"{p.name} 是 pytest 风格却没用 pytest 跑（假红根因回来了）：{r}")
        self.assertFalse(r.get("timeout"), f"{p.name} 超时：{r}")
        # 要么真跑了用例，要么如实"未验"；**绝不能**是"红但 0 条失败"
        ran = r.get("ran") or 0
        fails = r.get("fails_n") or 0
        self.assertTrue(ran > 0 or (not r.get("ok") and "未验" in str(r.get("why"))),
                        f"{p.name} 既没跑出用例也没标未验：{r}")
        if r.get("ok"):
            self.assertEqual(fails, 0, "ok 却带失败项")

    def test_unittest_style_file_uses_unittest(self):
        """unittest 风格文件仍走 unittest（双 runner 不是全都转 pytest）。"""
        samples = _unittest_style_files()
        if not samples:
            self.skipTest("没有 unittest 风格样本")
        m = _scan_mod()
        r = m.scan_one(samples[0], 300, self.store)
        self.assertEqual(r.get("runner"), "unittest",
                         f"{samples[0].name} 是 unittest 风格却走了别的 runner：{r}")

    def test_skip_is_not_red_and_not_pass(self):
        """B · 全 skip 的文件：ok=True 但要带 skipped_n（未验 ≠ 通过，也不是红）。"""
        m = _scan_mod()
        # 拿一个已知全 skip 的样本（silero_vad 缺依赖时全 skip）；找不到就跳过
        p = TESTS / "test_silero_vad.py"
        if not p.is_file():
            self.skipTest("没有已知全 skip 样本")
        r = m.scan_one(p, 180, self.store)
        if r.get("timeout"):
            self.skipTest("样本超时，本机环境不适用")
        if r.get("skipped_n"):
            self.assertTrue(r.get("ok"), f"全 skip 被记成红了（未验≠红）：{r}")
            self.assertEqual(r.get("fails_n") or 0, 0, "skip 不该有失败项")
        else:
            self.skipTest("本机该样本未全 skip（依赖已装），本条不适用")


class TestAcceptanceGateDoubleRunner(unittest.TestCase):
    """C · 验收闸也必须是双 runner。"""

    def test_layer_tests_mentions_both_runners(self):
        import inspect
        from gbt_allinone import acceptance_gate as AG
        src = inspect.getsource(AG.layer_tests)
        self.assertIn("pytest", src, "acceptance_gate.layer_tests 没有 pytest 分支 ⇒ 全量验收必假红")
        self.assertIn("unittest", src, "acceptance_gate.layer_tests 没有 unittest 分支")

    def test_layer_tests_reports_both_counts(self):
        """返回结构要分清 unittest / pytest 两边读数（不是合成一个数糊过去）。"""
        import inspect
        from gbt_allinone import acceptance_gate as AG
        src = inspect.getsource(AG.layer_tests)
        self.assertIn('"unittest"', src)
        self.assertIn('"pytest"', src)
        self.assertIn("pytest_missing", src, "缺 pytest 时要能如实标（否则函数式测试静默未验）")


class TestScanHonesty(unittest.TestCase):
    """自造问题：扫描器自己不撒谎。"""

    def test_nonexistent_file_fail_closed(self):
        m = _scan_mod()
        r = m.scan_one(Path("no_such_test_zzz.py"), 10,
                       tempfile.mkdtemp(prefix="ne_"))
        self.assertFalse(r.get("ok"), "不存在的文件竟被判 ok")
        self.assertFalse(r.get("timeout"), "不该说超时——是文件不存在")

    def test_summary_counts_red_and_timeout_separately(self):
        """汇总要把红与超时分开（混在一起会让人以为超时=红）。"""
        import inspect
        m = _scan_mod()
        src = inspect.getsource(m.main)
        self.assertIn("timeouts", src)
        self.assertIn("red_files", src)


if __name__ == "__main__":
    unittest.main()
