---
name: gbt-digital-human-video
description: 用一张人物图 + 一段文字，端到端生成「会说话的数字人视频」并发布到云端动作库的一套可复现流水线（含台湾腔/普通话女声、头部与口型驱动、身体微动、HD 交付、三条口径验收、云端播放页）。适用于：图生说话视频 / 数字人短视频 / 口型对齐 / 台湾腔配音 / 全身或头肩取景 / 动作库发布。当用户说「做个数字人视频」「让这张图说话」「台湾腔女声」「口型对上」「发到云上给 APP 播」时使用。
---

# 数字人视频流水线（GBT 口径 · 全链可复现 · 每步带读数）

> 本技能是 2026-10-20 一整夜真跑出来的结果，**每一步的命令都在本机真过**。
> 它回答一个问题：**「给一张图和一句话，怎么自己生成一条达标的数字人视频并发布到云」**。
> 姊妹技能：`digihuman-pipeline`（那条是「图→3D→绑骨→动画」的资产线，不是这条视频线）。

## 何时用

- 「让这张图说话」「做个数字人短视频」「换台湾腔女声」「口型对上」「发到云上给 APP 播」
- 需要**可复现**（不是一次性手搓）：换图/换文案/换声音都能同一套参数重跑

## 输入 / 输出

| 输入 | 说明 |
|---|---|
| 人物图 | 正脸清晰、干净背景最佳；736 宽的立姿图实测可用（`outputs/ref/character-ref.png`） |
| 文案 | 中文 4 句左右 ≈ 13-15 秒；短句更好配口型 |
| 声音风格 | 台湾腔（`zh-TW-HsiaoChenNeural`）/ 普通话（`zh-CN-*`） |

| 输出 | 落点 |
|---|---|
| 原始渲染 | `outputs/dh-talk/<名>.mp4`（SadTalker 的 mp4v，**别直接发**） |
| 交付件 | `outputs/dh-talk/<名>.mp4`（x264 crf16 + 中文字幕） |
| 三条口径回执 | `state/digital_human/qc-<名>.json` |
| 云端 | R2 桶 `gbt-motion` · 公网 `https://pub-3b817fc945aa4e1c8d7cce0ea93fa725.r2.dev` |

---

## 一条命令（2026-10-20 固化 · 首选，别手敲六段）

```powershell
py -3.14 tools\digihuman\finish-clip.py --render `
  --image outputs/ref/character-ref.png `
  --text "雨还没停耶，我一定要走到那栋楼啦。你连伞都没带，走到一半一定会后悔喔。" `
  --source outputs/ref/character-ref.png `
  --id fullbody-tw-v6 --title "全身・台灣腔" --framing full-body --voice-label "台灣腔（曉臻）"
```

它把 配音 → 自动字幕 → 渲染 → 微动 → 交付 → 三口径 → **只过线才上云** → 记账 焊成一次调用：

| 开关 | 作用 |
|---|---|
| `--text` / `--text-file` | 自动配音（`--voice tw` = 台湾腔曉臻 / `cn` = 普通話曉曉 / 也可直接给 edge-tts voice id） |
| （不给 `--srt`） | 自动切句：**逗号句数由标点定、切点由最长停顿定**（实测与手工切的 srt 逐帧一致） |
| `--render --image` | 自己起渲染；不给就进入"等外部渲染件"模式（`--wait`） |
| `--size 512` | 换 512 权重（脸生成分辨率更高，代价是慢 2-3 倍） |
| `--no-sway` / `--no-publish` | 关微动 / 关上云 |
| `--allow-fail-publish` | 不过线也发布（**默认不许**；失败件默认 `HOLD` 不发） |
| `--dry-run` | 只打印 PLAN（含三条达标线现值），不执行 |

- 产物分名：`<id>-raw.mp4`（渲染原件）/ `<id>-sway.mp4`（无字幕母版）/ `<id>.mp4`（交付件）——
  **别再撞名**：曾因 `--raw` 与 `--out` 同名，交付件把渲染原件覆盖掉，重做字幕要再等两小时。
- 每次运行落一行 `state/dh-loop.jsonl`（每步秒数 + 三条读数 + 判决 + sha16），这是"全程记录"的机器面。

## 六段流水线（拆开跑时照抄；调参/排错用）

### ① 配音 + 字幕（30 秒）

