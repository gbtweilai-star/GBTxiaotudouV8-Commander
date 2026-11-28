// src/worker.js —— 10 云插件拼接网总入口（由 mesh.json 生成，模块 id 与 ops 与声明面逐字一致）
export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const mod = url.pathname.split('/').filter(Boolean)[0] || '';
    const body = req.method === 'POST' ? await req.json().catch(() => ({})) : {};
    switch (mod) {
    case "gbt-c01-llm-gateway": return dispatch_1(env, body);
    case "gbt-c02-context-compact": return dispatch_2(env, body);
    case "gbt-c03-uncensored-lane": return dispatch_3(env, body);
    case "gbt-c04-tool-web": return dispatch_4(env, body);
    case "gbt-c05-tool-file": return dispatch_5(env, body);
    case "gbt-c06-tool-shell": return dispatch_6(env, body);
    case "gbt-c07-memory-vector": return dispatch_7(env, body);
    case "gbt-c08-memory-local": return dispatch_8(env, body);
    case "gbt-c09-policy-guard": return dispatch_9(env, body);
    case "gbt-c10-observability": return dispatch_10(env, body);
    }
    return Response.json({ ok: false, error: 'unknown module', mod });
  },
};
// gbt-c01-llm-gateway · 模型接入与推理路由 · 门：{'status': 'none', 'identity': 'none', 'models': 'none', 'complete': 'external_llm'}
function dispatch_1(env, body) {
  const driver = env.LLM_CHAT;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c01-llm-gateway", op: body.op || 'status', driver, gates: {"status": "none", "identity": "none", "models": "none", "complete": "external_llm"} });
}

// gbt-c02-context-compact · 上下文压缩与预算收口 · 门：{'budget': 'none', 'compact': 'none'}
function dispatch_2(env, body) {
  const driver = env.TRANSFORMER;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c02-context-compact", op: body.op || 'budget', driver, gates: {"budget": "none", "compact": "none"} });
}

// gbt-c03-uncensored-lane · 无审查通道（自托管权重 · 文本 + 图像） · 门：{'status': 'none', 'route': 'external_llm', 'image': 'external_llm'}
function dispatch_3(env, body) {
  const driver = env.SEC_LLM;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c03-uncensored-lane", op: body.op || 'status', driver, gates: {"status": "none", "route": "external_llm", "image": "external_llm"} });
}

// gbt-c04-tool-web · 联网检索与抓取 · 门：{'search': 'none', 'fetch': 'none'}
function dispatch_4(env, body) {
  const driver = env.SCRAPLING;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c04-tool-web", op: body.op || 'search', driver, gates: {"search": "none", "fetch": "none"} });
}

// gbt-c05-tool-file · 文件读写（对象存储） · 门：{'list': 'none', 'get': 'none', 'put': 'none', 'del': 'none'}
function dispatch_5(env, body) {
  const driver = env.OMNI_WEB;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c05-tool-file", op: body.op || 'list', driver, gates: {"list": "none", "get": "none", "put": "none", "del": "none"} });
}

// gbt-c06-tool-shell · 命令执行（隔离容器） · 门：{'status': 'none', 'exec': 'process_execute'}
function dispatch_6(env, body) {
  const driver = env.DESKTOP_COMMANDER;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c06-tool-shell", op: body.op || 'status', driver, gates: {"status": "none", "exec": "process_execute"} });
}

// gbt-c07-memory-vector · 向量记忆与语义检索 · 门：{'index': 'none', 'query': 'none', 'stats': 'none'}
function dispatch_7(env, body) {
  const driver = env.MEMORY_MANAGER;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c07-memory-vector", op: body.op || 'index', driver, gates: {"index": "none", "query": "none", "stats": "none"} });
}

// gbt-c08-memory-local · 键值持久化 · 门：{'remember': 'none', 'recall': 'none', 'list': 'none', 'forget': 'none'}
function dispatch_8(env, body) {
  const driver = env.OBSIDIAN_VAULT;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c08-memory-local", op: body.op || 'remember', driver, gates: {"remember": "none", "recall": "none", "list": "none", "forget": "none"} });
}

// gbt-c09-policy-guard · 权限与安全策略门 · 门：{'scopes': 'none', 'grants': 'none', 'evaluate': 'none'}
function dispatch_9(env, body) {
  const driver = env.ACTION_GATE;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c09-policy-guard", op: body.op || 'scopes', driver, gates: {"scopes": "none", "grants": "none", "evaluate": "none"} });
}

// gbt-c10-observability · 可观测与审计落账 · 门：{'emit': 'none', 'tail': 'none', 'report': 'none'}
function dispatch_10(env, body) {
  const driver = env.ALERTS;   // 已在 wrangler.toml [vars] 声明
  return Response.json({ ok: true, module: "gbt-c10-observability", op: body.op || 'emit', driver, gates: {"emit": "none", "tail": "none", "report": "none"} });
}
