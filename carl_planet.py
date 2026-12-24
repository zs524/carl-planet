"""
《卡尔星球》第一版可运行原型
月度宏观治理 + 自由行政指令 + AI 推演 + 存档/读档 + 无尽模式

运行：
    pip install openai
    python carl_planet.py

首次运行会要求填写 API 地址、API Key 和模型名。
配置保存在 carl_config.json；游戏存档保存在 carl_save.json。
"""

import json
import os
import random
import sys
from copy import deepcopy
from datetime import datetime

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "carl_config.json")
SAVE_PATH = os.path.join(BASE_DIR, "carl_save.json")

DEPARTMENTS = [
    "国家发展委员会",
    "财政部",
    "民政部",
    "卫生健康委员会",
    "教育部",
    "工业与科技部",
    "农业与食品部",
    "生态环境部",
    "公共安全部",
    "星际事务委员会",
]

TEMPLATES = {
    "民生保障": """【行政指令】
主题：
目标：
牵头部门：民政部
配合部门：财政部、国家发展委员会
预算或资源：
执行期限：
覆盖人群或地区：
实施方式：
监督与考核：
预期效果：
潜在风险：""",

    "经济财政": """【行政指令】
主题：
目标：
牵头部门：财政部
配合部门：国家发展委员会、工业与科技部
预算或资源：
执行期限：
覆盖人群或地区：
实施方式：
监督与考核：
预期效果：
潜在风险：""",

    "产业科技": """【行政指令】
主题：
目标：
牵头部门：工业与科技部
配合部门：财政部、教育部、国家发展委员会
预算或资源：
执行期限：
覆盖人群或地区：
实施方式：
监督与考核：
预期效果：
潜在风险：""",

    "农业生态": """【行政指令】
主题：
目标：
牵头部门：农业与食品部
配合部门：生态环境部、财政部、国家发展委员会
预算或资源：
执行期限：
覆盖人群或地区：
实施方式：
监督与考核：
预期效果：
潜在风险：""",

    "公共安全": """【行政指令】
主题：
目标：
牵头部门：公共安全部
配合部门：财政部、民政部、卫生健康委员会
预算或资源：
执行期限：
覆盖人群或地区：
实施方式：
监督与考核：
预期效果：
潜在风险：""",

    "星际事务": """【行政指令】
主题：
目标：
牵头部门：星际事务委员会
配合部门：工业与科技部、财政部、公共安全部
预算或资源：
执行期限：
接触对象：伟大的 6777
实施方式：
安全审查：
预期效果：
潜在风险：""",
}

EVENTS = [
    {
        "name": "青年就业压力上升",
        "type": "民生",
        "description": "部分青年群体就业周期延长，社会对职业培训和岗位创造的需求增加。",
        "effects": {"民生满意度": -2, "就业率": -3},
        "risk": {"官僚主义": 1},
    },
    {
        "name": "能源价格波动",
        "type": "经济",
        "description": "国际能源供应链出现波动，工业成本和居民用能支出上升。",
        "effects": {"财政储备": -300000000, "产业实力": -2},
        "risk": {"通胀压力": 3},
    },
    {
        "name": "粮食储备预警",
        "type": "农业",
        "description": "部分地区粮食库存低于安全线，需要加强储备和调运。",
        "effects": {"粮食储备": -80000000},
        "risk": {"债务风险": 1},
    },
    {
        "name": "极端气候灾害",
        "type": "公共安全",
        "description": "极端天气造成基础设施受损，应急救援和灾后重建压力增加。",
        "effects": {"财政储备": -500000000, "公共安全指数": -4, "民生满意度": -2},
        "risk": {"债务风险": 2},
    },
    {
        "name": "重大科研突破",
        "type": "科技",
        "description": "科研团队在能源、材料或智能系统领域取得阶段性突破。",
        "effects": {"科技水平": 4, "产业实力": 2},
        "risk": {},
    },
    {
        "name": "医疗资源挤兑",
        "type": "民生",
        "description": "重点城市医疗资源紧张，基层诊疗能力仍需加强。",
        "effects": {"民生满意度": -3, "人口健康指数": -2},
        "risk": {"官僚主义": 1},
    },
    {
        "name": "地方执行偏差",
        "type": "行政",
        "description": "部分地区在政策落地中出现一刀切、数据美化或执行滞后。",
        "effects": {"行政效率": -3, "社会公平指数": -1},
        "risk": {"官僚主义": 3, "腐败风险": 2},
    },
    {
        "name": "伟大的 6777 发送未知信号",
        "type": "星际",
        "description": "深空监测系统捕获来自伟大的 6777 的规律信号。信号内容尚未完成解析。",
        "effects": {"科技水平": 1},
        "risk": {"星际接触风险": 3},
    },
    {
        "name": "伟大的 6777 提出技术交换",
        "type": "星际",
        "description": "伟大的 6777 提出以先进能源技术交换卡尔星球的资源、数据或长期合作承诺。",
        "effects": {"科技水平": 3},
        "risk": {"星际接触风险": 4, "债务风险": 1},
    },
]

