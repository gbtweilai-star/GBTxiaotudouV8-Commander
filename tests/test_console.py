# -*- coding: utf-8 -*-
"""认知界面判据：旧面板拆干净、新控制台在位、土豆 Logo 用上、无限上下文口径在。

跑法：python tests/test_console.py
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, str(ROOT))

FAILED = []


def check(name, cond, detail=""):
    print(("  ok   " if cond else "  FAIL ") + name + ("" if cond else "  " + str(detail)[:260]))
    if not cond:
        FAILED.append(name)


def main() -> int:
    print("[1] 旧 28+ 面板已拆（只留 assets/theme/shell/tests/console）")
    w3 = ROOT / "holo_pet_w3"
    # 2026-11-27 修（验收审计抓出的冲突）：welcome 是启动页（铁律判据要它在位），
    #   energy 是能力台账生成器 capability-bindings.py 每次重建的真源产出——
    #   两者都是现行合法目录，不是「旧面板残留」。其余 4 个旧目录仍归档。
    keep = {"assets", "theme", "shell", "tests", "console",
            # voice-theater 是数字人资产硬判据（dh-asset-gate）要的真资产目录，同样保留。
            "dh-live", "blueprint3d", "teardown", "welcome", "energy", "voice-theater"}
    left = sorted(p.name for p in w3.iterdir() if p.is_dir() and p.name not in keep)
    check("面板目录清零", not left, left)
    arch = ROOT / ".archive" / "panels-20261101"
    check("归档目录存在", arch.is_dir(), str(arch))
    check("归档里有 panel/capabilities", (arch / "panel").is_dir() and (arch / "capabilities").is_dir())

    print("[2] 新控制台三件套在位")
    con = w3 / "console"
    for f in ("index.html", "app.css", "app.js"):
        check(f + " 存在", (con / f).is_file(), str(con / f))
    html = (con / "index.html").read_text(encoding="utf-8")
    check("头像由 CSS 引用（icons/avatar.png）", "../../icons/avatar.png" in html or "../../icons/avatar.png" in (con / "app.css").read_text(encoding="utf-8"))
    check("favicon 用头像", "avatar-96.png" in html)
    check("三栏结构（panel-l1/chat-area/panel-l2）",
          all(k in html for k in ('id="panel-l1"', 'id="chat-area"', 'id="panel-l2"')))

    print("[2b] 1:1 设计令牌/布局（照上游参考项目）")
    css = (con / "app.css").read_text(encoding="utf-8")
    for token in ("--side-panel-width: clamp(260px, 25vw, 362px)",
                  "--bg0: #111821", "--warm: #ff9f1c",
                  "--side-panel-console-inset", ".panel {"):
        check("令牌/规则 " + token[:28], token in css, token)
    check("侧栏 fixed 三栏", "position: fixed; top: 20px; bottom: 20px" in css)
    check("中栏 inset = side+40", "left: var(--side-panel-console-inset)" in css)
    check("中栏是底部座席（DSH composerSeat：bottom 0 + 渐变）", "bottom: 0" in css and "linear-gradient(180deg" in css)
    check("右栏透明 rail", "#panel-l2 {" in css and "background: transparent" in css)
    check("行动日志 clamp 高度", "clamp(180px, 25vh, 220px)" in css)
    check("心跳图 92px", "height: 92px" in css)

    print("[2c] 实测几何（与参考渲染对齐：面板 top=20 / 左 20-381 / 右 1218-1579）")
    check("无 38px 视口偏移", ".app-viewport { position: fixed; inset: 0;" in css)
    check("面板 top 20 / bottom 20", "position: fixed; top: 20px; bottom: 20px" in css)

    print("[3] 无限上下文 + 稳定输出口径写进界面")
    js = (con / "app.js").read_text(encoding="utf-8")
    check("界面写无限上下文", "无限上下文" in js or "无限制上下文" in js)
    check("界面写稳定输出 temperature=0", "temperature=0" in js)
    check("对话走 /api/chat", "/api/chat" in js)

    print("[3b] 四视图 + 3D 触手星图")
    for v in ("caps", "skills", "dash", "space"):
        check("视图页签 " + v, ('data-view="' + v + '"') in html)
    check("功能表容器", 'id="cap-rows"' in html)
    check("技能卡容器", 'id="skill-grid"' in html)
    check("3D canvas", 'id="space3d-canvas"' in html)
    sp = (con / "space3d.js")
    check("space3d.js 存在", sp.is_file())
    sj = sp.read_text(encoding="utf-8")
    check("3D 有 40 根/位触手", "TENTACLES_PER_CAP = 40" in sj)
    check("3D 标记可巡检", "data-space3d" in sj)
    check("three.js 已内置", (ROOT / "holo_pet_w3" / "assets" / "vendor" / "three" / "three.module.js").is_file())
    vendor = ROOT / "holo_pet_w3" / "assets" / "vendor" / "three"
    check("Bloom 后处理已内置", (vendor / "postprocessing" / "UnrealBloomPass.js").is_file())
    check("EffectComposer 已内置", (vendor / "postprocessing" / "EffectComposer.js").is_file())
    # 2026-11-02: 只查 three.module.js 不够 —— 它是 r180 的「壳」，内部 import 了
    #   './three.core.min.js'；core 缺了 ⇒ 六个 3D 视图全变
    #   "Failed to fetch dynamically imported module"，页面只留一句报错。
    _core = vendor / "three.core.min.js"
    check("three.core.min.js 分块在位（入口库的依赖）",
          _core.is_file() and "export" in _core.read_text(encoding="utf-8", errors="replace"))
    _s3 = (vendor / "postprocessing" / "UnrealBloomPass.js").read_text(encoding="utf-8", errors="replace")
    check("addon 裸模块名已接 importmap（from 'three'）", "from 'three'" in _s3 or 'from "three"' in _s3)
    check("3D 用 Bloom", "UnrealBloomPass" in sj)
    check("3D 有真实调用点亮", "pulse" in sj and "pulseOverlay" in sj)
    check("3D 支持实时 SSE", "EventSource" in sj and "liveBurst" in sj)
    check("鼠标拖动绑整块区域", "OrbitControls(camera, wrap)" in sj and ".space3d-wrap" in sj)
    check("大脑执行层视图", 'data-view="brain"' in html and 'id="brain3d-canvas"' in html)
    bj = (con / "brain3d.js")
    check("brain3d.js 存在", bj.is_file())
    bjs = bj.read_text(encoding="utf-8")
    check("脑图有七步", bjs.count("neighborhood") >= 0 and bjs.count("name:") >= 7)
    check("脑图标记可巡检", "data-brain3d" in bjs)
    check("脑图接审计闭环", "TorusGeometry" in bjs and "getPointAt" in bjs)
    check("万能插视图", 'data-view="plug"' in html and 'id="plug3d-canvas"' in html)
    pj = (con / "plug3d.js")
    check("plug3d.js 存在", pj.is_file())
    pjs = pj.read_text(encoding="utf-8")
    check("万能插有 8 插口", pjs.count("name:") >= 8)
    check("万能插数字流动", "offset.x" in pjs and "CanvasTexture" in pjs)
    check("万能插标记可巡检", "data-plug3d" in pjs)
    check("触手协作视图", 'data-view="team"' in html and 'id="team3d-canvas"' in html)
    tj = (con / "team3d.js")
    check("team3d.js 存在", tj.is_file())
    tjs = tj.read_text(encoding="utf-8")
    check("协作有 8 角色", tjs.count("name:") >= 8)
    check("协作有流动消息", "pulses" in tjs and "getPointAt" in tjs)
    check("协作标记可巡检", "data-team3d" in tjs)
    check("触手协作有脉冲特效", "ringSprite" in tjs and "waves" in tjs)
    check("脉冲标记可巡检", "team3dPulses" in tjs)
    check("脉冲有自检/演示开关", "pulse" in tjs and "selftest" in tjs)
    # 2026-11-02 重做：参考视频是点云 + 线段的"星座网络"，不是彩色粗管/底座环
    check("协作是点云+线段（星座网络）", "LineSegments" in tjs and "Points" in tjs)
    check("协作有呼吸（每线相位）", "edgeCol" in tjs and "Math.sin(t * e.speed + e.phase)" in tjs)
    check("思维导图视图", 'data-view="mind"' in html and 'id="mindmap-canvas"' in html)
    mj = (con / "mindmap3d.js")
    check("mindmap3d.js 存在", mj.is_file())
    mjs = mj.read_text(encoding="utf-8")
    check("导图 6 分支×3 叶", mjs.count("leaves:") >= 6)
    check("导图标记可巡检", "data-mindmap" in mjs)
    check("穿透扫描视图", 'data-view="scan"' in html and 'id="scan3d-canvas"' in html)
    sj2 = (con / "scan3d.js")
    check("scan3d.js 存在", sj2.is_file())
    sjs = sj2.read_text(encoding="utf-8")
    check("扫描节点取真实扫描单元", "unit_details" in sjs and "arbitrated" in sjs)
    check("扫描有反思/穿透", "reflect" in sjs and "penetrations" in sjs)
    check("扫描标记可巡检", "dataset.scan3d" in sjs and "scan3dSwept" in sjs)
    check("五感面板在页面里", "五感覆盖" in html and "data-sense" in html)
    check("眼睛=视觉全谱不止 OCR", "视觉全谱" in html and "不止 OCR" in html and "vision_loop" in html)
    check("扫描数据来自真跑", "unit_details" in (ROOT / "tools" / "penetrating_cross_scan.py").read_text(encoding="utf-8"))
    check("导出脚本存在", (ROOT / "tools" / "export-scan-data.py").is_file())
    import json as _json
    _cd = (ROOT / "state" / "console-data.js").read_text(encoding="utf-8")
    _d = _json.loads(_cd[_cd.find("{"):_cd.rfind("}") + 1])
    _scans = ((_d.get("scan") or {}).get("scans") or [])
    check("console-data 含真实扫描", len(_scans) >= 2, str([x.get("target") for x in _scans]))
    check("扫描数据带明细", any(len(x.get("unit_details") or []) > 0 for x in _scans))
    check("支持真实目标切换", "scan-targets" in html and "switchTo" in sjs)
    _scan_py = (ROOT / "tools" / "penetrating_cross_scan.py").read_text(encoding="utf-8")
    check("扫描器有无死角口径", "full_coverage" in _scan_py and "dead_spots" in _scan_py)
    check("补扫 3 轮", "RESCAN_ROUNDS = 3" in _scan_py)
    _srv = (ROOT / "tools" / "console-server.py").read_text(encoding="utf-8")
    check("服务端有现场重扫接口", "/api/scan" in _srv and "dead_spot_count" in _srv)
    check("页面有覆盖率/死角 HUD", 'id="scan-coverage"' in html and 'id="scan-dead"' in html)
    check("可视化有漏扫计数", "scan3dMissed" in sjs)
    check("可视化有现场重扫", "async function rescan" in sjs and "/api/scan?target=" in sjs)
    check("职业视图在页面里", 'data-view="prof"' in html and 'id="prof-grid"' in html)
    check("职业生成器存在", (ROOT / "tools" / "gen-professions.py").is_file())
    check("职业数据存在", (ROOT / "data" / "professions.json").is_file())
    import json as _json2
    _pj = _json2.loads((ROOT / "data" / "professions.json").read_text(encoding="utf-8"))
    _profs = _pj.get("professions") or []
    check("21 种职业", len(_profs) >= 21, str(len(_profs)))
    check("编程是首席", any(p.get("chief") and p.get("title") == "编程工程师" for p in _profs))
    _titles = {p.get("title") for p in _profs}
    _cov = _pj.get("coverage") or {}
    check("职业全覆盖能力位", _cov.get("caps_covered") == _cov.get("caps_total") == 385, str(_cov))
    check("职业无孤儿", _cov.get("orphans") == [], str((_cov.get("orphans") or [])[:6]))
    check("职业覆盖全部域", _cov.get("domains_covered") == _cov.get("domains_total"), str(_cov))
    check("职业路由模块存在", (ROOT / "gbt_allinone" / "profession_router.py").is_file())
    sys.path.insert(0, str(ROOT))
    from gbt_allinone.profession_router import plan as _plan
    _cases = {"剪一条30秒短视频": "短视频编导", "给这段歌词编曲混音": "音乐制作",
              "修一个 bug 并跑测试": "编程工程师", "做一个数字人口播直播": "数字人 / 直播"};
    _bad = [k for k, v in _cases.items() if _plan(k).get("profession") != v]
    check("职业路由 4 例命中", not _bad, str(_bad))
    _srv2 = (ROOT / "tools" / "console-server.py").read_text(encoding="utf-8")
    check("路由接口在服务端", "/api/route" in _srv2 and "_api_route" in _srv2)
    _appj2 = (con / "app.js").read_text(encoding="utf-8")
    check("路由条在页面", 'id="route-input"' in html and "wireProfRoute" in _appj2)
    check("派单模块存在", (ROOT / "gbt_allinone" / "profession_dispatch.py").is_file())
    from gbt_allinone.profession_dispatch import dispatch as _dispatch
    _dp = _dispatch("剪一条30秒短视频", dry_run=True)
    check("派单 dry-run 出计划", _dp.get("ok") and not _dp.get("executed")
          and bool(_dp.get("caps_planned")), str(_dp.get("profession")))
    _srv3 = (ROOT / "tools" / "console-server.py").read_text(encoding="utf-8")
    check("派单接口在服务端", "/api/dispatch" in _srv3 and "_api_dispatch" in _srv3)
    check("派单按钮在页面", 'id="dispatch-btn"' in html and "wireProfDispatch" in _appj2)
    check("赏金视图在页面", 'data-view="bounty"' in html and 'id="bounty-gate"' not in html
          and 'id="bounty-program"' in html)
    check("赏金模块存在", (ROOT / "gbt_allinone" / "bounty.py").is_file())
    _bounty_py = (ROOT / "gbt_allinone" / "bounty.py").read_text(encoding="utf-8")
    check("赏金有授权闸", "authorization_ref" in _bounty_py and "拒绝建项" in _bounty_py)
    check("赏金有范围闸", "def in_scope" in _bounty_py and "out_of_scope" in _bounty_py)
    check("赏金证据 sha256", "_sha256" in _bounty_py and "evidence" in _bounty_py)
    check("有短视频/音乐/电影职业", {"短视频编导", "音乐制作", "影视 / 电影"} <= _titles,
          str(sorted(_titles))[:120])
    check("职业接能力位", all(p.get("cap_count", 0) > 0 for p in _profs))
    _appj = (con / "app.js").read_text(encoding="utf-8")
    check("职业有渲染函数", "renderProfessions" in _appj and "dataset.prof" in _appj)
    check("有拖动自检", "selfTestDrag" in sj and "space3dDrag" in sj)
    check("中心有她的头像", "avatarBall" in sj and "space3dAvatar" in sj)
    css3 = (con / "app.css").read_text(encoding="utf-8")
    check("3D 区域 grab 光标", "cursor: grab" in css3)
    srv = (ROOT / "tools" / "console-server.py").read_text(encoding="utf-8")
    check("服务端放行 /icons/", 'path.startswith("/icons/")' in srv)
    srv = (ROOT / "tools" / "console-server.py").read_text(encoding="utf-8")
    check("服务端有 /api/events", '"/api/events"' in srv and "text/event-stream" in srv)
    import re as _re
    data = (ROOT / "state" / "console-data.js").read_text(encoding="utf-8")
    from gbt_allinone import api as _api
    _caps = len(_api.list_capabilities())
    check("数据含 %d 能力位" % _caps,
          '"items"' in data and _re.search(r'"total": %d' % _caps, data) is not None)
    _dskills = __import__("json").loads(data[data.find("{"):data.rfind("}") + 1])
    _skills = (_dskills.get("skills") or {}).get("count") or 0
    check("数据含 %d 技能" % _skills,
          _re.search(r'"count": %d' % _skills, data) is not None)

    print("[4] 本地服务 + 跨对话默认执行纪律 + 数据 + Logo 生成器")
    console_server = ROOT / "tools" / "console-server.py"
    check("console-server 存在", console_server.is_file())
    _cs_src = console_server.read_text(encoding="utf-8") if console_server.is_file() else ""
    _dialog_defaults = (ROOT / "gbt_allinone" / "dialog_defaults.py").read_text(encoding="utf-8")
    check("所有控制台对话引用统一默认纪律", "GBT_DIALOG_DEFAULTS" in _cs_src)
    check("统一默认纪律含 GBT万能插 + 原生视觉",
          "GBT万能插" in _dialog_defaults and "gbt_native_vision" in _dialog_defaults
          and "vision_loop" in _dialog_defaults)
    check("用户自定义 system_prompt 不覆盖硬默认", 
          "用户自定义 system_prompt（补充项）" in _cs_src and "_system +=" in _cs_src)
    check("screen capability_router 走 vision_loop.look", 
          'run_task("vision_loop", {"op": "look"})' in (ROOT / "gbt_allinone" / "capability_router.py").read_text(encoding="utf-8"))

    # ── 所有对话窗口的覆盖面：逐个入口核对「默认纪律」真源被引用 ──
    # 2026-11-26 主人令：所有对话框默认 GBT万能插主执行器 + 原生视觉。
    # 入口清单按「谁能发起一次对话」列全；漏一个就是漏一个窗口。
    _entries = {
        "Codex 面板/线程（developer_instructions）":
            (ROOT / "gbt_allinone" / "codex_bridge.py"),
        "对话控制台自带模型道（_openai_chat）":
            (ROOT / "tools" / "console-server.py"),
        "对话控制台本机权重道（energy_core）":
            (ROOT / "tools" / "console-server.py"),
        "面板降级脑（ChatClient 配置）":
            (ROOT / "holo_pet" / "panel_server.py"),
    }
    for _name, _path in _entries.items():
        check("对话入口带默认纪律：%s" % _name,
              _path.is_file() and "GBT_DIALOG_DEFAULTS" in _path.read_text(encoding="utf-8"))
    # 面板降级脑那条：必须真的把纪律写进传给 ChatClient 的配置，而不是只在别处 import。
    _ps_src = (ROOT / "holo_pet" / "panel_server.py").read_text(encoding="utf-8")
    check("面板降级脑走 _config_with_dialog_defaults",
          "_config_with_dialog_defaults" in _ps_src
          and "ChatClient(self._config_with_dialog_defaults())" in _ps_src)
    # 本机权重道：system 里必须同时带 persona 与纪律（不能只有 persona）。
    check("本机权重道 system 带纪律",
          'GBT_PERSONA + "\\n\\n" + GBT_DIALOG_DEFAULTS' in _cs_src
          or 'GBT_PERSONA + "\\n\\n" + GBT_DIALOG_DEFAULTS' in _cs_src)

    # ── 三处纪律文本不漂移：运行时真源 / 人类入口 AGENTS.md / 技能规程 SKILL.md ──
    # 三份各写一份就会各说各话；这里钉住**关键锚点**，任一处漏写就红。
    _anchors = {
        "D1 GBT万能插主执行器": ("GBT万能插", "GBT万能插"),
        "D2 原生视觉默认": ("gbt_native_vision", "gbt_native_vision"),
        "D3 触手查全链路": ("impact_check", "impact_check"),
        "D4 镜像多维空间": ("mirror_space", "mirror_space"),
    }
    _agents_src = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    _skill_src = (ROOT / "skills" / "gbt-universal-plug" / "SKILL.md").read_text(encoding="utf-8")
    for _label, (_a, _b) in _anchors.items():
        check("纪律锚点在运行时真源：%s" % _label, _a in _dialog_defaults)
        check("纪律锚点在 AGENTS.md：%s" % _label, _a in _agents_src)
        check("纪律锚点在 SKILL.md：%s" % _label, _b in _skill_src)
    check("SKILL.md 指向单一真源 dialog_defaults",
          "dialog_defaults" in _skill_src)
    check("AGENTS.md 指向单一真源 dialog_defaults",
          "dialog_defaults" in _agents_src)
    # ── 看图片/视频两条正门：三份都要写（用户给图片/视频时不许答「我看不到」）──
    _media_anchors = ("understand_image", "understand_video")
    check("真源含两条视觉正门", all(a in _dialog_defaults for a in _media_anchors))
    check("AGENTS.md 含两条视觉正门", all(a in _agents_src for a in _media_anchors))
    check("SKILL.md 含两条视觉正门", all(a in _skill_src for a in _media_anchors))
    _vc_src = (ROOT / "gbt_allinone" / "tentacle" / "brain" / "visual_cortex.py").read_text(encoding="utf-8")
    check("视觉皮层真实现 understand_image/video",
          "def understand_image(" in _vc_src and "def understand_video(" in _vc_src)
    # ── 媒体保真链：原版进原版出，三处文档 + 两处接入点都要在 ──
    _mf_src = (ROOT / "gbt_allinone" / "media_fidelity.py").read_text(encoding="utf-8")
    check("媒体保真模块有三环",
          all(x in _mf_src for x in ("def capture(", "def payload(", "def regenerate(")))
    check("媒体保真链在真源", "media_fidelity" in _dialog_defaults and "sha256_original" in _dialog_defaults)
    check("媒体保真链在 AGENTS.md", "media_fidelity" in _agents_src)
    check("媒体保真链在 SKILL.md", "media_fidelity" in _skill_src)
    # 两处接入：喂模型走保真链、重生成回流走保真链
    _vcap_src = (ROOT / "gbt_allinone" / "vision_cap.py").read_text(encoding="utf-8")
    check("cloud_recognize 接保真链", "media_fidelity" in _vcap_src and "lossless" in _vcap_src)
    check("_openai_chat 接重生成回流",
          "regenerated_images" in _cs_src and "media_fidelity" in _cs_src)
    # ── 触手军作战条令 D1-D4：三处文档 + 两处接入点（桥脑接口/硬闸、视觉全景定点）──
    _td_src = (ROOT / "gbt_allinone" / "tentacle_doctrine.py").read_text(encoding="utf-8")
    check("触手条令模块有四口径",
          all(x in _td_src for x in ("D1_brain_per_tentacle", "D2_vision_full_screen",
                                     "D3_human_style_input", "D4_focus_is_exception")))
    check("触手条令在真源", "tentacle_doctrine" in _dialog_defaults and "共享脑池" in _dialog_defaults)
    check("触手条令在 AGENTS.md", "tentacle_doctrine" in _agents_src and "亿万根触手" in _agents_src)
    check("触手条令在 SKILL.md", "tentacle_doctrine" in _skill_src)
    _br_src = (ROOT / "gbt_allinone" / "tentacle" / "bridge.py").read_text(encoding="utf-8")
    check("桥接 D1 脑接口 + D3 硬闸",
          "tentacle_doctrine" in _br_src and "brain_decision" in _br_src
          and "legacy_input_denied" in _td_src)
    _vl_src2 = (ROOT / "gbt_allinone" / "vision_loop.py").read_text(encoding="utf-8")
    check("视觉 D2 全景 + D4 定点",
          "def look(focus" in _vl_src2 and "vision_mode" in _vl_src2)
    # ── 放射式触手拓扑：中心=万能插，域臂外环，能力节点沿臂（思维导图式手臂）──
    _rd_src = (ROOT / "gbt_allinone" / "radial_dispatch.py").read_text(encoding="utf-8")
    check("放射分派模块有拓扑/伸臂/末端执行",
          all(x in _rd_src for x in ("def topology(", "def reach(", "def dispatch(")))
    check("放射拓扑在真源", "radial" in _dialog_defaults and "域臂" in _dialog_defaults)
    check("放射拓扑在 AGENTS.md", "radial_dispatch" in _agents_src and "放射" in _agents_src)
    check("放射拓扑在 SKILL.md", "radial_dispatch" in _skill_src and "域臂" in _skill_src)
    check("万能插 capability 默认沿臂",
          "radial_path" in (ROOT / "gbt_allinone" / "universal_plug.py").read_text(encoding="utf-8"))
    # ── 本地主权 + 云端反向算力：本地听我们的 / 插不上就改改不了重接 / 云端反向借算力 ──
    _ls_src = (ROOT / "gbt_allinone" / "local_sovereignty.py").read_text(encoding="utf-8")
    check("本地主权模块四档+反向算力",
          all(x in _ls_src for x in ("plug", "adapt", "rebuild", "reverse_cloud")))
    check("本地主权在真源", "local_sovereignty" in _dialog_defaults and "听我们的" in _dialog_defaults)
    check("本地主权在 AGENTS.md", "local_sovereignty" in _agents_src and "反向" in _agents_src)
    check("本地主权在 SKILL.md", "local_sovereignty" in _skill_src)
    check("决策不绕门", "唯一门" in _ls_src and "不绕门" in _ls_src)
    # ── 固化与进化守则：跑通即固化/可进化即加强/绝不丢失 + V8 部署法 + 先看再动 ──
    _cg_src = (ROOT / "gbt_allinone" / "consolidation_guard.py").read_text(encoding="utf-8")
    check("固化守卫三环齐全",
          all(x in _cg_src for x in ("def consolidate(", "def evolve(", "def check_loss(")))
    check("固化守则在真源", "consolidation_guard" in _dialog_defaults and "跑通即固化" in _dialog_defaults)
    check("V8部署法+先看再动在真源",
          "action_gate" in _dialog_defaults and "mirror_space" in _dialog_defaults and "严禁无脑" in _dialog_defaults)
    check("固化守卫在 AGENTS.md", "consolidation_guard" in _agents_src and "先看再动" in _agents_src)
    check("固化守卫在 SKILL.md", "consolidation_guard" in _skill_src)
    check("部署状态诚实(UNREHEARSED)", "UNREHEARSED" in _cg_src)
    # ── 全套视觉能力：开源视觉引擎 + AntiCAP 验证码专用（零 torch）──
    _ac_src = (ROOT / "gbt_allinone" / "tools" / "anticap_cap.py").read_text(encoding="utf-8")
    check("AntiCAP 能力封装在盘",
          all(x in _ac_src for x in ("LiteManager", "solve_math", "零 torch")))
    check("AntiCAP 注册+分派",
          "anticap_captcha" in (ROOT / "gbt_allinone" / "caps_registry.py").read_text(encoding="utf-8")
          and "anticap_captcha" in (ROOT / "gbt_allinone" / "api.py").read_text(encoding="utf-8"))
    check("全套视觉在 AGENTS.md",
          "anticap_captcha" in _agents_src and "开源视觉引擎" in _agents_src)
    check("全套视觉在 SKILL.md", "anticap_captcha" in _skill_src)
    # ── 验收钢印：每次验收盖 GBT 钢印、可追根源 ──
    _vs_src = (ROOT / "gbt_allinone" / "verification_seal.py").read_text(encoding="utf-8")
    check("验收钢印模块三环齐",
          all(x in _vs_src for x in ("def seal(", "def verify_seal(", "def trace(")))
    check("验收钢印注册+分派",
          "verification_seal" in (ROOT / "gbt_allinone" / "caps_registry.py").read_text(encoding="utf-8")
          and "verification_seal" in (ROOT / "gbt_allinone" / "api.py").read_text(encoding="utf-8"))
    check("验收钢印在真源+AGENTS", "verification_seal" in _dialog_defaults and "验收钢印" in _agents_src)
    check("验收钢印在 SKILL.md", "verification_seal" in _skill_src)
    # ── 扫描默认=穿透式交叉扫描 + 五类安全全覆盖 ──
    _os_src = (ROOT / "gbt_allinone" / "tools" / "omni_security_scan.py").read_text(encoding="utf-8")
    check("五类安全扫描齐",
          all(x in _os_src for x in ("病因", "故障", "漏洞", "病毒", "木马")))
    check("扫描位注册+分派",
          "omni_security_scan" in (ROOT / "gbt_allinone" / "caps_registry.py").read_text(encoding="utf-8")
          and "omni_security_scan" in (ROOT / "gbt_allinone" / "api.py").read_text(encoding="utf-8"))
    check("扫描默认在真源+AGENTS",
          "penetrating_cross_scan" in _dialog_defaults and "扫描默认" in _agents_src)
    check("扫描默认在 SKILL.md", "穿透式交叉扫描" in _skill_src)
    # ── 脑眼手嘴同拍：禁截图传统动作 + 台湾腔女声 ──
    _vl_src = (ROOT / "gbt_allinone" / "vision_loop.py").read_text(encoding="utf-8")
    check("嘴接进同拍闭环",
          "def _say(" in _vl_src and "speak: bool" in _vl_src and "say_on" in _vl_src)
    check("眼走持续帧流非截图",
          "eye-stream" in _vl_src
          and "latest" in (ROOT / "tools" / "codex-scripts" / "eye-stream.py").read_text(encoding="utf-8").lower())
    _vc_src = (ROOT / "gbt_allinone" / "voice_cap.py").read_text(encoding="utf-8")
    check("嘴默认台湾腔女声", "zh-TW-HsiaoChenNeural" in _vc_src)
    check("脑眼手嘴在真源+AGENTS",
          "脑眼手嘴" in _dialog_defaults and "台湾腔" in _agents_src)
    check("脑眼手嘴在 SKILL.md", "脑眼手嘴" in _skill_src)
    # ── 嘴分场景 + 情绪 + APP 内播放 ──
    _vpol = (ROOT / "gbt_allinone" / "voice_policy.py").read_text(encoding="utf-8")
    check("嘴五场景齐",
          all(x in _vpol for x in ('"dialogue"', '"report"', '"task"', '"fault"', '"fun"')))
    _vemo = (ROOT / "gbt_allinone" / "voice_emotion.py").read_text(encoding="utf-8")
    check("七情六欲齐",
          all(x in _vemo for x in ("happy", "angry", "sad", "fear", "love", "disgust", "desire")))
    check("播放不弹外部播放器",
          "_play_inside" in _vc_src and "ffplay" in _vc_src and "external_window" in _vc_src)
    check("嘴策略注册+分派",
          "voice_policy" in (ROOT / "gbt_allinone" / "caps_registry.py").read_text(encoding="utf-8")
          and "voice_policy" in (ROOT / "gbt_allinone" / "api.py").read_text(encoding="utf-8")
          and "voice_emotion" in (ROOT / "gbt_allinone" / "caps_registry.py").read_text(encoding="utf-8"))
    check("嘴策略在真源+AGENTS", "voice_policy" in _dialog_defaults and "七情" in _agents_src)

    # ── 编码行为纪律：懂的那层是原有 coding_discipline（不许被削弱），拦的那层是 coding_judges ──
    # 为什么不注册能力位：纯提示词包成能力位取到 ≠ 遵守，且会污染 sensory_neighborhood 的现算能力数。
    _cd_src = (ROOT / "gbt_allinone" / "coding_discipline.py").read_text(encoding="utf-8")
    _cj_src = (ROOT / "gbt_allinone" / "coding_judges.py").read_text(encoding="utf-8")
    _ag_src = (ROOT / "gbt_allinone" / "tools" / "action_gate.py").read_text(encoding="utf-8")
    check("原版 coding_discipline 完好(8阶段+宪章+自动注入)",
          all(x in _cd_src for x in ("def detect(", "def apply_llm(", "def charter_drift(",
                                     '"orient"', '"implement"', "第二十六章")))
    check("判据层只做两条且不重复定义原则文本",
          all(x in _cj_src for x in ("K3_surgical_changes", "K4_goal_driven_execution", "def gate_surgical(",
                                     "def gate_goal("))
          and "DISCIPLINE = {" not in _cj_src and "INVARIANTS = (" not in _cj_src)
    check("K3/K4 真焊进 action_gate 不是纸面",
          all(x in _ag_src for x in ("coding_judges", "gate_goal", "gate_surgical",
                                     "verify_steps", "touched_files")))
    check("编码纪律在真源+AGENTS",
          "coding_judges" in _dialog_defaults and "coding_discipline" in _dialog_defaults
          and "Karpathy" in _agents_src and "coding_judges" in _agents_src)
    check("编码纪律在 SKILL.md",
          "coding_judges" in _skill_src and "K3 手术式改动" in _skill_src)
    check("判据文件在盘(含原版反向保护)",
          (ROOT / "gbt_allinone" / "tests" / "test_coding_judges.py").is_file())

    check("gen-potato-logo 存在", (ROOT / "tools" / "gen-potato-logo.py").is_file())
    avatar = ROOT / "icons" / "avatar.png"
    check("头像 avatar.png 存在且 >50KB", avatar.is_file() and avatar.stat().st_size > 50000,
          avatar.stat().st_size if avatar.is_file() else 0)
    for n in ("icon-512.png", "icon-192.png", "apple-touch-icon.png", "favicon-32.png"):
        f = ROOT / "icons" / n
        check(n + " 存在", f.is_file() and f.stat().st_size > 500)
    data = ROOT / "state" / "console-data.js"
    check("console-data.js 存在", data.is_file())
    m = re.search(r'"total":\s*(\d+)', data.read_text(encoding="utf-8")) if data.is_file() else None
    from gbt_allinone.caps_registry import BENIGN_CAPS
    check("数据 total == 注册表", m and int(m.group(1)) == len(BENIGN_CAPS),
          (m.group(1) if m else None, len(BENIGN_CAPS)))

    print("[5] 壳注册表只剩 控制台 + 对话")
    wj = json.loads((w3 / "shell" / "windows.json").read_text(encoding="utf-8"))
    ids = [w.get("id") for w in wj.get("windows") or []]
    check("2 个窗", len(ids) == 2, ids)
    check("含 console", "console" in ids, ids)

    print()
    if FAILED:
        print("FAILED %d: %s" % (len(FAILED), ", ".join(FAILED)))
        return 1
    print("ALL OK —— 旧面板拆净、控制台在位、土豆 Logo 用上、无限上下文口径在")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
