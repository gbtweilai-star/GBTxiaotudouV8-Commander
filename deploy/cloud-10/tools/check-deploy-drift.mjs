// check-deploy-drift.mjs —— R-H617 部署漂移对账器（离线核心）
//
// 回答「云上跑的是不是仓里这份」：比声明面（mesh.json 的模块 id / ops / 门值）。
// 真跑要联网，所以常设判据只收离线能咬的那部分：
//   · 5 处种植差异（改值 / 云上多键 / 云上少键 / 数组长度 / 嵌套改值）——每处都必须被逮住；
//   · 2 道防空转（比对清单不许为空 · pick 真选到了键）。
// 观察面（worker 源）不在盘上时如实报告缺失，不许假装比过远端、不许出假「零漂移」结论。
//
// 用法:
//   node check-deploy-drift.mjs                  human 报告（exit 0/1）
//   node check-deploy-drift.mjs --json           完整 JSON 读数（exit 0/1）
//   node check-deploy-drift.mjs --selftest --json  同上（自检恒跑；stdout 从 { 起为合法 JSON）
import { readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const CLOUD10 = dirname(HERE);
const MESH_PATH = join(CLOUD10, "mesh.json");
const WORKER_PATH = join(CLOUD10, "worker.js");

// 声明面指纹：模块 id 集合 + 每模块 ops + 每模块 op_gates（对比锚）
function makeFingerprint(m) {
  const ids = (m.modules || []).map((x) => x.id);
  const ops = {};
  const opGates = {};
  for (const mod of m.modules || []) {
    ops[mod.id] = (mod.ops || []).slice();
    opGates[mod.id] = { ...(mod.op_gates || {}) };
  }
  return { ids, ops, opGates };
}

// 比对两份指纹：差异逐条列出。任一侧清单为空 ⇒ 直接返回 empty-list 异常，
// 不允许把「空清单 vs 空清单」念成零漂移（防空转第一道）。
function compare(declared, observed) {
  const diffs = [];
  if (!declared.ids.length || !observed.ids.length) {
    diffs.push({ kind: "empty-list", msg: "比对清单为空 ⇒ 不允许当作零漂移结论" });
    return diffs;
  }
  const dset = new Set(declared.ids);
  const oset = new Set(observed.ids);
  for (const id of oset) {
    if (!dset.has(id)) diffs.push({ kind: "extra-key", id, msg: `云上多键 ${id}` });
  }
  for (const id of dset) {
    if (!oset.has(id)) diffs.push({ kind: "missing-key", id, msg: `云上少键 ${id}` });
  }
  for (const id of dset) {
    if (!oset.has(id)) continue;
    const dOps = declared.ops[id] || [];
    const oOps = observed.ops[id] || [];
    if (dOps.length !== oOps.length) {
      diffs.push({ kind: "array-len", id, msg: `${id} ops 长度 ${dOps.length} vs ${oOps.length}` });
    }
    const ds = dOps.slice().sort().join(",");
    const os = oOps.slice().sort().join(",");
    if (ds !== os) diffs.push({ kind: "value-changed", id, msg: `${id} ops 内容漂移` });
    const dg = declared.opGates[id] || {};
    const og = observed.opGates[id] || {};
    for (const op of new Set([...Object.keys(dg), ...Object.keys(og)])) {
      if (dg[op] !== og[op]) {
        diffs.push({ kind: "nested-changed", id, op, msg: `${id}.${op} 门值 ${dg[op]} vs ${og[op]}` });
      }
    }
  }
  return diffs;
}

// pick 真遍历：命中返回值，没命中返回 null（防空转第二道：遍历必须真取到键）
function pickPath(obj, pathArr) {
  let cur = obj;
  for (const seg of pathArr) {
    if (cur === null || cur === undefined || typeof cur !== "object") return null;
    cur = cur[seg];
  }
  return cur === undefined ? null : cur;
}

function run() {
  const rows = [];
  const wantJson = process.argv.includes("--json");

  // 1) 声明面真读数
  let mesh = null;
  let readErr = null;
  let meshBytes = 0;
  try {
    meshBytes = statSync(MESH_PATH).size;
    mesh = JSON.parse(readFileSync(MESH_PATH, "utf8"));
  } catch (e) {
    readErr = String(e && e.message ? e.message : e);
  }

  if (readErr) {
    rows.push({ name: "声明面：mesh.json 存在且可解析", pass: false, reading: `读取失败：${readErr}` });
  } else {
    rows.push({
      name: "声明面：mesh.json 存在",
      pass: true,
      reading: `真实读盘 OK（${meshBytes} 字节）`,
    });
    const nMod = (mesh.modules || []).length;
    rows.push({
      name: "声明面：模块数",
      pass: nMod === mesh.count && nMod === 10,
      reading: `count=${mesh.count} · modules=${nMod}（10 云插件单一真源）`,
    });

    // 2) 观察面：worker 源不在盘上 ⇒ 如实报告缺失，不做假对账
    let workerExists = false;
    try {
      workerExists = statSync(WORKER_PATH).isFile();
    } catch (e) {
      workerExists = false;
    }
    if (workerExists) {
      const ws = readFileSync(WORKER_PATH, "utf8");
      const missing = (mesh.modules || [])
        .map((x) => x.id)
        .filter((id) => !ws.includes(id));
      rows.push({
        name: "观察面：worker.js 与声明面 id 对齐",
        pass: missing.length === 0,
        reading: missing.length === 0
          ? `worker.js 在盘且包含全部 ${nMod} 个模块 id`
          : `worker.js 缺声明 id：${missing.join("、")}`,
      });
    } else {
      rows.push({
        name: "观察面：worker.js 缺失如实报告",
        pass: true,
        reading: "worker.js 不在盘上 ⇒ 观察面缺失：只出声明面读数与自检，不许假装比对过远端、不许出假零漂移",
      });
    }

    // 3) 五处种植差异——每处独立比对，期望逮住对应的差异类（有牙）
    const base = makeFingerprint(mesh);
    const planted = [
      {
        label: "改值",
        kind: "value-changed",
        build: () => {
          const o = JSON.parse(JSON.stringify(base));
          o.ops["gbt-c01-llm-gateway"] = ["status", "identity", "models", "completeX"];
          return o;
        },
      },
      {
        label: "云上多键",
        kind: "extra-key",
        build: () => {
          const o = JSON.parse(JSON.stringify(base));
          o.ids.push("gbt-c99-ghost");
          return o;
        },
      },
      {
        label: "云上少键",
        kind: "missing-key",
        build: () => {
          const o = JSON.parse(JSON.stringify(base));
          o.ids = o.ids.filter((id) => id !== "gbt-c10-observability");
          return o;
        },
      },
      {
        label: "数组长度",
        kind: "array-len",
        build: () => {
          const o = JSON.parse(JSON.stringify(base));
          o.ops["gbt-c06-tool-shell"] = ["status", "exec", "boom"];
          return o;
        },
      },
      {
        label: "嵌套改值",
        kind: "nested-changed",
        build: () => {
          const o = JSON.parse(JSON.stringify(base));
          o.opGates["gbt-c01-llm-gateway"]["complete"] = "none";
          return o;
        },
      },
    ];
    planted.forEach((p, i) => {
      const observed = p.build();
      const diffs = compare(base, observed);
      const hit = diffs.some((d) => d.kind === p.kind);
      rows.push({
        name: `自检·种植差异能被逮住（${p.label} ${i + 1}/5）`,
        pass: hit,
        reading: hit
          ? `${p.kind} 差异被逮住：${diffs.find((d) => d.kind === p.kind).msg}`
          : `差役清单里有 ${diffs.length} 条但没逮到 ${p.kind} ⇒ 对账器没牙`,
      });
    });

    // 4) 防空转第一道：比对清单不许为空
    const emptyCheck = compare({ ids: [], ops: {}, opGates: {} }, base);
    const emptyCaught = emptyCheck.some((d) => d.kind === "empty-list");
    rows.push({
      name: "防空转·比对清单不许为空",
      pass: emptyCaught,
      reading: emptyCaught
        ? "空清单被当作异常（empty-list），不会念成零漂移"
        : "空清单竟然没被拦住 ⇒ 空转",
    });

    // 5) 防空转第二道：pick 遍历必须真选到键
    const hitKey = pickPath(mesh, ["modules", 0, "id"]);
    const missPath = pickPath(mesh, ["modules", 0, "no-such-field"]);
    const pickOk = typeof hitKey === "string" && hitKey.length > 0 && missPath === null;
    rows.push({
      name: "防空转·pick 真选到了键",
      pass: pickOk,
      reading: pickOk
        ? `真遍历选到键：modules[0].id = ${hitKey}；不存在的路径被正确判为未命中`
        : `pick 没真取到键（hit=${String(hitKey)} miss=${String(missPath)}）⇒ 遍历是假的`,
    });
  }

  const total = rows.length;
  const failed = rows.filter((r) => !r.pass).length;
  const summary = `对账器本机验收（离线自检）：total=${total} failed=${failed}${failed === 0 ? " 绿" : " 红"}`;

  if (wantJson) {
    process.stdout.write(JSON.stringify({ tool: "check-deploy-drift.mjs", mode: "offline-selftest", rows, total, failed, summary }, null, 2) + "\n");
  } else {
    process.stdout.write("部署漂移对账器 · 本机离线自检\n");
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