"""卡尔星球：省级治理模拟器 Pro 版
本地规则结算 + 可选 AI 润色 + 多接口配置。
仅用于虚构游戏，不对应现实国家、机构、人物或事件。
"""
from __future__ import annotations

import json
import os
import random
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from typing import Any

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE, "carl_api_profiles.json")
SAVE_PATH = os.path.join(BASE, "carl_save_pro.json")

METRICS = ["民生满意度", "社会公平", "就业率", "人口健康", "教育发展", "产业实力", "科技水平", "生态环境", "公共安全", "行政效率"]
RISKS = ["债务风险", "通胀压力", "官僚主义", "腐败风险", "执行偏差", "星际接触风险"]
DEPARTMENTS = ["发展改革委", "财政厅", "民政厅", "教育厅", "卫健委", "农业农村厅", "工信厅", "科技厅", "生态环境厅", "公安厅", "应急管理厅", "审计厅", "统计厅", "星际事务办"]

POLICY_TEMPLATES = {
    "民生保障": {"dept": "民政厅", "support": ["财政厅", "卫健委", "教育厅"], "cost": 800000000, "focus": "民生满意度", "effect": 4, "risk": {"债务风险": 1}},
    "就业培训": {"dept": "人社厅", "support": ["教育厅", "工信厅", "财政厅"], "cost": 500000000, "focus": "就业率", "effect": 4, "risk": {"官僚主义": 1}},
    "产业升级": {"dept": "工信厅", "support": ["科技厅", "财政厅", "发展改革委"], "cost": 1200000000, "focus": "产业实力", "effect": 4, "risk": {"债务风险": 2}},
    "科技攻关": {"dept": "科技厅", "support": ["财政厅", "教育厅", "工信厅"], "cost": 900000000, "focus": "科技水平", "effect": 4, "risk": {"债务风险": 1}},
    "粮食安全": {"dept": "农业农村厅", "support": ["财政厅", "发展改革委", "生态环境厅"], "cost": 600000000, "focus": "粮食储备", "effect": 80000000, "risk": {"通胀压力": 1}},
    "生态治理": {"dept": "生态环境厅", "support": ["财政厅", "工信厅", "应急管理厅"], "cost": 700000000, "focus": "生态环境", "effect": 4, "risk": {"产业实力": -1}},
    "公共安全": {"dept": "公安厅", "support": ["应急管理厅", "民政厅", "财政厅"], "cost": 450000000, "focus": "公共安全", "effect": 4, "risk": {}},
    "基层减负": {"dept": "办公厅", "support": ["审计厅", "统计厅", "民政厅"], "cost": 100000000, "focus": "行政效率", "effect": 4, "risk": {"官僚主义": -3}},
    "审计监督": {"dept": "审计厅", "support": ["财政厅", "监察办", "统计厅"], "cost": 80000000, "focus": "行政效率", "effect": 2, "risk": {"腐败风险": -4, "执行偏差": -2}},
    "星际交流": {"dept": "星际事务办", "support": ["科技厅", "工信厅", "公安厅"], "cost": 350000000, "focus": "科技水平", "effect": 3, "risk": {"星际接触风险": 3}},
}

EVENTS = [
    {"name": "青年技能培训需求上升", "desc": "部分青年需要更匹配的职业技能培训，基层报名组织能力成为关键。", "effects": {"就业率": -2, "民生满意度": -1}, "risk": {"官僚主义": 1}},
    {"name": "能源价格短期波动", "desc": "能源供应成本上升，企业和居民支出受到影响。", "effects": {"财政储备": -250000000, "产业实力": -1}, "risk": {"通胀压力": 2}},
    {"name": "粮食库存预警", "desc": "部分地区库存低于安全线，需要加强调运和储备管理。", "effects": {"粮食储备": -60000000}, "risk": {"债务风险": 1}},
    {"name": "极端天气应急", "desc": "局部灾害造成设施损坏，应急救援和灾后重建需要资源。", "effects": {"财政储备": -350000000, "公共安全": -2}, "risk": {"债务风险": 1}},
    {"name": "科研团队取得突破", "desc": "本地科研团队在能源材料和智能系统方面取得阶段性进展。", "effects": {"科技水平": 3, "产业实力": 1}, "risk": {}},
    {"name": "基层数据核查", "desc": "统计和审计部门发现部分地区存在材料重复报送、数据口径不一致。", "effects": {"行政效率": -2}, "risk": {"执行偏差": 2, "官僚主义": 2}},
    {"name": "群众诉求集中", "desc": "教育、医疗和养老服务诉求集中，需要优化资源配置。", "effects": {"民生满意度": -2}, "risk": {"官僚主义": 1}},
    {"name": "星际信号异常", "desc": "深空监测系统捕获来自“伟大的 6777”的规律信号，暂未形成结论。", "effects": {"科技水平": 1}, "risk": {"星际接触风险": 2}},
]