```powershell
py -3.14 -c "
import asyncio, edge_tts
TXT='雨还没停耶，我一定要走到那栋楼啦。你连伞都没带，走到一半一定会后悔喔。'
asyncio.run(edge_tts.Communicate(TXT,'zh-TW-HsiaoChenNeural',rate='+15%').save('tw.mp3'))"
ffmpeg -y -v error -i tw.mp3 -ac 1 -ar 16000 tw.wav
```

- **台湾腔要改词**（耶/啦/喔/啊、一定、才…），不只是换发音人；
- 字幕别手写时间轴：用 `silencedetect=noise=-30dB:d=0.25` 找**最长的 3 处停顿**当句子边界（实测比按字数分摊准）；
- `edge-tts` 装在 `.venv-sadtalker`（`uv pip install --python .venv-sadtalker\Scripts\python.exe edge-tts`）。

### ② 头部驱动（SadTalker · 本机 CPU）

```powershell
.venv-sadtalker\Scripts\python.exe tools\digihuman\talk-photo.py `
  --image outputs/ref/character-ref.png `
  --audio outputs/voice-studio/short-video/tw-chen15.wav `
  --out outputs/dh-talk/<名>-raw.mp4 `
  --enhancer gfpgan --no-still
```

| 参数 | 为什么 |
|---|---|
| `--no-still` | **不加这条脑袋被钉死**（头动只有 0.05）——"动作不自然"最常见的真因 |
| `--enhancer gfpgan` | 脸只能生成 256px，不修一定糊；GFPGAN 把脸修回照片级并 2x |
| `--size 512` | 可选：**需要 512 权重**（`SadTalker_V0.0.2_512.safetensors`，691MB）→ 脸的真分辨率翻倍，CPU 慢 2.5-3 倍 |
| `--expression 1.1` | 表情更活，>1.2 会夸张 |

**成本（实测）**：256 档 ≈ 16.6 s/帧（全身 1472×2496）；13.7 秒 ≈ 2 小时。512 档 ≈ 2.5-3 倍。

### ③ 身体动作（两档，按需选）

**③-A 逐行 S 形重心转移（推荐 · `body-motion.py`）** —— 下半身几乎不动、腰往上逐渐跟、肩到头摆最多，
再叠上身反向倾斜；逐行连续、无分块接缝。可带 `--audio` 让重音处摆幅略大。

```powershell
.venv-sadtalker\Scripts\python.exe tools/digihuman/body-motion.py `
  --in <名>-raw.mp4 --out <名>-moved.mp4 --bend 0.006 --lean 0.003 --breath 0.003 --hz 0.12 --crf 10 `
  --audio outputs/voice-studio/short-video/tw-chen15.wav
```
实测（1 秒全身试片）逐帧差：原始 0.1311 → 旧仿射 0.3813 → **本件 0.4026**。

**③-B 整帧仿射（`body-sway.py`，老一档）** —— 呼吸缩放 + 平移 + 极小旋转，像"被推一下"。

> 两档都**不是骨骼动画**：不做单肢绕关节旋转。要那个，必须换带姿态驱动的视频模型。

```powershell
.venv-sadtalker\Scripts\python.exe tools\digihuman\body-sway.py `
  --in <名>-raw.mp4 --out <名>-sway.mp4 `
  --breathe 0.004 --shift 0.003 --rot 0.15 --crf 10
```

- 呼吸 0.4%/0.22Hz + 重心横摆 0.3%/0.09Hz + 0.15° 旋转，**支点在脚底中线**（脚不动、头动最多）；
- 实测把逐帧差从 0.05 抬到 **0.229**（4.6 倍），闪烁率反而降到 0.0081；
- **它不是骨骼动画** —— 交付话术里必须写明，胳膊腿各自动要换带姿态驱动的模型。

### ④ 交付装配（一次编码 + 字幕 · 2 分钟）

```powershell
py -3.14 tools/digihuman/deliver.py --raw <名>-sway.mp4 `
  --srt outputs/voice-studio/short-video/dialogue-tw.srt `
  --out outputs/dh-talk/<名>.mp4 --qc state/digital_human/qc-<名>.json
```

- **只编这一次**（SadTalker 的 mp4v 再压一次 = 掉两次画质）；
- 中文硬字幕用 `Microsoft YaHei`，srt 必须先搬到 ASCII 暂存（ffmpeg 不认中文路径）；
- 量具必须用**装了 cv2 的解释器**（`.venv-sadtalker`），不是跑 deliver 的那个；
- 🔴 **字幕字号按"画面宽"算，不许写死**：`FontSize` 的单位是 libass 的 288 高参考空间，
  实高 = `FontSize/288 × 画面高`。写死 22 在 896 高上是 68px（正好），在 2496 高的全身竖屏上是 **190px（巨型）**。
  `deliver.py` 已改成 `fsize = 宽 × 0.0462 × 288/高`（回执里有 `sub_style.cap_px_est`）；
  **但 `MarginV` 不要跟着字号缩**（缩了会贴画面底边，手机上手势条会压住），固定 18 = 画面高 6.25%。

