"""云端导演反向驱动全链验收（主人口径 2026-11-28）。

口径（不是传统方式）：
  · **本地不推理**：GBT天真所有能力默认由**云端大模型当导演**产出提示词/参数，
    再**反向调用云端算力**去执行；本地只做契约、闸与落盘。
  · 判据：每一条能力都必须给出「导演产出 → 云端算力产物 → 本地过闸」三段证据。
  · 不许把"本地纯逻辑跑通"当成能力可用（那是传统方式，主人明确否掉）。

用法：python tools/cloud_direct_verify.py [能力名 ...]   不带参数 = 全量
"""
import json
import pathlib
import sys
import tempfile
import time

sys.path.insert(0, r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
from gbt_allinone import api  # noqa: E402
from gbt_allinone.llm import cloud_llm as CL  # noqa: E402
from gbt_allinone.tools import comfy_native as C  # noqa: E402

OUT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\cloud_direct")
OUT.mkdir(parents=True, exist_ok=True)


def body(resp):
    g = resp.get("gbt_result") or {}
    mid = g.get("result") or {}
    inner = mid.get("result")
    if isinstance(inner, dict):
        return inner, mid.get("gate")
    return mid, None


def run_node(node, inputs):
    return body(api.run_task("comfy_native", {"op": "node", "node": node, "inputs": inputs}))


def director(brief: str) -> dict:
    """云端大模型当导演：按需求产出结构化执行计划（只花 token）。

    **主模型同步**（主人令 2026-11-28「跟主模型同步使用」）：
    导演不另挑免费小模型——读 `model_sync` 拿当前主模型（与主人对话里正在用的同一个），
    主模型换它就跟着换。真源过期时 model_sync 会自动从 cloud_llm 实时取。
    """
    from gbt_allinone import model_sync as MS
    syn = MS.run("get")
    main_model = str(syn.get("model") or "").strip()
    provider = str(syn.get("provider") or "").strip()

    prompt = (
        "你是短剧/图像/语音生成的技术导演。按下面需求产出一个**可直接执行**的 JSON，"
        "只回 JSON，不要解释。字段：\n"
        '{"prompts":[{"scene":"场景名","prompt":"英文出图提示词(具体、含构图光线材质)","size":"1024x1024"}],'
        '"tts":{"text":"中文台词","language":"zh-TW"},'
        '"pick":{"question":"用于在候选图里挑选的中文问题"} }\n'
        "需求：" + brief
    )
    # 关键：这个唯一门只认 prompt/q/message（不认 messages），
    # 且 `purpose="json"` 才会跳过 fact_gate/policy_gate 的散文抢答（否则导演会被"直答"顶掉）。
    kw = {"action": "chat", "prompt": prompt, "purpose": "json", "temperature": 0}
    if main_model:
        kw["model"] = main_model
    if provider:
        kw["provider"] = provider
    r = CL.run(**kw)
    txt = ""
    if isinstance(r, dict):
        for k in ("text", "content", "answer", "reply", "output"):
            if isinstance(r.get(k), str) and r[k].strip():
                txt = r[k]
                break
        if not txt:
            ch = r.get("choices")
            if isinstance(ch, list) and ch:
                txt = (ch[0].get("message") or {}).get("content", "")
    if not txt:
        return {"ok": False, "raw": str(r)[:400]}
    import re
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return {"ok": False, "raw": txt[:400]}
    try:
        plan = json.loads(m.group(0))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "raw": "%s | %s" % (e, txt[:300])}
    return {"ok": True, "plan": plan, "model": r.get("model") if isinstance(r, dict) else None}


BRIEF = ("做一组竖屏短剧《九道神龙诀》EP1 的主视觉：男主叶锋（冷峻剑客，黑衣，雨夜山巅，"
         "雷电映剑光）、女主胡千妞（红衣，火光映面，惊惶又倔强）、反派云霄（白袍老者，"
         "云雾环绕，眼神阴鸷）。再加一句男主的台湾腔台词，以及一个用于从三张候选里"
         "挑出“最像雨夜剑客那张”的问题。")

print("=" * 92)
print("① 云端大模型当导演（只花 token）")
print("=" * 92)
t0 = time.time()
d = director(BRIEF)
if not d.get("ok"):
    print("导演失败：", d.get("raw"))
    raise SystemExit(1)
plan = d["plan"]
print("导演模型：%s   耗时 %.1fs" % (d.get("model"), time.time() - t0))
print(json.dumps(plan, ensure_ascii=False, indent=1)[:1200])

prompts = plan.get("prompts") or []
tts = plan.get("tts") or {}
pick = plan.get("pick") or {}
print("\n导演产出：%d 张图 / 台词=%r / 挑选问题=%r"
      % (len(prompts), str(tts.get("text"))[:30], str(pick.get("question"))[:30]))

print()
print("=" * 92)
print("② 反向调用云端算力执行（本地零推理）")
print("=" * 92)
td = pathlib.Path(tempfile.mkdtemp(prefix="gbt_cd_"))
made = []
for i, item in enumerate(prompts[:3]):
    p = str(item.get("prompt") or "").strip()
    if not p:
        continue
    b, gate = run_node("AgnesImageGen", {
        "prompt": p, "output_dir": str(td),
        "size": str(item.get("size") or "1024x1024")})
    ok = bool(b.get("ok")) and pathlib.Path(str(b.get("out") or "")).is_file()
    gp = (gate or {}).get("pass")
    print("图%-2d %-12s ok=%-5s 过闸=%-5s %s"
          % (i + 1, str(item.get("scene"))[:12], b.get("ok"), gp,
             str(b.get("bytes") or b.get("status") or "")[:40]))
    if ok:
        made.append(b.get("out"))

if tts.get("text"):
    b, gate = run_node("BreezeTextToSpeech", {
        "text": str(tts["text"]), "language": str(tts.get("language") or "zh-TW"),
        "output_dir": str(td)})
    print("语音  %-12s ok=%-5s 过闸=%-5s %s"
          % ("台词", b.get("ok"), (gate or {}).get("pass"),
             str(b.get("bytes") or b.get("status") or b.get("detail") or "")[:50]))
    if b.get("ok"):
        made.append(b.get("audio"))

if pick.get("question") and len(made) >= 2:
    imgs = [x for x in made if str(x).lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
    if len(imgs) >= 2:
        b, _ = run_node("TypeSafeJevPickImage",
                        {"images": imgs, "question": str(pick["question"])})
        print("挑选  %-12s ok=%-5s index=%s conf=%s why=%s"
              % ("云端裁判", b.get("ok"), b.get("INT"), b.get("confidence"),
                 str(b.get("why"))[:34]))

print()
print("=" * 92)
print("③ 本地只做契约与闸")
print("=" * 92)
for f in sorted(td.iterdir()):
    print("  %-46s %9d B" % (f.name, f.stat().st_size))
print("产物目录：%s" % td)

# 落一份计划，留证据
(OUT / ("plan_%s.json" % time.strftime("%Y%m%d_%H%M%S"))).write_text(
    json.dumps({"brief": BRIEF, "plan": plan, "made": [str(x) for x in made]},
               ensure_ascii=False, indent=1), encoding="utf-8")
print("\n计划与产物已留证：%s" % OUT)
