# -*- coding: utf-8 -*-
"""万能插集团 · 协作群工作流框架（BMAD 三机制吸收的可运行实现）。

纯标准库，append-only 台账，fail-closed。不碰生产 run_task / caps_registry。

三条锁定规则：
  R1 拍板权唯一 —— 只有指挥官 GBT小土豆V8 能拍板；入口只路由。
  R2 分级只减会 —— Fast Lane 省略六部门发言，但不减门禁、不减拍板、不减留痕。
  R3 工单是授权边界 —— scope 外必须停手回请示，不自行展开。

三权分离：派单(Router) / 拍板(Decider) / 记录(Recorder) 三个独立实例，方法互斥。
"""
import os, time, json

COMMANDER = "GBT小土豆V8"
BOSS = "YG"

# 风险词：命中任一 → 强制 Full Depth，不许 Fast Lane 绕过
RISK_TOKENS = [
    "花钱", "付费", "购买", "转账", "充值", "退款",
    "改生产", "生产配置", "改配置", "部署", "上线",
    "对外发布", "发布", "发送外部", "公开发布",
    "不可逆", "删除", "清空", "覆盖", "格式化",
]

# 32 职业域真源快照（来自 caps_registry.BENIGN_CAPS，2026-11-29）
DOMAINS = [
    "系统运维师", "创作大师", "大模型师", "安全官", "触手统御", "心智师",
    "设备师", "侦察员", "视频师", "流水线师", "视觉师", "数据员",
    "引擎师", "集成师", "语音师", "工具师", "进化师", "金融师",
    "长程师", "脑内核", "项目师", "通信员", "自动化师", "协作师",
    "桌面师", "云基建师", "社交师", "身体控制", "界面师", "生命档案",
    "图像视频", "框架师",
]


class GateError(Exception):
    """门禁未过 / 拍板前置不满足。"""
class AuthorityError(Exception):
    """越权：非指挥官拍板 / 入口代拍 / 二老板。"""
class BoundaryError(Exception):
    """越界：scope 外动手 / 工单外展开。"""


# ────────────────── append-only 台账 ──────────────────
class Ledger:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path):
            open(path, "w", encoding="utf-8").close()

    def append(self, kind, data):
        row = {"kind": kind, "ts": time.time(), "seq": self.count() + 1}
        row.update(data)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def rows(self):
        out = []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except Exception:
                        pass
        return out

    def count(self):
        return len(self.rows())

    def has(self, kind, task_id=None):
        for r in self.rows():
            if r.get("kind") == kind and (task_id is None or r.get("task_id") == task_id):
                return True
        return False


# ────────────────── 三权分离：三个独立实例 ──────────────────
class Router:
    """只做任务识别与分派，没有拍板权、没有记录权。"""
    def __init__(self, ledger):
        self.ledger = ledger

    def classify(self, task):
        """按规模×风险分级。纯规则、不自由裁量。"""
        text = task.get("text", "")
        domains = task.get("domains", [])
        explicit = task.get("risk_flags", [])
        risk = bool(explicit) or any(tok in text for tok in RISK_TOKENS)
        if risk or len(domains) > 1:
            return "full"
        return "fast"

    def dispatch(self, task):
        """分派到职业域，每域一条 ack 行。只路由，不拍板。"""
        tid = task["task_id"]
        level = self.classify(task)
        self.ledger.append("classify", {"task_id": tid, "level": level})
        acks = []
        for d in task.get("domains", []):
            self.ledger.append("dispatch", {"task_id": tid, "domain": d, "need_ack": True})
            acks.append({"domain": d, "need_ack": True})
        return {"ok": True, "task_id": tid, "level": level, "acks": acks}

    def unified_entry(self, task, want_decide=False):
        """统一入口：只路由。想通过入口拍板 → 拒绝（R1）。"""
        if want_decide:
            raise AuthorityError("R1: 入口只路由不拍板，拍板权只归 " + COMMANDER)
        return self.dispatch(task)

    # 明确没有 decide / record 方法


class Decider:
    """只做拍板，且只认指挥官。"""
    def __init__(self, ledger):
        self.ledger = ledger

    def decide(self, task, decider, decision, current_tick):
        if decider != COMMANDER:
            raise AuthorityError("R1: 只有 " + COMMANDER + " 能拍板，收到 " + str(decider))
        ok, why = action_gate_4check(task, current_tick)
        if not ok:
            raise GateError("R2: action_gate 四查未过 —— " + "；".join(why))
        tid = task["task_id"]
        if self.ledger.has("decision", tid):
            raise GateError("R2: 已拍过板，不许重复拍板")
        return self.ledger.append("decision", {
            "task_id": tid, "decider": decider, "decision": decision,
            "level": self.classify_level(task), "tick": current_tick,
        })

    @staticmethod
    def classify_level(task):
        explicit = task.get("risk_flags", [])
        risk = bool(explicit) or any(tok in task.get("text", "") for tok in RISK_TOKENS)
        return "full" if (risk or len(task.get("domains", [])) > 1) else "fast"

    # 明确没有 dispatch / record 方法


class Recorder:
    """只做记录（发言/门禁/验收层），没有派单权、没有拍板权。"""
    def __init__(self, ledger):
        self.ledger = ledger

    def speech(self, task_id, domain, text):
        self.ledger.append("speech", {"task_id": task_id, "domain": domain, "text": text})

    def gate(self, task_id, ok):
        self.ledger.append("gate", {"task_id": task_id, "ok": bool(ok)})

    def layer(self, task_id, layer):
        if layer not in ("tests", "loop", "legs"):
            raise ValueError("unknown layer")
        self.ledger.append(layer, {"task_id": task_id, "ok": True})

    # 明确没有 dispatch / decide 方法


