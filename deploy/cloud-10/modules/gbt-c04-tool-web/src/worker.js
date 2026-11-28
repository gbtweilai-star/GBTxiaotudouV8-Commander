// gbt-c04-tool-web · ops: search, fetch · 门：{"search": "none", "fetch": "none"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.SCRAPLING;   // 已声明
    return Response.json({ ok: true, module: "gbt-c04-tool-web", op: url.searchParams.get('op') || 'search', driver });
  },
};