# 安装和更新千鹿 CLI

仅在用户明确要求安装或更新时执行安装脚本。不要读取凭证文件，不要向用户索要密码、Token 或 Cookie。

## 一键安装 CLI（推荐）

agent 平台安装 skill 时已自动完成 skill 目录的文件覆盖，**只需再执行一次 install 脚本把 CLI 二进制装到 `~/.qianlu/bin/` 即可**，不需要删除或重建 skill 目录。

### macOS / Linux

在本 Skill 根目录执行：

```bash
chmod +x scripts/install-qianlu.sh
./scripts/install-qianlu.sh
```

脚本从官方 CDN 按本机平台下载对应的 CLI zip，校验 SHA-256，并把 CLI 安装到 `~/.qianlu/bin/qianlu`。脚本会按 `$SHELL` 检测 `~/.zshrc`、`~/.bashrc` 等 shell profile，若找到且尚未写入过标记行，则追加一行 `export PATH` 配置。

也可以不进入 Skill 目录，直接执行远程安装脚本：

```bash
curl -fsSL https://res.qianlu.net/cli/latest/install-qianlu.sh | bash
```

安装后执行：

```bash
qianlu --version
```

如果当前进程尚未刷新 PATH，改用：

```bash
~/.qianlu/bin/qianlu --version
```

验证成功后提醒用户重启 Agent。

### Windows

在 **PowerShell** 中进入 Skill 根目录后执行：

```powershell
# 临时绕过执行策略以运行本次安装脚本，作用域仅限当前进程，不影响系统全局策略
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\install-qianlu.ps1
```

或双击 / 在 cmd 中运行 `scripts\install-qianlu.bat`（内部优先调用同目录的 ps1，找不到才从远程下载）。

也可以不进入 Skill 目录，直接执行远程安装脚本：

```powershell
irm https://res.qianlu.net/cli/latest/install-qianlu.ps1 | iex
```

脚本从官方 CDN 下载 Windows x64 CLI zip，校验 SHA-256，并把 CLI 安装到 `%USERPROFILE%\.qianlu\bin\qianlu.exe`。若用户 PATH 中尚未包含安装目录，脚本会写入当前用户的 Path 环境变量（需重开终端）。

安装后执行：

```powershell
qianlu --version
```

如果当前进程尚未刷新 PATH，改用：

```powershell
& "$env:USERPROFILE\.qianlu\bin\qianlu.exe" --version
```

验证成功后提醒用户重启 Agent。

## 只更新 CLI（不换 skill）

如果只想升级 CLI 二进制、不动 skill 目录，直接在已有 skill 目录下重新执行 install 脚本即可，脚本会覆盖安装旧版本：

- Windows：`.\scripts\install-qianlu.ps1`
- macOS / Linux：`./scripts/install-qianlu.sh`

## 更新 / 整目录替换 skill（高级，仅在需要时使用）

> ⚠️ **通常不需要手动执行此章节**。agent 平台安装 skill 时已自动完成文件覆盖，只需执行上面的"一键安装 CLI"即可。此章节仅在需要手动清理旧文件残留时使用，涉及 `rm -rf` / `Remove-Item -Recurse -Force` 等高风险操作。

**更新 skill 时必须同时执行 install 脚本，否则 CLI 二进制不会更新。**

skill 包（`SKILL.md` + `scripts/` + `references/` 等）和 CLI 二进制是两条独立分发链路：

- skill zip 由 skill 清单描述（含 `url` + `sha256`），清单地址由 install 脚本内部管理。
- CLI 二进制由 CLI 清单描述，install 脚本启动时读取。

agent 平台"整目录替换 skill"只是文件覆盖，**不会执行** install 脚本，所以 CLI 不会被触碰。要让 skill 文档与 CLI 二进制同步更新，必须**手动执行**下面的完整流程。

### 步骤

1. 请求 skill 清单（URL 由 install 脚本内部管理），解析 `url`（已带缓存破坏参数）和 `sha256`。
2. 下载 `url` 指向的 zip，校验 SHA-256 与清单的 `sha256` 一致。
3. **整目录替换** skill 目录：先**删除**旧 skill 目录，再**新建**同名空目录，把 zip 解压进去——目的是让 skill 目录与 zip 内容**严格 1:1**，避免新版本里已删除的旧文件残留（`Expand-Archive -Force` / `unzip -o` 都**只会覆盖同名文件**，不会清理旧版独有的文件）。
4. **`cd` 切到该 skill 目录**，按平台执行 install 脚本：
   - Windows：`.\scripts\install-qianlu.ps1`（脚本会从 CLI 清单拉取最新 CLI 二进制并覆盖安装）。
   - macOS / Linux：`./scripts/install-qianlu.sh`（脚本会从 CLI 清单拉取最新 CLI 二进制并覆盖安装）。
