# 贡献指南

感谢你对千鹿 Skills 项目的兴趣！

## 项目性质

本仓库为 **Skill 文档 + 安装脚本** 的开源项目。核心功能（千鹿 CLI）为闭源二进制，**不接受社区代码贡献**。

可接受的贡献：
- 文档错误修正（SKILL.md、references/、README.md）
- 安装脚本 bug 修复（scripts/）
- 新平台适配（如 Linux ARM 等）
- 翻译（英文 README 等）

不接受的贡献：
- 新增 CLI 功能（如需新功能，请访问官网 [qianlu.net](https://qianlu.net) 或扫码加入企微交流群反馈，详见 [README.md](README.md)「加入交流群」）
- 修改安全口径（SKILL.md 中的"❌ 严禁出现"清单）
- 修改登录机制/回调/token 等技术约束

## 开发流程

1. Fork 仓库
2. 创建分支：`git checkout -b fix/xxx` 或 `feat/xxx`
3. 提交修改（见下方提交规范）
4. 提交 PR，描述清楚修改内容和原因

## 提交信息规范

格式：`<type>(<scope>): <subject>`

类型（type）：
- `fix`：bug 修复
- `docs`：文档修改
- `feat`：新功能
- `refactor`：重构
- `chore`：杂项

范围（scope）：`skill` / `scripts` / `references` / `readme` 等

示例：
- `fix(scripts): 修复 macOS ARM 安装失败`
- `docs(references): 修正 account 命令返回字段说明`
- `chore(readme): 添加英文翻译`

**禁止使用"补充"等无意义提交信息**。

## 代码风格

- Shell 脚本：`set -euo pipefail`，2 空格缩进
- PowerShell：`$ErrorActionPreference = "Stop"`，4 空格缩进
- Markdown：中文与英文/数字之间加空格

## 行为准则

参与本项目即同意保持尊重和友善。骚扰、歧视或攻击性行为将被禁止。
