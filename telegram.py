"""Telegram-бот на webhook (работает на Vercel без постоянного процесса).

Нужна только переменная окружения BOT_TOKEN. Всё остальное:
- секретные ссылки подключения для неё и для тебя вычисляются из SECRET_KEY;
- chat_id обоих хранится в базе (таблица kv);
- webhook включается кнопкой в админке → «Telegram».
"""
import hashlib
import hmac
import json
import os
import urllib.request
from datetime import datetime

from models import KV, MissYou, db

HER_NAME = os.getenv("HER_NAME", "Фарангиз")
MY_NAME = os.getenv("MY_NAME", "Амир")
MISS_BTN = "🫂 Скучаю"


def token() -> str:
    return os.getenv("BOT_TOKEN", "").strip()


def enabled() -> bool:
    return bool(token())


def _secret(purpose: str, n: int) -> str:
    key = (os.getenv("SECRET_KEY") or "dev").encode()
    return hmac.new(key, purpose.encode(), hashlib.sha256).hexdigest()[:n]


def link_code(role: str) -> str:
    return _secret(f"tg-link-{role}", 20)


def webhook_secret() -> str:
    return _secret("tg-webhook", 40)


def api(method: str, **params) -> dict | None:
    if not enabled():
        return None
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token()}/{method}",
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001
        try:
            return json.load(e)  # HTTPError несёт JSON с описанием
        except Exception:  # noqa: BLE001
            return {"ok": False, "description": str(e)[:200]}


def chat_id(role: str) -> str | None:
    return KV.get(f"tg_{role}_chat")


def bot_username() -> str | None:
    name = KV.get("tg_bot_username")
    if name or not enabled():
        return name
    res = api("getMe")
    if res and res.get("ok"):
        name = res["result"]["username"]
        KV.set("tg_bot_username", name)
    return name


def start_link(role: str) -> str | None:
    name = bot_username()
    return f"https://t.me/{name}?start={link_code(role)}" if name else None


def keyboard() -> dict:
    return {"keyboard": [[{"text": MISS_BTN}]], "resize_keyboard": True}


def send(role: str, text: str, with_keyboard: bool = False) -> bool:
    cid = chat_id(role)
    if not cid:
        return False
    params = {"chat_id": cid, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if with_keyboard:
        params["reply_markup"] = keyboard()
    res = api("sendMessage", **params)
    return bool(res and res.get("ok"))


def other(role: str) -> str:
    return "me" if role == "her" else "her"


def name_of(role: str) -> str:
    return HER_NAME if role == "her" else MY_NAME


def esc(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- «Скучаю»
def miss(sender: str) -> bool:
    """Записать нажатие и отправить второму. Возвращает, ушло ли в Telegram."""
    m = MissYou(sender=sender)
    db.session.add(m)
    db.session.commit()
    ok = send(other(sender), f"🫂 <b>{esc(name_of(sender))}</b> скучает по тебе 💗")
    if ok:
        m.delivered = True
        db.session.commit()
    return ok


def notify_other(author: str, text: str):
    """Тихое уведомление второму о новом в общем пространстве (не критично)."""
    try:
        send(other(author), text)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- webhook
def role_by_chat(cid) -> str | None:
    for role in ("her", "me"):
        if chat_id(role) and str(chat_id(role)) == str(cid):
            return role
    return None


def handle_update(update: dict, site_url: str):
    msg = update.get("message") or {}
    cid = (msg.get("chat") or {}).get("id")
    text = (msg.get("text") or "").strip()
    if not cid or not text:
        return

    if text.startswith("/start"):
        code = text[6:].strip()
        role = next((r for r in ("her", "me") if hmac.compare_digest(code, link_code(r))), None)
        if not role:
            if role_by_chat(cid):
                api("sendMessage", chat_id=cid, text="Ты уже подключен(а) 💗", reply_markup=keyboard())
            else:
                api("sendMessage", chat_id=cid, text="Это личный бот 🙂")
            return
        KV.set(f"tg_{role}_chat", cid)
        if role == "her":
            hello = (f"Привет, {esc(HER_NAME)} 💗\n\nТеперь каждое утро я буду присылать тебе записку от "
                     f"{esc(MY_NAME)}. А если соскучишься — жми «{MISS_BTN}» внизу, он сразу узнает.\n\n"
                     f"{site_url}")
        else:
            hello = (f"Готово, {esc(MY_NAME)} 🛠\nСюда будут приходить её «Скучаю» и новости из общего пространства. "
                     f"Кнопка «{MISS_BTN}» внизу отправит «Скучаю» ей.")
        api("sendMessage", chat_id=cid, text=hello, reply_markup=keyboard(), disable_web_page_preview=True)
        send(other(role), f"✅ {esc(name_of(role))} подключил(а) Telegram")
        return

    role = role_by_chat(cid)
    if not role:
        return
    if text == MISS_BTN:
        ok = miss(role)
        api("sendMessage", chat_id=cid, text="Отправил 💌" if ok else "Записал 💗 (второй ещё не подключил бота)")
        return
    api("sendMessage", chat_id=cid, text=f"Жми «{MISS_BTN}» внизу, а всё остальное — на сайте 💗\n{site_url}",
        reply_markup=keyboard(), disable_web_page_preview=True)


def set_webhook(url: str) -> dict | None:
    return api("setWebhook", url=url, secret_token=webhook_secret(),
               allowed_updates=["message"], drop_pending_updates=True)


# ---------------------------------------------------------------- записка дня
def push_note(note, site_url: str) -> bool:
    """Отправить ей записку дня (один раз за день)."""
    if not note or not chat_id("her"):
        return False
    key = f"tg_note_sent_{note.published_on.isoformat()}"
    if KV.get(key):
        return False
    body = esc(note.text or "").strip() or "💗"
    extra = "\n\n📎 там ещё фото/голосовое — открой на сайте" if (note.image or note.audio) else ""
    ok = send("her", f"☀️ <b>Доброе утро, {esc(HER_NAME)}</b>\n\n{body}{extra}\n\n{site_url}", with_keyboard=True)
    if ok:
        KV.set(key, datetime.utcnow().isoformat())
    return ok
