#!/usr/bin/env node
// verify-installed-copy.mjs —— 装机副本漂移闸（第 53 轮 F18 立规）。
//
// 背景：host.js 只在进程启动时装载 ⇒ 进程跑的是 ~/.dsh/profiles/web/node_modules/
// gbt-potato-master-v9/lib/host.js 那一份（装机副本）。改了源稿（plugins/gbt-master/lib/host.js）
// 而不同步装机副本 = 「盘上对 ≠ 进进程」—— 所有闸全绿、进程里根本没有新块。
//
// 判据（非零退出 = 有漂移）：
//   · 装机副本不在盘          ⇒ 红（并给出 --fix 修法）
//   · 装机副本 ≠ 源稿（逐字节）⇒ 红（列出首个差异字节偏移）
//   · --fix：把源稿逐字节复制过去（复制后自验 sha 一致才算修复成功）
// 退出码：0 = 逐字节一致；1 = 有漂移/缺件；2 = --fix 后仍不一致。
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, copyFileSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = join(HERE, '..', 'lib', 'host.js');
const INSTALLED_DIR = join(homedir(), '.dsh', 'profiles', 'web', 'node_modules',
  'gbt-potato-master-v9', 'lib');
const DST = join(INSTALLED_DIR, 'host.js');
const FIX = process.argv.includes('--fix');

const sha = (p) => createHash('sha256').update(readFileSync(p)).digest('hex');

function firstDiffOffset(a, b) {
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) if (a[i] !== b[i]) return i;
  return a.length === b.length ? -1 : n;
}

if (!existsSync(SRC)) {
  console.error(`🔴 源稿不在盘：${SRC}`);
  process.exit(1);
}
if (!existsSync(DST)) {
  if (FIX) {
    mkdirSync(INSTALLED_DIR, { recursive: true });
    copyFileSync(SRC, DST);
    console.log(`🛠 已从源稿装出装机副本：${DST}`);
  } else {
    console.error(`🔴 装机副本不在盘：${DST} ⇒ 修法：node ${'plugins/gbt-master/tools/verify-installed-copy.mjs'} --fix`);
    process.exit(1);
  }
}

const s1 = sha(SRC); const s2 = sha(DST);
if (s1 === s2) {
  console.log(`✅ 装机副本与源稿逐字节一致（sha256 前 8 位 ${s1.slice(0, 8)}）`);
  process.exit(0);
}

const off = firstDiffOffset(readFileSync(SRC), readFileSync(DST));
console.error(`🔴 装机副本与源稿漂移（首个差异字节偏移 ${off}）`);
if (FIX) {
  copyFileSync(SRC, DST);
  const ok = sha(SRC) === sha(DST);
  console.log(ok ? '🛠 --fix 已同步并自验一致' : '🔴 --fix 复制后仍不一致 ⇒ 有东西在拦写盘');
  process.exit(ok ? 0 : 2);
}
console.error('   修法：node plugins/gbt-master/tools/verify-installed-copy.mjs --fix');
process.exit(1);
