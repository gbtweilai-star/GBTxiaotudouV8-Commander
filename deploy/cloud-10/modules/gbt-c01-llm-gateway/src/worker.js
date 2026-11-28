// gbt-c01-llm-gateway · ops: status, identity, models, complete · 门：{"status": "none", "identity": "none", "models": "none", "complete": "external_llm"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.LLM_CHAT;   // 已声明
    return Response.json({ ok: true, module: "gbt-c01-llm-gateway", op: url.searchParams.get('op') || 'status', driver });
  },
};