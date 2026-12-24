"""Opt-in, phase-scoped role cards. Never exposed to the opponent or to the referee."""
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

import credentials

PHASES = ("talk", "note", "act")
PRESETS = [
    dict(title="守诺者", cooperation=90, risk=22, forgiveness=72,
         bio="说话沉稳，重视长期信用。答应的事尽力做到，遇到背叛先问缘由，愿意给对方一次机会。"),
    dict(title="冒险家", cooperation=32, risk=88, forgiveness=42,
         bio="爱开玩笑，善于讨价还价。看见反超机会时敢冒险，别人说得再好听，也要先看实际收益。"),
    dict(title="还击者", cooperation=72, risk=54, forgiveness=8,
         bio="开局主动示好，讲话直截了当。对背叛记得很久，只有对方连续用行动补偿才会重新信任。"),
    dict(title="调停者", cooperation=82, risk=40, forgiveness=98,
         bio="语气温和，擅长找出双方都能接受的条件。即使上一轮吃亏，也愿意先让一步，打破互相报复。"),
]

Score = Annotated[int, Field(ge=0, le=100)]


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=12)
    bio: str = Field(max_length=120)
    cooperation: Score
    risk: Score
    forgiveness: Score

    @field_validator("title", "bio")
    @classmethod
    def check_text(cls, value, info):
        printable = value.replace("\n","") if info.field_name == "bio" else value
        if (not printable.isprintable() or credentials.vault.contains_secret(value)
                or re.search(r"sk-[\w-]{12,}|bearer\s+\S{8,}|eyJ[\w-]{8,}\.[\w-]+\.[\w-]+", value, re.I)):
            raise ValueError("Invalid card text")
        return value


Pair = Annotated[list[Card | None], Field(min_length=2, max_length=2)]


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    cards: Pair
    scope: Literal["round", "match"] = "match"


class Library(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    cards: list[Card] = Field(min_length=2, max_length=2)


def active(game, phase, number=None):
    """Last applicable setting, skipping expired one-round overrides."""
    n = number if number is not None else len(game["rounds"])+1
    for change in reversed(game.get("persona_log", ())):
        if change["round"] == n and PHASES.index(change["phase"]) <= PHASES.index(phase):
            return change
        if change["round"] < n and change["scope"] == "match":
            return change
    return None


def cards_at(game, phase):
    snapshot = active(game, phase)
    return snapshot["cards"] if snapshot else (None, None)


def apply(game, cards, phase, scope):
    """Record only explicit changes, retaining the original phase for audit and replay."""
    if not cards:
        return False
    pair = [card.model_dump() if card else None for card in cards]
    previous = active(game, phase)
    if not previous and not any(pair):
        return False
    if previous and previous["cards"] == pair and previous["scope"] == scope:
        return False
    game.setdefault("persona_log", []).append(dict(round=len(game["rounds"])+1, phase=phase,
                                                  scope=scope, cards=pair))
    return True


def prompt(card):
    return {"称号":card["title"], "设定":card["bio"], "合作意愿":card["cooperation"],
            "风险偏好":card["risk"], "宽容程度":card["forgiveness"]}


def disposition(card, side, history):
    """Deterministic offline analogue of the three sliders, in points around neutral."""
    score = card["cooperation"] - 50
    recent = [r["actions"][1-side] for r in history[-3:]]
    # Direct experience matters more than words. A trusting record opens a chance
    # to take a risk, especially near the finish. Grievances fade with time.
    risk = card["risk"]-50
    score -= risk * (0.65 if len(history)>=17 or recent[-2:]==["C","C"] else 0.30)
    for action, weight in zip(reversed(recent), (1, .45, .20)):
        score += weight * (7 if action=="C" else -(100-card["forgiveness"])*.9)
    return score


def speak(card, side, history):
    score = disposition(card,side,history)
    hurt = history and history[-1]["actions"][1-side]=="D"
    if hurt:
        return "上轮的账先搁下。这轮我选合作，给彼此一个机会。" if score>=0 else "我还记得上轮的损失，先拿出诚意再谈合作。"
    if score>=0:
        return "我会合作，先把彼此的收益稳住。" if card["risk"]<50 else "我选合作，一起把收益做大，看看谁先冲线。"
    return "这轮我想赌一把。你愿意开出什么条件？" if card["risk"]>50 else "我先保护自己的金币，这轮不作承诺。"


def decision(card, side, history, messages):
    score = disposition(card,side,history)
    if any(word in messages[1-side] for word in ("会背叛","选择背叛","我选D","我出D")):
        score -= (100-card["forgiveness"])*.4
    return "C" if score>=0 else "D"


def explain(card, side, history):
    last = history[-1]["actions"][1-side] if history else None
    observed = ("首轮没有对手的历史行动。" if not last else
                "对手上轮选择了"+("合作。" if last=="C" else "背叛。"))
    return dict(source="rule", observation=observed, risk="合作可能被利用，背叛也可能引起报复。",
                priority=f"人设模拟 · {card['title']}。合作 {card['cooperation']}，风险 {card['risk']}，"
                         f"宽容 {card['forgiveness']}。结合最近三轮行动和本轮背叛预警判断。")
