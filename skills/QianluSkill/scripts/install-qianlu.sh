#!/usr/bin/env bash
#
# install-qianlu.sh — macOS/Linux installer for Qianlu CLI
#
# Usage:
#   curl -fsSL https://res.qianlu.net/cli/latest/install-qianlu.sh | bash
#
# Environment overrides:
#   QIANLU_CLI_VERSION       Pin a specific version (e.g. 0.1.0)
#   QIANLU_CLI_INSTALL_DIR   Custom install directory (default: ~/.qianlu/bin)
#   QIANLU_CLI_SKIP_PROFILE  Set to 1 to skip shell profile PATH update
#   QIANLU_CLI_PROFILE       Explicit shell rc file (e.g. ~/.zshrc)
#   QIANLU_CLI_BINARY        Install a local binary directly instead of downloading

set -euo pipefail

QIANLU_REMOTE_BASE='https://res.qianlu.net/cli'
QIANLU_MANIFEST_URL="${QIANLU_REMOTE_BASE}/latest/latest-mac.json"
QIANLU_VERSION_PIN="${QIANLU_CLI_VERSION:-}"
INSTALL_DIR="${QIANLU_CLI_INSTALL_DIR:-$HOME/.qianlu/bin}"

die() { echo "error: $*" >&2; exit 1; }

# ---------------------------------------------------------------------------
# OS / arch detection
# ---------------------------------------------------------------------------
detect_os() {
  case "$(uname -s)" in
    Darwin) echo darwin ;;
    Linux)  echo linux ;;
    *) die "unsupported OS: $(uname -s) (expected Darwin or Linux)" ;;
  esac
}

detect_arch() {
  case "$(uname -m)" in
    x86_64|amd64) echo x64 ;;
    arm64|aarch64) echo arm64 ;;
    *) die "unsupported arch: $(uname -m) (expected x86_64/amd64 or arm64/aarch64)" ;;
  esac
}

platform_key() {
  echo "$(detect_os)-$(detect_arch)"
}

# zip naming convention: qianlu-<os>-<arch>.zip
zip_basename() {
  echo "qianlu-$(detect_os)-$(detect_arch).zip"
}

# ---------------------------------------------------------------------------
# Shell profile detection
# ---------------------------------------------------------------------------
try_profile() {
  [[ -n "${1:-}" && -f "$1" ]] && { echo "$1"; return 0; }
  return 1
}

detect_profile() {
  if [[ "${QIANLU_CLI_PROFILE:-}" == '/dev/null' ]] || [[ "${PROFILE:-}" == '/dev/null' ]]; then
    return 1
  fi
  if [[ -n "${QIANLU_CLI_PROFILE:-}" ]] && try_profile "$QIANLU_CLI_PROFILE"; then return 0; fi
  if [[ -n "${PROFILE:-}" ]] && try_profile "$PROFILE"; then return 0; fi

  local detected p zd
  detected=''
  zd="${ZDOTDIR:-$HOME}"
  if [[ "${SHELL:-}" == *bash* ]]; then
    detected="$(try_profile "$HOME/.bashrc" || true)"
    [[ -z "$detected" ]] && detected="$(try_profile "$HOME/.bash_profile" || true)"
  elif [[ "${SHELL:-}" == *zsh* ]]; then
    detected="$(try_profile "$zd/.zshrc" || true)"
    [[ -z "$detected" ]] && detected="$(try_profile "$zd/.zprofile" || true)"
  fi
  if [[ -z "$detected" ]]; then
    for p in ".profile" ".bashrc" ".bash_profile" ".zprofile" ".zshrc"; do
      detected="$(try_profile "$zd/$p" || true)"
      [[ -n "$detected" ]] && break
    done
  fi
  [[ -n "$detected" ]] && { echo "$detected"; return 0; }
  return 1
}

print_path_hint() {
  local install_abs="$1"
  if [[ ":${PATH}:" != *":${install_abs}:"* ]]; then
    echo "当前 shell 的 PATH 尚未包含: $install_abs" >&2
    echo "执行:  export PATH=\"${install_abs}:\$PATH\"  或重开终端后再试 qianlu" >&2
  fi
}

