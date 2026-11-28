// gbt-c10-observability · ops: emit, tail, report · 门：{"emit": "none", "tail": "none", "report": "none"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.ALERTS;   // 已声明
    return Response.json({ ok: true, module: "gbt-c10-observability", op: url.searchParams.get('op') || 'emit', driver });
  },
};