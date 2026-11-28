#!/usr/bin/env node
// verify-state-injection.mjs —— 注入面诚实性探针（audit-injection-honesty.py 的取件器）。
//
// 职责：把「会话头里真的会被注入的那几段」原样取出来给审计器逐段机判——
// 不另造 ctx 假件：直接装载 host.js（源稿一份、装机副本一份、负对照一份），
// mock Cordis 的 systemPrompt.context 把 render() 的真返回收进 blocks。
// 输出（stdout，纯 JSON，人读行一律走 stderr）：
//   {"runs":[{"tag":"源稿","blocks":[{"name":"gbt-master-panels","text":"…"},…]},…]}
// 退出码：0 = 三份都取到；1 = 有取不动的（如实诊断）。
import { createRequire } from 'node:module';
import { existsSync, readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { homedir, tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = join(HERE, '..', 'lib', 'host.js');
const INSTALLED = join(homedir(), '.dsh', 'profiles', 'web', 'node_modules',
  'gbt-potato-master-v9', 'lib', 'host.js');

// mock Cordis：收 render() 真返回；effect 透传（host.js 的注册语义就是「直接调」）。
function loadBlocks(hostPath, tag) {
  const blocks = [];
  const ctx = {
    effect(fn) { fn(ctx); },
    systemPrompt: {
      context(def) {
        let text = '';
        try { text = String(def.render() || ''); } catch { text = ''; }
        blocks.push({ name: def.name, order: def.order, text });
      },
    },
  };
  const req = createRequire(hostPath);
  const mod = req(hostPath);
  mod(ctx);
  return { tag, path: hostPath, blocks };
}

function runOne(p, tag) {
  if (!existsSync(p)) {
    process.stderr.write(`🔴 ${tag} 不在盘：${p}\n`);
    return { tag, blocks: [], error: 'missing' };
  }
  try {
    return loadBlocks(p, tag);
  } catch (e) {
    process.stderr.write(`🔴 ${tag} 装载失败：${e && e.message}\n`);
    return { tag, blocks: [], error: String(e && e.message || e) };
  }
}

// 负对照：同一份源稿但把台账路径指到必不存在的文件 ⇒ render 必须如实报「读不到」不许编。
function negativeRun() {
  const t = mkdtempSync(join(tmpdir(), 'gbt-neg-'));
  const src = readFileSync(SRC, 'utf8');
  const neg = src.replace("process.env.GBT_LEDGER_PATH || 'state/排查台账.json'",
    "process.env.GBT_LEDGER_PATH || 'state/必不存在的负对照台账.json'");
  const p = join(t, 'host.js');
  writeFileSync(p, neg);
  return runOne(p, '负对照');
}

const runs = [];
runs.push(runOne(SRC, '源稿'));
runs.push(runOne(INSTALLED, '装机副本'));
runs.push(negativeRun());

const total = runs.reduce((n, r) => n + (r.blocks ? r.blocks.length : 0), 0);
const errs = runs.filter((r) => r.error).length;
process.stdout.write(JSON.stringify({ runs, blocks_total: total }));
process.exit(errs >= 3 ? 1 : 0);
