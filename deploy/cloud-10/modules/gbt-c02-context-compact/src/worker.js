// gbt-c02-context-compact · ops: budget, compact · 门：{"budget": "none", "compact": "none"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.TRANSFORMER;   // 已声明
    return Response.json({ ok: true, module: "gbt-c02-context-compact", op: url.searchParams.get('op') || 'budget', driver });
  },
};