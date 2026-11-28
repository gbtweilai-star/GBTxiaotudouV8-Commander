// gbt-c05-tool-file · ops: list, get, put, del · 门：{"list": "none", "get": "none", "put": "none", "del": "none"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.OMNI_WEB;   // 已声明
    return Response.json({ ok: true, module: "gbt-c05-tool-file", op: url.searchParams.get('op') || 'list', driver });
  },
};