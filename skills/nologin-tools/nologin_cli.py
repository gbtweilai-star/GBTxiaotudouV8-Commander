#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nologin_cli.py - NoLogin.tools 本地原生自动化与免登录工具平替引擎
支持全量离线缓存、高速搜索、SaaS平替推荐、安全评测查看与端到端工作流自动化。
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
import argparse
import webbrowser
from pathlib import Path

# 确保在 Windows 控制台支持 UTF-8 打印
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TOOLS_CACHE_FILE = DATA_DIR / "tools_cache.json"
WORKFLOWS_CACHE_FILE = DATA_DIR / "workflows_cache.json"
ALTERNATIVES_MAP_FILE = DATA_DIR / "alternatives_map.json"

API_BASE_URL = "https://nologin.tools/api/v1"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 NoLoginCLI/1.0"

# 常见封闭商业SaaS/付费墙软件内置基础映射补充库
BUILTIN_ALTERNATIVES = {
    "photoshop": ["photopea-com", "photocraft-sailtoworld-com-psd-inspector", "squoosh-app"],
    "canva": ["photopea-com", "excalidraw-com", "carbon-now-sh"],
    "figma": ["tldraw-com", "excalidraw-com", "app-diagrams-net"],
    "miro": ["excalidraw-com", "tldraw-com", "app-diagrams-net"],
    "lucidchart": ["app-diagrams-net", "excalidraw-com"],
    "drawio": ["app-diagrams-net"],
    "zoom": ["meet-jit-si"],
    "teams": ["meet-jit-si"],
    "acrobat": ["tools-pdf24-org-en", "bytepriva-com-merge-pdf", "tinywow-com"],
    "adobe acrobat": ["tools-pdf24-org-en", "bytepriva-com-merge-pdf", "tinywow-com"],
    "smallpdf": ["tools-pdf24-org-en", "bytepriva-com-merge-pdf"],
    "ilovepdf": ["tools-pdf24-org-en", "bytepriva-com-merge-pdf"],
    "wetransfer": ["wormhole-app", "pairdrop-net", "tmp-tf"],
    "notion": ["dillinger-io", "write-as", "hemingwayapp-com"],
    "google docs": ["dillinger-io", "hemingwayapp-com", "write-as"],
    "grammarly": ["languagetool-org", "hemingwayapp-com"],
    "audacity": ["audiomass-co", "audiotrimmer-com"],
    "adobe audition": ["audiomass-co", "audiotrimmer-com", "online-tone-generator-com"],
    "tinypng": ["squoosh-app", "artboardlab-com"],
    "jwt debugger": ["jwt-io", "bytepane-com"],
    "postman": ["jsoncrack-com", "transform-tools", "jsonformatter-org"],
    "docusign": ["tools-pdf24-org-en"],
    "bitly": ["til-re", "tmp-tf"],
    "airdrop": ["pairdrop-net", "wormhole-app"]
}