SYSTEM_PROMPT = """
你是《卡尔星球》的宏观治理推演引擎。
玩家是卡尔理想主席，负责发布行政指令。

你的任务：
1. 解析指令目标、牵头部门、配合部门、资源需求、期限、受益群体和风险。
2. 判断指令是否可行。若财政、粮食、能源、行政能力或政策条件不足，应给出部分执行、暂缓或驳回。
3. 生成部门反馈、社会反应、执行结果和后续风险。
4. 给出建议数值变化，但不要虚构精确到不合理的结果。
5. 伟大的 6777 是神秘高级外星文明，只作为特殊事件和星际变量出现，不能代替玩家决策。
6. 所有输出必须是合法 JSON，不要输出 JSON 外的解释。

JSON 结构：
{
  "指令摘要": "简短概括",
  "指令类型": "民生保障/经济财政/产业科技/农业生态/公共安全/星际事务/其他",
  "牵头部门": ["部门名称"],
  "配合部门": ["部门名称"],
  "可行性": "可行/部分可行/条件不足/驳回",
  "执行结果": "政策如何落地",
  "部门反馈": "牵头部门和配合部门的意见",
  "社会反应": "民众、企业、地方或舆论反应",
  "资源消耗": {
    "财政储备": 0,
    "粮食储备": 0,
    "能源储备": 0
  },
  "数值变化": {
    "民生满意度": 0,
    "社会公平指数": 0,
    "就业率": 0,
    "人口健康指数": 0,
    "教育发展指数": 0,
    "产业实力": 0,
    "科技水平": 0,
    "生态指数": 0,
    "公共安全指数": 0,
    "行政效率": 0
  },
  "风险变化": {
    "债务风险": 0,
    "通胀压力": 0,
    "官僚主义": 0,
    "腐败风险": 0,
    "地方执行偏差": 0,
    "星际接触风险": 0
  },
  "后续事件": "可能在未来月份出现的问题或机会"
}

数值变化只能使用整数。若指令被驳回，资源消耗和数值变化应尽量为 0，除非存在明确的行政成本。
"""


def default_state():
    return {
        "year": 1,
        "month": 1,
        "turn": 1,
        "fiscal": 12000000000,
        "monthly_income": 1800000000,
        "monthly_expense": 1500000000,
        "food": 500000000,
        "energy": 300000000,
        "metrics": {
            "民生满意度": 62,
            "社会公平指数": 58,
            "就业率": 72,
            "人口健康指数": 65,
            "教育发展指数": 60,
            "产业实力": 64,
            "科技水平": 55,
            "生态指数": 57,
            "公共安全指数": 66,
            "行政效率": 61,
        },
        "risks": {
            "债务风险": 20,
            "通胀压力": 18,
            "官僚主义": 25,
            "腐败风险": 15,
            "地方执行偏差": 20,
            "星际接触风险": 5,
        },
        "departments": {
            name: {
                "budget": 0,
                "capacity": random.randint(55, 75),
                "support": random.randint(50, 75),
                "status": "正常运行",
            }
            for name in DEPARTMENTS
        },
        "history": [],
        "milestones": [],
        "relationship_6777": "未接触",
    }