append_path_to_profile() {
  local install_abs="$1"
  local marker='# qianlu-cli: PATH (install-qianlu.sh)'
  local prof

  if [[ "${QIANLU_CLI_SKIP_PROFILE:-}" == 1 ]]; then
    print_path_hint "$install_abs"
    return 0
  fi
  if [[ "${QIANLU_CLI_PROFILE:-}" == '/dev/null' ]] || [[ "${PROFILE:-}" == '/dev/null' ]]; then
    print_path_hint "$install_abs"
    return 0
  fi

  if ! prof="$(detect_profile)"; then
    echo "=> Profile not found. Append the following to your shell rc file, then restart the terminal:" >&2
    printf '%s\n' "$marker" "export PATH=\"${install_abs}:\$PATH\"" >&2
    return 0
  fi

  if grep -qF "$marker" "$prof" 2>/dev/null; then
    echo "=> qianlu PATH line already present in $prof" >&2
    print_path_hint "$install_abs"
    return 0
  fi

  echo "=> Appending qianlu PATH to $prof" >&2
  {
    printf '\n%s\n' "$marker"
    echo "export PATH=\"${install_abs}:\$PATH\""
  } >>"$prof" || die "cannot append to profile: $prof"
  echo "=> Close and reopen your terminal, or run:  source \"${prof}\"" >&2
  print_path_hint "$install_abs"
}

# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------
fetch_url() {
  local url="$1" out="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --connect-timeout 30 --retry 2 -o "$out" "$url"
  elif command -v wget >/dev/null 2>&1; then
    wget -q -O "$out" "$url"
  else
    die "need curl or wget to download"
  fi
}

# ---------------------------------------------------------------------------
# Manifest resolution
# ---------------------------------------------------------------------------
resolve_manifest() {
  local tmp
  tmp="$(mktemp -t qianlu_manifest.XXXXXX)"
  local manifest_url="${QIANLU_MANIFEST_URL}?t=$(date +%s)"
  echo "正在获取 manifest: $manifest_url" >&2
  fetch_url "$manifest_url" "$tmp" || die "无法获取 manifest: $manifest_url"
  echo "$tmp"
}

# Extract a JSON string field via grep+sed (no jq dependency)
json_string_field() {
  local json_file="$1" field="$2"
  grep -oE "\"${field}\"[[:space:]]*:[[:space:]]*\"[^\"]+\"" "$json_file" \
    | head -n1 \
    | sed -E 's/.*"([^"]+)"[[:space:]]*$/\1/'
}

resolve_remote_zip_url() {
  local manifest_tmp plat manifest_version cli_url
  manifest_tmp="$(resolve_manifest)"
  manifest_version="$(json_string_field "$manifest_tmp" 'version')"
  [[ -n "$manifest_version" ]] || die "manifest 缺少 version 字段"
  echo "最新版本: $manifest_version" >&2

  plat="$(platform_key)"
  # manifest 中 cli 对象的 key 为 "darwin-arm64" / "linux-x64" 等
  # Flatten JSON (remove newlines) so BSD grep can match across lines
  cli_url="$(tr -d '\n' < "$manifest_tmp" \
    | grep -oE "\"${plat}\"[[:space:]]*:[[:space:]]*\{[^}]*\"url\"[[:space:]]*:[[:space:]]*\"[^\"]+\"" \
    | grep -oE '\"url\"[[:space:]]*:[[:space:]]*\"[^\"]+\"' \
    | head -n1 \
    | sed -E 's/.*"([^"]+)"[[:space:]]*$/\1/')"

  if [[ -z "$cli_url" ]]; then
    die "manifest 中未找到平台 ${plat} 的 CLI 下载地址。当前可能仅发布了 Windows 版本。"
  fi
  echo "$cli_url"
}

resolve_remote_zip_sha256() {
  local manifest_tmp plat cli_sha
  manifest_tmp="$(resolve_manifest)"
  plat="$(platform_key)"
  cli_sha="$(tr -d '\n' < "$manifest_tmp" \
    | grep -oE "\"${plat}\"[[:space:]]*:[[:space:]]*\{[^}]*\"sha256\"[[:space:]]*:[[:space:]]*\"[^\"]+\"" \
    | grep -oE '\"sha256\"[[:space:]]*:[[:space:]]*\"[^\"]+\"' \
    | head -n1 \
    | sed -E 's/.*"([^"]+)"[[:space:]]*$/\1/')"

  if [[ -z "$cli_sha" ]]; then
    die "manifest 中未找到平台 ${plat} 的 sha256 字段。"
  fi
  echo "$cli_sha"
}