def load_json(path: str, default: Any) -> Any:
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def save_json(path: str, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def clamp(v: int, lo: int = 0, hi: int = 100) -> int:
    return max(lo, min(hi, int(v)))


def money(v: int) -> str:
    if abs(v) >= 1e8:
        return f"{v/1e8:.2f}亿"
    if abs(v) >= 1e4:
        return f"{v/1e4:.1f}万"
    return f"{v:,}"


def random_name() -> str:
    surnames = ["林", "沈", "顾", "陆", "周", "许", "江", "秦", "叶", "苏", "程", "方"]
    given = ["知行", "明远", "景和", "承安", "砚秋", "望舒", "云舟", "怀瑾", "启山", "清川", "知衡", "允之"]
    return random.choice(surnames) + random.choice(given)


def make_officials() -> list[dict[str, Any]]:
    posts = [
        ("省级主席", 98), ("常务副主席", 92), ("秘书长", 88),
        ("发展改革委主任", 82), ("财政厅厅长", 84), ("民政厅厅长", 80),
        ("教育厅厅长", 79), ("卫健委主任", 81), ("农业农村厅厅长", 78),
        ("工信厅厅长", 83), ("科技厅厅长", 80), ("生态环境厅厅长", 77),
        ("公安厅厅长", 85), ("应急管理厅厅长", 82), ("审计厅厅长", 86),
        ("统计厅厅长", 78), ("星际事务办主任", 80),
    ]
    result = []
    for post, ability in posts:
        result.append({
            "id": f"O{len(result)+1:03d}", "name": random_name(), "post": post, "level": "省级",
            "ability": ability + random.randint(-5, 5), "loyalty": random.randint(68, 92),
            "integrity": random.randint(70, 94), "performance": random.randint(60, 88),
            "pressure": random.randint(15, 45), "tenure": random.randint(1, 5),
            "years": random.randint(3, 18), "status": "正常履职", "history": [],
            "violations": [], "audit": "未发现异常",
        })
    return result


def default_state() -> dict[str, Any]:
    return {
        "year": 1, "month": 1, "turn": 1, "difficulty": "低难度",
        "fiscal": 18000000000, "income": 2600000000, "expense": 1900000000,
        "food": 900000000, "energy": 600000000,
        "metrics": {k: 65 for k in METRICS},
        "risks": {k: 15 for k in RISKS},
        "departments": {d: {"budget": 0, "capacity": random.randint(65, 82), "support": random.randint(60, 82), "status": "正常运行"} for d in DEPARTMENTS},
        "officials": make_officials(),
        "policies": [], "events": [], "reports": [], "audit_logs": [],
        "relationship_6777": "尚未接触", "ai_enabled": False,
        "ai_profile": "", "token_mode": "极简",
    }


def parse_policy(text: str) -> dict[str, Any]:
    matched = None
    for name, cfg in POLICY_TEMPLATES.items():
        if name in text or cfg["dept"] in text:
            matched = name
            break
    if not matched:
        matched = "民生保障" if any(x in text for x in ["民生", "养老", "医疗", "教育", "就业"]) else "基层减负"
    cfg = POLICY_TEMPLATES[matched]
    return {"template": matched, **cfg, "raw": text[:500]}


def apply_metric(state: dict[str, Any], changes: dict[str, int]) -> None:
    for k, v in changes.items():
        if k in state["metrics"]:
            state["metrics"][k] = clamp(state["metrics"][k] + v)
        elif k in state["risks"]:
            state["risks"][k] = clamp(state["risks"][k] + v)
        elif k in ["财政储备", "粮食储备", "能源储备"]:
            state[k] = max(0, state[k] + v)


def local_execute(state: dict[str, Any], policy: dict[str, Any], bypass: bool = False) -> dict[str, Any]:
    cost = policy["cost"]
    if state["fiscal"] < cost:
        return {"ok": False, "reason": "财政储备不足，政策进入缩减或延期状态。", "changes": {}}
    state["fiscal"] -= cost
    dept = policy["dept"]
    cap = state["departments"].get(dept, {}).get("capacity", 65)
    support = state["departments"].get(dept, {}).get("support", 65)
    execution = clamp(round((cap + support) / 2 + random.randint(-5, 5)), 20, 98)
    scale = 0.45 + execution / 140
    changes: dict[str, int] = {}
    focus = policy["focus"]
    if focus in state["metrics"]:
        changes[focus] = max(1, round(policy["effect"] * scale))
    elif focus in ["粮食储备", "能源储备", "财政储备"]:
        changes[focus] = int(policy["effect"] * scale)
    for risk, delta in policy.get("risk", {}).items():
        changes[risk] = delta
    if bypass:
        changes["腐败风险"] = changes.get("腐败风险", 0) + random.randint(4, 8)
        changes["执行偏差"] = changes.get("执行偏差", 0) + random.randint(3, 7)
        changes["官僚主义"] = changes.get("官僚主义", 0) + random.randint(2, 5)
    apply_metric(state, changes)
    state["departments"][dept]["budget"] += cost
    state["departments"][dept]["support"] = clamp(support + random.randint(-2, 3))
    return {"ok": True, "execution": execution, "changes": changes, "reason": f"{dept}已形成执行方案，综合落实度 {execution}%。"}


def monthly_settlement(state: dict[str, Any]) -> tuple[int, int]:
    m = state["metrics"]
    income = int(state["income"] * (0.88 + m["产业实力"] / 350 + m["就业率"] / 500))
    expense = int(state["expense"] * (0.92 + m["民生满意度"] / 600 + state["risks"]["官僚主义"] / 700))
    state["fiscal"] = max(0, state["fiscal"] + income - expense)
    state["food"] = max(0, state["food"] - int(70000000 * (0.85 + m["人口健康"] / 400)))
    state["energy"] = max(0, state["energy"] - int(40000000 * (0.85 + m["产业实力"] / 350)))
    for risk, metric in [("债务风险", "民生满意度"), ("通胀压力", "社会公平"), ("官僚主义", "行政效率"), ("腐败风险", "社会公平")]:
        if state["risks"][risk] >= 70:
            state["metrics"][metric] = clamp(state["metrics"][metric] - 1)
    return income, expense


def choose_event(state: dict[str, Any]) -> dict[str, Any]:
    e = random.choice(EVENTS)
    apply_metric(state, e.get("effects", {}))
    apply_metric(state, e.get("risk", {}))
    return e


def next_month(state: dict[str, Any]) -> None:
    state["month"] += 1
    if state["month"] > 12:
        state["month"] = 1
        state["year"] += 1
    state["turn"] += 1


def ai_polish(state: dict[str, Any], policy: dict[str, Any], result: dict[str, Any], event: dict[str, Any]) -> tuple[str, str]:
    """返回：(AI 文本, 错误信息)。AI 失败不影响本地结算。"""
    profiles = load_json(CONFIG_PATH, {"profiles": [], "active": ""})
    active = next((p for p in profiles.get("profiles", []) if p.get("name") == profiles.get("active")), None)
    if not state.get("ai_enabled"):
        return "", "AI 未启用，已使用本地规则结算。"
    if not active:
        return "", "未找到当前接口配置。"
    if OpenAI is None:
        return "", "缺少 openai 依赖，请重新打包或安装依赖。"
    try:
        client = OpenAI(api_key=active["api_key"], base_url=active["base_url"], timeout=active.get("timeout", 20))
        mode = state.get("token_mode", "极简")
        max_tokens = {"极简": 180, "标准": 320, "详细": 500}.get(mode, 180)
        prompt = (
            "你是虚构游戏《卡尔星球》的月度简报润色器。只根据给定数字写简短中文反馈，"
            "不得修改任何数值，不讨论现实国家、政府、人物、政策或事件。"
            f"月份：{state['year']}-{state['month']}；政策：{policy['template']}；"
            f"执行结果：{result}；事件：{event['name']}。输出三行以内。"
        )
        resp = client.chat.completions.create(
            model=active["model"],
            messages=[{"role": "user", "content": prompt}],
            temperature=0.35,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content.strip(), ""
    except Exception as e:
        return "", f"{type(e).__name__}: {str(e)[:180]}"


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("卡尔星球｜省级治理模拟器 Pro")
        self.root.geometry("1440x900")
        self.root.minsize(1180, 760)
        self.root.configure(bg="#07111f")
        self.configs = load_json(CONFIG_PATH, {"profiles": [], "active": "", "token_mode": "极简", "ai_enabled": True, "call_mode": "后台异步"})
        self.state = load_json(SAVE_PATH, None) or default_state()
        self.state["token_mode"] = self.configs.get("token_mode", "极简")
        has_active_profile = bool(self.configs.get("active")) and any(
            p.get("name") == self.configs.get("active") for p in self.configs.get("profiles", [])
        )
        self.state["ai_enabled"] = self.configs.get("ai_enabled", has_active_profile)
        self.state["call_mode"] = self.configs.get("call_mode", "后台异步")
        self.busy = False
        self.ai_pending = False
        self.setup_style()
        self.show_boot()

    def setup_style(self) -> None:
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("TFrame", background="#07111f")
        s.configure("Card.TFrame", background="#101d31", relief="flat")
        s.configure("Top.TFrame", background="#0b1728")
        s.configure("Title.TLabel", background="#07111f", foreground="#f8fafc", font=("Microsoft YaHei UI", 22, "bold"))
        s.configure("Sub.TLabel", background="#07111f", foreground="#8aa4c3", font=("Microsoft YaHei UI", 10))
        s.configure("CardTitle.TLabel", background="#101d31", foreground="#e2e8f0", font=("Microsoft YaHei UI", 12, "bold"))
        s.configure("CardText.TLabel", background="#101d31", foreground="#a8bdd6", font=("Microsoft YaHei UI", 9))
        s.configure("Value.TLabel", background="#101d31", foreground="#67e8f9", font=("Microsoft YaHei UI", 15, "bold"))
        s.configure("Primary.TButton", background="#2563eb", foreground="white", font=("Microsoft YaHei UI", 10, "bold"), padding=(14, 8))
        s.map("Primary.TButton", background=[("active", "#1d4ed8")])
        s.configure("Ghost.TButton", background="#1e293b", foreground="#dbeafe", font=("Microsoft YaHei UI", 9), padding=(10, 6))
        s.map("Ghost.TButton", background=[("active", "#334155")])
        s.configure("Danger.TButton", background="#7f1d1d", foreground="#fee2e2", font=("Microsoft YaHei UI", 9), padding=(10, 6))
        s.configure("TNotebook", background="#07111f", borderwidth=0)
        s.configure("TNotebook.Tab", background="#0b1728", foreground="#94a3b8", padding=(18, 9), font=("Microsoft YaHei UI", 10))
        s.map("TNotebook.Tab", background=[("selected", "#1d4ed8")], foreground=[("selected", "white")])
        s.configure("Horizontal.TProgressbar", troughcolor="#1e293b", background="#38bdf8", thickness=8)
        s.configure("Treeview", background="#0b1728", fieldbackground="#0b1728", foreground="#dbeafe", rowheight=28)
        s.configure("Treeview.Heading", background="#17253d", foreground="#e2e8f0", font=("Microsoft YaHei UI", 9, "bold"))

    def clear(self) -> None:
        for w in self.root.winfo_children():
            w.destroy()

    def show_boot(self) -> None:
        self.clear()
        wrap = ttk.Frame(self.root)
        wrap.place(relx=.5, rely=.5, anchor="center")
        card = ttk.Frame(wrap, style="Card.TFrame", padding=42)
        card.pack()
        ttk.Label(card, text="卡尔星球", style="Title.TLabel").pack()
        ttk.Label(card, text="省级治理模拟器 · 低难度本地结算版", style="Sub.TLabel").pack(pady=(8, 24))
        self.boot_status = ttk.Label(card, text="正在检查本地配置……", style="CardText.TLabel")
        self.boot_status.pack(pady=8)
        bar = ttk.Progressbar(card, mode="indeterminate", length=360)
        bar.pack(pady=12)
        bar.start(12)
        btns = ttk.Frame(card, style="Card.TFrame")
        btns.pack(pady=10)
        ttk.Button(btns, text="进入治理中枢", style="Primary.TButton", command=self.enter_game).pack(side="left", padx=8)
        ttk.Button(btns, text="接口配置", style="Ghost.TButton", command=self.show_api_center).pack(side="left", padx=8)
        self.root.after(700, self.boot_check)

    def boot_check(self) -> None:
        active = self.configs.get("active")
        profiles = self.configs.get("profiles", [])
        if active and any(p.get("name") == active for p in profiles):
            self.boot_status.config(text="接口已配置。可直接进入；未测试也可使用本地规则。")
        else:
            self.boot_status.config(text="尚未配置 AI 接口。你可以直接进入，游戏会使用本地规则结算。")

    def enter_game(self) -> None:
        self.clear()
        self.build_top()
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self.tab_dashboard = ttk.Frame(nb)
        self.tab_policy = ttk.Frame(nb)
        self.tab_officials = ttk.Frame(nb)
        self.tab_audit = ttk.Frame(nb)
        self.tab_api = ttk.Frame(nb)
        nb.add(self.tab_dashboard, text="治理总览")
        nb.add(self.tab_policy, text="行政指令")
        nb.add(self.tab_officials, text="官员与流程")
        nb.add(self.tab_audit, text="审计与事件")
        nb.add(self.tab_api, text="AI 接口")
        self.build_dashboard()
        self.build_policy()
        self.build_officials()
        self.build_audit()
        self.build_api_tab()
        self.refresh_all()

    def build_top(self) -> None:
        top = ttk.Frame(self.root, style="Top.TFrame", padding=(18, 12))
        top.pack(fill="x")
        ttk.Label(top, text="卡尔星球 · 省级治理中枢", style="Title.TLabel").pack(side="left")
        right = ttk.Frame(top, style="Top.TFrame")
        right.pack(side="right")
        self.time_label = ttk.Label(right, text="", style="Sub.TLabel")
        self.time_label.pack(side="left", padx=12)
        ttk.Button(right, text="保存", style="Ghost.TButton", command=self.save).pack(side="left", padx=4)
        ttk.Button(right, text="新游戏", style="Danger.TButton", command=self.new_game).pack(side="left", padx=4)

    def card(self, parent: tk.Widget, title: str) -> tuple[ttk.Frame, ttk.Frame]:
        box = ttk.Frame(parent, style="Card.TFrame", padding=14)
        ttk.Label(box, text=title, style="CardTitle.TLabel").pack(anchor="w", pady=(0, 10))
        body = ttk.Frame(box, style="Card.TFrame")
        body.pack(fill="both", expand=True)
        return box, body

    def build_dashboard(self) -> None:
        self.dash = self.tab_dashboard
        resources, rb = self.card(self.dash, "财政与资源")
        resources.pack(fill="x", padx=12, pady=12)
        self.resource_vars = {}
        for i, key in enumerate(["财政储备", "粮食储备", "能源储备", "本月收入", "本月支出"]):
            cell = ttk.Frame(rb, style="Card.TFrame")
            cell.grid(row=0, column=i, padx=10, sticky="w")
            ttk.Label(cell, text=key, style="CardText.TLabel").pack()
            v = ttk.Label(cell, text="", style="Value.TLabel")
            v.pack(pady=4)
            self.resource_vars[key] = v

        mid = ttk.Frame(self.dash)
        mid.pack(fill="both", expand=True, padx=12)
        metrics, mb = self.card(mid, "核心指标")
        metrics.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.metric_bars = {}
        for i, name in enumerate(METRICS):
            row = ttk.Frame(mb, style="Card.TFrame")
            row.grid(row=i//2, column=i%2, sticky="ew", padx=8, pady=5)
            ttk.Label(row, text=name, style="CardText.TLabel", width=10).pack(side="left")
            bar = ttk.Progressbar(row, maximum=100, length=150)
            bar.pack(side="left", padx=8)
            val = ttk.Label(row, text="", style="CardText.TLabel", width=5)
            val.pack(side="left")
            self.metric_bars[name] = (bar, val)
        mb.columnconfigure(0, weight=1)
        mb.columnconfigure(1, weight=1)

        risks, rsb = self.card(mid, "风险与星际关系")
        risks.pack(side="right", fill="both", expand=True, padx=(8, 0))
        self.risk_bars = {}
        for i, name in enumerate(RISKS):
            row = ttk.Frame(rsb, style="Card.TFrame")
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=name, style="CardText.TLabel", width=12).pack(side="left")
            bar = ttk.Progressbar(row, maximum=100, length=150)
            bar.pack(side="left", padx=8)
            val = ttk.Label(row, text="", style="CardText.TLabel", width=5)
            val.pack(side="left")
            self.risk_bars[name] = (bar, val)
        self.relation_label = ttk.Label(rsb, text="", style="CardText.TLabel")
        self.relation_label.pack(anchor="w", pady=(12, 0))

        bottom, bb = self.card(self.dash, "本月治理简报")
        bottom.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.brief = scrolledtext.ScrolledText(bb, bg="#081424", fg="#cbd5e1", insertbackground="#cbd5e1", relief="flat", height=8, font=("Microsoft YaHei UI", 10))
        self.brief.pack(fill="both", expand=True)
        self.ai_status = ttk.Label(bb, text="AI 状态：未调用", style="CardText.TLabel")
        self.ai_status.pack(anchor="w", pady=(8, 0))

    def build_policy(self) -> None:
        p = self.tab_policy
        left, lb = self.card(p, "行政指令")
        left.pack(side="left", fill="both", expand=True, padx=12, pady=12)
        ttk.Label(lb, text="可直接输入，也可选择模板。数值由本地规则结算，AI 只负责简短润色。", style="CardText.TLabel").pack(anchor="w")
        self.edict = scrolledtext.ScrolledText(lb, bg="#081424", fg="#e5e7eb", insertbackground="#e5e7eb", relief="flat", height=10, font=("Microsoft YaHei UI", 10))
        self.edict.pack(fill="x", pady=10)
        row = ttk.Frame(lb, style="Card.TFrame")
        row.pack(fill="x")
        self.template_var = tk.StringVar(value=list(POLICY_TEMPLATES)[0])
        ttk.Combobox(row, textvariable=self.template_var, values=list(POLICY_TEMPLATES), state="readonly", width=18).pack(side="left")
        ttk.Button(row, text="插入模板", style="Ghost.TButton", command=self.insert_template).pack(side="left", padx=8)
        self.bypass_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="启用抽象风险通道", variable=self.bypass_var).pack(side="left", padx=8)
        ttk.Button(row, text="发布并结算", style="Primary.TButton", command=self.submit_policy).pack(side="right")

        right, rb = self.card(p, "政策队列与执行结果")
        right.pack(side="right", fill="both", expand=True, padx=(0, 12), pady=12)
        self.policy_tree = ttk.Treeview(rb, columns=("month", "name", "dept", "exec", "result"), show="headings")
        for col, text, width in [("month", "月份", 80), ("name", "政策", 130), ("dept", "牵头部门", 130), ("exec", "落实度", 80), ("result", "结果", 260)]:
            self.policy_tree.heading(col, text=text)
            self.policy_tree.column(col, width=width)
        self.policy_tree.pack(fill="both", expand=True)

    def build_officials(self) -> None:
        o = self.tab_officials
        top, tb = self.card(o, "官员档案与人事流程")
        top.pack(fill="x", padx=12, pady=12)
        ttk.Label(tb, text="所有任免、调动、晋升、借调、挂职、奖惩均进入流程；异常操作会留下审计痕迹。", style="CardText.TLabel").pack(anchor="w")
        btns = ttk.Frame(tb, style="Card.TFrame")
        btns.pack(fill="x", pady=10)
        ttk.Button(btns, text="正规任免/调动", style="Primary.TButton", command=lambda: self.official_action(False)).pack(side="left")
        ttk.Button(btns, text="风险操作（抽象）", style="Danger.TButton", command=lambda: self.official_action(True)).pack(side="left", padx=8)
        ttk.Button(btns, text="考核与审计", style="Ghost.TButton", command=self.audit_official).pack(side="left", padx=8)

        table, ab = self.card(o, "官员列表")
        table.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.official_tree = ttk.Treeview(ab, columns=("id", "name", "post", "level", "ability", "integrity", "performance", "pressure", "status"), show="headings")
        for col, text, width in [("id", "编号", 70), ("name", "姓名", 90), ("post", "职务", 180), ("level", "层级", 80), ("ability", "能力", 70), ("integrity", "廉洁", 70), ("performance", "政绩", 70), ("pressure", "压力", 70), ("status", "状态", 120)]:
            self.official_tree.heading(col, text=text)
            self.official_tree.column(col, width=width)
        self.official_tree.pack(fill="both", expand=True)

    def build_audit(self) -> None:
        a = self.tab_audit
        left, lb = self.card(a, "审计、处分与事件记录")
        left.pack(side="left", fill="both", expand=True, padx=12, pady=12)
        self.audit_text = scrolledtext.ScrolledText(lb, bg="#081424", fg="#cbd5e1", relief="flat", font=("Microsoft YaHei UI", 9))
        self.audit_text.pack(fill="both", expand=True)
        right, rb = self.card(a, "月度事件")
        right.pack(side="right", fill="both", expand=True, padx=(0, 12), pady=12)
        self.event_text = scrolledtext.ScrolledText(rb, bg="#081424", fg="#cbd5e1", relief="flat", font=("Microsoft YaHei UI", 9))
        self.event_text.pack(fill="both", expand=True)

    def build_api_tab(self) -> None:
        api = self.tab_api
        api_nb = ttk.Notebook(api)
        api_nb.pack(fill="both", expand=True, padx=12, pady=12)

        config_tab = ttk.Frame(api_nb)
        model_tab = ttk.Frame(api_nb)
        strategy_tab = ttk.Frame(api_nb)
        api_nb.add(config_tab, text="接口配置")
        api_nb.add(model_tab, text="模型选择")
        api_nb.add(strategy_tab, text="调用策略")

        left, lb = self.card(config_tab, "接口配置中心")
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.profile_var = tk.StringVar()
        self.base_var = tk.StringVar()
        self.key_var = tk.StringVar()
        self.model_var = tk.StringVar()
        self.timeout_var = tk.IntVar(value=20)
        fields = [("配置名称", self.profile_var), ("Base URL", self.base_var), ("API Key", self.key_var), ("模型名", self.model_var)]
        for i, (label, var) in enumerate(fields):
            ttk.Label(lb, text=label, style="CardText.TLabel").grid(row=i, column=0, sticky="w", pady=7)
            show = "*" if label == "API Key" else ""
            ttk.Entry(lb, textvariable=var, width=48, show=show).grid(row=i, column=1, pady=7)
        ttk.Label(lb, text="超时秒数", style="CardText.TLabel").grid(row=4, column=0, sticky="w", pady=7)
        ttk.Spinbox(lb, from_=5, to=120, textvariable=self.timeout_var, width=10).grid(row=4, column=1, sticky="w")
        btns = ttk.Frame(lb, style="Card.TFrame")
        btns.grid(row=5, column=0, columnspan=2, pady=14)
        ttk.Button(btns, text="保存配置", style="Primary.TButton", command=self.save_profile).pack(side="left")
        ttk.Button(btns, text="测试连接", style="Ghost.TButton", command=self.test_profile).pack(side="left", padx=8)
        ttk.Button(btns, text="设为当前", style="Ghost.TButton", command=self.set_active).pack(side="left")
        ttk.Button(btns, text="删除", style="Danger.TButton", command=self.delete_profile).pack(side="left", padx=8)

        right, rb = self.card(config_tab, "已保存接口")
        right.pack(side="right", fill="both", expand=True, padx=(8, 0))
        self.profile_tree = ttk.Treeview(rb, columns=("name", "base", "model", "active"), show="headings")
        for col, text, width in [("name", "名称", 130), ("base", "Base URL", 260), ("model", "模型", 150), ("active", "当前", 70)]:
            self.profile_tree.heading(col, text=text)
            self.profile_tree.column(col, width=width)
        self.profile_tree.pack(fill="both", expand=True)
        ttk.Button(rb, text="载入选中配置", style="Ghost.TButton", command=self.load_profile).pack(pady=10)
        self.api_status = ttk.Label(rb, text="", style="CardText.TLabel", wraplength=360)
        self.api_status.pack(anchor="w")

        model_box, mb = self.card(model_tab, "模型调用选项")
        model_box.pack(fill="both", expand=True)
        ttk.Label(mb, text="选择当前接口使用的模型。保存后，游戏每次结算只调用这一个模型。", style="CardText.TLabel").pack(anchor="w")
        self.model_choice_var = tk.StringVar()
        self.model_list = ttk.Combobox(mb, textvariable=self.model_choice_var, values=["deepseek-chat", "deepseek-reasoner"], state="readonly", width=32)
        self.model_list.pack(anchor="w", pady=12)
        ttk.Button(mb, text="应用模型选择", style="Primary.TButton", command=self.apply_model_choice).pack(anchor="w")
        ttk.Label(mb, text="说明：deepseek-chat 更省 Token、响应更快；deepseek-reasoner 推理更强，但耗时和消耗通常更高。", style="CardText.TLabel", wraplength=620).pack(anchor="w", pady=14)
        self.model_status = ttk.Label(mb, text="当前模型：未选择", style="CardText.TLabel")
        self.model_status.pack(anchor="w")

        strategy_box, sb = self.card(strategy_tab, "调用策略")
        strategy_box.pack(fill="both", expand=True)
        self.ai_enabled_var = tk.BooleanVar(value=self.state.get("ai_enabled", True))
        self.call_mode_var = tk.StringVar(value=self.state.get("call_mode", "后台异步"))
        self.tokens_var = tk.StringVar(value=self.state.get("token_mode", "极简"))
        ttk.Checkbutton(sb, text="启用 AI 润色（关闭后只保留本地结算）", variable=self.ai_enabled_var, command=self.save_strategy).pack(anchor="w", pady=8)
        ttk.Label(sb, text="调用方式", style="CardText.TLabel").pack(anchor="w", pady=(12, 4))
        ttk.Combobox(sb, textvariable=self.call_mode_var, values=["后台异步", "同步等待"], state="readonly", width=18).pack(anchor="w")
        ttk.Label(sb, text="Token 模式", style="CardText.TLabel").pack(anchor="w", pady=(12, 4))
        ttk.Combobox(sb, textvariable=self.tokens_var, values=["极简", "标准", "详细"], state="readonly", width=18).pack(anchor="w")
        ttk.Button(sb, text="保存调用策略", style="Primary.TButton", command=self.save_strategy).pack(anchor="w", pady=16)
        ttk.Label(sb, text="极简模式只传月份、资源、指标、风险、政策摘要和输出限制；AI 不参与数值计算。", style="CardText.TLabel", wraplength=620).pack(anchor="w")

    def show_api_center(self) -> None:
        self.enter_game()
        for child in self.root.winfo_children():
            if isinstance(child, ttk.Notebook):
                child.select(4)

    def refresh_all(self) -> None:
        s = self.state
        self.time_label.config(text=f"第 {s['year']} 年 {s['month']} 月｜{s['difficulty']}｜第 {s['turn']} 回合")
        for k, v in self.resource_vars.items():
            if k == "本月收入":
                val = money(s["income"])
            elif k == "本月支出":
                val = money(s["expense"])
            else:
                val = money(s[k])
            v.config(text=val)
        for name, (bar, val) in self.metric_bars.items():
            bar["value"] = s["metrics"][name]
            val.config(text=s["metrics"][name])
        for name, (bar, val) in self.risk_bars.items():
            bar["value"] = s["risks"][name]
            val.config(text=s["risks"][name])
        self.relation_label.config(text=f"伟大的 6777：{s['relationship_6777']}")
        self.brief.delete("1.0", "end")
        if s["reports"]:
            self.brief.insert("end", s["reports"][-1])
        else:
            self.brief.insert("end", "欢迎进入卡尔星球。先选择一条政策，或在“官员与流程”中开展人事管理。")
        if hasattr(self, "ai_status"):
            active_name = self.configs.get("active")
            active = next((p for p in self.configs.get("profiles", []) if p.get("name") == active_name), None)
            if self.ai_pending:
                self.ai_status.config(text="AI 状态：正在后台生成简报……")
            elif not s.get("ai_enabled"):
                self.ai_status.config(text="AI 状态：已关闭，使用本地规则结算。")
            elif not active:
                self.ai_status.config(text="AI 状态：已启用，但还没有选择当前接口。")
            elif not active.get("api_key") or not active.get("model"):
                self.ai_status.config(text="AI 状态：接口信息不完整，请检查 API Key 和模型名。")
            else:
                self.ai_status.config(text=f"AI 状态：已启用，当前模型 {active.get('model')}，等待下一次政策结算。")
        self.refresh_policy()
        self.refresh_officials()
        self.refresh_audit()
        self.refresh_profiles()

    def refresh_policy(self) -> None:
        self.policy_tree.delete(*self.policy_tree.get_children())
        for p in self.state["policies"][-30:]:
            self.policy_tree.insert("", "end", values=(p["month"], p["template"], p["dept"], p.get("execution", "-"), p.get("reason", "")))

    def refresh_officials(self) -> None:
        self.official_tree.delete(*self.official_tree.get_children())
        for o in self.state["officials"]:
            self.official_tree.insert("", "end", values=(o["id"], o["name"], o["post"], o["level"], o["ability"], o["integrity"], o["performance"], o["pressure"], o["status"]))

    def refresh_audit(self) -> None:
        self.audit_text.delete("1.0", "end")
        for item in self.state["audit_logs"][-80:]:
            self.audit_text.insert("end", f"[{item['time']}] {item['text']}\n")
        self.event_text.delete("1.0", "end")
        for e in self.state["events"][-30:]:
            self.event_text.insert("end", f"[{e['time']}] {e['name']}\n{e['desc']}\n\n")

    def refresh_profiles(self) -> None:
        self.profile_tree.delete(*self.profile_tree.get_children())
        for p in self.configs.get("profiles", []):
            active = "是" if p.get("name") == self.configs.get("active") else ""
            self.profile_tree.insert("", "end", values=(p.get("name"), p.get("base_url"), p.get("model"), active))
        active_name = self.configs.get("active")
        active = next((p for p in self.configs.get("profiles", []) if p.get("name") == active_name), None)
        current_model = active.get("model", "") if active else ""
        if hasattr(self, "model_choice_var"):
            self.model_choice_var.set(current_model)
        if hasattr(self, "model_status"):
            self.model_status.config(text=f"当前模型：{current_model or '未选择'}")
        if hasattr(self, "ai_enabled_var"):
            self.ai_enabled_var.set(self.state.get("ai_enabled", True))
        if hasattr(self, "call_mode_var"):
            self.call_mode_var.set(self.state.get("call_mode", "后台异步"))
        if hasattr(self, "tokens_var"):
            self.tokens_var.set(self.state.get("token_mode", "极简"))

    def apply_model_choice(self) -> None:
        name = self.configs.get("active")
        profile = next((p for p in self.configs.get("profiles", []) if p.get("name") == name), None)
        if not profile:
            messagebox.showwarning("提示", "请先保存并选择一个接口配置。")
            return
        model = self.model_choice_var.get().strip()
        if not model:
            messagebox.showwarning("提示", "请选择模型。")
            return
        profile["model"] = model
        save_json(CONFIG_PATH, self.configs)
        self.model_var.set(model)
        self.refresh_profiles()
        self.api_status.config(text=f"已将 {name} 的模型切换为 {model}。")

    def save_strategy(self) -> None:
        self.state["ai_enabled"] = bool(self.ai_enabled_var.get())
        self.state["call_mode"] = self.call_mode_var.get()
        self.state["token_mode"] = self.tokens_var.get()
        self.configs["ai_enabled"] = self.state["ai_enabled"]
        self.configs["call_mode"] = self.state["call_mode"]
        self.configs["token_mode"] = self.state["token_mode"]
        save_json(CONFIG_PATH, self.configs)
        self.save(silent=True)
        self.refresh_all()
        self.api_status.config(text="调用策略已保存。")

    def insert_template(self) -> None:
        name = self.template_var.get()
        cfg = POLICY_TEMPLATES[name]
        self.edict.delete("1.0", "end")
        self.edict.insert("1.0", f"【{name}】\n牵头部门：{cfg['dept']}\n配合部门：{'、'.join(cfg['support'])}\n预算：{money(cfg['cost'])}\n目标：提升{cfg['focus']}。\n执行要求：明确市县乡任务、完成时限、考核指标和审计节点。")

    def submit_policy(self) -> None:
        if self.busy:
            return
        text = self.edict.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("提示", "请先输入行政指令。")
            return
        policy = parse_policy(text)
        bypass = self.bypass_var.get()
        result = local_execute(self.state, policy, bypass)
        if not result["ok"]:
            self.state["audit_logs"].append({"time": f"{self.state['year']}-{self.state['month']}", "text": result["reason"]})
            self.refresh_all()
            messagebox.showinfo("执行受限", result["reason"])
            return
        income, expense = monthly_settlement(self.state)
        event = choose_event(self.state)
        report = (
            f"【{self.state['year']}年{self.state['month']}月治理简报】\n"
            f"政策：{policy['template']}；牵头：{policy['dept']}；落实度：{result['execution']}%。\n"
            f"财政：收入{money(income)}，支出{money(expense)}，结余{money(self.state['fiscal'])}。\n"
            f"事件：{event['name']}。{event['desc']}\n"
            f"变化：{self.format_changes(result['changes'])}。\n"
        )
        if bypass:
            report += "风险提示：本次操作留下异常记录，审计、举报或巡视可能在后续月份触发调查。\n"
        report += "AI 润色：正在生成……\n"
        self.state["policies"].append({"month": f"{self.state['year']}-{self.state['month']}", **policy, **result})
        self.state["events"].append({"time": f"{self.state['year']}-{self.state['month']}", **event})
        self.state["reports"].append(report)
        self.state["audit_logs"].append({"time": f"{self.state['year']}-{self.state['month']}", "text": f"发布{policy['template']}，落实度{result['execution']}%。"})
        next_month(self.state)
        self.save(silent=True)
        self.refresh_all()
        self.start_ai_polish(policy, result, event)

    def start_ai_polish(self, policy: dict[str, Any], result: dict[str, Any], event: dict[str, Any]) -> None:
        if not self.state.get("ai_enabled", True):
            if self.state["reports"]:
                self.state["reports"][-1] = self.state["reports"][-1].replace("AI 润色：正在生成……", "AI 润色：已关闭，仅保留本地结算结果。")
            self.ai_status.config(text="AI 状态：已关闭。")
            self.save(silent=True)
            self.refresh_all()
            return
        if self.ai_pending:
            self.ai_status.config(text="AI 状态：上一次请求仍在处理，本次跳过。")
            return
        self.ai_pending = True
        self.ai_status.config(text="AI 状态：正在生成简报……")

        def worker() -> None:
            text, error = ai_polish(self.state, policy, result, event)
            self.root.after(0, lambda: self.finish_ai_polish(text, error))

        if self.state.get("call_mode") == "同步等待":
            self.root.update_idletasks()
            text, error = ai_polish(self.state, policy, result, event)
            self.finish_ai_polish(text, error)
        else:
            threading.Thread(target=worker, daemon=True).start()

    def finish_ai_polish(self, text: str, error: str) -> None:
        self.ai_pending = False
        if not self.state["reports"]:
            self.ai_status.config(text="AI 状态：没有可更新的简报。")
            return
        if text:
            self.state["reports"][-1] = self.state["reports"][-1].replace("AI 润色：正在生成……", f"AI 润色：{text}")
            self.ai_status.config(text="AI 状态：生成成功。")
        else:
            self.state["reports"][-1] = self.state["reports"][-1].replace("AI 润色：正在生成……", f"AI 润色：未生成。{error}")
            self.ai_status.config(text=f"AI 状态：失败。{error}")
        self.save(silent=True)
        self.refresh_all()

    def format_changes(self, changes: dict[str, int]) -> str:
        if not changes:
            return "无显著数值变化"
        return "；".join(f"{k}{'+' if v > 0 else ''}{v}" for k, v in changes.items())

    def official_action(self, risky: bool) -> None:
        selected = self.official_tree.selection()
        if not selected:
            messagebox.showwarning("提示", "请先选择一名官员。")
            return
        oid = self.official_tree.item(selected[0], "values")[0]
        official = next((x for x in self.state["officials"] if x["id"] == oid), None)
        if not official:
            return
        if risky:
            if not messagebox.askyesno("风险确认", "这是虚构游戏中的抽象风险通道。\n只记录风险、审计和处分后果，不提供现实操作方法。是否继续？"):
                return
            official["integrity"] = clamp(official["integrity"] - random.randint(8, 16))
            official["pressure"] = clamp(official["pressure"] + random.randint(8, 15))
            official["violations"].append(f"{self.state['year']}-{self.state['month']}：异常人事操作记录")
            self.state["risks"]["腐败风险"] = clamp(self.state["risks"]["腐败风险"] + random.randint(4, 8))
            self.state["risks"]["执行偏差"] = clamp(self.state["risks"]["执行偏差"] + random.randint(3, 6))
            self.state["audit_logs"].append({"time": f"{self.state['year']}-{self.state['month']}", "text": f"{official['name']}出现异常人事操作痕迹，已进入审计观察名单。"})
        else:
            if official["tenure"] < 1 and random.random() < 0.35:
                messagebox.showinfo("流程限制", "任期未满且缺少岗位空缺或组织调整依据，暂不能完成调动。")
                return
            official["tenure"] = 0
            official["post"] = official["post"] + "（新任）"
            official["performance"] = clamp(official["performance"] + random.randint(1, 4))
            official["history"].append(f"{self.state['year']}-{self.state['month']}：完成考察、审议、公示、任命和备案。")
            self.state["audit_logs"].append({"time": f"{self.state['year']}-{self.state['month']}", "text": f"{official['name']}的任免/调动已完成考察、审议、公示和备案。"})
        self.save(silent=True)
        self.refresh_all()

    def audit_official(self) -> None:
        selected = self.official_tree.selection()
        if not selected:
            messagebox.showwarning("提示", "请先选择一名官员。")
            return
        oid = self.official_tree.item(selected[0], "values")[0]
        official = next((x for x in self.state["officials"] if x["id"] == oid), None)
        if not official:
            return
        if official["violations"]:
            official["status"] = "接受调查"
            official["integrity"] = clamp(official["integrity"] - 10)
            self.state["risks"]["腐败风险"] = clamp(self.state["risks"]["腐败风险"] + 3)
            self.state["audit_logs"].append({"time": f"{self.state['year']}-{self.state['month']}", "text": f"{official['name']}被启动审计调查，相关岗位暂由副职代理。"})
        else:
            official["performance"] = clamp(official["performance"] + random.randint(1, 3))
            official["audit"] = "未发现异常"
            self.state["audit_logs"].append({"time": f"{self.state['year']}-{self.state['month']}", "text": f"{official['name']}完成例行考核与审计，未发现异常。"})
        self.save(silent=True)
        self.refresh_all()

    def save(self, silent: bool = False) -> None:
        save_json(SAVE_PATH, self.state)
        if not silent:
            messagebox.showinfo("已保存", "治理进度已保存。")

    def new_game(self) -> None:
        if messagebox.askyesno("确认", "确定开启新游戏？当前存档会被覆盖。"):
            self.state = default_state()
            has_active_profile = bool(self.configs.get("active")) and any(
                p.get("name") == self.configs.get("active") for p in self.configs.get("profiles", [])
            )
            self.state["ai_enabled"] = self.configs.get("ai_enabled", has_active_profile)
            self.state["ai_profile"] = self.configs.get("active", "")
            self.state["token_mode"] = self.configs.get("token_mode", "极简")
            self.state["call_mode"] = self.configs.get("call_mode", "后台异步")
            self.save(silent=True)
            self.refresh_all()

    def save_profile(self) -> None:
        name = self.profile_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "请填写配置名称。")
            return
        profile = {
            "name": name,
            "base_url": self.base_var.get().strip().rstrip("/"),
            "api_key": self.key_var.get().strip(),
            "model": self.model_var.get().strip(),
            "timeout": int(self.timeout_var.get()),
        }
        profiles = self.configs.setdefault("profiles", [])
        profiles = [p for p in profiles if p.get("name") != name]
        profiles.append(profile)
        self.configs["profiles"] = profiles
        self.configs["token_mode"] = self.tokens_var.get()
        if not self.configs.get("active"):
            self.configs["active"] = name
        save_json(CONFIG_PATH, self.configs)
        self.state["token_mode"] = self.tokens_var.get()
        self.configs["token_mode"] = self.tokens_var.get()
        self.refresh_profiles()
        self.api_status.config(text="配置已保存到本地。API Key 不会写入代码或上传仓库。")

    def load_profile(self) -> None:
        sel = self.profile_tree.selection()
        if not sel:
            return
        name = self.profile_tree.item(sel[0], "values")[0]
        p = next((x for x in self.configs["profiles"] if x["name"] == name), None)
        if not p:
            return
        self.profile_var.set(p.get("name", ""))
        self.base_var.set(p.get("base_url", ""))
        self.key_var.set(p.get("api_key", ""))
        self.model_var.set(p.get("model", ""))
        self.timeout_var.set(p.get("timeout", 20))

    def set_active(self) -> None:
        sel = self.profile_tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先选择配置。")
            return
        name = self.profile_tree.item(sel[0], "values")[0]
        self.configs["active"] = name
        self.configs["ai_enabled"] = True
        self.state["ai_enabled"] = True
        self.state["ai_profile"] = name
        save_json(CONFIG_PATH, self.configs)
        self.save(silent=True)
        self.refresh_all()
        self.api_status.config(text=f"当前接口：{name}。AI 仅用于简短润色，不参与数值计算。")

    def delete_profile(self) -> None:
        sel = self.profile_tree.selection()
        if not sel:
            return
        name = self.profile_tree.item(sel[0], "values")[0]
        self.configs["profiles"] = [p for p in self.configs["profiles"] if p.get("name") != name]
        if self.configs.get("active") == name:
            self.configs["active"] = ""
            self.configs["ai_enabled"] = False
            self.state["ai_enabled"] = False
        save_json(CONFIG_PATH, self.configs)
        self.save(silent=True)
        self.refresh_all()

    def test_profile(self) -> None:
        if OpenAI is None:
            messagebox.showerror("依赖缺失", "请先安装 openai：pip install openai")
            return
        base = self.base_var.get().strip().rstrip("/")
        key = self.key_var.get().strip()
        model = self.model_var.get().strip()
        if not base or not key or not model:
            messagebox.showwarning("提示", "请填写 Base URL、API Key 和模型名。")
            return
        self.api_status.config(text="正在测试连接……")

        def worker() -> None:
            try:
                client = OpenAI(api_key=key, base_url=base, timeout=int(self.timeout_var.get()))
                resp = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": "ping"}],
                    max_tokens=8,
                    temperature=0,
                )
                text = resp.choices[0].message.content or "连接成功"
                self.root.after(0, lambda: self.api_status.config(text=f"测试成功：{text[:40]}"))
            except Exception as e:
                self.root.after(0, lambda: self.api_status.config(text=f"测试失败：{str(e)[:180]}"))

        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
#（注：内容由AI生成）