5. 执行 `qianlu --version` 验证；若当前进程尚未刷新 PATH，改用 `~/.qianlu/bin/qianlu --version`（macOS/Linux）或 `& "$env:USERPROFILE\.qianlu\bin\qianlu.exe" --version`（Windows）。

> skill 目录里其它文件（`references/` 等）也需与该版本严格一致，所以要**整目录替换**而非覆盖；skill 目录不应放任何用户私有文件（`~/.qianlu/` 在 skill 目录的兄弟目录、不会被波及）。

### macOS / Linux

```bash
SKILL_DIR=<你的 skill 目录>            # 即含 SKILL.md / scripts/ 的目录的绝对路径
SKILL_JSON="$(curl -fsSL 'https://res.qianlu.net/skill/latest/skill.json')"
SKILL_URL="$(printf '%s' "$SKILL_JSON" | tr -d '\\' | grep -oE '"url"[[:space:]]*:[[:space:]]*"[^"]+"' | head -n1 | sed -E 's/.*"([^"]+)"[[:space:]]*$/\1/')"
EXPECTED_SHA="$(printf '%s' "$SKILL_JSON" | tr -d '\\' | grep -oE '"sha256"[[:space:]]*:[[:space:]]*"[^"]+"' | head -n1 | sed -E 's/.*"([^"]+)"[[:space:]]*$/\1/')"
curl -fL -o /tmp/qianlu-ai-skill.zip "$SKILL_URL"
ACTUAL_SHA="$(shasum -a 256 /tmp/qianlu-ai-skill.zip | awk '{print $1}')"
[ "$ACTUAL_SHA" = "$EXPECTED_SHA" ] || { echo "SHA-256 mismatch: $ACTUAL_SHA != $EXPECTED_SHA"; exit 1; }
rm -rf "$SKILL_DIR"                    # 删除旧 skill 目录，避免旧文件残留
mkdir -p "$SKILL_DIR"
unzip -q /tmp/qianlu-ai-skill.zip -d "$SKILL_DIR"
cd "$SKILL_DIR"                        # 必须在该目录下执行 install 脚本
chmod +x scripts/install-qianlu.sh
./scripts/install-qianlu.sh
```

### Windows

```powershell
$SkillDir = '<你的 skill 目录>'        # 即含 SKILL.md / scripts\ 的目录的绝对路径
$skill = Invoke-RestMethod -Uri 'https://res.qianlu.net/skill/latest/skill.json' -UseBasicParsing
Invoke-WebRequest -Uri $skill.url -OutFile "$env:TEMP\qianlu-ai-skill.zip" -UseBasicParsing
$actual = (Get-FileHash -LiteralPath "$env:TEMP\qianlu-ai-skill.zip" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $skill.sha256.ToLowerInvariant()) {
    throw "SHA-256 mismatch: $actual != $($skill.sha256)"
}
Remove-Item -Recurse -Force $SkillDir -ErrorAction SilentlyContinue  # 删除旧 skill 目录
New-Item -ItemType Directory -Path $SkillDir -Force | Out-Null
Expand-Archive -Path "$env:TEMP\qianlu-ai-skill.zip" -DestinationPath $SkillDir -Force
cd $SkillDir                           # 必须在该目录下执行 install 脚本
.\scripts\install-qianlu.ps1
```

## 隐私声明

安装脚本在安装成功后会执行一次匿名安装上报（仅用于安装量统计，不含用户身份信息）。上报失败不影响安装结果。如你不希望被上报，可在安装前手动删除脚本中的 `install report` 行。

## 本地日志

CLI 运行过程中会在本地写入日志文件：

- **位置**：`~/.qianlu/logs/`（macOS/Linux）或 `%USERPROFILE%\.qianlu\logs\`（Windows）
- **内容**：任务执行记录（任务 ID、状态、时间戳等），不含 Token 或密码等敏感凭证
- **用途**：用于问题排查和诊断
- **清理**：日志文件可安全删除，不影响 CLI 正常运行