def load_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_config(config):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def load_game():
    if os.path.exists(SAVE_PATH):
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def save_game(state):
    with open(SAVE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def clamp(value, low, high):
    return max(low, min(high, value))


def apply_delta(target, changes, low=None, high=None):
    for key, delta in changes.items():
        if key not in target or not isinstance(delta, int):
            continue
        target[key] += delta
        if low is not None:
            target[key] = max(low, target[key])
        if high is not None:
            target[key] = min(high, target[key])


def format_number(value):
    if abs(value) >= 100000000:
        return f"{value / 100000000:.2f}亿"
    if abs(value) >= 10000:
        return f"{value / 10000:.2f}万"
    return str(value)


def print_state(state):
    print("\n" + "=" * 64)
    print(f"卡尔星球 | 第 {state['year']} 年 {state['month']} 月 | 第 {state['turn']} 回合")
    print("=" * 64)
    print(f"财政储备：{format_number(state['fiscal'])}")
    print(f"月收入/支出：{format_number(state['monthly_income'])} / {format_number(state['monthly_expense'])}")
    print(f"粮食储备：{format_number(state['food'])}    能源储备：{format_number(state['energy'])}")
    print("-" * 64)
    for key, value in state["metrics"].items():
        print(f"{key}：{value}")
    print("-" * 64)
    risk_text = "，".join(f"{k} {v}" for k, v in state["risks"].items())
    print(f"风险：{risk_text}")
    print(f"伟大的 6777 关系：{state['relationship_6777']}")


def choose_event(state):
    # 星际事件在早期降低概率，避免每回合都出现。
    pool = []
    for event in EVENTS:
        weight = 1
        if event["type"] == "星际":
            weight = 0.25 if state["turn"] < 3 else 0.6
        pool.append((event, weight))

    total = sum(weight for _, weight in pool)
    roll = random.random() * total
    current = 0
    for event, weight in pool:
        current += weight
        if roll <= current:
            return deepcopy(event)
    return deepcopy(pool[-1][0])


def apply_event(state, event):
    apply_delta(state["metrics"], event.get("effects", {}), 0, 100)
    apply_delta(state["risks"], event.get("risk", {}), 0, 100)

    for resource in ("财政储备", "粮食储备", "能源储备"):
        if resource in event.get("effects", {}):
            state[resource] = max(0, state[resource] + event["effects"][resource])

    if event["type"] == "星际":
        if "信号" in event["name"]:
            state["relationship_6777"] = "已收到信号"
        elif "交换" in event["name"]:
            state["relationship_6777"] = "技术交换谈判中"

    return event


def monthly_settlement(state):
    # 基础收支：收入受产业和就业影响，支出随人口、民生和行政规模增加。
    income_factor = 0.85 + state["metrics"]["产业实力"] / 250 + state["metrics"]["就业率"] / 500
    expense_factor = 0.9 + state["metrics"]["民生满意度"] / 500 + state["risks"]["官僚主义"] / 500

    income = int(state["monthly_income"] * income_factor)
    expense = int(state["monthly_expense"] * expense_factor)

    state["fiscal"] = max(0, state["fiscal"] + income - expense)
    state["food"] = max(0, state["food"] - int(80000000 * (0.8 + state["metrics"]["人口健康指数"] / 300)))
    state["energy"] = max(0, state["energy"] - int(45000000 * (0.8 + state["metrics"]["产业实力"] / 300)))

    # 自然变化：风险过高会拖累指标。
    if state["risks"]["债务风险"] > 65:
        state["metrics"]["民生满意度"] = clamp(state["metrics"]["民生满意度"] - 1, 0, 100)
    if state["risks"]["官僚主义"] > 65:
        state["metrics"]["行政效率"] = clamp(state["metrics"]["行政效率"] - 1, 0, 100)
    if state["risks"]["通胀压力"] > 65:
        state["metrics"]["社会公平指数"] = clamp(state["metrics"]["社会公平指数"] - 1, 0, 100)

    # 低民生和低就业会缓慢增加社会风险。
    if state["metrics"]["民生满意度"] < 35:
        state["risks"]["地方执行偏差"] = clamp(state["risks"]["地方执行偏差"] + 1, 0, 100)
    if state["metrics"]["就业率"] < 45:
        state["risks"]["官僚主义"] = clamp(state["risks"]["官僚主义"] + 1, 0, 100)

    return income, expense


def call_ai(state, edict, config):
    if OpenAI is None:
        raise RuntimeError("未安装 openai 库，请运行 pip install openai")

    client = OpenAI(
        api_key=config["api_key"],
        base_url=config["base_url"],
    )

    user_content = json.dumps(
        {
            "当前时间": f"第{state['year']}年{state['month']}月",
            "财政储备": state["fiscal"],
            "粮食储备": state["food"],
            "能源储备": state["energy"],
            "核心指标": state["metrics"],
            "风险": state["risks"],
            "部门状态": state["departments"],
            "伟大的6777关系": state["relationship_6777"],
            "玩家行政指令": edict,
        },
        ensure_ascii=False,
        indent=2,
    )

    response = client.chat.completions.create(
        model=config["model"],
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        temperature=0.75,
        response_format={"type": "json_object"},
    )

    return json.loads(response.choices[0].message.content)


def validate_and_apply(state, result):
    # 资源消耗校验：若财政不足，不允许直接扣成负数。
    cost = result.get("资源消耗", {})
    for resource, key in [
        ("财政储备", "财政储备"),
        ("粮食储备", "粮食储备"),
        ("能源储备", "能源储备"),
    ]:
        amount = cost.get(resource, 0)
        if not isinstance(amount, int) or amount < 0:
            amount = 0
        if amount > state[key]:
            # 资源不足时，只扣除现有资源，并把可行性降为部分可行。
            amount = state[key]
            result["可行性"] = "部分可行"
            result["执行结果"] += "\n由于资源不足，政策只能分阶段实施。"
        state[key] -= amount

    apply_delta(state["metrics"], result.get("数值变化", {}), 0, 100)
    apply_delta(state["risks"], result.get("风险变化", {}), 0, 100)

    # 部门支持度简单变化。
    for dept in result.get("牵头部门", []) + result.get("配合部门", []):
        if dept in state["departments"]:
            state["departments"][dept]["support"] = clamp(
                state["departments"][dept]["support"] + random.randint(-3, 3), 0, 100
            )

    return result


def next_month(state):
    state["month"] += 1
    if state["month"] > 12:
        state["month"] = 1
        state["year"] += 1
    state["turn"] += 1


def record_history(state, edict, result, event, income, expense):
    state["history"].append(
        {
            "时间": f"第{state['year']}年{state['month']}月",
            "指令": edict,
            "AI结果": result,
            "随机事件": event,
            "月度收入": income,
            "月度支出": expense,
            "记录时间": datetime.now().isoformat(timespec="seconds"),
        }
    )
    # 只保留最近 50 条，避免存档无限膨胀。
    state["history"] = state["history"][-50:]


def check_milestones(state):
    milestones = [
        ("全民基础医疗覆盖", state["metrics"]["人口健康指数"] >= 85),
        ("保障性住房体系初步建成", state["metrics"]["民生满意度"] >= 80),
        ("粮食安全稳定", state["food"] >= 500000000 and state["metrics"]["民生满意度"] >= 70),
        ("科技进入星际交流阶段", state["metrics"]["科技水平"] >= 85),
        ("社会公平达到较高水平", state["metrics"]["社会公平指数"] >= 85),
        ("与伟大的 6777 建立正式接触", state["relationship_6777"] in ["技术交换谈判中", "正式合作", "建立外交关系"]),
    ]

    for name, reached in milestones:
        if reached and name not in state["milestones"]:
            state["milestones"].append(name)
            print(f"\n【里程碑达成】{name}")


def setup_config():
    config = load_config()
    print("首次运行，请配置 AI 接口。")
    config["base_url"] = input(f"API Base URL（默认 {config.get('base_url', 'https://api.deepseek.com')}）：").strip() or "https://api.deepseek.com"
    config["api_key"] = input("API Key：").strip()
    config["model"] = input(f"模型名（默认 {config.get('model', 'deepseek-chat')}）：").strip() or "deepseek-chat"
    save_config(config)
    return config


def show_help():
    print(
        """
可用命令：
  直接输入文字：发布行政指令
  /template：查看行政指令模板
  /status：查看当前状态
  /save：手动保存
  /load：读取存档
  /history：查看最近治理记录
  /help：显示帮助
  /exit：保存并退出
        """
    )


def main():
    config = load_config()
    if not config.get("api_key"):
        config = setup_config()

    state = load_game()
    if state:
        print("检测到存档，已自动读取。输入 /new 可开启新游戏。")
    else:
        state = default_state()
        print("欢迎来到《卡尔星球》。你是卡尔理想主席。")

    show_help()

    while True:
        print_state(state)
        raw = input("\n请输入行政指令或命令：\n> ").strip()

        if not raw:
            continue

        if raw == "/exit":
            save_game(state)
            print("已保存，再见。")
            break

        if raw == "/help":
            show_help()
            continue

        if raw == "/status":
            continue

        if raw == "/save":
            save_game(state)
            print("存档已保存。")
            continue

        if raw == "/load":
            loaded = load_game()
            if loaded:
                state = loaded
                print("存档已读取。")
            else:
                print("没有找到存档。")
            continue

        if raw == "/new":
            confirm = input("确定开启新游戏？当前未保存进度会丢失。输入 yes 确认：").strip().lower()
            if confirm == "yes":
                state = default_state()
                save_game(state)
                print("新游戏已开启。")
            continue

        if raw == "/history":
            for item in state["history"][-5:]:
                print("\n" + "-" * 48)
                print(item["时间"])
                print("指令：", item["指令"][:180])
                print("结果：", item["AI结果"].get("执行结果", ""))
            continue

        if raw == "/template":
            print("\n模板列表：")
            for i, name in enumerate(TEMPLATES.keys(), 1):
                print(f"{i}. {name}")
            choice = input("输入编号查看模板，或直接回车返回：").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(TEMPLATES):
                name = list(TEMPLATES.keys())[int(choice) - 1]
                print("\n" + TEMPLATES[name])
            continue

        print("\n正在推演行政指令……")
        try:
            result = call_ai(state, raw, config)
            result = validate_and_apply(state, result)
        except Exception as e:
            print(f"AI 调用失败，本月不执行指令：{e}")
            result = {
                "指令摘要": "调用失败",
                "可行性": "驳回",
                "执行结果": "接口异常，未产生政策变化。",
                "部门反馈": "",
                "社会反应": "",
                "资源消耗": {},
                "数值变化": {},
                "风险变化": {},
                "后续事件": "",
            }

        print("\n===== 指令推演结果 =====")
        print("摘要：", result.get("指令摘要"))
        print("可行性：", result.get("可行性"))
        print("执行结果：", result.get("执行结果"))
        print("部门反馈：", result.get("部门反馈"))
        print("社会反应：", result.get("社会反应"))
        if result.get("后续事件"):
            print("后续事件：", result.get("后续事件"))

        # 月度结算
        income, expense = monthly_settlement(state)

        # 随机事件
        event = choose_event(state)
        apply_event(state, event)
        print("\n===== 本月事件 =====")
        print(f"{event['name']}（{event['type']}）")
        print(event["description"])

        record_history(state, raw, result, event, income, expense)
        check_milestones(state)
        next_month(state)
        save_game(state)
        print("\n本月结算完成，进度已自动保存。")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已中断。")
#（注：内容由AI生成）
