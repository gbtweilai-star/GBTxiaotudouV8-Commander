// gbt-c08-memory-local · ops: remember, recall, list, forget · 门：{"remember": "none", "recall": "none", "list": "none", "forget": "none"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.OBSIDIAN_VAULT;   // 已声明
    return Response.json({ ok: true, module: "gbt-c08-memory-local", op: url.searchParams.get('op') || 'remember', driver });
  },
};