// gbt-c09-policy-guard · ops: scopes, grants, evaluate · 门：{"scopes": "none", "grants": "none", "evaluate": "none"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.ACTION_GATE;   // 已声明
    return Response.json({ ok: true, module: "gbt-c09-policy-guard", op: url.searchParams.get('op') || 'scopes', driver });
  },
};