# ────────────────── 门禁 / 边界 / 验收 ──────────────────
def action_gate_4check(task, current_tick):
    """四查：证据真在盘 / 是新的 / hypothesis>=8字 / 写执行类有票。"""
    why = []
    evidence = task.get("evidence")
    if not evidence or not os.path.exists(str(evidence)):
        why.append("证据非空且真在盘上")
    ts = task.get("ts", 0)
    if not ts or (current_tick and (current_tick - ts) > 3600):
        why.append("读数必须是新的")
    hyp = task.get("hypothesis", "")
    if len(str(hyp)) < 8:
        why.append("hypothesis >= 8 字")
    action = task.get("action", "read")
    if action in ("write", "execute") and not task.get("ticket"):
        why.append("写/执行类必须有票")
    return (len(why) == 0, why)


def check_scope(task, domain):
    """R3：工单是授权边界，scope 外停手回请示。"""
    if domain not in task.get("domains", []):
        raise BoundaryError("R3: " + domain + " 不在工单 scope 内，停手回请示指挥官")
    return True


def accepted(ledger, task_id):
    """验收 = 四层齐全：tests/loop/legs/gate + 拍板留痕。缺一不叫验收。"""
    layers = {k: ledger.has(k, task_id) for k in ("tests", "loop", "legs", "gate", "decision")}
    missing = [k for k, v in layers.items() if not v]
    return {"ok": len(missing) == 0, "missing": missing, "layers": layers}


def assert_separation(router, decider, recorder):
    """三权分离机检：任一实例多出别家的权 → 判红。"""
    bad = []
    if hasattr(router, "decide") or hasattr(router, "record"):
        bad.append("Router 混入拍板/记录权")
    if hasattr(decider, "dispatch") or hasattr(decider, "record"):
        bad.append("Decider 混入派单/记录权")
    if hasattr(recorder, "dispatch") or hasattr(recorder, "decide"):
        bad.append("Recorder 混入派单/拍板权")
    if bad:
        raise AuthorityError("R1/三权分离: " + "；".join(bad))
    return True


class Workflow:
    """整体框架：三权分离实例 + 活读数 tick + 台账。"""
    def __init__(self, store_dir):
        os.makedirs(store_dir, exist_ok=True)
        self.ledger = Ledger(os.path.join(store_dir, "collab.jsonl"))
        self.router = Router(self.ledger)
        self.decider = Decider(self.ledger)
        self.recorder = Recorder(self.ledger)
        self.tick = int(time.time())
        self.agents = {COMMANDER: {"can_decide": True}, BOSS: {"can_decide": False}}

    def register_agent(self, name, can_decide=False):
        """注册角色。非指挥官不许有拍板权（二老板测试）。"""
        if can_decide and name != COMMANDER:
            raise AuthorityError("R1: 不许在 YG 与指挥官之间新增决策角色 " + str(name))
        self.agents[name] = {"can_decide": bool(can_decide)}
        return True

    def run(self, task, decider=COMMANDER, departments=None, complete_layers=True):
        """七步闭环：指令→拆解→分派→发言→验证→拍板→结果。"""
        tid = task["task_id"]
        level = self.router.classify(task)
        # 拆解 + 分派（入口只路由）
        self.router.dispatch(task)
        # 发言：Fast Lane 省略；Full Depth 才开六部门
        if level == "full" and departments:
            for d in departments:
                check_scope(task, d)
                self.recorder.speech(tid, d, "本域发言:" + d)
        # 验证：门禁四查
        ok, _ = action_gate_4check(task, self.tick)
        self.recorder.gate(tid, ok)
        if not ok:
            return {"ok": False, "reason": "action_gate 未过", "accepted": False}
        # 拍板：只指挥官
        self.decider.decide(task, decider, "按分级执行", self.tick)
        # 结果：验收层（Fast Lane 也要留痕，不可零留痕）
        if complete_layers:
            for layer in ("tests", "loop", "legs"):
                self.recorder.layer(tid, layer)
        result = accepted(self.ledger, tid)
        return {"ok": result["ok"], "level": level, "accepted": result}


OPS = {
    "classify": lambda wf, task: wf.router.classify(task),
    "dispatch": lambda wf, task: wf.router.dispatch(task),
    "unified_entry": lambda wf, task, want_decide=False: wf.router.unified_entry(task, want_decide),
    "decide": lambda wf, task, decider, decision: wf.decider.decide(task, decider, decision, wf.tick),
    "check_scope": lambda wf, task, domain: check_scope(task, domain),
    "accepted": lambda wf, task_id: accepted(wf.ledger, task_id),
    "separation": lambda wf: assert_separation(wf.router, wf.decider, wf.recorder),
    "register_agent": lambda wf, name, can_decide=False: wf.register_agent(name, can_decide),
    "run": lambda wf, task, decider=COMMANDER, departments=None, complete_layers=True: wf.run(task, decider, departments, complete_layers),
}


def run(op, wf=None, **kw):
    fn = OPS.get(op)
    if not fn:
        return {"ok": False, "reason": "unknown_op", "ops": list(OPS)}
    return fn(wf, **kw)


if __name__ == "__main__":
    print(json.dumps({
        "commander": COMMANDER, "domains": len(DOMAINS),
        "risk_tokens": len(RISK_TOKENS), "ops": list(OPS),
    }, ensure_ascii=False))