### ⑤ 三条口径验收（必须跑）

```powershell
.venv-sadtalker\Scripts\python.exe tools\digihuman\qc-video.py `
  --video outputs/dh-talk/<名>.mp4 --audio <同名音频> `
  --source outputs/ref/character-ref.png --track --max-width 736 --ref-width 736 `
  --out state/digital_human/qc-<名>.json
```

| 维度 | 读数 | 达标线 |
|---|---|---|
| 画质清晰 | 人脸框 Laplacian 比（两边**同宽**归一化） | ≥ 0.90 |
| 动作自然 | 脸框外逐帧差均值 + 尖峰率 | ≥ 0.15 且尖峰 ≤ 0.08 |
| 语音嘴对齐 | 逐帧 MAR 对音频包络互相关 + **负控** | r ≥ 0.55 · \|lag\| ≤ 2 帧 · 负控 ≤ 0.15 |

### ⑥ 发布到云动作库（APP 直接拉）

```powershell
py -3.14 tools/digihuman/motion-publish.py add outputs/dh-talk/<名>.mp4 `
  --id <名> --title "全身・台灣腔" --framing full-body --voice "台灣腔（曉臻）" `
  --qc state/digital_human/qc-<名>.json
```

- 成片进 `gbt-motion/motions/clips/`，**上传后必须用公网 URL 下载回来比 sha256**；
- 同时重建 `manifest.json` + 自包含播放页 `index.html`（也在桶里，**零部署**）；
- 播放页：`https://pub-3b817fc945aa4e1c8d7cce0ea93fa725.r2.dev/index.html`

---

## 五个真坑（每条都真拦过一次）

| # | 症状 | 真因 | 修法 |
|---|---|---|---|
| 1 | 头部几乎不动、像照片贴了张会动的嘴 | 命令里默认带 `--still` | 加 `--no-still` |
| 2 | 画质 ratio 只有 0.54 | 脸只能生成 256px | `--enhancer gfpgan`；要更多细节上 512 权重 |
| 3 | 跨分辨率读 ratio 看着"变糊" | Laplacian 随尺度变（∝1/尺度²） | 两边缩到同宽再量（`--ref-width`） |
| 4 | 每个操作都吃一张票 | `pod_link` 的 `gpus`/`create` 各吃一张 `data_export`（`run`/`stop` 不吃） | 先囤票、先看库存再建卡 |
| 5 | 卡 nvidia-smi 看得到、torch 却 CUDA=False | 容器 env `NVIDIA_VISIBLE_DEVICES=void` ⇒ `cuInit` 999 | 建卡时显式带 `NVIDIA_VISIBLE_DEVICES=all` / `NVIDIA_DRIVER_CAPABILITIES=all` |

另外两条量具坑：`qc-video` 的 `_stage` 同文件会 `SameFileError`（已修：同路径直返）；`torchrun` 的真 traceback 会被 elastic 横幅淹掉（日志落文件再取）。

另外两条**认文件**的坑（都能让你交个糊片或白等一小时）：

- **`_full.mp4` 不是成品，`_enhanced.mp4` 才是**。SadTalker 顺序是 `paste_pic → _full.mp4`（源图**原位**尺寸）
  → `enhancer → _enhanced.mp4`（`GFPGANer(upscale=2)` ⇒ **源图 2 倍**）。「高清」就是这一步 2 倍还原给的，
  不是编码参数给的。源图 `character-ref.png` 是 736×1248 ⇒ 这条链天花板 = **1472×2496**；要更高清只能换更大的源图。
- **`enhancer_list` 是 `return list(gen)`** ⇒ 增强阶段**整段帧先收齐才写文件**，中途目录里看不到 `_enhanced.mp4`，
  只有半分辨率的 `_full.mp4`。看着像"进程卡住/没落盘"，其实是在跑。判据看**尺寸**：`_full` == 源尺寸、
  `_enhanced` == 源尺寸×2；见到 `_full` 就交付 = 交一个糊一半的片子。

---

## 云端 GPU 支线（整肢动作那条，唯一正路）

