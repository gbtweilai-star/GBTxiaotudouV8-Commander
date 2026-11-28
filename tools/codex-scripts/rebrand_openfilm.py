# -*- coding: utf-8 -*-
"""把 OpenFilm 的两个入口页改成 GBT天真：title + favicon + 运行时品牌注入。
只改 <head> 里的 title/favicon，并在 </body> 前注入一段自执行脚本（替换可见文字与 logo）。
原文件先备份 .bak-gbt。
"""
from __future__ import annotations

import base64
import io
import pathlib
import shutil
import time

SRC = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\openfilm_src")
AVATAR = pathlib.Path(r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\custom_nodes\GBT_tianzhen\web\gbt_avatar.png")

TARGETS = [
    ("shell/dist/index.html", "GBT天真"),
    ("node_modules/openfilm/studio/ui/dist/index.html", "GBT天真 · 影棚"),
]

BRAND_JS = """
<script>
/* GBT天真 品牌注入（2026-11-28）：只改可见文本/标题/logo，不动任何功能代码 */
(function () {
  var BRAND = 'GBT天真';
  var RE = /OpenFilm/g;
  var SKIP = {SCRIPT:1, STYLE:1, TEXTAREA:1, INPUT:1, CODE:1, PRE:1};
  function fixTitle() {
    if (document.title && RE.test(document.title)) document.title = document.title.replace(RE, BRAND);
  }
  function fixText(root) {
    if (!root) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), n, hits = [];
    while ((n = w.nextNode())) {
      var v = n.nodeValue;
      if (v && v.indexOf('OpenFilm') !== -1) {
        var p = n.parentElement;
        if (p && !SKIP[p.tagName] && !p.isContentEditable) hits.push(n);
      }
    }
    for (var i = 0; i < hits.length; i++) hits[i].nodeValue = hits[i].nodeValue.replace(RE, BRAND);
  }
  function boot() {
    fixTitle(); fixText(document.body);
    new MutationObserver(function () { fixTitle(); fixText(document.body); })
      .observe(document.body, {childList: true, subtree: true, characterData: true});
    setInterval(fixTitle, 1500);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, {once: true});
  else boot();
})();
</script>
"""


def favicon_data_uri() -> str:
    from PIL import Image
    with Image.open(AVATAR) as im:
        im = im.convert("RGB")
        im.thumbnail((64, 64))
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/png;base64,{b64}"


def main() -> int:
    if not AVATAR.is_file():
        print(f"[ERR] 头像不在: {AVATAR}")
        return 2
    uri = favicon_data_uri()
    print(f"favicon data-uri 长度 {len(uri)//1024} KB")

    for rel, title in TARGETS:
        p = SRC / rel
        if not p.is_file():
            print(f"[跳过] 不存在 {rel}")
            continue
        s = p.read_text(encoding="utf-8", errors="replace")
        bak = p.with_name(p.name + f".bak-gbt-{time.strftime('%H%M%S')}")
        shutil.copyfile(p, bak)

        import re
        # title
        s2 = re.sub(r"<title>[^<]*</title>", f"<title>{title}</title>", s, count=1)
        # favicon：把内联 svg data-uri 那个 link 整条换掉
        s2 = re.sub(
            r'<link rel="icon"[^>]*>',
            f'<link rel="icon" type="image/png" href="{uri}">',
            s2, count=1,
        )
        # 注入品牌脚本
        if "GBT天真 品牌注入" not in s2:
            s2 = s2.replace("</body>", BRAND_JS + "</body>") if "</body>" in s2 else s2 + BRAND_JS
        p.write_text(s2, encoding="utf-8")
        print(f"[改好] {rel}  {len(s)} -> {len(s2)} 字节")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
