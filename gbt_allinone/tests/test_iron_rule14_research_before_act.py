# -*- coding: utf-8 -*-
"""铁律14·先看再动手（不懂必取证）判据（主人令 2026-11-27）。

主人原话：「你要把不管做什么在使用万能插动手的时候必须先看在动手，如果不懂的东西
必须精准抓取核心资料以及全网搜索在分析真实度以及关键细节要点在开始，严禁无脑操作
这个必须固化到位。」

为什么做成判据而不是口号：本仓血账里最贵三类翻车全是"没看就动手"（出货没看图 /
ffmpeg 白跑没看报错 / 拿 -c 当探针）。既有 action_gate 四查（先看/新鲜/动脑/有票）
管**盘上证据**；本判据锁第五查——**陌生面的认知取证**：
  A. preflight 对陌生域（不在 familiar 登记表）缺 research ⇒ 必须拒；
  B. research 形状必须是 {query, sources[citations], analysis} —— 三样齐 =
     精准抓核心资料 + 全网搜索 + 真实度/关键细节分析（analysis <30 字 = 没分析）；
  C. close 回填成功 ⇒ 域转熟（做过且看到结果），再跑不重复索证（闸不碍事）；
  D. 闸挂载在位：preflight 里有「陌生面」规则、close 有转熟、where 列了拒因。
负控（喂故障必须判红）：A/B 两路直接在断言里喂假动作验证判红——判据与被测闸同源，
不另造第二份读数。
"""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "gbt_allinone" / "tools" / "action_gate.py"
FAMILIAR = ROOT / "state" / "action-gate-domains.json"


def _load():
    spec = importlib.util.spec_from_file_location("iron14_gate", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_RESEARCH_OK = {
    "query": "pymeshlab glb 骨架重拓扑 最小工作流",
    "sources": ["https://pymeshlab.readthedocs.io/en/latest/filter_list.html",
                "https://github.com/cnr-isti-vclab/PyMeshLab"],
    "analysis": "核实官方文档：PyMeshLab 用 MeshSet 接口；GLB 导入可行，骨架需先 bind 后 export，真实度以官方 filter_list 为准。",
}
_ACTION = "铁律14负控专用动作-网格重拓扑探针"
_SCOPE = "filesystem_write"  # 主人令口径：「在动手的时候」= 有副作用的动作；探针挂写作用域


class TestIronRule14ResearchBeforeAct(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = _load()

    def _familiar_backup(self):
        """测试前备份熟域表（只动测试专用域键，不碰生产登记）。"""
        p = FAMILIAR
        backup = None
        if p.is_file():
            backup = p.read_text(encoding="utf-8")
        return backup

    def _restore(self, backup):
        if backup is None:
            FAMILIAR.unlink(missing_ok=True)
        else:
            FAMILIAR.write_text(backup, encoding="utf-8")

    def test_a_unfamiliar_without_research_is_refused(self):
        """A. 陌生面 + 无 research ⇒ 必须拒（rule=陌生面没取证）。"""
        backup = self._familiar_backup()
        try:
            # 确保探针域是陌生的
            if FAMILIAR.is_file():
                d = json.loads(FAMILIAR.read_text(encoding="utf-8"))
                d["familiar"] = [x for x in (d.get("familiar") or []) if x != _ACTION]
                FAMILIAR.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            r = self.m.preflight(action=_ACTION, evidence="README.md", scope=_SCOPE,
                                 hypothesis="我预期它能读入GLB并输出65骨架")
            rules = [x["rule"] for x in r.get("refuses") or []]
            self.assertIn("陌生面没取证", rules,
                          "陌生面没带 research 必须被拒（铁律14核心）：%s" % rules)
        finally:
            self._restore(backup)

    def test_b_shallow_research_is_refused(self):
        """B. 只贴链接不写分析 ⇒ 必须拒（分析 <30 字不算「分析了真实度与关键细节」）。"""
        backup = self._familiar_backup()
        try:
            if FAMILIAR.is_file():
                d = json.loads(FAMILIAR.read_text(encoding="utf-8"))
                d["familiar"] = [x for x in (d.get("familiar") or []) if x != _ACTION]
                FAMILIAR.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            r = self.m.preflight(action=_ACTION, evidence="README.md", scope=_SCOPE,
                                 hypothesis="我预期它能读入GLB并输出65骨架",
                                 research={"query": "pymeshlab", "sources": ["https://x"]})
            rules = [x["rule"] for x in r.get("refuses") or []]
            self.assertIn("陌生面没取证", rules, "缺 analysis 的 research 必须被拒：%s" % rules)
        finally:
            self._restore(backup)

    def test_c_full_research_passes_and_close_marks_familiar(self):
        """C. 三样齐 ⇒ 放行发闸号；close 回填 ⇒ 域转熟，同域不再索证。"""
        backup = self._familiar_backup()
        try:
            if FAMILIAR.is_file():
                d = json.loads(FAMILIAR.read_text(encoding="utf-8"))
                d["familiar"] = [x for x in (d.get("familiar") or []) if x != _ACTION]
                FAMILIAR.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            b = self.m.observe(paths="README.md")
            self.assertTrue(b.get("ok"), "observe 要能记账")
            # 隔离 store 内自给写票（filesystem_write 要票；不发票正控会被「没票」拒）
            import sys as _sys
            _sys.path.insert(0, str(ROOT))
            from gbt_allinone import auth_gate as _ag
            _ag._append_grant("filesystem_write", "iron14-selftest", 300, "rule14 positive control")
            r = self.m.preflight(action=_ACTION, evidence="README.md", scope=_SCOPE,
                                 hypothesis="我预期它能读入GLB并输出65骨架",
                                 research=dict(_RESEARCH_OK))
            self.assertTrue(r.get("ok"), "三样齐的 research 必须放行：%s"
                            % [x["rule"] for x in r.get("refuses") or []])
            self.assertTrue(r.get("gate_id"), "放行必须发闸号")
            c = self.m.close(gate_id=r["gate_id"], result="跑通", saw="输出65骨架", action=_ACTION)
            self.assertTrue(c.get("ok"), "close 要成功")
            # 转熟后同一动作不再因「陌生面没取证」被拒
            r2 = self.m.preflight(action=_ACTION, evidence="README.md", scope=_SCOPE,
                                  hypothesis="我预期它能读入GLB并输出65骨架")
            rules = [x["rule"] for x in r2.get("refuses") or []]
            self.assertNotIn("陌生面没取证", rules, "转熟后不应再索证：%s" % rules)
        finally:
            self._restore(backup)

    def test_d_gate_wired_in_source(self):
        """D. 闸挂载在位：preflight 有「陌生面」规则、close 有转熟、where 列了拒因。"""
        src = TOOL.read_text(encoding="utf-8")
        self.assertIn("陌生面没取证", src, "preflight 里没有第五查")
        self.assertIn("_mark_familiar", src, "close 没有域转熟路径")
        self.assertIn("铁律14", src, "主人令 2026-11-27 没有留痕在闸源里")
        w = self.m.where()
        rules = " | ".join(w.get("refuse_rules") or [])
        self.assertIn("陌生面没取证", rules, "where 的拒因清单没更新")


if __name__ == "__main__":
    unittest.main(verbosity=2)