```powershell
py -3.14 tools/digihuman/gpu-avatar.py status      # 只读看卡（只认 gbt-dh-4090*）
py -3.14 tools/digihuman/gpu-avatar.py ensure --yes
py -3.14 tools/digihuman/gpu-avatar.py run         # 卡上跑 OmniAvatar 1.3B（音频驱动全身）
py -3.14 tools/digihuman/gpu-avatar.py fetch
py -3.14 tools/digihuman/gpu-avatar.py publish
py -3.14 tools/digihuman/gpu-avatar.py down --yes  # 停卡止损
```

- 卡上脚本 `tools/digihuman/pod-omniavatar.py`：**只装纯 Python 侧依赖**（transformers 4.52.3 / peft 0.15.1 / numpy 1.26.4 / scipy 1.14.0），**镜像里的 torch 一律不碰**（碰了会 `torchvision::nms` 或 `ncclCommResume` 崩）；
- 权重走 `huggingface_hub.snapshot_download`（不依赖 CLI），并**按实测字节数**校验（OmniAvatar-1.3B 只有 0.35G，阈值别写 0.5）；
- 建卡前先用 `pod_link.gpus` 看库存 —— 但注意这个 op 现在打的是**已下线的 REST 路径**（400），基本只烧票。

---

## 自检清单（每次交付前照这条顺序念一遍）

1. 音频是不是**改过词**的台湾腔（不是只换发音人）？
2. 渲染命令里有没有 `--no-still`？有没有 `--enhancer`？
3. 交付是**一次编码**吗（raw → deliver，不要中间再压一次）？
4. `qc-*.json` 三条都过了吗？没过就照读数改，不许目测"差不多"。
5. 上传后用**公网 URL 回读比 sha256** 了吗？
6. 播放页打开能播吗？manifest 里这条的 `qc` 字段是不是真读数？

## 账（谁在写）

- 生成/发布：`state/motion-library.jsonl`（只追加）· `state/digital_human/jobs.jsonl`
- 口径回执：`state/digital_human/qc-*.json`
- 编排账：`state/orchestrator-ledger.jsonl`（`py -3.14 tools/codex-scripts/orch-note.py add --job-id ... --verdict ...`）

> 开发者：自由的风 · 守护者：公主土豆 · 本署名不可删除、不可篡改归属

## 全程记录（要改这一行，先读它）

- **人读版（每一个细节 + 每一条失败原话 + 成本账）**：`holo_pet_w3/voice-theater/DH-全程记录-2026-10-20.md`
- **机器版（只追加）**：`state/orchestrator-ledger.jsonl`（`py -3.14 tools/codex-scripts/orch-note.py check` 验形状）
- **口径回执**：`state/digital_human/qc-*.json` ｜ **动作目录**：`state/motion-library.jsonl`
- 收尾一件流：`tools/digihuman/finish-clip.py`（等片→微动→交付→三条验收→上云，无人值守）

> 规矩：**每加一条参数/每踩一个坑，当天写进上面的记录**。没写进账的"经验"等于没有。

---

## 新增件（2026-10-20 第二批 · 全部已机检）

### A. 图生视频（云端）
- `tools/digihuman/i2v-ark.py` — `probe`（分开报：端点/账号验证/模型）· `run`（建端点 `gbt-i2v` → 出片 → 落 `outputs/i2v/` → 核对真有 mp4 → 记账 `state/i2v-ark.jsonl`）
- 模型必须带版本：`dreamina-seedance-2-5-260628`
- **当前唯一卡点**：`account_not_verified`（主人需在 console.byteplus.com/user/basics/ 完成开通+支付验证）

### B. 离线耳朵（语音→动作）
- `tools/digihuman/ear-listen.ps1` — 本机 zh-CN 识别器（零密钥零联网）；**只挂命令词文法**（挂听写会互相打架，实测崩）
- `tools/digihuman/ear-server.py` — 只监听回环的桥：`/health`、`/listen?seconds=6`、`/listen?wav=<文件>`（**没麦克风也能验**）
- 读数：走过来→come(0.604) · 停下→stop(0.938) · 负对照正确拒绝

### C. 浮层（她一个人）
- `holo_pet/companion.js`（holo_pet 3D 版）：透明 WebGL + `avatar-hd.glb`(65 骨/含手指)；
  **不播 GLB 自带的 `idle`/`walk`**（那两段数据是废的，见坑 3），待机/走路全程序化；自巡游、可拖、点她应声