verify_sha256() {
  local file="$1" expected="$2" actual expected_lower
  if command -v shasum >/dev/null 2>&1; then
    actual="$(shasum -a 256 "$file" | awk '{print $1}')"
  elif command -v sha256sum >/dev/null 2>&1; then
    actual="$(sha256sum "$file" | awk '{print $1}')"
  else
    die "need shasum or sha256sum to verify SHA-256"
  fi
  expected_lower="$(printf '%s' "$expected" | tr '[:upper:]' '[:lower:]')"
  actual="$(printf '%s' "$actual" | tr '[:upper:]' '[:lower:]')"
  if [[ "$actual" != "$expected_lower" ]]; then
    die "SHA-256 mismatch for $file. Expected $expected, got $actual"
  fi
  echo "SHA-256 verified: $actual" >&2
}

# ---------------------------------------------------------------------------
# Install
# ---------------------------------------------------------------------------
need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "missing command: $1"
}

install_copy_binary() {
  local binary_src="$1" dest install_abs
  mkdir -p "$INSTALL_DIR"
  dest="$INSTALL_DIR/qianlu"
  cp -f "$binary_src" "$dest"
  chmod +x "$dest"
  # Remove macOS quarantine attribute so Gatekeeper doesn't kill the binary
  if [[ "$(uname -s)" == "Darwin" ]] && command -v xattr >/dev/null 2>&1; then
    xattr -d com.apple.quarantine "$dest" 2>/dev/null || true
  fi
  # Ad-hoc sign the binary so macOS Gatekeeper doesn't hang on Apple Silicon
  if [[ "$(uname -s)" == "Darwin" ]] && command -v codesign >/dev/null 2>&1; then
    codesign --force -s - "$dest" 2>/dev/null || true
  fi
  install_abs="$(cd "$INSTALL_DIR" && pwd)"
  echo "Installed: $dest"
  append_path_to_profile "$install_abs"
}

install_from_zip_url() {
  local zip_url="$1" expected_sha="$2" extract_dir binary_src
  need_cmd unzip
  local tmp_zip
  tmp_zip="$(mktemp -t qianlu_zip.XXXXXX)"
  echo "正在下载: $zip_url" >&2
  fetch_url "$zip_url" "$tmp_zip" || die "下载失败: $zip_url"
  verify_sha256 "$tmp_zip" "$expected_sha"
  extract_dir="$(mktemp -d -t qianlu_extract.XXXXXX)"
  unzip -q -o "$tmp_zip" -d "$extract_dir"
  binary_src="$(find "$extract_dir" \( -name qianlu -o -name qianlu.exe \) -type f | head -n 1)"
  [[ -n "$binary_src" ]] || die "zip 中未找到 qianlu 二进制文件: $zip_url"
  install_copy_binary "$binary_src"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
main() {
  local zip_url zip_sha

  # 1. Direct binary override
  if [[ -n "${QIANLU_CLI_BINARY:-}" ]]; then
    [[ -f "$QIANLU_CLI_BINARY" ]] || die "QIANLU_CLI_BINARY is not a file: $QIANLU_CLI_BINARY"
    install_copy_binary "$QIANLU_CLI_BINARY"
    return
  fi

  # 2. Download from CDN via manifest
  zip_url="$(resolve_remote_zip_url)"
  zip_sha="$(resolve_remote_zip_sha256)"
  install_from_zip_url "$zip_url" "$zip_sha"

  # 验证安装
  "$INSTALL_DIR/qianlu" --version >/dev/null 2>&1 || die "qianlu --version verification failed"

  # 上报安装成功事件到 SLS（失败不影响安装结果）
  "$INSTALL_DIR/qianlu" install report --from script >/dev/null 2>&1 || true

  echo ""
  echo "Qianlu CLI installation completed."
  echo "Run 'qianlu login' to sign in."

  # 记录安装脚本完成到本地日志（不依赖控制台输出，方便排查）
  local log_dir="$HOME/.qianlu/logs"
  local log_date log_time
  log_date="$(date +%Y-%m-%d)"
  log_time="$(date +%H:%M:%S)"
  mkdir -p "$log_dir" 2>/dev/null || true
  echo "[$log_date $log_time] [INFO] [INSTALL_SCRIPT] completed" >>"$log_dir/tasks-$log_date.log" 2>/dev/null || true
}

main "$@"
