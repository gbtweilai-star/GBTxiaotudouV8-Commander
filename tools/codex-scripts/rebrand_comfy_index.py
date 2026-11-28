# -*- coding: utf-8 -*-
"""把 ComfyUI 静态入口（index.html）改成 GBT天真：
  ① <title>  ② splash 里的 aria-label 与巨型 SVG logo  ③ favicon
splash 在 Vue 起来之前就渲染，brand.js 管不到 ⇒ 只能改这个入口文件。
改前自动备份 .bak-gbt；原文件可随时还原。
"""
import pathlib
import re
import shutil
import time

P = pathlib.Path(
    r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\python\Lib\site-packages"
    r"\comfyui_frontend_package\static\index.html"
)
AVATAR = "/extensions/GBT_tianzhen/gbt_avatar.png"
BRAND = "GBT天真"

NEW_SPLASH_INNER = (
    f'<img src="{AVATAR}" alt="{BRAND}" '
    'style="width:min(180px,42vw);height:auto;border-radius:18px;'
    'box-shadow:0 8px 32px rgba(0,0,0,.45);transform:translateZ(0)"/>'
    f'<div style="margin-top:18px;font-size:20px;letter-spacing:.35em;font-weight:600;'
    f'color:#e8eef7;font-family:system-ui,-apple-system,\'Segoe UI\',sans-serif">{BRAND}</div>'
)


def main() -> int:
    if not P.is_file():
        print(f"[ERR] 找不到 {P}")
        return 2
    s = P.read_text(encoding="utf-8", errors="replace")
    orig = s

    bak = P.with_name(P.name + f".bak-gbt-{time.strftime('%Y%m%d_%H%M%S')}")
    shutil.copyfile(P, bak)
    print(f"[备份] {bak}")

    changed = []

    # ① title
    s2 = re.sub(r"<title>[^<]*</title>", f"<title>{BRAND}</title>", s, count=1)
    if s2 != s:
        changed.append("title")
        s = s2

    # ② favicon
    s2 = s.replace(
        '<link rel="icon" type="image/x-icon" href="./assets/favicon.ico"/>',
        f'<link rel="icon" type="image/png" href="{AVATAR}"/>',
    )
    if s2 != s:
        changed.append("favicon")
        s = s2

    # ③ aria-label
    s2 = s.replace('aria-label="Loading ComfyUI"', f'aria-label="正在载入 {BRAND}"')
    if s2 != s:
        changed.append("aria-label")
        s = s2

    # ④ splash 里那个画着 Comfy 的巨型 SVG → 土豆头像 + 名字
    m = re.search(r'<svg viewBox="0 0 879 284".*?</svg>', s, re.S)
    if m:
        s = s[: m.start()] + NEW_SPLASH_INNER + s[m.end():]
        changed.append(f"splash-svg(替换 {m.end() - m.start()} 字节)")

    if s == orig:
        print("[跳过] 没有可改的地方（可能已经改过）")
        return 0

    P.write_text(s, encoding="utf-8")
    print(f"[完成] 改动: {', '.join(changed)}")
    print(f"[大小] {len(orig)} → {len(s)} 字节")

    # 读回断言
    back = P.read_text(encoding="utf-8", errors="replace")
    print("[断言] title==BRAND:", f"<title>{BRAND}</title>" in back)
    print("[断言] 无 Loading ComfyUI:", 'aria-label="Loading ComfyUI"' not in back)
    print("[断言] splash 用头像:", AVATAR in back)
    print("[断言] 残留 879 284 svg:", 'viewBox="0 0 879 284"' in back)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
