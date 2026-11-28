// gbt-master 宿主半边 host.js —— 会话上下文注入（三块）+ 版本纪律。
// 规矩（写在 host.js 里的仓规）：每次改宿主半边必须动下面的 version 号 ——
// 进程只在启动时装载本文件，版本号是「进程跑的是哪一版」的唯一现读信号。
'use strict';

const fs = require('fs');
const path = require('path');

const HOST_VERSION = '1.9.0';
const PLUGIN_VERSION = HOST_VERSION; // version: '1.9.0' —— F18 之后版本号必须高过 1.8.1

// 台账单一真源：state/排查台账.json（相对仓库根；可用 GBT_LEDGER_PATH 覆盖）
const LEDGER_REL = process.env.GBT_LEDGER_PATH || 'state/排查台账.json';

// ── 进程内上下文登记簿（自报给 /gbt-master payload 的那份）────────────────
// 「问进程」的路：宿主必须自报它注册了哪几块 —— 注册成功记 ok、抛错记 err，
// 两边成对，注册点与记录点一一对应。
const contextRegistry = [];   // { name, order, ok, err }
function noteContext(name, order, err) {
  contextRegistry.push(err
    ? { name: name, order: order, ok: false, err: String(err && err.message || err) }
    : { name: name, order: order, ok: true, err: null });
}

// ── 台账渲染器：只渲染、不编造；缺字段写「（未写）」──────────────────────
function renderLedger(led) {
  const lines = [];
  const na = '（未写）';
  const fmtTime = (t) => {
    const s = String(t || '').trim();
    return s || na;
  };
  const fmtList = (items, fields) => {
    if (!Array.isArray(items) || items.length === 0) return ['  · （空）'];
    return items.map((it) => {
      const parts = fields.map((f) => {
        const v = it && it[f];
        const s = (v === undefined || v === null || String(v).trim() === '') ? na : String(v);
        return f + '=' + s;
      });
      return '  · [' + ((it && it.id) || na) + '] ' + parts.join(' · ');
    });
  };

  lines.push('## 排查台账（重启之后自动读取 · 唯一进度真源）');
  lines.push('- updated_at: ' + fmtTime(led.updated_at));
  lines.push('- rounds_done: ' + ((led.rounds_done === undefined) ? na : String(led.rounds_done)));
  lines.push('- in_progress: ' + ((led.in_progress && String(led.in_progress).trim()) || na));
  lines.push('- not_done:');
  lines.push.apply(lines, fmtList(led.not_done, ['what', 'why']));
  lines.push('- open_faults:');
  lines.push.apply(lines, fmtList(led.open_faults, ['title', 'severity']));
  lines.push('- owner_decisions:');
  lines.push.apply(lines, fmtList(led.owner_decisions, ['what']));
  lines.push('- today_done:');
  lines.push.apply(lines, fmtList(led.today_done, ['what']));
  lines.push('- log（排查记录，按时间正序）:');
  lines.push.apply(lines, fmtList(led.log, ['at', 'what']));

  // 根因模式表：大模型必读名单 —— 渲染器必须真读它
  // （P8 型「修复件没接上驱动」的假必读：表躺在文件里、模型永远看不到 = 等于没写）
  const pm = led['根因模式表'];
  lines.push('- 根因模式表（故障每次都是这么出的，固化登记在必读名单里）:');
  if (pm && typeof pm === 'object' && !Array.isArray(pm)) {
    const keys = Object.keys(pm).filter((k) => !String(k).startsWith('_'));
    if (keys.length === 0) {
      lines.push('  · （空）');
    } else {
      keys.sort().forEach((k) => {
        const v = String(pm[k] || '').trim() || na;
        lines.push('  · ' + k + ' = ' + v);
      });
    }
  } else {
    lines.push('  · （未写）');
  }
  return lines.join('\n');
}

function readLedger() {
  // 与数字人状态同一条口径：读不到就说读不到，不许猜
  try {
    const p = path.resolve(process.cwd(), LEDGER_REL);
    const raw = fs.readFileSync(p, 'utf8');
    const led = JSON.parse(raw);
    return renderLedger(led);
  } catch (err) {
    return '排查台账：台账文件读不到（' + LEDGER_REL + ' · ' + String(err && err.message || err) + '）—— 不许猜。';
  }
}

function renderPanels() {
  return '## GBT 总面板\n（宿主半边 · v' + HOST_VERSION + '）';
}
function renderDigitalHuman() {
  return '## 数字人工作流\n（宿主半边 · v' + HOST_VERSION + '）';
}

// ── 三块会话上下文注册（总面板 / 数字人 / 台账，同一机制同一刷新节奏）────
// 每处注册都包在 try/catch 里：「没进去」与「进去但内容是空的」得分得开；
// 注册成功记 ok、抛错记 err（带 err 的失败记录）——成对出现，注册抛错时名单不漏报。
function registerContexts(ctx) {
  // ① 总面板
  try {
    ctx.effect(() => ctx.systemPrompt.context({
      name: 'gbt-master-panels',
      order: 10,
      render: renderPanels,
    }));
  } catch (err) {
    noteContext('gbt-master-panels', 10, err);
    return;
  }
  noteContext('gbt-master-panels', 10);

  // ② 数字人工作流
  try {
    ctx.effect(() => ctx.systemPrompt.context({
      name: 'gbt-digital-human',
      order: 20,
      render: renderDigitalHuman,
    }));
  } catch (err) {
    noteContext('gbt-digital-human', 20, err);
    return;
  }
  noteContext('gbt-digital-human', 20);

  // ③ 排查台账（主人令：「重启之后自动读取」）
  try {
    ctx.effect(() => ctx.systemPrompt.context({
      name: 'gbt-progress-ledger',
      order: 30,
      render: readLedger,
    }));
  } catch (err) {
    noteContext('gbt-progress-ledger', 30, err);
    return;
  }
  noteContext('gbt-progress-ledger', 30);
}

// ── 插件入口 ────────────────────────────────────────────────────────────
module.exports = function gbtMasterHost(ctx) {
  registerContexts(ctx);
};

// /gbt-master payload 自报面：① 必须仍按进程自报的 version 判；
// ⑨ 必须读活的那份 contexts —— 「盘上对」不等于「进了进程」。
module.exports.payload = function payload() {
  return {
    version: PLUGIN_VERSION,
    contexts: contextRegistry,
  };
};
module.exports.version = PLUGIN_VERSION;
module.exports.renderLedger = renderLedger;
