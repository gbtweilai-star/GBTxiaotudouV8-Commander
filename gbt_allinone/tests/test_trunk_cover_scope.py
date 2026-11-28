# -*- coding: utf-8 -*-
"""trunk_cover 的「第三方树登记」判据（2026-11-28）

由来（实测账）：`orphan_n=332` 里 **309 条落在 `external/nanobrowser-src`** ——
那是 Nanobrowser 的第三方源码，既不是本仓写的，也不是"该被触手认领"的对象。
把它算孤儿 = 把别人的代码算成我们的死债，而且 orphan 的口径是「必须 0」，
于是一条永远消不掉的假红把真红（剩下 20 个）埋了。

本用例钉住四条，防止下次有人图省事**整目录一删了事**：
  ① 每棵第三方树的理由 ≥15 字（空话不算理由，"没用/无关"这种也不够）；
  ② 登记的前缀必须**真在盘上**，且里面真有代码文件（不是装饰性排除）；
  ③ 前缀匹配精确：只吃登记的那棵，不许顺带吃掉本仓代码（`caps/` 别被 `external/` 阴到）；
  ④ 口径透明：跳过的条数必须能数出来（`skipped_external_n`），不许静默消失。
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

from gbt_allinone.tentacle import trunk_cover as tc  # noqa: E402


class ExternalCorporaDeclarationTests(unittest.TestCase):
    def test_every_reason_is_substantive(self):
        """理由必须实在：≥15 字，且不许是"没用/无/无关"这类空话。"""
        for pre, reason in tc.EXTERNAL_CORPORA.items():
            self.assertGreaterEqual(len(reason.strip()), 15,
                                    "排除理由太短（等于没说）：%s -> %r" % (pre, reason))
            for empty in ("没用", "无关", "无", "略", "不需要"):
                self.assertNotEqual(reason.strip(), empty, "空话不算理由：%s" % pre)

    def test_declared_trees_exist_and_hold_code(self):
        """登记的前缀必须真在盘上、且里面真有代码 —— 否则就是装饰性排除。"""
        for pre in tc.EXTERNAL_CORPORA:
            d = ROOT / pre
            self.assertTrue(d.is_dir(), "登记的第三方树不存在：%s" % pre)
            hits = 0
            for _dirpath, _dirnames, filenames in os.walk(d):
                hits += sum(1 for f in filenames
                            if Path(f).suffix.lower() in tc.CODE_EXT)
                if hits:
                    break
            self.assertGreater(hits, 0, "登记的树里一个代码文件都没有：%s" % pre)

    def test_prefix_match_is_exact(self):
        """前缀匹配要精确：吃自己那棵，不许顺手吃掉本仓代码面。"""
        pre = "external/nanobrowser-src"
        self.assertEqual(tc._external_prefix(pre + "/src/a.js"), pre)
        self.assertEqual(tc._external_prefix(pre), pre)
        # 兄弟目录 / 前缀相近但不同树 → 不许命中
        self.assertEqual(tc._external_prefix("external/nanobrowser-src2/a.js"), "")
        self.assertEqual(tc._external_prefix("external/other/a.js"), "")
        # 本仓代码面绝不能被任何登记前缀吃掉
        for rel in ("gbt_allinone/api.py", "caps/__init__.py",
                    "plugins/dsh/pack.py", "deploy/cloud-10/container/server.py"):
            self.assertEqual(tc._external_prefix(rel), "",
                             "本仓文件被第三方前缀误伤：%s" % rel)

    def test_skip_is_counted_not_silent(self):
        """口径透明：快照里必须有逐棵计数，且跳过的不是 0（0 就等于没执行）。"""
        snap = tc.scan()
        self.assertIn("skipped_external", snap)
        self.assertGreater(snap.get("skipped_external_n", 0), 0,
                           "跳过条数为 0 —— 排除没生效，或者被写成了静默")
        for pre, row in (snap.get("skipped_external") or {}).items():
            self.assertIn(pre, tc.EXTERNAL_CORPORA, "跳了没登记的树：%s" % pre)
            self.assertGreater(row["files"], 0, "登记了却一个没跳过：%s" % pre)
        # 跳过的树不许再出现在 rows 里（否则等于没跳）
        for r in snap.get("rows") or []:
            self.assertEqual(tc._external_prefix(r["file"]), "",
                             "被登记排除的文件仍进了 rows：%s" % r["file"])


class OwnershipRuleTests(unittest.TestCase):
    """认领规则的两条对称补充（2026-11-28）——都是"本该有主却被判孤儿"的真缺口。"""

    @classmethod
    def setUpClass(cls):
        cls.snap = tc.scan()
        cls.by_file = {r["file"]: r for r in cls.snap.get("rows") or []}

    def test_reverse_import_claims_helper_package(self):
        """被框架代码 import 的辅助包，要归 import 方的主人（不再判孤儿）。

        实测样本：`caps/console_vision/console_vision.py` 被
        `gbt_allinone/tentacle/omni_read.py` 5 处 import。
        """
        r = self.by_file.get("caps/console_vision/console_vision.py")
        self.assertIsNotNone(r, "样本文件不见了：认领规则被测对象缺失")
        self.assertEqual("owned", r["class"], "被 import 的辅助包仍判孤儿：%s" % r)
        self.assertTrue(r["owners"], "认领了却没有 owner：%s" % r)
        self.assertIn("反向 import", r["why"])
        self.assertIn("omni_read", r["why"])

    def test_package_init_follows_directory(self):
        """包的 `__init__.py` 跟随目录：实现有主，入口不许单独成孤儿。"""
        r = self.by_file.get("caps/console_vision/__init__.py")
        self.assertIsNotNone(r)
        self.assertEqual("owned", r["class"], "包入口仍判孤儿：%s" % r)
        self.assertIn("跟随目录", r["why"])

    def test_conftest_is_test_support_not_orphan(self):
        """根 `conftest.py` 是 pytest 基建 ⇒ 归 tests 支撑件，不该算孤儿。"""
        r = self.by_file.get("conftest.py")
        self.assertIsNotNone(r)
        self.assertEqual("support", r["class"], "根 conftest.py 判成孤儿：%s" % r)
        self.assertIn("tests", r["why"])

    def test_terse_names_are_not_reverse_claimed(self):
        """太泛的文件名不许按名字反查认领 —— 那必然误认领（`main`/`server`/`__init__` …）。"""
        for rel in ("desktop-humanoid/main.py",):
            r = self.by_file.get(rel)
            if not r:
                continue
            self.assertNotIn("反向 import", r["why"],
                             "泛名文件被反向 import 认领了：%s" % rel)

    def test_path_reference_claim_needs_two_real_hits(self):
        """路径引用认领：`deploy/cloud-10` 被**多处生产代码现读/执行**，才归那些能力位。

        实测出处：`god_view.py`「可执行的真身是 deploy/cloud-10/mesh.json」·
        `tools/console_pages.py` 现读 mesh.json · `digital_human.py` 的
        `owner_cmd: cd deploy/cloud-10; npx wrangler …`。
        """
        r = self.by_file.get("deploy/cloud-10/container/server.py")
        self.assertIsNotNone(r)
        self.assertEqual("owned", r["class"], "活部署面仍判孤儿：%s" % r)
        self.assertIn("路径引用", r["why"])
        self.assertGreaterEqual(len(r["owners"]), 2, "认领方少于 2 个，说明门槛没生效：%s" % r)

    def test_self_and_tests_are_not_reference_evidence(self):
        """反向保护：本模块自己的注释 + 判据文件**不许**当成"有人在用"的证据。

        2026-11-28 实测过这个坑：`trunk_cover.py` 注释里写了 `plugins/dsh` / `deploy/cloud-10`
        的样例路径，判据文件里也写了同样路径 ⇒ "被 2 处现读"命中的是它自己和判据，
        把 `plugins/*` 全认成了有主（owners 里赫然是 `['trunk_cover','tentacle']` —— 自己认自己）。
        """
        r = self.by_file.get("plugins/dsh/pack.py")
        self.assertIsNotNone(r)
        self.assertEqual("orphan", r["class"],
                         "自指/判据被当成证据了，plugins/dsh 被误认领：%s" % r)
        for rel, row in self.by_file.items():
            if str(row.get("why", "")).startswith("路径引用"):
                self.assertNotEqual(["trunk_cover"], row["owners"][:1],
                                     "自己认自己：%s -> %s" % (rel, row["owners"]))


if __name__ == "__main__":
    unittest.main()
