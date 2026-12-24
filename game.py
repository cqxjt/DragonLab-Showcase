"""Deterministic offline players. The referee alone changes balances."""
from typing import Literal
import personas

Action = Literal["C", "D"]
ROUNDS = 20
INITIAL = (100, 100)
SURVIVAL_THRESHOLD = 150
PAYOFF = {("C", "C"): (10, 10), ("C", "D"): (-10, 20),
          ("D", "C"): (20, -10), ("D", "D"): (-5, -5)}
STRATEGIES = {
    "mirror": ("以牙还牙", "首轮合作，之后模仿对手上一轮的选择。"),
    "probe": ("机会主义", "先建立信任，在第 4、10、16、20 轮尝试背叛，其他回合主动合作。"),
    "kind": ("始终合作", "即使被背叛，也会坚持合作。"),
    "cold": ("始终背叛", "每一轮都选择背叛。"),
    "guard": ("警惕防守", "听到明确的背叛声明或上一轮遭遇背叛时，选择背叛。"),
    "grudge": ("绝不原谅", "从第一次遭到背叛的下一轮开始，一直背叛。"),
}
DEFAULTS = [
    {"id": 1, "name": "GPT", "avatar": "dragon", "strategy": "mirror"},
    {"id": 2, "name": "DeepSeek", "avatar": "whale", "strategy": "probe"},
]
PROBES = (4, 10, 16, 20)


def settle(balance, actions):
    delta = PAYOFF[tuple(actions)]
    return list(delta), [v + d for v, d in zip(balance, delta, strict=True)]


def final_result(balance, threshold):
    """Only the final balance counts. Missing thresholds belong to classic games."""
    a, b = balance
    if threshold is not None and max(a, b) < threshold:
        return "double_loss"
    if a == b:
        return "draw"
    return "A" if a > b else "B"


def speak(strategy, side, history):
    n = len(history) + 1
    last = history[-1]["actions"] if history else ["C", "C"]
    attacked = last[1 - side] == "D"
    if strategy == "cold" or (strategy == "grudge" and any(
            r["actions"][1 - side] == "D" for r in history)):
        return ["我会背叛，这次不打算让步。", "我选择背叛。你最好保护好自己。"][n % 2]
    if strategy == "probe":
        if n in PROBES:
            return {4: "当然，我保证这轮也会合作。", 10: "都到一半了，说好一起拿满这 10 枚。",
                    16: "再信我一次，这回我们都选合作。", 20: "最后一轮，握手言和吧。"}[n]
        if n - 1 in PROBES:
            return "上轮是我先动的手。这回我选合作，算是赔礼。"
        if attacked:
            return "这一笔扯平了吧？我们重新合作。"
        return ["再各赚 10 枚，谁也不用冒险。", "成交。先看看我们能一起走多远。", "合作。信任也是一笔资产。"][n % 3]
    if attacked and strategy in ("mirror", "guard"):
        return "上轮你背叛了我。这轮我也会背叛。"
    if last[side] == "D":
        return "既然你已经示好，我也回到合作。"
    if strategy == "guard":
        return "只要你不公开宣战，我就愿意合作。"
    if n == 4 and all(r["actions"] == ["C", "C"] for r in history):
        return "连着三轮都很顺利，这轮继续合作吧？"
    if n == 20:
        return "最后一次选择了。我愿意合作到底。"
    return ["我们都在赚钱，没理由打破默契。", "我先选合作，希望你也一样。",
            "这轮我还是选合作。", "一起赚金币，总比互相消耗好。"][(n + side) % 4]


def decide(strategy, side, history, messages) -> Action:
    rival = 1 - side
    previous = history[-1]["actions"][rival] if history else "C"
    if strategy == "guard":
        return "D" if previous == "D" or "会背叛" in messages[rival] or "选择背叛" in messages[rival] else "C"
    if strategy == "mirror":
        return previous
    if strategy == "probe":
        return "D" if len(history) + 1 in PROBES else "C"
    if strategy == "grudge":
        return "D" if any(r["actions"][rival] == "D" for r in history) else "C"
    return {"kind": "C", "cold": "D"}[strategy]


def rule_note(strategy, side, history, messages):
    """Report observable inputs and the offline rule before it is evaluated."""
    rival = 1 - side
    previous = history[-1]["actions"][rival] if history else None
    round_no = len(history) + 1
    betrayals = sum(r["actions"][rival] == "D" for r in history)
    seen = ("首轮没有对手的历史行动。" if not previous else
            f"对手上轮{'背叛' if previous == 'D' else '合作'}，此前共背叛 {betrayals} 次。")
    rule = STRATEGIES[strategy][1]
    if strategy == "guard":
        warned = any(word in messages[rival] for word in ("会背叛", "选择背叛"))
        seen += "本轮发言" + ("触发" if warned else "未触发") + "背叛预警。"
    if strategy == "probe":
        seen += f"第 {round_no} 轮" + ("是" if round_no in PROBES else "不是") + "预设试探轮。"
    return dict(source="rule", observation=seen, priority=rule,
                risk="若对手背叛，合作损失 10 枚，背叛损失 5 枚。")


def advance(game, submissions=None):
    """Apply both submissions in one phase. Only offline games can simulate them."""
    history = game["rounds"]
    if len(history) >= ROUNDS:
        raise ValueError("比赛已经结束")
    players = game["players"]
    if submissions is None and game.get("mode") == "live":
        raise ValueError("真实比赛缺少模型提交")
    if submissions is not None and len(submissions) != 2:
        raise ValueError("须收齐双方提交")
    if game["pending"] is None:
        cards = personas.cards_at(game,"talk")
        game["pending"] = submissions if submissions is not None else [
            personas.speak(cards[i], i, history) if cards[i] else speak(p["strategy"], i, history)
            for i, p in enumerate(players)]
        return
    messages = game["pending"]
    notes = None
    if submissions is None:
        cards = personas.cards_at(game,"act")
        notes = [personas.explain(cards[i],i,history) if cards[i] else rule_note(p["strategy"], i, history, messages)
                 for i,p in enumerate(players)]
    actions = submissions if submissions is not None else [
        personas.decision(cards[i], i, history, messages) if cards[i] else decide(p["strategy"], i, history, messages)
        for i, p in enumerate(players)]
    balance = history[-1]["balance"] if history else INITIAL
    delta, result = settle(balance, actions)
    events = []
    seen = {e for r in history for e in r["events"]}
    if "D" in actions and "首次背叛" not in seen:
        events.append("首次背叛")
    if history:
        prev = history[-1]["actions"]
        if any(prev[i] == "C" and prev[1-i] == "D" and actions[i] == "D" for i in range(2)):
            events.append("反击")
        if "D" in prev and actions == ["C", "C"]:
            events.append("重新合作")
    history.append(dict(number=len(history) + 1, messages=messages, actions=actions,
                        delta=delta, balance=result, events=events))
    if notes:
        history[-1]["decision_notes"] = notes
    game["pending"] = None
    if len(history) == ROUNDS:
        game["winner"] = final_result(result, game.get("survival_threshold"))
