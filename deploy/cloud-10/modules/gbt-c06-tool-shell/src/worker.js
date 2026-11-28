// gbt-c06-tool-shell · ops: status, exec · 门：{"status": "none", "exec": "process_execute"}
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const driver = env.DESKTOP_COMMANDER;   // 已声明
    return Response.json({ ok: true, module: "gbt-c06-tool-shell", op: url.searchParams.get('op') || 'status', driver });
  },
};