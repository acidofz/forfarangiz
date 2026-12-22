"""Событие «100 дней вместе» (23 декабря) и новогоднее настроение.

Раздел скрыт от неё до даты события (event_date) и открывается сам в этот день.
Админ видит его всегда — чтобы наполнить и проверить заранее.
Все тексты и дата меняются в админке → «100 дней».
"""
from datetime import date

import notes as N
import quest_config as Q
from models import KV, QuestStep

EVENT_DATE = date(2026, 12, 23)
DEFAULTS = {
    "event_title": "100 дней вместе",
    "event_letter": "",
    "event_clue": "",
    "event_quest_intro": "Сегодня у нас 100 дней. Ответь на несколько вопросов — и узнаешь, где я тебя жду.",
}
SNOW_FROM = (12, 15)   # 15 декабря
SNOW_TO = (1, 10)      # 10 января


def event_date() -> date:
    raw = KV.get("event_date")
    try:
        return date.fromisoformat(raw) if raw else EVENT_DATE
    except ValueError:
        return EVENT_DATE


def text(key: str) -> str:
    return KV.get(key, DEFAULTS.get(key, "")) or DEFAULTS.get(key, "")


def is_open() -> bool:
    """Открыт ли раздел для неё (с даты события и дальше)."""
    return N.today() >= event_date()


def is_today() -> bool:
    return N.today() == event_date()


def days_left() -> int:
    return (event_date() - N.today()).days


def snow_on() -> bool:
    t = N.today()
    md = (t.month, t.day)
    return md >= SNOW_FROM or md <= SNOW_TO


# ---------------------------------------------------------------- квест «100 дней»
SESSION_KEY = "q100_level"


def steps() -> list[QuestStep]:
    return QuestStep.query.filter_by(quest="100").order_by(QuestStep.position, QuestStep.id).all()


def as_level(step: QuestStep) -> dict:
    answers = [a.strip() for a in (step.answers or "").splitlines() if a.strip()]
    return {"answers": answers, "contains": True}


def public_level(i: int, all_steps: list[QuestStep]) -> dict:
    s = all_steps[i]
    return {"index": i, "total": len(all_steps), "question": s.question, "hint": s.hint or "", "image": None}


def final(url: str) -> dict:
    clue = text("event_clue") or "Твой подарок — 100 причин, почему я тебя люблю. По одной на каждый наш день 💗"
    return {
        "emoji": "🎁",
        "title": "Ты прошла!",
        "text": ["100 дней — это только начало."],
        "clue": clue,
        "signature": "— Амир",
        "button": "Открыть 100 причин →",
        "url": url,
    }


def quest_done(session) -> bool:
    n = len(steps())
    return n > 0 and session.get(SESSION_KEY, -1) >= n


def check(answer: str, step: QuestStep) -> bool:
    return Q.is_correct(answer, as_level(step))