def _http_get(url: str, timeout: int = 15):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sync_data(verbose: bool = True) -> bool:
    """全量同步并更新本地离线数据库"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if verbose:
        print("[*] 正在从 nologin.tools 同步全量已验证工具元数据...", file=sys.stderr)

    all_tools = []
    limit = 100
    offset = 0
    total = None

    while True:
        url = f"{API_BASE_URL}/tools?limit={limit}&offset={offset}&sort=score"
        try:
            res = _http_get(url)
        except Exception as e:
            if verbose:
                print(f"[!] 同步工具列表失败 (offset={offset}): {e}", file=sys.stderr)
            break

        if not res.get("ok"):
            break

        data = res.get("data", {})
        tools = data.get("tools", [])
        total = data.get("total", len(tools))
        all_tools.extend(tools)
        if verbose:
            print(f"    - 已拉取 {len(all_tools)} / {total} 款工具...", file=sys.stderr)

        if len(all_tools) >= total or not tools:
            break
        offset += len(tools)
        time.sleep(0.15)

    if all_tools:
        with open(TOOLS_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({"total": len(all_tools), "synced_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tools": all_tools}, f, ensure_ascii=False, indent=2)
        if verbose:
            print(f"[+] 工具元数据同步完成，共写入 {len(all_tools)} 款工具到 {TOOLS_CACHE_FILE.name}", file=sys.stderr)

    # 同步 workflows
    if verbose:
        print("[*] 正在同步精选免登录工作流配方...", file=sys.stderr)
    try:
        wf_res = _http_get(f"{API_BASE_URL}/workflows")
        if wf_res.get("ok"):
            wfs = wf_res.get("data", {}).get("workflows", [])
            with open(WORKFLOWS_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump({"total": len(wfs), "synced_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "workflows": wfs}, f, ensure_ascii=False, indent=2)
            if verbose:
                print(f"[+] 工作流配方同步完成，共写入 {len(wfs)} 条流水线到 {WORKFLOWS_CACHE_FILE.name}", file=sys.stderr)
    except Exception as e:
        if verbose:
            print(f"[!] 同步工作流失败: {e}", file=sys.stderr)

    # 构建并更新反向平替映射表
    build_alternatives_map(all_tools, verbose=verbose)
    return True


def build_alternatives_map(tools: list = None, verbose: bool = False):
    """构建付费软件 -> 免登录平替工具映射表"""
    if not tools and TOOLS_CACHE_FILE.exists():
        with open(TOOLS_CACHE_FILE, "r", encoding="utf-8") as f:
            tools = json.load(f).get("tools", [])

    alt_map = {}
    # 首先填充内置高频平替映射
    for k, v in BUILTIN_ALTERNATIVES.items():
        alt_map[k.lower()] = list(v)

    # 扫描抓取到的所有工具的 editorial.alternativeTo 字段
    if tools:
        for t in tools:
            slug = t.get("slug")
            editorial = t.get("editorial") or {}
            alts = editorial.get("alternativeTo") or []
            for target in alts:
                target_norm = target.strip().lower()
                if target_norm not in alt_map:
                    alt_map[target_norm] = []
                if slug not in alt_map[target_norm]:
                    alt_map[target_norm].append(slug)

    with open(ALTERNATIVES_MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(alt_map, f, ensure_ascii=False, indent=2)
    if verbose:
        print(f"[+] 平替映射表构建完成，覆盖 {len(alt_map)} 款目标软件", file=sys.stderr)


def get_cached_tools() -> list:
    """获取本地缓存工具列表，不存在则尝试触发同步"""
    if not TOOLS_CACHE_FILE.exists():
        sync_data(verbose=True)
    if TOOLS_CACHE_FILE.exists():
        with open(TOOLS_CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("tools", [])
    return []


def get_cached_workflows() -> list:
    """获取本地缓存工作流列表"""
    if not WORKFLOWS_CACHE_FILE.exists():
        sync_data(verbose=True)
    if WORKFLOWS_CACHE_FILE.exists():
        with open(WORKFLOWS_CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("workflows", [])
    return []


def get_alternatives_map() -> dict:
    if not ALTERNATIVES_MAP_FILE.exists():
        build_alternatives_map()
    if ALTERNATIVES_MAP_FILE.exists():
        with open(ALTERNATIVES_MAP_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return BUILTIN_ALTERNATIVES


def search_tools(query: str = "", category: str = "", client_side: bool = False,
                 offline: bool = False, open_source: bool = False, free: bool = False,
                 limit: int = 10, offset: int = 0) -> dict:
    """多维度快速检索工具"""
    tools = get_cached_tools()
    results = []

    q = (query or "").strip().lower()
    cat = (category or "").strip().lower()

    for t in tools:
        # 分类过滤
        if cat and t.get("category", "").lower() != cat:
            continue

        # 属性过滤
        caps = t.get("capabilities", {})
        if client_side and not caps.get("clientSideOnly"):
            continue
        if offline and not caps.get("worksOffline"):
            continue
        if open_source and not caps.get("openSource"):
            continue
        if free and not caps.get("free"):
            continue

        # 关键词匹配
        if q:
            name = (t.get("name") or "").lower()
            slug = (t.get("slug") or "").lower()
            desc = (t.get("description") or "").lower()
            task = (t.get("coreTask") or "").lower()
            host = (t.get("hostname") or "").lower()
            alts = [a.lower() for a in (t.get("editorial", {}) or {}).get("alternativeTo", [])]
            alt_text = " ".join(alts)

            score = 0
            if q == slug or q == name:
                score += 100
            elif q in name:
                score += 50
            elif q in slug:
                score += 40
            elif q in alt_text:
                score += 35
            elif q in task:
                score += 25
            elif q in desc:
                score += 15
            elif q in host:
                score += 10

            if score == 0:
                continue
            t["_match_score"] = score
        else:
            t["_match_score"] = (t.get("editorial", {}) or {}).get("productScore", {}).get("overall", 50)

        results.append(t)

    # 排序：匹配度/综合评分降序
    results.sort(key=lambda x: (x.get("_match_score", 0), (x.get("editorial", {}) or {}).get("productScore", {}).get("overall", 0)), reverse=True)

    paginated = results[offset: offset + limit]
    return {
        "total": len(results),
        "limit": limit,
        "offset": offset,
        "tools": paginated
    }


def find_alternatives(target: str, limit: int = 5) -> dict:
    """寻找封闭商业SaaS的免登录、纯端侧高分平替"""
    target_clean = (target or "").strip().lower()
    alt_map = get_alternatives_map()
    tools = {t.get("slug"): t for t in get_cached_tools()}

    matched_slugs = set()

    # 1. 精确与包含匹配
    for saas_name, slugs in alt_map.items():
        if target_clean in saas_name or saas_name in target_clean:
            for s in slugs:
                matched_slugs.add(s)

    # 2. 从工具的 editorial.alternativeTo 与描述匹配
    for slug, t in tools.items():
        editorial = t.get("editorial") or {}
        alts = [a.lower() for a in editorial.get("alternativeTo") or []]
        for a in alts:
            if target_clean in a or a in target_clean:
                matched_slugs.add(slug)

    # 如果还没找到，尝试全局搜该关键词
    if not matched_slugs:
        search_res = search_tools(query=target, limit=limit)
        matched_slugs = [t.get("slug") for t in search_res.get("tools", [])]

    # 装配工具对象
    found_tools = []
    for slug in matched_slugs:
        if slug in tools:
            found_tools.append(tools[slug])

    # 按 productScore overall 降序排
    found_tools.sort(key=lambda x: (x.get("editorial", {}) or {}).get("productScore", {}).get("overall", 0), reverse=True)
    return {
        "target": target,
        "count": len(found_tools),
        "alternatives": found_tools[:limit]
    }


def inspect_tool(slug_or_name: str) -> dict:
    """查看工具的完整技术规格、安全评测与实测信息"""
    key = (slug_or_name or "").strip().lower()
    tools = get_cached_tools()

    matched = None
    for t in tools:
        if t.get("slug", "").lower() == key or t.get("name", "").lower() == key:
            matched = t
            break

    if not matched:
        # 模糊查找
        for t in tools:
            if key in t.get("slug", "").lower() or key in t.get("name", "").lower():
                matched = t
                break

    if not matched:
        return {"ok": False, "error": f"Tool '{slug_or_name}' not found."}

    return {"ok": True, "tool": matched}


def list_workflows(category: str = None, slug: str = None) -> dict:
    """列出或筛选免登录端到端组合流水线"""
    wfs = get_cached_workflows()
    cat = (category or "").strip().lower()
    s = (slug or "").strip().lower()

    filtered = []
    for wf in wfs:
        if s and wf.get("slug", "").lower() != s:
            continue
        if cat and wf.get("category", "").lower() != cat:
            continue
        filtered.append(wf)

    return {"total": len(filtered), "workflows": filtered}


def open_tool_target(slug_or_name: str, target_type: str = "url"):
    """在系统浏览器中快速打开工具官网或评测页面"""
    info = inspect_tool(slug_or_name)
    if not info.get("ok"):
        print(f"[!] 找不到工具: {slug_or_name}", file=sys.stderr)
        return False
    t = info.get("tool")
    url = t.get("url") if target_type == "url" else t.get("links", {}).get("canonical", t.get("url"))
    print(f"[*] 正在打开: {t.get('name')} -> {url}")
    webbrowser.open(url)
    return True


def format_tool_summary(t: dict) -> str:
    name = t.get("name", "Unknown")
    slug = t.get("slug", "")
    url = t.get("url", "")
    cat = t.get("category", "")
    score = (t.get("editorial", {}) or {}).get("productScore", {}).get("overall", "N/A")
    caps = t.get("capabilities", {})
    cap_tags = []
    if caps.get("clientSideOnly"): cap_tags.append("🛡️纯端侧内存处理")
    if caps.get("worksOffline"): cap_tags.append("✈️支持离线PWA")
    if caps.get("openSource"): cap_tags.append("💻开源")
    if caps.get("free"): cap_tags.append("🎁完全免费")
    cap_str = " | ".join(cap_tags) if cap_tags else "免登录"

    task = t.get("coreTask") or t.get("description", "")
    alts = (t.get("editorial", {}) or {}).get("alternativeTo") or []
    alt_str = f" [平替: {', '.join(alts)}]" if alts else ""

    lines = [
        f"★ {name} ({slug}) 评分: {score}/100 [{cat}]",
        f"  URL: {url}",
        f"  属性: {cap_str}{alt_str}",
        f"  核心能力: {task}"
    ]
    return "\n".join(lines)


def main():
    base_parser = argparse.ArgumentParser(add_help=False)
    base_parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结果")

    parser = argparse.ArgumentParser(description="NoLoginTools 本地原生自动化与免登录平替引擎", parents=[base_parser])
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # 1. sync
    sub_sync = subparsers.add_parser("sync", parents=[base_parser], help="全量同步 nologin.tools 数据到本地离线缓存")

    # 2. search
    sub_search = subparsers.add_parser("search", parents=[base_parser], help="搜索已验证免登录工具")
    sub_search.add_argument("query", nargs="?", default="", help="搜索关键词（任务、名称、格式等）")
    sub_search.add_argument("-c", "--category", help="分类筛选 (AI, Design, Writing, Development, Productivity, Media, Privacy, Data, Communication, Education, Finance)")
    sub_search.add_argument("--client-side", action="store_true", help="仅筛选纯浏览器端本地处理（零上传）的工具")
    sub_search.add_argument("--offline", action="store_true", help="仅筛选支持离线运行的工具")
    sub_search.add_argument("--open-source", action="store_true", help="仅筛选已验证开源代码仓库的工具")
    sub_search.add_argument("--free", action="store_true", help="仅筛选100%完全免费（无付费墙）的工具")
    sub_search.add_argument("-n", "--limit", type=int, default=10, help="最多返回条数（默认 10）")
    sub_search.add_argument("--offset", type=int, default=0, help="分页偏移量")

    # 3. alt
    sub_alt = subparsers.add_parser("alt", aliases=["alternatives"], parents=[base_parser], help="根据封闭商业SaaS查找免登录纯本地平替")
    sub_alt.add_argument("target", help="商业软件名称 (如 Photoshop, Canva, Miro, Zoom, Acrobat, WeTransfer 等)")
    sub_alt.add_argument("-n", "--limit", type=int, default=5, help="最多返回条数（默认 5）")

    # 4. inspect
    sub_inspect = subparsers.add_parser("inspect", aliases=["info", "get"], parents=[base_parser], help="查看指定工具的安全审计详情与实测规格")
    sub_inspect.add_argument("slug", help="工具 Slug 或名称 (如 photopea-com, excalidraw-com)")

    # 5. workflow
    sub_wf = subparsers.add_parser("workflow", aliases=["workflows"], parents=[base_parser], help="列出或查询端到端多工具组合工作流配方")
    sub_wf.add_argument("slug", nargs="?", default="", help="工作流配方 Slug")
    sub_wf.add_argument("-c", "--category", help="按分类过滤工作流")

    # 6. open
    sub_open = subparsers.add_parser("open", aliases=["launch"], parents=[base_parser], help="在浏览器中直接打开工具")
    sub_open.add_argument("slug", help="工具 Slug 或名称")
    sub_open.add_argument("--audit", action="store_true", help="打开安全评测档案页面而非官网")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "sync":
        ok = sync_data(verbose=not args.json)
        if args.json:
            print(json.dumps({"ok": ok, "status": "synced", "tools_count": len(get_cached_tools())}))
        return

    if args.command == "search":
        res = search_tools(
            query=args.query,
            category=args.category,
            client_side=args.client_side,
            offline=args.offline,
            open_source=args.open_source,
            free=args.free,
            limit=args.limit,
            offset=args.offset
        )
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"=== 找到 {res['total']} 款匹配工具 (当前展示 {len(res['tools'])} 条) ===")
            for idx, t in enumerate(res["tools"], 1):
                print(f"\n[{idx}] {format_tool_summary(t)}")
        return

    if args.command in ("alt", "alternatives"):
        res = find_alternatives(args.target, limit=args.limit)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"=== 为 '{args.target}' 匹配到 {res['count']} 款免登录/纯端侧平替工具 ===")
            for idx, t in enumerate(res["alternatives"], 1):
                print(f"\n[{idx}] {format_tool_summary(t)}")
                editorial = t.get("editorial") or {}
                if editorial.get("pros"):
                    print(f"    - 核心亮点: {'; '.join(editorial.get('pros')[:2])}")
                if editorial.get("privacyVerdict"):
                    print(f"    - 隐私结论: {editorial.get('privacyVerdict')}")
        return

    if args.command in ("inspect", "info", "get"):
        res = inspect_tool(args.slug)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            if not res.get("ok"):
                print(f"[!] {res.get('error')}")
                return
            t = res["tool"]
            print(f"==================================================")
            print(f"工具名称: {t.get('name')} ({t.get('slug')})")
            print(f"官方网址: {t.get('url')}")
            print(f"分类领域: {t.get('category')} | 评分: {(t.get('editorial',{}) or {}).get('productScore',{}).get('overall','N/A')}/100")
            print(f"核心任务: {t.get('coreTask')}")
            print(f"运行特征:")
            caps = t.get("capabilities", {})
            print(f"  - 纯客户端本地处理: {'是 (零数据外传)' if caps.get('clientSideOnly') else '否'}")
            print(f"  - 支持离线PWA: {'是' if caps.get('worksOffline') else '否'}")
            print(f"  - 开源代码仓库: {'是 (' + (t.get('repository',{}) or {}).get('url','') + ')' if caps.get('openSource') else '否'}")
            print(f"  - 费用模式: {'完全免费' if caps.get('free') else '免费可用/含广告或高级选项'}")

            ed = t.get("editorial") or {}
            if ed.get("bestFor"):
                print(f"最适合场景: {ed.get('bestFor')}")
            if ed.get("alternativeTo"):
                print(f"可替代软件: {', '.join(ed.get('alternativeTo'))}")
            if ed.get("pros"):
                print(f"优势:")
                for p in ed.get("pros"): print(f"  + {p}")
            if ed.get("cons"):
                print(f"注意事项/局限:")
                for c in ed.get("cons"): print(f"  - {c}")
            if ed.get("privacyVerdict"):
                print(f"隐私安全核验结论: {ed.get('privacyVerdict')}")
            if ed.get("benchmarkNotes"):
                print(f"实测表现: {ed.get('benchmarkNotes')}")
            print(f"==================================================")
        return

    if args.command in ("workflow", "workflows"):
        res = list_workflows(category=args.category, slug=args.slug)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            wfs = res["workflows"]
            print(f"=== 精选免登录端到端组合流水线 (共 {len(wfs)} 条) ===")
            for idx, wf in enumerate(wfs, 1):
                print(f"\n[{idx}] {wf.get('title')} ({wf.get('slug')})")
                print(f"    分类: {wf.get('category')} | 耗时估算: {wf.get('timeEstimate')} | 难度: {wf.get('difficulty')}")
                print(f"    隐私承诺: {wf.get('privacyGuarantee')}")
                print(f"    流程概述: {wf.get('headline')}")
                steps = wf.get("steps") or []
                print(f"    自动化步骤 ({len(steps)} 步):")
                for s in steps:
                    print(f"      {s.get('stepNumber')}. [{s.get('toolSlug')}] {s.get('actionTitle')}")
                    print(f"         输入: {s.get('inputFormat')} -> 输出: {s.get('outputFormat')}")
                    print(f"         操作: {s.get('actionDescription')}")
                    if s.get("proTip"):
                        print(f"         💡 专家提示: {s.get('proTip')}")
        return

    if args.command in ("open", "launch"):
        target_type = "audit" if args.audit else "url"
        open_tool_target(args.slug, target_type=target_type)
        return


if __name__ == "__main__":
    main()
