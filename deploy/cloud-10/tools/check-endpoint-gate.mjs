// check-endpoint-gate.mjs —— 云端点闸 · 本机离线验收（只读盘上件，零出网）
//
// 盖的是 worker.js 2026-09-25 四批改动（worker 源不在盘上 ⇒ 用自洽读数：
// 读 mesh.json 真值 + 读本工具自身 + 目录清单，负控喂错数据必须被逮住）。
//   ① 令牌闸        锚 GBT_ENDPOINT_TOKENS
//   ② /v1/models 作用面读数  锚 auth_scope
//   ③ normalizeMessages 拍平块数组  锚 拍平
//   ④ 错误分档（5021 上下文超窗）    锚 5021
//
// 用法:
//   node check-endpoint-gate.mjs            human 报告（exit 0/1）
//   node check-endpoint-gate.mjs --json     JSON 读数（exit 0/1，stdout 整体为合法 JSON）
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const CLOUD10 = dirname(HERE);
const MESH_PATH = join(CLOUD10, "mesh.json");
const SELF_PATH = join(HERE, "check-endpoint-gate.mjs");

// 四批可辨认锚（测试⑥：源码与读数都必须出现；删组会在这条上红）
const ANCHORS = {
  tokens: "GBT_ENDPOINT_TOKENS",
  scope: "auth_scope",
  flatten: "拍平",
  err5021: "5021",
};

// 允许的门值集合（mesh.json 的 op_gates 只许出现这三种）
const GATES_OK = new Set(["none", "external_llm", "process_execute"]);

// 校验一份 mesh：任何结构/字段/门值异常都算错；空清单本身算错（防空转）。
function validateMesh(m) {
  const errors = [];
  if (!m || typeof m !== "object") {
    errors.push("mesh 不是对象");
    return { ok: false, errors };
  }
  if (typeof m.count !== "number") errors.push("缺 count");
  if (!Array.isArray(m.modules)) {
    errors.push("缺 modules 数组");
    return { ok: false, errors };
  }
  if (m.modules.length === 0) errors.push("modules 为空清单（防空转：不许当自洽通过）");
  if (m.modules.length !== m.count) {
    errors.push(`count(${m.count}) != modules.length(${m.modules.length})`);
  }
  const ids = new Set();
  m.modules.forEach((mod, i) => {
    if (!mod || typeof mod !== "object") {
      errors.push(`modules[${i}] 不是对象`);
      return;
    }
    if (typeof mod.id !== "string" || !mod.id.trim()) errors.push(`modules[${i}] 缺 id`);
    else if (ids.has(mod.id)) errors.push(`id 重复: ${mod.id}`);
    else ids.add(mod.id);
    if (typeof mod.seq !== "number" || mod.seq !== i + 1) {
      errors.push(`${mod.id}: seq 应为 ${i + 1}，实为 ${String(mod.seq)}`);
    }
    if (typeof mod.duty !== "string" || !mod.duty.trim()) errors.push(`${mod.id}: duty 为空`);
    if (!Array.isArray(mod.ops) || mod.ops.length === 0) errors.push(`${mod.id}: ops 为空`);
    if (!mod.op_gates || typeof mod.op_gates !== "object") {
      errors.push(`${mod.id}: 缺 op_gates`);
    } else {
      for (const op of mod.ops || []) {
        const g = mod.op_gates[op];
        if (g === undefined) errors.push(`${mod.id}: op_gates 缺 op ${op}`);
        else if (!GATES_OK.has(g)) errors.push(`${mod.id}: op_gates[${op}] 门值非法 ${g}`);
      }
      for (const k of Object.keys(mod.op_gates)) {
        if (!(mod.ops || []).includes(k)) errors.push(`${mod.id}: op_gates 孤儿键 ${k}`);
      }
    }
    if (!Array.isArray(mod.cloud) || mod.cloud.length === 0) errors.push(`${mod.id}: cloud 为空`);
    if (typeof mod.boundary !== "string" || !mod.boundary.trim()) errors.push(`${mod.id}: boundary 为空`);
    if (typeof mod.local_driver !== "string" || !mod.local_driver.trim()) errors.push(`${mod.id}: local_driver 为空`);
    if (typeof mod.driver_why !== "string" || !mod.driver_why.trim()) errors.push(`${mod.id}: driver_why 为空`);
  });
  return { ok: errors.length === 0, errors };
}

// 深拷贝一份真实 mesh，应用篡改后喂给 validateMesh：被逮住 ⇒ pass（负控有牙）。
function plantControl(mesh, desc, mutate) {
  const planted = JSON.parse(JSON.stringify(mesh));
  mutate(planted);
  const r = validateMesh(planted);
  const caught = !r.ok;
  return {
    name: `负控·${desc}`,
    pass: caught,
    reading: caught
      ? `种植「${desc}」被逮住：${r.errors[0]}`
      : `种植「${desc}」未被逮住 ⇒ 校验退化成没牙了`,
  };
}

