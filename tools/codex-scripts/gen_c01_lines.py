# -*- coding: utf-8 -*-
"""生成 C01（男主夜风）两句台词的配音，用于对口型样片。"""
import asyncio
import pathlib
import edge_tts

OUT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\openfilm_ep01\vo\ep01")
LINES = [
    ("line_c01_27.mp3", "今日，我终于踏上修真界的大门了。"),
    ("line_c01_28.mp3", "等我学成，看谁还敢小瞧我。"),
]


async def main():
    for fn, text in LINES:
        p = OUT / fn
        if not p.is_file():
            await edge_tts.Communicate(text, "zh-CN-YunjianNeural").save(str(p))
        print(fn, p.stat().st_size, "bytes", text, flush=True)


if __name__ == "__main__":
    asyncio.run(main())
