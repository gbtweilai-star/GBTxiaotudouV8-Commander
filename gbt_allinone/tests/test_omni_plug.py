# -*- coding: utf-8 -*-
"""万能插（omni_plug）判据（主人令 2026-10-09：把自己这边缺的插座能力补齐）。

锁三件事：
  ① **插座是真探测**：文件存在/进程就绪/URL 合法，非法类型如实 failed；
  ② **驱动是真执行**：真起进程、真读回（不是装饰数字）；
  ③ **门按插座类型挂**：process→process_execute · file写→filesystem_write · api→external_llm+data_export ·
     web→desktop_control+privacy_read · **判不出 fail-closed** —— 这正是 V9 那套最缺的一环。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# 留痕隔离（2026-11-04）：本位每跑一次动作都会往 `state/omni-impact.jsonl` 写一行，
# 判据跑一遍就往生产流水里灌一堆噪音。指到临时文件，全程不碰生产。
import os as _os          # noqa: E402
import tempfile as _tempfile  # noqa: E402
_os.environ.setdefault(
    "GBT_IMPACT_LEDGER",
    str(Path(_tempfile.gettempdir()) / ("gbt-omni-plug-%d.jsonl" % _os.getpid())))

from gbt_allinone import omni_plug as OP  # noqa: E402
from gbt_allinone.security import policy  # noqa: E402


class OmniPlugTest(unittest.TestCase):

    def test_status_says_wansongcha(self):
        r = OP.run("status")
        self.assertTrue(r["ok"])
        self.assertEqual(r["名字"], "万能插")
        # 🔴 2026-10-25 · 原期望 → 新口径 → 为什么翻：
        #   原期望：写死五个插座 [process, file, api, web, app]。
        #   新口径：**与派生源 OP.SOCKET_KINDS 对齐**，并仍然咬住两条：
        #           ① 五个核心插座必须都在（少一个就是真缺件，照样红）；
        #           ② 不许有重复项（名字重复 = 注册表被写坏）。
        #   为什么翻：插头后来多接了一路 i，判据没跟上 ⇒ 「实得多一项」被当成失败。
        #   这不是放宽：核心五项缺任何一个、或出现重复，都还是红。
        kinds = list(r["插座类型"])
        self.assertEqual(kinds, list(OP.SOCKET_KINDS),
                         "status 报的插座类型必须与派生源 SOCKET_KINDS 一致：%r vs %r" % (kinds, list(OP.SOCKET_KINDS)))
        for core in ("process", "file", "api", "web", "app"):
            self.assertIn(core, kinds, "核心插座丢了：%s（现读 %r）" % (core, kinds))
        self.assertEqual(len(kinds), len(set(kinds)), "插座类型有重复项：%r" % (kinds,))

    def test_plug_is_a_real_probe(self):
        good = OP.run("plug", socket="file", target="projects")
        self.assertTrue(good["ok"], good)
        bad_kind = OP.run("plug", socket="not_a_kind", target="x")
        self.assertFalse(bad_kind["ok"], "非法插座类型必须如实失败")
        # 父目录在 ⇒ 算插得上（新件可建）；父目录都不在 ⇒ 才 failed
        creatable = OP.run("plug", socket="file", target="projects/__不存在的件__.txt")
        self.assertTrue(creatable["ok"], "父目录在就该插得上（否则写新件被自己挡死）")
        missing = OP.run("plug", socket="file", target="__没有这个目录__/x.txt")
        self.assertFalse(missing["ok"], "父目录都不在就必须 failed")

    def test_drive_is_real_execution(self):
        st = OP.run("selftest")
        self.assertTrue(st["ok"], st)
        self.assertEqual(st["真驱动"]["stdout"], "42",
                         "面板上那个数字必须来自真动作（真起进程、真读回）")
        self.assertGreaterEqual(st["插座数"], 4)
        self.assertTrue(any("not_a_kind" in x for x in st["失败"]), "故意非法那个必须在失败里")

    def test_file_write_is_narrowed(self):
        inside = OP.plug_and_run(".scratch/_omni_plug_probe.txt", kind="file",
                                 action="write", args={"text": "probe"})
        self.assertTrue(inside.get("ok"), inside)
        (ROOT / ".scratch" / "_omni_plug_probe.txt").unlink(missing_ok=True)
        outside = OP.plug_and_run(str(Path.home() / "_omni_plug_outside.txt"), kind="file",
                                  action="write", args={"text": "x"})
        self.assertFalse(outside.get("ok"), "写面必须自收窄在 projects/outputs/.scratch")
        self.assertIn("写面", str(outside.get("reason")))

    def test_gate_scopes_by_socket_kind(self):
        cases = [
            ({"op": "status"}, set(), False),
            ({"op": "selftest"}, set(), False),
            ({"op": "plug", "socket": "file", "target": "x"}, set(), False),
            # 🔴 2026-11-04 主人重申（逐字）：「我的要求就是不限制能力不阉割能力，
            #    危险能力和资金转账必须找我那票才行，其他的你按照专业规范推进」
            #
            # 前半句（2026-11-03 令）：「只有危险能力和转账需要票，其他的取消掉别影响工作效率」
            #
            # ⇒ 这条判据上一版把 process / api / 未知 socket 三条的 restricted 写成了 False，
            #    与上面两句话**直接冲突**，所以它一直红着（红久了就没人看）。
            #    按新人令的分界重判：
            #
            #      · process_execute —— 「执行任意代码」是**最典型的危险能力** ⇒ 要票 True
            #      · external_llm / data_export —— 「把数据送出本体」属**资金/转账那一类**
            #        （出去的都收不回）⇒ 要票 True
            #      · 未知 socket —— 判不出就是 fail-closed，按最大危险保守要票 ⇒ True
            #      · filesystem_write / desktop_control —— 不是危险能力、不是转账 ⇒ 免票 False
            #        （「不限制能力不阉割能力」就落在这几条上：能干，只是不拦）
            #
            # 注意：scopes 断言**一个字都没动** —— 作用域是审计、risk 分级、判据的共同依据，
            # 免不免票是上面那一层（HUMAN_GATES）的事，不能把作用域记录一起抹掉。
            #
            # 🔴 2026-11-28 对齐新人令（否则这条一直在咬旧口径）：
            #    2026-11-27 主人令「以后除了危险能力和资金转账出去需要终端YES确认其他一切都不需要」，
            #    `security/policy.py` 的 HUMAN_GATES 已明确把 privacy_read / process_execute /
            #    network_private / osint_private **移出票门**（policy.py 里带日期注释的那段），
            #    只留 remote_device / deploy_* / external_llm / data_export / transfer。
            #    ⇒ process（起进程）与 web（看屏幕）按新令**免票**，本表期望随之对齐；
            #      牙齿没有丢：反向保护见本文件 test_high_risk_scopes_still_need_a_ticket。
            #    ⚠️ 未知 socket 那一行单独拆出去（test_unknown_socket_fails_closed_with_a_ticket）：
            #      那是**口径待拍板**的缺口，不许在这里默默改成"免票"就算了事。
            ({"op": "run", "socket": "process", "target": "py:print(1)"}, {"process_execute"}, False),
            ({"op": "run", "socket": "file", "target": "projects/a", "do": "write"}, {"filesystem_write"}, False),
            ({"op": "run", "socket": "file", "target": "projects/a", "do": "read"}, set(), False),
            ({"op": "run", "socket": "api", "target": "https://e.com"}, {"external_llm", "data_export"}, True),
            ({"op": "run", "socket": "web", "target": "https://e.com"}, {"desktop_control", "privacy_read"}, False),
            ({"op": "weird_op"}, {"filesystem_write"}, False),
        ]
        for payload, want, restricted in cases:
            d = policy.evaluate("omni_plug", dict(payload))
            self.assertEqual(set(d.scopes), want, "作用域不对：%s -> %s" % (payload, list(d.scopes)))
            self.assertEqual(bool(d.restricted), restricted, "restricted 不对：%s" % payload)

    def test_high_risk_scopes_still_need_a_ticket(self):
        """反向保护：11-27 令放宽的是**日常技术动作**，高危与资金口必须还在门里。

        这条是给上面那张表看的牙齿 —— 免得哪天有人图省事把 HUMAN_GATES 整片清空，
        表里的期望照样"通过"（那就是把判据当摆设）。
        """
        from gbt_allinone.security import policy as _p
        for s in ("remote_device", "deploy_publish", "deploy_force",
                  "external_llm", "data_export", "transfer"):
            self.assertIn(s, _p.HUMAN_GATES, "高危/资金作用域被误移出票门：%s" % s)
        for s in ("process_execute", "privacy_read"):
            self.assertNotIn(s, _p.HUMAN_GATES,
                             "2026-11-27 令已把日常动作移出票门；回到要票=每步回终端敲 YES")

    def test_unknown_socket_records_heaviest_scopes_without_ticket(self):
        """判不出插座类型：**作用域按最重登记，但不因此要票**（2026-11-28 口径定案）

        主人原话：「除了我规定的两个要票（危险能力 + 资金转账）其余一切不需要票」。
        ⇒ 未知 socket 的正确行为是：`scopes={process_execute, filesystem_write}`（审计/风险
        要看得见它动了什么）+ `restricted=False`（不因此变成每步回终端敲 YES）。

        ⚠️ 曾经的实现里那段注释写的是「判不出来一律 fail-closed 按最重处理」，
        而 `restricted` 只看 HUMAN_GATES、那两个作用域 11-27 已移出票门 ⇒ 注释与行为打架。
        现在两处对齐到上面那条令：**fail-closed 落在"作用域全登记 + 风险按最重"，不落在"要票"**；
        想靠"判不出类"扩 HUMAN_GATES 的走法会被 `test_capability_no_cripple` 挡住（那是对的）。
        """
        d = policy.evaluate("omni_plug", {"op": "run", "socket": "??"})
        self.assertEqual(set(d.scopes), {"process_execute", "filesystem_write"},
                         "判不出类必须按最重登记作用域（审计要看得见）：%s" % list(d.scopes))
        self.assertFalse(bool(d.restricted),
                         "未知 socket 也不许要票 —— 要票只有两个口：危险能力 + 资金转账")

    def test_web_socket_does_not_pretend(self):
        r = OP.plug_and_run("https://example.com", kind="web", action="run")
        self.assertFalse(r.get("ok"), "web 插座不许假装能驱动：要她自己的眼+手")
        self.assertIn("tentacle", str(r.get("how") or r.get("reason")))

    def test_app_socket_plugs_a_real_app_and_drives_her_eyes(self):
        """🔴 主人点破的那一层：万能插要能**插任意 APP 并操控**（不是指个路）。"""
        r = OP.run("plug", socket="app", target="__绝对不存在的窗口__")
        self.assertFalse(r["ok"], "插不上的 APP 必须如实 failed")
        self.assertIn("窗口没命中", str(r["插座"]["detail"]))
        wins = OP._windows()[0]
        if not wins:
            self.skipTest("本机当前没有可枚举窗口（无头环境）")
        title = str(wins[0].get("title") or wins[0].get("name") or "").strip()
        if len(title) < 2:
            self.skipTest("窗口标题太短，无法作为匹配串")
        hit = OP.run("plug", socket="app", target=title[:6])
        self.assertTrue(hit["ok"], hit)
        self.assertEqual(hit["插座"]["state"], "plugged")
        seen = OP.plug_and_run(title[:6], kind="app", action="see")
        self.assertTrue(seen.get("ok"), seen)
        self.assertIn("看", seen)

    def test_app_action_space_is_a_whitelist(self):
        # 先用一个真能插上的目标（本机 python.exe 属于 app 插座可认的可执行件），再试非法动作
        import sys as _s
        bad = OP.plug_and_run(_s.executable, kind="app", action="act",
                              args={"action": "format_c_drive"})
        self.assertFalse(bad.get("ok"), "动作不在白名单里必须拒")
        self.assertIn("不认的动作", str(bad.get("reason")))
        self.assertIn("click", bad.get("known") or [], "必须给出已知动作集")

    def test_app_socket_is_gated(self):
        self.assertEqual(set(policy.evaluate("omni_plug", {"op": "plug", "socket": "app",
                                                            "target": "x"}).scopes),
                         {"privacy_read"})
        self.assertEqual(set(policy.evaluate("omni_plug", {"op": "run", "socket": "app",
                                                            "target": "x", "do": "see"}).scopes),
                         {"desktop_control", "privacy_read"})
        self.assertEqual(set(policy.evaluate("omni_plug", {"op": "run", "socket": "app",
                                                            "target": "x", "do": "launch"}).scopes),
                         {"desktop_control", "privacy_read", "process_execute"})


    def test_chat_url_handles_both_v1_forms(self):
        """接免费 OpenAI 兼容口时，base_url 填**带不带 /v1** 都必须落到同一个端点。

        🔴 2026-10-29 加：主人问「插座支不支持自定义 base_url」时查出**两处各写一套**拼接规则
        （`_ai_call` 一律 `+"/chat/completions"`；`_local_ai_call` 三档补 `/v1`）⇒
        `https://x` 在两处得到不同端点，表现成"有时通有时 404"。现在两处都调 `chat_url`。

        负对照（两条 Gemini）：它的兼容口是 `…/v1beta/openai`，**没有** `/v1` 这一层 ——
        无条件补 `/v1` 的实现会被这两条咬住。
        """
        cases = [
            ("https://integrate.api.nvidia.com/v1",
             "https://integrate.api.nvidia.com/v1/chat/completions"),
            ("https://api.groq.com/openai/v1",
             "https://api.groq.com/openai/v1/chat/completions"),
            ("https://api.cerebras.ai/v1",
             "https://api.cerebras.ai/v1/chat/completions"),
            # 不带 /v1 的常见写法 ⇒ 补 /v1（DeepSeek / OpenAI 的默认）
            ("https://api.deepseek.com", "https://api.deepseek.com/v1/chat/completions"),
            # 已经写全的不许再加工
            ("https://gw.example.com/chat/completions",
             "https://gw.example.com/chat/completions"),
            # 🔴 负对照：补了 /v1 就错
            ("https://generativelanguage.googleapis.com/v1beta/openai",
             "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
            ("https://generativelanguage.googleapis.com/v1beta",
             "https://generativelanguage.googleapis.com/v1beta/chat/completions"),
            ("", ""),
        ]
        bad = [(b, OP.chat_url(b), want) for b, want in cases if OP.chat_url(b) != want]
        self.assertEqual(bad, [], "base_url 拼接不符（填的 / 实得 / 应为）：%r" % (bad,))
        self.assertEqual(OP.chat_url("https://x/v1/"), OP.chat_url("https://x/v1"),
                         "尾斜杠不许改变结果")


if __name__ == "__main__":
    unittest.main()