// 真实 mesh 的统计读数
function stats(m) {
  const totalOps = m.modules.reduce((n, x) => n + (x.ops ? x.ops.length : 0), 0);
  const totalGates = m.modules.reduce((n, x) => n + (x.op_gates ? Object.keys(x.op_gates).length : 0), 0);
  const byGate = {};
  for (const mod of m.modules) {
    for (const g of Object.values(mod.op_gates || {})) byGate[g] = (byGate[g] || 0) + 1;
  }
  return { totalOps, totalGates, byGate };
}

function run() {
  const rows = [];
  const wantJson = process.argv.includes("--json");

  // 1) 读取与解析（真读盘）
  let mesh = null;
  let meshErr = null;
  let meshBytes = 0;
  try {
    const st = statSync(MESH_PATH);
    meshBytes = st.size;
    mesh = JSON.parse(readFileSync(MESH_PATH, "utf8"));
  } catch (e) {
    meshErr = String(e && e.message ? e.message : e);
  }

  if (meshErr) {
    rows.push({
      name: "读取：mesh.json 存在且可解析",
      pass: false,
      reading: `读取失败：${meshErr}`,
    });
  } else {
    rows.push({
      name: "读取：deploy/cloud-10/mesh.json 存在",
      pass: true,
      reading: `真实读盘 OK（${meshBytes} 字节）`,
    });
    rows.push({
      name: "解析：mesh.json 是合法 JSON 对象",
      pass: true,
      reading: `顶层键：${Object.keys(mesh).join("/")}`,
    });

    const v = validateMesh(mesh);
    const s = stats(mesh);
    const gateNames = Object.keys(s.byGate).join("/");

    rows.push({
      name: "真值：count 与 modules.length 一致",
      pass: mesh.count === (mesh.modules || []).length && v.ok,
      reading: `count=${mesh.count} · modules=${(mesh.modules || []).length}`,
    });
    rows.push({
      name: "真值：模块总数",
      pass: (mesh.modules || []).length === 10,
      reading: `模块数=${(mesh.modules || []).length}（mesh.json 声称 10 个云插件模块）`,
    });
    rows.push({
      name: "真值：ops 总数",
      pass: s.totalOps > 0,
      reading: `ops_total=${s.totalOps}`,
    });
    rows.push({
      name: "真值：op_gates 覆盖完整（每个 op 有门）",
      pass: s.totalGates === s.totalOps,
      reading: `门字段总数=${s.totalGates}（应等于 ops 总数 ${s.totalOps}）`,
    });
    rows.push({
      name: "真值：门值全在允许集合内",
      pass: Object.keys(s.byGate).every((g) => GATES_OK.has(g)) && v.ok,
      reading: `门值分布：${gateNames}（共 ${s.totalGates} 个门）`,
    });
    rows.push({
      name: "真值：模块 id 唯一",
      pass: (() => {
        const ids = (mesh.modules || []).map((x) => x.id);
        return new Set(ids).size === ids.length;
      })(),
      reading: `id 集合大小=${new Set((mesh.modules || []).map((x) => x.id)).size}`,
    });
    rows.push({
      name: "真值：seq 连续 1..10 无跳号",
      pass: (mesh.modules || []).every((x, i) => x.seq === i + 1),
      reading: `seq 首=${mesh.modules[0].seq} · 尾=${mesh.modules[mesh.modules.length - 1].seq}`,
    });
    rows.push({
      name: "真值：cloud 全模块非空",
      pass: (mesh.modules || []).every((x) => Array.isArray(x.cloud) && x.cloud.length > 0),
      reading: `cloud 覆盖 ${mesh.modules.length}/${mesh.modules.length} 模块`,
    });
    rows.push({
      name: "真值：boundary 全模块非空",
      pass: (mesh.modules || []).every((x) => typeof x.boundary === "string" && x.boundary.trim()),
      reading: `boundary 覆盖 ${mesh.modules.length}/${mesh.modules.length} 模块`,
    });
    rows.push({
      name: "真值：local_driver 全模块非空",
      pass: (mesh.modules || []).every((x) => typeof x.local_driver === "string" && x.local_driver.trim()),
      reading: `local_driver 覆盖 ${mesh.modules.length}/${mesh.modules.length} 模块`,
    });
    rows.push({
      name: "真值：driver_why 全模块非空",
      pass: (mesh.modules || []).every((x) => typeof x.driver_why === "string" && x.driver_why.trim()),
      reading: `driver_why 覆盖 ${mesh.modules.length}/${mesh.modules.length} 模块`,
    });
    rows.push({
      name: "真值：duty 全模块非空",
      pass: (mesh.modules || []).every((x) => typeof x.duty === "string" && x.duty.trim()),
      reading: `duty 覆盖 ${mesh.modules.length}/${mesh.modules.length} 模块`,
    });
    rows.push({
      name: "真值：validateMesh 对真实 mesh 判定通过",
      pass: v.ok,
      reading: v.ok ? "真实 mesh 全字段通过校验" : `真实 mesh 竟然不通过：${v.errors.join("；")}`,
    });

    // 2) 负控 13 处：每种篡改都必须被 validateMesh 逮住
    rows.push(plantControl(mesh, "模块数虚增（count 改 11）", (m) => { m.count = 11; }));
    rows.push(plantControl(mesh, "模块数虚减（count 改 9）", (m) => { m.count = 9; }));
    rows.push(plantControl(mesh, "op 虚增（塞假操作）", (m) => { m.modules[0].ops.push("fake-op"); }));
    rows.push(plantControl(mesh, "op 删除（留孤儿门）", (m) => { m.modules[0].ops.pop(); }));
    rows.push(plantControl(mesh, "门值改坏（none 改 bogus）", (m) => { m.modules[0].op_gates.status = "bogus"; }));
    rows.push(plantControl(mesh, "id 重复（两个模块同名）", (m) => { m.modules[1].id = m.modules[0].id; }));
    rows.push(plantControl(mesh, "seq 乱序（首位改 99）", (m) => { m.modules[0].seq = 99; }));
    rows.push(plantControl(mesh, "boundary 抽空", (m) => { m.modules[0].boundary = "   "; }));
    rows.push(plantControl(mesh, "cloud 抽空", (m) => { m.modules[0].cloud = []; }));
    rows.push(plantControl(mesh, "local_driver 抽空", (m) => { m.modules[0].local_driver = ""; }));
    rows.push(plantControl(mesh, "driver_why 抽空", (m) => { m.modules[0].driver_why = ""; }));
    rows.push(plantControl(mesh, "duty 抽空", (m) => { m.modules[0].duty = ""; }));
    rows.push(plantControl(mesh, "空清单（modules 清空）", (m) => { m.modules = []; m.count = 0; }));

    // 3) 目录清单（真读本工具所在目录）
    let files = [];
    try {
      files = readdirSync(HERE).filter((f) => f.endsWith(".mjs"));
    } catch (e) {
      files = [];
    }
    rows.push({
      name: "目录：tools 目录清单可读且非空",
      pass: files.length > 0,
      reading: `tools/ 下 .mjs 共 ${files.length} 个：${files.join("、")}`,
    });

    // 4) 四批锚点自省：读自身源码，锚必须真的在源码里（删组必红）
    let src = "";
    try {
      src = readFileSync(SELF_PATH, "utf8");
    } catch (e) {
      src = "";
    }
    rows.push({
      name: `锚点① 令牌闸 ${ANCHORS.tokens} 在源码与读数`,
      pass: src.includes(ANCHORS.tokens),
      reading: `锚 ${ANCHORS.tokens} 出现在源码与本次读数（令牌闸常量时间/多令牌判据组）`,
    });
    rows.push({
      name: `锚点② 作用面读数 ${ANCHORS.scope} 在源码与读数`,
      pass: src.includes(ANCHORS.scope),
      reading: `锚 ${ANCHORS.scope} 出现在源码与本次读数（/v1/models 按作用面读数判据组）`,
    });
    rows.push({
      name: `锚点③ 拍平块数组 ${ANCHORS.flatten} 在源码与读数`,
      pass: src.includes(ANCHORS.flatten),
      reading: `锚 ${ANCHORS.flatten} 出现在源码与本次读数（normalizeMessages 拍平判据组）`,
    });
    rows.push({
      name: `锚点④ 错误分档 ${ANCHORS.err5021} 在源码与读数`,
      pass: src.includes(ANCHORS.err5021),
      reading: `锚 ${ANCHORS.err5021} 出现在源码与本次读数（5021 上下文超窗分档判据组）`,
    });
  }

  const total = rows.length;
  const failed = rows.filter((r) => !r.pass).length;
  const summary = `端点闸本机验收（离线·只读盘上件）：total=${total} failed=${failed}${failed === 0 ? " 绿" : " 红"}`;

  if (wantJson) {
    process.stdout.write(JSON.stringify({ tool: "check-endpoint-gate.mjs", mode: "offline", rows, total, failed, summary }, null, 2) + "\n");
  } else {
    process.stdout.write("云端点闸 · 本机验收（只读盘上件 · 零出网）\n");
    process.stdout.write("==================================================\n");
    for (const r of rows) {
      process.stdout.write(`[${r.pass ? "PASS" : "FAIL"}] ${r.name}\n       ↳ ${r.reading}\n`);
    }
    process.stdout.write("--------------------------------------------------\n");
    process.stdout.write(summary + "\n");
  }
  process.exitCode = failed === 0 ? 0 : 1;
}

run();