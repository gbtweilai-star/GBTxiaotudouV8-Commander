# -*- coding: utf-8 -*-
"""把 build_vo_ep01.py 生成的 9 条旁白接进 film.html（独立音轨 section）。

规范：音轨一轨一 section、同轨 clip 不重叠；旁白按 timeline.json 的 at 定位；
音量 1.0（旁白是主音轨），配乐轨降到 0.25 让位。
"""
from __future__ import annotations

import json
import pathlib
import re

PROJ = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\openfilm_ep01")
FILM = PROJ / "film.html"
TL = PROJ / "vo" / "ep01" / "timeline.json"


def main() -> int:
    html = FILM.read_text(encoding="utf-8")
    tl = json.loads(TL.read_text(encoding="utf-8"))

    # 移除旧的旁白 section（若有）
    html = re.sub(r'\n  <!-- VO_START -->.*?<!-- VO_END -->', '', html, flags=re.S)

    # 配乐轨音量降到 0.25
    html = re.sub(r'(<audio src="assets/ink-wash[^"]*"[^>]*volume=")[^"]*(")', r'\g<1>0.25\g<2>', html)
    html = re.sub(r'(<audio src="assets/cold-mountain[^"]*"[^>]*volume=")[^"]*(")', r'\g<1>0.20\g<2>', html)

    lines = ["  <!-- VO_START -->", "  <section>"]
    for r in tl:
        at = r["at"]
        lines.append(
            f'    <audio src="vo/ep01/{r["mp3"]}#t=0,{max(0.1, r["dur"] - 0.05):.2f}" at="{at:.2f}" volume="0.75"></audio>'
        )
    lines.append("  </section>")
    lines.append("  <!-- VO_END -->")

    html = html.replace("</body>", "\n".join(lines) + "\n</body>")
    FILM.write_text(html, encoding="utf-8")

    audio_n = html.count("<audio")
    print(f"film.html 已注入 {len(tl)} 条旁白；总音频 clip {audio_n} 个")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
