// gbt-c07-memory-vector · ops: index, query, stats · 门：{"index": "none", "query": "none", "stats": "none"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.MEMORY_MANAGER;   // 已声明
    return Response.json({ ok: true, module: "gbt-c07-memory-vector", op: url.searchParams.get('op') || 'index', driver });
  },
};