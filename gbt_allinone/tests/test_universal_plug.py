# -*- coding: utf-8 -*-
"""GBT万能插（动态接口融合层）判据测试。

守四条不变量：
  ① 识别 + 自动生成接口（classify → descriptor.ops）
  ② 落盘持久化（ports.json，重启还在）
  ③ 门不绕（invoke 转 omni_plug / mcp_call，policy 现场判类）
  ④ 如实报缺（未接执行器标 not_wired，不冒充可调用）
  ⑤ 融入触手（bridge.is_capability + call_capability 能调到）
"""
import unittest

from gbt_allinone import universal_plug as UP


class TestUniversalPlug(unittest.TestCase):
    def setUp(self):
        # 每个用例清空端口表，避免相互污染
        for p in list(UP._load().keys()):
            UP.unplug(p)

    def tearDown(self):
        for p in list(UP._load().keys()):
            UP.unplug(p)

    def test_verify_selfcheck(self):
        v = UP.verify()
        self.assertTrue(v["ok"], "自检必须全过：%s" % v.get("failed"))
        self.assertGreaterEqual(v["checks"], 8)

    def test_capability_routes_internal_kind_through_main_executor(self):
        # 内部框架能力也能从 GBT万能插主入口派发，目标能力仍走 run_task 唯一门。
        from unittest import mock
        from gbt_allinone import api
        marker = {"status": "ok", "kind": "count_words"}
        with mock.patch.object(api, "run_task", return_value=marker) as patched:
            out = UP.run("capability", kind="count_words", payload={"text": "a b"})
        self.assertEqual(out, marker)
        self.assertEqual(patched.call_args[0][0], "count_words")
        self.assertEqual(patched.call_args[0][1], {"text": "a b"})

    def test_dispatch_preserves_omni_plug_legacy_payload(self):
        # 统一执行主入口只做转发，原 payload 不删字段，由 omni_plug 原门判。
        from unittest import mock
        from gbt_allinone import api
        legacy = {"op": "universal", "target": "https://example.com", "do": "get",
                  "args": {"timeout": 7}}
        marker = {"status": "ok", "kind": "omni_plug", "result": {"ok": True}}
        with mock.patch.object(api, "run_task", return_value=marker) as patched:
            out = UP.run("dispatch", payload=legacy)
        self.assertEqual(out, marker)
        self.assertEqual(patched.call_args[0][0], "omni_plug")
        self.assertEqual(patched.call_args[0][1], legacy)

    def test_classify_and_generate_interface(self):
        # 给任意连接点 → 自动识别 → 自动生成 ops 接口
        r = UP.plug("https://example.com", name="web1")
        self.assertTrue(r["ok"])
        self.assertEqual(r["port"]["kind"], "http")
        self.assertIn("get", r["port"]["ops"])
        self.assertEqual(r["port"]["executor"], "omni_plug")

    def test_persistence(self):
        # 落盘持久化：第二次读还在（重启模拟 = 重新 _load）
        UP.plug("python", name="py1")
        again = UP._load()
        self.assertIn("py1", again)
        self.assertEqual(again["py1"]["kind"], "bin")

    def test_not_wired_is_honest(self):
        # ws/mcp/ws 未接执行器如实标，不冒充可调用
        r = UP.plug("ws://localhost:9000", name="ws1")
        self.assertEqual(r["port"]["executor"], "not_wired")
        inv = UP.invoke("ws1", "connect")
        self.assertFalse(inv["ok"])
        self.assertEqual(inv.get("status"), "not_wired")

    def test_op_not_generated_refused(self):
        # 生成接口时没有的动词，invoke 拒绝，不冒充可调
        UP.plug("https://example.com", name="web2")
        inv = UP.invoke("web2", "delete")
        self.assertFalse(inv["ok"])
        self.assertEqual(inv.get("error"), "op_not_generated")

    def test_invoke_delegates_to_gate(self):
        # 🔴 门不绕：invoke http → 转 omni_plug → policy 挂 external_llm+data_export
        from gbt_allinone.security import policy as P
        d = P.evaluate("omni_plug", {"op": "universal", "target": "https://example.com"})
        self.assertIn("external_llm", d.scopes)
        self.assertIn("data_export", d.scopes)
        self.assertTrue(d.restricted)
        # 新 kind 本身零作用域（读类/登记免票），真执行在下游门判
        d2 = P.evaluate("gbt_universal_plug", {"op": "invoke", "name": "web2"})
        self.assertEqual(d2.scopes, ())

    def test_autoconnect(self):
        r = UP.autoconnect(["python", "127.0.0.1:8080", "ws://x"])
        self.assertTrue(r["ok"])
        self.assertGreaterEqual(r["added"], 2)
        self.assertTrue(any(s.get("kind") == "ws" for s in r["skipped"]),
                        "ws 执行器未接必须进 skipped 如实报")
        self.assertEqual(UP.ports()["count"], r["added"])

    def test_capability_router_uses_gbt_universal_plug_primary(self):
        # 本地多对话入口的四类路由（file/web/image）必须先过 GBT万能插 dispatch。
        from gbt_allinone import capability_router as CR
        route = {"intent": "file", "action": "read", "target": "README.md",
                 "target_abs": str(UP._ROOT / "README.md"), "write_text": ""}
        out = CR.execute(route)
        self.assertEqual(out.get("call", {}).get("kind"), "gbt_universal_plug")
        self.assertEqual(out.get("call", {}).get("payload", {}).get("op"), "dispatch")
        self.assertTrue(out.get("ok"), str(out)[:400])
        self.assertTrue((out.get("capability") or {}).get("read"))

    def test_screen_router_uses_native_vision(self):
        # 屏幕观察默认进 vision_loop 原生视觉，不走截图转文字快捷腿。
        from unittest import mock
        from gbt_allinone import api, capability_router as CR
        fake = {"status": "ok", "gbt_result": {"status": "ok", "kind": "vision_loop",
                "result": {"ok": True, "screenshot": "C:/scratch/frame.png",
                           "raw": {"window": "test", "size": [800, 600]}}}}
        route = {"intent": "screen", "action": "look", "target": "", "target_abs": ""}
        with mock.patch.object(api, "run_task", return_value=fake) as patched:
            out = CR.execute(route)
        self.assertEqual(patched.call_args[0][0], "vision_loop")
        self.assertEqual(patched.call_args[0][1], {"op": "look"})
        self.assertEqual(out.get("via"), "vision_loop")
        self.assertFalse(out.get("degraded"))
        self.assertEqual(out["capability"]["看"]["path"], "C:/scratch/frame.png")

    def test_tentacle_integration(self):
        # 融入触手：ability 名册认它 + call_capability 能调到
        from gbt_allinone.tentacle import bridge
        self.assertTrue(bridge.is_capability("gbt_universal_plug"))
        UP.plug("https://example.com", name="t1")
        out = bridge.call_capability("gbt_universal_plug", {"op": "ports"})
        self.assertTrue(out.get("ok"))
        self.assertGreaterEqual(out.get("count", 0), 1)

    def test_via_run_task(self):
        # 走唯一门 run_task 全通
        from gbt_allinone import api
        for op, p in [("schema", {}), ("plug", {"target": "python", "name": "r1"}),
                      ("ports", {}), ("describe", {"name": "r1"}),
                      ("unplug", {"name": "r1"}), ("verify", {})]:
            r = api.run_task("gbt_universal_plug", {"op": op, **p})
            body = r.get("gbt_result", r)
            self.assertEqual(body.get("status"), "ok", "%s 应 ok：%s" % (op, str(body)[:200]))

    # ── 2026-11-26 正门①：万能插原生视觉看图片/视频 ──
    def test_visual_kinds_classified_and_interfaces_generated(self):
        """图片/视频文件必须认成 image/video，并生成 view 接口（不是空壳）。"""
        # 用框架自己的现场加载器（_adapter），不做非限定的 tools 包导入 ——
        # 仓里有 gbt_allinone/tools/ 影子目录，非限定 import 会撞"活的解析错位"判据。
        OA = UP._adapter()
        # 裸文件名 + 带分隔符的相对路径 + 盘符路径（存在与否都按后缀认成 image/video；
        # 文件是否真存在由 invoke 时如实报，不冒充成功）。
        for t, kind in (("a.png", "image"), ("clip.mp4", "video"),
                        ("dir/v.webm", "video"), ("pics/photo.jpeg", "image"),
                        ("C:/pics/x.jpg", "image")):
            self.assertEqual(OA.classify(t)["kind"], kind, "%s 应判成 %s" % (t, kind))
        r = UP.plug("a.png", name="img1")
        self.assertTrue(r["ok"])
        self.assertEqual(r["port"]["kind"], "image")
        self.assertIn("view", r["port"]["ops"])
        self.assertNotEqual(r["port"]["executor"], "not_wired",
                            "image 执行器已接（原生视觉），不许标 not_wired")
        r2 = UP.plug("clip.mp4", name="vid1")
        self.assertEqual(r2["port"]["kind"], "video")
        self.assertIn("view", r2["port"]["ops"])

    def test_image_invoke_delegates_to_vision_loop(self):
        """image.view → vision_loop.understand_image（不是 omni_plug 读字节）。"""
        from unittest import mock
        from gbt_allinone import api
        UP.plug("a.png", name="im2")
        marker = {"gbt_result": {"status": "ok", "result": {
            "ok": True, "engine_set": ["agnes"], "description": "一只猫"}}}
        with mock.patch.object(api, "run_task", return_value=marker) as patched:
            out = UP.invoke("im2", "view")
        self.assertEqual(patched.call_args[0][0], "vision_loop")
        self.assertEqual(patched.call_args[0][1].get("op"), "understand_image")
        self.assertEqual(patched.call_args[0][1].get("path"), "a.png")
        self.assertTrue(out.get("ok"))
        self.assertIn("vision_loop", out.get("gate", ""))
        self.assertIn("一只猫", out.get("description", ""))

    def test_video_invoke_uses_understand_video(self):
        from unittest import mock
        from gbt_allinone import api
        UP.plug("clip.mp4", name="vd2")
        marker = {"gbt_result": {"status": "ok", "result": {"ok": True, "frames": []}}}
        with mock.patch.object(api, "run_task", return_value=marker) as patched:
            UP.invoke("vd2", "view")
        self.assertEqual(patched.call_args[0][1].get("op"), "understand_video")

    def test_verify_covers_visual_gates(self):
        """自检必须覆盖两条视觉正门，且全过。"""
        v = UP.verify()
        self.assertTrue(v["ok"], "自检失败：%s" % v.get("failed"))
        names = [c["name"] for c in v.get("failed", [])]
        self.assertFalse(names, names)
        # 断言关键项确实在检查集里（不是被悄悄删掉）
        self.assertGreaterEqual(v["checks"], 12)

    def test_parallel_unbounded_workers_and_all_through_main_gate(self):
        """触手并发：workers=任务数不封顶（上限交设备），每项经 run_task 唯一门。"""
        from unittest import mock
        from gbt_allinone import api
        tasks = [{"kind": "count_words", "payload": {"text": "a b"}} for _ in range(12)]
        marker = {"gbt_result": {"status": "ok", "result": {}}}
        with mock.patch.object(api, "run_task", return_value=marker) as patched:
            out = UP.run("parallel", parallel=tasks)
        self.assertTrue(out["ok"])
        self.assertEqual(out["parallel"], 12)
        self.assertEqual(out["workers"], 12, "workers 必须=任务数，代码不设上限")
        self.assertEqual(out["limit_policy"], "device_bound")
        self.assertEqual(len(out["results"]), 12)
        self.assertEqual(patched.call_count, 12, "每项都必须过 run_task 唯一门")
        for call in patched.call_args_list:
            self.assertEqual(call[0][0], "count_words")

    def test_parallel_explicit_cap_respected(self):
        """显式 max_workers 时按调用方要求封顶（逃生口，默认仍不封顶）。"""
        from unittest import mock
        from gbt_allinone import api
        tasks = [{"kind": "count_words", "payload": {}} for _ in range(8)]
        with mock.patch.object(api, "run_task", return_value={"gbt_result": {"status": "ok"}}):
            out = UP.run("parallel", parallel=tasks, max_workers=2)
        self.assertEqual(out["workers"], 2)
        self.assertEqual(out["limit_policy"], "caller_capped")

    def test_parallel_rejects_empty_and_bad_items(self):
        """fail-closed：空 tasks / 缺 kind 必须拒，不冒充并发成功。"""
        self.assertFalse(UP.parallel([])["ok"])
        self.assertFalse(UP.parallel([{"payload": {}}])["ok"])


if __name__ == "__main__":
    unittest.main()