- 手指级手势库：`open/fist/point/peace/thumbsup/cup`；实测握拳 **30 根指骨**同时收（每节 0.55/0.45/0.35）、点指食指归零
- `api`：`where/go/stop/wave/say/lastSaid/do/hear/hand/handState/handApplied/boneCount/boneRot/boneEuler/view/handCenter/pose/poseNow/poseState/yoga/yogaPlay/yogaTeach/yogaPlaying/yogaStop/yogaStopAll/yogaState/aim/setBone/worldPos/bindPose/stopMixer/yaw/face`
- 动作（语音 → 身体，`do(action)`）：`come/stop/wave/sit/stand/dance/spin/jump/nod/shake` +
  手形 `open/fist/point/peace/thumbsup/cup` + 手臂手势 `heart/clap/hug`（手到胸前，见坑 5）
- 教学（目标口径「先完整示范 → 再分解讲步骤 → 可循环 → 可切换」）：`yogaTeach(i)` = 0s 说"先看一遍完整的「X」"并给完整式样 → 2.6s 起每 2.6s 念一步 → "跟着我，再来一遍" → 第二遍 → "做完啦"，播放态归 false；中途 `yogaTeach(下一式)` 旧计划整段作废。
- Cordis 版（DSH 界面）：`gbtdh-1/pkg-1` 已定义，**等主人点批准**才跑

### 五条必须记住的坑
1. **`AnimationClip` ≠ `AnimationAction`**：`findByName()` 拿到 clip，必须先 `mixer.clipAction(clip)` 再 `.play()`。
2. **three.js 会 sanitize 节点名**（`mixamorig:` 的 `:` 被去掉）⇒ 查骨必须用**归一化键**，并且 **设了 0 根骨头就要返回 false**（否则是假绿）。
3. 🔴 **这具 `avatar-hd.glb` 自带的 `idle`/`walk` 两段 clip 是废数据**（2026-10-20 用隔离台三图定死）：
   同一具模、同一版 three.js，`play=none` 是干净 T-pose，`play=idle` 腿翻到头顶、手臂横飞，
   `play=walk` 同上还把 Hips 整体位移飘出画面。**判据必须看画面，不能只看"clips 存在、骨头能写"**。
   隔离台：`holo_pet/_glb-lab.html?play=none|idle|walk`（换模型先跑它）。
4. 🔴 **摆体位的"衰减落点"必须是绑定姿势，不是 0**：这具骨架的锁骨在绑定姿势里本来就带角度，
   衰减到 0 会把肩关节挪位 ⇒ 同一组手臂角度"刚设完"和"跑一秒后"量出两个手位置（实测差 19 cm，症状是"一只手甩在体侧"）。
   做法：`resetToBind()` 里快照每根骨的 `bindRot`，`stepPose()` 对没目标的骨朝 `bindRot` 收敛。
  另外：这具模**正面朝镜头 = yaw −90°**（0 是侧面、π 是背面），靠"加 180° 换朝向"会一半时间给用户看后背。
5. **"瞄准"只保证方向，不保证落点**：手掌在骨**末端**，目标比前臂短时会甩过头（比心实测双手间距 15 cm 收不下去）。
   试过 3 次"量误差反向挪目标"，只从 0.151 收到 0.148 —— 真正卡的是**肘位得离胸 0.39 m 才够得着**（前臂长度决定）。
   所以：要手到某点，先摆肘、再瞄手；摆肘错了，瞄多少次都白费。`heart` 现在只能做到"双手捧胸"，不是心形。

### D. 判死的路（别再走）
`tools/digihuman/photo-motion.py`（分段蒙版 + 绕肩旋转做"以图生动作"）——
读数能动（帧差 1.098），但**肉眼是废的**：手臂旋转糊出黑块。证据 `state/evidence/photo-motion-fail-t1.5.png`。
要正，必须逐像素位移场（TPS）+ 遮挡处理，且仍无中生有不出原信息。**细节级/照片级只能走 GPU 或云端 i2v 钥匙。**

### 已知边界：含命令词的整句会被误收（2026-10-20 实测）
- 不含命令词的日常句：MinConf=0 下也**全部不命中** —— 拦它们的是**文法**，不是门槛。
- 含命令词的整句（"他走过来的时候我在看电视" → come 0.856 · "站起来有点头晕" → stand 0.985）**会被当命令执行**；
  时长与置信度都分不开（口令与短句都 ~1.87 s，句子置信度甚至更高）。
- **防线是交互层**：点 🎤 才开听 6 秒，不是常开麦。语料见 `state/ear-e2e/adversarial-negatives.json`。
