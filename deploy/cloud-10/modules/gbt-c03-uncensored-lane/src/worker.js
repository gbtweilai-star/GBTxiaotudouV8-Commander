// gbt-c03-uncensored-lane · ops: status, route, image · 门：{"status": "none", "route": "external_llm", "image": "external_llm"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.SEC_LLM;   // 已声明
    return Response.json({ ok: true, module: "gbt-c03-uncensored-lane", op: url.searchParams.get('op') || 'status', driver });
  },
};