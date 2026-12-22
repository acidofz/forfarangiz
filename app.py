import hmac
import os
import secrets
import uuid
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

from dotenv import load_dotenv
from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, send_from_directory, session, url_for)
from markupsafe import Markup, escape
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

import notes as N  # noqa: E402  (читает .env при импорте)
import quest_config as Q  # noqa: E402
import storage as S  # noqa: E402
import event as E  # noqa: E402
import telegram as T  # noqa: E402
from models import (DEFAULT_ENVELOPES, KV, Envelope, MissYou, Moment, Note,  # noqa: E402
                    QuestStep, Reason, SharedItem, SharedPhoto, db)

ON_VERCEL = bool(os.getenv("VERCEL"))
IMG_EXT = {"jpg", "jpeg", "png", "webp", "gif", "heic"}
AUDIO_EXT = {"mp3", "m4a", "ogg", "oga", "wav", "webm", "aac"}
TOGETHER_SINCE = date(2026, 9, 14)   # по умолчанию; меняется в админке → «Настройки»
TOGETHER_TEXT = "мы вместе уже"
SPACE_TABS = {
    "wish": ("🎁", "Хотелки", "Что хочется: подарки, вещи, мечты"),
    "movie": ("🎬", "Фильмы", "Что посмотреть вместе"),
    "plan": ("🗓", "Планы", "Куда сходить и что сделать"),
    "photo": ("📸", "Фото", "Наши фотографии"),
}


def database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        if ON_VERCEL:
            raise RuntimeError("DATABASE_URL не задан (строка подключения Supabase)")
        return f"sqlite:///{BASE / 'gift.db'}"
    # явный драйвер psycopg2: он не использует prepared statements,
    # что важно для пулера Supabase в режиме transaction (порт 6543)
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg2://" + url[len(prefix):]
    if url.startswith("postgresql") and "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


def pick_pooler(url: str) -> tuple[str, list]:
    """Пулер Supabase живёт на кластере aws-0 или aws-1 — пробуем оба, берём рабочий."""
    if "pooler.supabase.com" not in url:
        return url, []
    import psycopg2
    from sqlalchemy.engine import make_url
    u = make_url(url)
    hosts = [u.host]
    for a, b in (("aws-0-", "aws-1-"), ("aws-1-", "aws-0-")):
        if u.host.startswith(a):
            hosts.append(b + u.host[len(a):])
    tried = []
    for h in hosts:
        try:
            conn = psycopg2.connect(host=h, port=u.port or 6543, user=u.username, password=u.password,
                                    dbname=u.database or "postgres", sslmode="require", connect_timeout=5)
            conn.close()
            return u.set(host=h).render_as_string(hide_password=False), tried + [(h, "ok")]
        except Exception as e:  # noqa: BLE001
            tried.append((h, str(e).strip().splitlines()[0][:200]))
    return url, tried


def init_db():
    """Таблицы + стартовые конверты. Безопасно вызывать много раз."""
    db.create_all()
    if Envelope.query.count() == 0:
        for i, (title, emoji) in enumerate(DEFAULT_ENVELOPES):
            db.session.add(Envelope(title=title, emoji=emoji, position=i))
        db.session.commit()


class RestorePath:
    """На Vercel vercel.json переписывает все запросы на одну функцию и передаёт
    исходный путь в параметре __path. Возвращаем его во Flask, чтобы маршруты работали
    при любой точке входа (app.py или api/index.py)."""

    def __init__(self, wsgi):
        self.wsgi = wsgi

    def __call__(self, environ, start_response):
        from urllib.parse import parse_qsl, urlencode
        qs = environ.get("QUERY_STRING", "")
        if "__path=" in qs:
            pairs = parse_qsl(qs, keep_blank_values=True)
            orig = next((v for k, v in pairs if k == "__path"), None)
            if orig is not None:
                environ["PATH_INFO"] = orig if orig.startswith("/") else "/" + orig
                environ["SCRIPT_NAME"] = ""
                environ["QUERY_STRING"] = urlencode([(k, v) for k, v in pairs if k != "__path"])
        return self.wsgi(environ, start_response)


def create_app():
    secret = os.getenv("SECRET_KEY")
    if ON_VERCEL and not secret:
        raise RuntimeError("SECRET_KEY не задан")
    url, probe = pick_pooler(database_url())
    app = Flask(__name__, static_folder=str(BASE / "public" / "static"), static_url_path="/static")
    app.config.update(
        SECRET_KEY=secret or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=url,
        # serverless: не держим пул соединений, их держит пулер Supabase
        SQLALCHEMY_ENGINE_OPTIONS={"poolclass": NullPool} if url.startswith("postgresql") else {},
        MAX_CONTENT_LENGTH=25 * 1024 * 1024,
        PERMANENT_SESSION_LIFETIME=timedelta(days=365),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "1" if ON_VERCEL else "0") == "1",
    )
    app.config["DB_PROBE"] = probe
    db.init_app(app)

    if os.getenv("AUTO_INIT", "0" if ON_VERCEL else "1") == "1":
        with app.app_context():
            init_db()
            S.ensure_bucket()

    @app.cli.command("init")
    def init_command():
        """Создать таблицы, стартовые конверты и бакет."""
        init_db()
        S.ensure_bucket()
        print("Готово: таблицы, конверты и хранилище на месте")

    register_routes(app)
    app.wsgi_app = RestorePath(app.wsgi_app)
    return app


# ---------------------------------------------------------------- helpers
def quest_level() -> int:
    return session.get("quest_level", -1)


def unlocked() -> bool:
    return quest_level() >= len(Q.LEVELS)


def require_unlocked(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not unlocked():
            return redirect(url_for("quest"))
        return f(*a, **kw)
    return wrapper


def require_event(f):
    """Раздел «100 дней»: ей — только с даты события, админу — всегда."""
    @wraps(f)
    def wrapper(*a, **kw):
        if not unlocked():
            return redirect(url_for("quest"))
        if not session.get("admin") and not E.is_open():
            return redirect(url_for("home"))
        return f(*a, **kw)
    return wrapper


def require_admin(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("admin_login", next=request.path))
        return f(*a, **kw)
    return wrapper


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
    if not hmac.compare_digest(sent, session.get("csrf", "")):
        abort(400, "CSRF")


KIND_EXT = {"image": IMG_EXT, "audio": AUDIO_EXT}


def role() -> str:
    """Кто сейчас на сайте: ты (вошёл в админку) или она."""
    return "me" if session.get("admin") else "her"


def site_url() -> str:
    return ("https://" + request.host) if ON_VERCEL else request.host_url.rstrip("/")


def together() -> tuple[int, str]:
    since = TOGETHER_SINCE
    raw = KV.get("together_since")
    if raw:
        try:
            since = date.fromisoformat(raw)
        except ValueError:
            pass
    return max(0, (N.today() - since).days), KV.get("together_text", TOGETHER_TEXT)


def make_upload_target(kinds: set[str]):
    """Выдать браузеру ссылку для прямой загрузки файла в хранилище."""
    data = request.get_json(silent=True) or {}
    kind = data.get("kind")
    name = str(data.get("filename", ""))
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ON_VERCEL and not S.USE_SUPABASE:
        return jsonify(error="Не настроено хранилище: добавь SUPABASE_SECRET_KEY в Vercel и сделай Redeploy"), 503
    if kind not in kinds or ext not in KIND_EXT[kind]:
        return jsonify(error=f"Формат .{ext or '?'} не поддерживается"), 400
    if ext == "jpeg":
        ext = "jpg"
    path = f"{kind}/{uuid.uuid4().hex}.{ext}"
    ctype = str(data.get("content_type") or "application/octet-stream")[:100]
    try:
        target = S.upload_target(path, ctype, url_for("local_upload", path=path), csrf_token())
    except S.StorageError as e:
        return jsonify(error=f"Хранилище не ответило: {e}"), 502
    return jsonify(path=path, **target)


def apply_media(obj, form):
    """Поля image/audio из формы: новый путь (уже загружен браузером) или удаление."""
    for field in ("image", "audio"):
        if not hasattr(obj, field):
            continue
        old = getattr(obj, field)
        if form.get(f"remove_{field}"):
            S.delete(old)
            setattr(obj, field, None)
            old = None
        new = form.get(f"{field}_path", "").strip()
        if new and S.valid_path(new) and new.startswith(field + "/") and new != old:
            S.delete(old)
            setattr(obj, field, new)


# ---------------------------------------------------------------- routes
def register_routes(app: Flask):
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.context_processor
    def inject_season():
        try:
            return {"snow": E.snow_on()}
        except Exception:  # noqa: BLE001
            return {"snow": False}

    @app.template_filter("paragraphs")
    def paragraphs(text: str):
        parts = [p.strip() for p in (text or "").split("\n\n") if p.strip()]
        return Markup("".join(f"<p>{escape(p).replace(chr(10), Markup('<br>'))}</p>" for p in parts))

    @app.template_filter("plural_days")
    def plural_days(n: int):
        n = abs(int(n))
        if n % 10 == 1 and n % 100 != 11:
            return "день"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return "дня"
        return "дней"

    # ----- квест
    @app.get("/")
    def index():
        return redirect(url_for("home" if unlocked() else "quest"))

    @app.get("/quest")
    def quest():
        if request.args.get("reset") is not None:
            session.pop("quest_level", None)
            session.pop("mistakes", None)
        return render_template("quest.html", intro=Q.INTRO, wrong=Q.WRONG, hint_after=Q.HINT_AFTER,
                               api=url_for("quest_state"), home_url=url_for("home"))

    @app.get("/api/quest")
    def quest_state():
        lvl = quest_level()
        if lvl < 0:
            return jsonify(stage="intro")
        if lvl >= len(Q.LEVELS):
            return jsonify(stage="final", final=Q.FINAL, total=len(Q.LEVELS))
        return jsonify(stage="level", level=Q.public_level(lvl))

    @app.post("/api/quest/start")
    def quest_start():
        check_csrf()
        session.permanent = True
        if quest_level() < 0:
            session["quest_level"] = 0
        return quest_state()

    @app.post("/api/quest/answer")
    def quest_answer():
        check_csrf()
        lvl = quest_level()
        if not 0 <= lvl < len(Q.LEVELS):
            return quest_state()
        answer = (request.get_json(silent=True) or {}).get("answer", "")[:200]
        level = Q.LEVELS[lvl]
        if Q.is_correct(answer, level):
            session["quest_level"] = lvl + 1
            return jsonify(correct=True, success=level["success"])
        return jsonify(correct=False)

    # ----- приложение
    @app.get("/home")
    @require_unlocked
    def home():
        if E.is_today() and not session.get("admin") and not session.get("seen_100"):
            session["seen_100"] = True
            return redirect(url_for("event_page"))
        envelopes = (Envelope.query.filter_by(published=True)
                     .order_by(Envelope.position, Envelope.id).all())
        days, together_text = together()
        note = N.ensure_today_published()
        if note and not session.get("admin") and not note.seen_at:
            note.seen_at = datetime.utcnow()
            db.session.commit()
        bot_link = None
        if T.enabled() and not session.get("admin") and not T.chat_id("her"):
            bot_link = T.start_link("her")
        event_card = None
        if E.is_open() or session.get("admin"):
            event_card = {"title": E.text("event_title"), "open": E.is_open(), "days_left": E.days_left()}
        return render_template("home.html", envelopes=envelopes, days=days, together_text=together_text,
                               note=note, has_archive=len(N.archive()) > 1, bot_link=bot_link,
                               event_card=event_card)

    # ----- «100 дней»
    @app.get("/100")
    @require_event
    def event_page():
        days, _ = together()
        has_story = Moment.query.filter_by(published=True).count() > 0
        return render_template("event.html", title=E.text("event_title"), letter=E.text("event_letter"),
                               days=days, has_story=has_story, has_quest=len(E.steps()) > 0,
                               preview=not E.is_open())

    @app.get("/reasons")
    @require_event
    def reasons():
        if not session.get("admin") and not E.quest_done(session):
            return redirect(url_for("event_quest"))
        items = [r.text for r in Reason.query.order_by(Reason.position, Reason.id).all()]
        return render_template("reasons.html", reasons=items)

    @app.route("/admin/reasons", methods=["GET", "POST"])
    @require_admin
    def admin_reasons():
        if request.method == "POST":
            check_csrf()
            lines = [ln.strip() for ln in request.form.get("reasons", "").splitlines()]
            lines = [ln for ln in lines if ln][:200]
            Reason.query.delete()
            for i, ln in enumerate(lines):
                db.session.add(Reason(position=i, text=ln[:500]))
            db.session.commit()
            flash(f"Сохранено: {len(lines)} причин")
            return redirect(url_for("admin_reasons"))
        items = [r.text for r in Reason.query.order_by(Reason.position, Reason.id).all()]
        return render_template("admin/reasons.html", text="\n".join(items), count=len(items))

    @app.get("/flowers")
    @require_event
    def flowers():
        return render_template("flowers.html", back_url=url_for("event_page"))

    @app.get("/story")
    @require_event
    def story():
        since = TOGETHER_SINCE
        raw = KV.get("together_since")
        if raw:
            try:
                since = date.fromisoformat(raw)
            except ValueError:
                pass
        moments = (Moment.query.filter_by(published=True)
                   .order_by(Moment.day.isnot(None), Moment.day, Moment.position, Moment.id).all())
        return render_template("story.html", moments=moments, since=since)

    @app.get("/100/quest")
    @require_event
    def event_quest():
        if request.args.get("reset") is not None:
            session.pop(E.SESSION_KEY, None)
        intro = {"emoji": "🎄", "title": E.text("event_title"), "text": [E.text("event_quest_intro")],
                 "button": "Начать"}
        return render_template("quest.html", intro=intro, wrong=Q.WRONG, hint_after=Q.HINT_AFTER,
                               api=url_for("q100_state"), home_url=url_for("reasons"))

    @app.get("/api/q100")
    @require_event
    def q100_state():
        all_steps = E.steps()
        lvl = session.get(E.SESSION_KEY, -1)
        if lvl < 0:
            return jsonify(stage="intro")
        if lvl >= len(all_steps):
            return jsonify(stage="final", final=E.final(url_for("reasons")), total=len(all_steps))
        return jsonify(stage="level", level=E.public_level(lvl, all_steps))

    @app.post("/api/q100/start")
    @require_event
    def q100_start():
        check_csrf()
        if session.get(E.SESSION_KEY, -1) < 0:
            session[E.SESSION_KEY] = 0
        return q100_state()

    @app.post("/api/q100/answer")
    @require_event
    def q100_answer():
        check_csrf()
        all_steps = E.steps()
        lvl = session.get(E.SESSION_KEY, -1)
        if not 0 <= lvl < len(all_steps):
            return q100_state()
        answer = (request.get_json(silent=True) or {}).get("answer", "")[:200]
        step = all_steps[lvl]
        if E.check(answer, step):
            session[E.SESSION_KEY] = lvl + 1
            if lvl + 1 == len(all_steps) and not session.get("admin"):
                T.notify_other("her", "🎁 Фарангиз прошла квест «100 дней» и открыла 100 причин 💗")
            return jsonify(correct=True, success=step.success or "Верно! 💗")
        return jsonify(correct=False)

    # ----- «Скучаю»
    @app.post("/api/miss")
    @require_unlocked
    def api_miss():
        check_csrf()
        now = datetime.utcnow().timestamp()
        if now - session.get("last_miss", 0) < 10:   # защита от двойных нажатий
            return jsonify(ok=True, delivered=True)
        session["last_miss"] = now
        return jsonify(ok=True, delivered=T.miss(role()))

    # ----- общее пространство
    @app.get("/space")
    @require_unlocked
    def space():
        tab = request.args.get("tab", "wish")
        if tab not in SPACE_TABS:
            tab = "wish"
        items, photos = [], []
        if tab == "photo":
            photos = SharedPhoto.query.order_by(SharedPhoto.created_at.desc()).all()
        else:
            q = SharedItem.query.filter_by(kind=tab)
            if tab == "plan":
                q = q.order_by(SharedItem.done, SharedItem.plan_date.is_(None), SharedItem.plan_date,
                               SharedItem.created_at.desc())
            else:
                q = q.order_by(SharedItem.done, SharedItem.created_at.desc())
            items = q.all()
        return render_template("space.html", tab=tab, tabs=SPACE_TABS, items=items, photos=photos,
                               me=role(), names={"her": T.HER_NAME, "me": T.MY_NAME})

    @app.post("/space/item")
    @require_unlocked
    def space_add():
        check_csrf()
        f = request.form
        kind = f.get("kind")
        text_ = f.get("text", "").strip()[:300]
        if kind not in ("wish", "movie", "plan") or not text_:
            return redirect(url_for("space", tab=kind if kind in SPACE_TABS else "wish"))
        link = f.get("link", "").strip()
        try:
            plan_date = date.fromisoformat(f.get("plan_date", "")) if f.get("plan_date") else None
        except ValueError:
            plan_date = None
        item = SharedItem(kind=kind, text=text_, author=role(), plan_date=plan_date,
                          link=link[:500] if link.startswith(("https://", "http://")) else None)
        db.session.add(item)
        db.session.commit()
        icon, title, _ = SPACE_TABS[kind]
        T.notify_other(role(), f"{icon} {T.esc(T.name_of(role()))} добавил(а) в «{title}»: <b>{T.esc(text_)}</b>")
        return redirect(url_for("space", tab=kind))

    @app.post("/space/item/<int:iid>/toggle")
    @require_unlocked
    def space_toggle(iid):
        check_csrf()
        item = db.get_or_404(SharedItem, iid)
        item.done = not item.done
        item.done_at = datetime.utcnow() if item.done else None
        db.session.commit()
        return redirect(url_for("space", tab=item.kind))

    @app.post("/space/item/<int:iid>/delete")
    @require_unlocked
    def space_delete(iid):
        check_csrf()
        item = db.get_or_404(SharedItem, iid)
        kind = item.kind
        db.session.delete(item)
        db.session.commit()
        return redirect(url_for("space", tab=kind))

    @app.post("/space/upload-url")
    @require_unlocked
    def space_upload_url():
        check_csrf()
        return make_upload_target({"image"})

    @app.post("/space/photo")
    @require_unlocked
    def space_photo_add():
        check_csrf()
        path = request.form.get("image_path", "").strip()
        if S.valid_path(path) and path.startswith("image/"):
            db.session.add(SharedPhoto(path=path, caption=request.form.get("caption", "").strip()[:200] or None,
                                       author=role()))
            db.session.commit()
            T.notify_other(role(), f"📸 {T.esc(T.name_of(role()))} добавил(а) фото в общий альбом")
        return redirect(url_for("space", tab="photo"))

    @app.post("/space/photo/<int:pid>/delete")
    @require_unlocked
    def space_photo_delete(pid):
        check_csrf()
        photo = db.get_or_404(SharedPhoto, pid)
        S.delete(photo.path)
        db.session.delete(photo)
        db.session.commit()
        return redirect(url_for("space", tab="photo"))

    # ----- Telegram webhook и ежедневный крон
    @app.post("/tg/webhook")
    def tg_webhook():
        if not T.enabled():
            abort(404)
        sent = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(sent, T.webhook_secret()):
            abort(403)
        T.handle_update(request.get_json(silent=True) or {}, site_url())
        return jsonify(ok=True)

    @app.get("/cron/daily")
    def cron_daily():
        """Vercel Cron раз в день (~8:00–9:00 по Ташкенту): записка дня + отправка ей в Telegram.
        Заодно держит Supabase активным."""
        secret = os.getenv("CRON_SECRET")
        if secret and not hmac.compare_digest(request.headers.get("Authorization", ""), f"Bearer {secret}"):
            abort(401)
        note, _ = N.publish_today()
        pushed = T.push_note(note, site_url()) if T.enabled() else False
        left = N.queue_left()
        if T.enabled() and left <= N.LOW_QUEUE:
            T.send("me", f"📝 В очереди записок осталось {left}. Пора пополнить: {site_url()}/admin/notes")
        return jsonify(ok=True, note=bool(note), pushed=pushed, queue_left=left)

    @app.get("/notes")
    @require_unlocked
    def notes_archive():
        return render_template("notes.html", notes=N.archive())

    @app.get("/envelope/<int:eid>")
    @require_unlocked
    def envelope(eid):
        env = db.get_or_404(Envelope, eid)
        if not env.published:
            abort(404)
        if not session.get("admin"):
            env.open_count += 1
            env.first_opened_at = env.first_opened_at or datetime.utcnow()
            db.session.commit()
        return render_template("envelope.html", env=env)

    @app.get("/media/<path:name>")
    @require_unlocked
    def media(name):
        if not S.valid_path(name):
            abort(404)
        if S.USE_SUPABASE:
            try:
                return redirect(S.public_url(name, ""))
            except (S.StorageError, Exception):
                abort(404)
        return send_from_directory(S.UPLOADS, name)

    @app.get("/healthz")
    def healthz():
        """Для пинга из GitHub Actions: держит проект Supabase активным."""
        try:
            db.session.execute(text("select 1"))
            return jsonify(ok=True)
        except SQLAlchemyError as e:
            msg = str(getattr(e, "orig", e)).strip().splitlines()[0][:200]
            return jsonify(ok=False, error=msg, pooler=app.config.get("DB_PROBE")), 503

    # ----- загрузка файлов (админ): браузер грузит напрямую по выданной ссылке
    @app.post("/admin/upload-url")
    @require_admin
    def admin_upload_url():
        check_csrf()
        return make_upload_target({"image", "audio"})

    @app.put("/local-upload/<path:path>")
    @require_unlocked
    def local_upload(path):
        """Только для запуска на своём компьютере (без Supabase)."""
        check_csrf()
        if S.USE_SUPABASE or not S.valid_path(path):
            abort(404)
        if not session.get("admin") and not path.startswith("image/"):
            abort(403)
        S.save_local(path, request.get_data())
        return jsonify(ok=True)

    # ----- админка
    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            check_csrf()
            pw = os.getenv("ADMIN_PASSWORD", "")
            if pw and hmac.compare_digest(request.form.get("password", ""), pw):
                session.permanent = True
                session["admin"] = True
                session["quest_level"] = max(quest_level(), len(Q.LEVELS))  # чтобы видеть всё
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("admin"))
            flash("Неверный пароль")
        return render_template("admin/login.html")

    @app.post("/admin/logout")
    def admin_logout():
        check_csrf()
        session.clear()
        return redirect(url_for("quest"))

    @app.get("/admin")
    @require_admin
    def admin():
        envelopes = Envelope.query.order_by(Envelope.position, Envelope.id).all()
        return render_template("admin/index.html", envelopes=envelopes)

    @app.route("/admin/envelope/new", methods=["GET", "POST"])
    @app.route("/admin/envelope/<int:eid>", methods=["GET", "POST"])
    @require_admin
    def admin_edit(eid=None):
        env = db.get_or_404(Envelope, eid) if eid else Envelope(emoji="💌", position=Envelope.query.count())
        if request.method == "POST":
            check_csrf()
            f = request.form
            env.title = f.get("title", "").strip() or "Без названия"
            env.emoji = f.get("emoji", "").strip()[:16] or "💌"
            env.body = f.get("body", "")
            url = f.get("music_url", "").strip()
            env.music_url = url if url.startswith(("https://", "http://")) else None
            try:
                env.position = int(f.get("position") or 0)
            except ValueError:
                env.position = 0
            env.published = "published" in f
            apply_media(env, f)
            db.session.add(env)
            db.session.commit()
            flash("Сохранено")
            return redirect(url_for("admin"))
        return render_template("admin/edit.html", env=env)

    @app.post("/admin/envelope/<int:eid>/delete")
    @require_admin
    def admin_delete(eid):
        check_csrf()
        env = db.get_or_404(Envelope, eid)
        S.delete(env.image)
        S.delete(env.audio)
        db.session.delete(env)
        db.session.commit()
        flash("Удалено")
        return redirect(url_for("admin"))

    # ----- админка: «100 дней»
    @app.route("/admin/event", methods=["GET", "POST"])
    @require_admin
    def admin_event():
        if request.method == "POST":
            check_csrf()
            f = request.form
            raw = f.get("event_date", "").strip()
            try:
                KV.set("event_date", date.fromisoformat(raw).isoformat() if raw else None)
            except ValueError:
                flash("Неверная дата")
                return redirect(url_for("admin_event"))
            for key in ("event_title", "event_letter", "event_clue", "event_quest_intro"):
                KV.set(key, f.get(key, "").strip() or None)
            flash("Сохранено")
            return redirect(url_for("admin_event"))
        moments = Moment.query.order_by(Moment.day.isnot(None), Moment.day, Moment.position, Moment.id).all()
        return render_template("admin/event.html", event_date=E.event_date().isoformat(),
                               title=E.text("event_title"), letter=E.text("event_letter"),
                               clue=E.text("event_clue"), quest_intro=E.text("event_quest_intro"),
                               moments=moments, steps=E.steps(), is_open=E.is_open(), days_left=E.days_left())

    @app.route("/admin/moment/new", methods=["GET", "POST"])
    @app.route("/admin/moment/<int:mid>", methods=["GET", "POST"])
    @require_admin
    def admin_moment(mid=None):
        m = db.get_or_404(Moment, mid) if mid else Moment(published=True)
        if request.method == "POST":
            check_csrf()
            f = request.form
            m.title = f.get("title", "").strip()[:120] or "Без названия"
            m.text = f.get("text", "")
            try:
                m.day = date.fromisoformat(f.get("day", "")) if f.get("day") else None
            except ValueError:
                m.day = None
            try:
                m.position = int(f.get("position") or 0)
            except ValueError:
                m.position = 0
            m.published = "published" in f
            apply_media(m, f)
            db.session.add(m)
            db.session.commit()
            flash("Момент сохранён")
            return redirect(url_for("admin_event"))
        return render_template("admin/moment.html", m=m)

    @app.post("/admin/moment/<int:mid>/delete")
    @require_admin
    def admin_moment_delete(mid):
        check_csrf()
        m = db.get_or_404(Moment, mid)
        S.delete(m.image)
        db.session.delete(m)
        db.session.commit()
        flash("Удалено")
        return redirect(url_for("admin_event"))

    @app.route("/admin/step/new", methods=["GET", "POST"])
    @app.route("/admin/step/<int:sid>", methods=["GET", "POST"])
    @require_admin
    def admin_step(sid=None):
        st = db.get_or_404(QuestStep, sid) if sid else QuestStep(quest="100", position=len(E.steps()))
        if request.method == "POST":
            check_csrf()
            f = request.form
            st.question = f.get("question", "").strip()[:300]
            st.answers = "\n".join(a.strip() for a in f.get("answers", "").splitlines() if a.strip())
            st.hint = f.get("hint", "").strip()[:300] or None
            st.success = f.get("success", "").strip()[:200] or None
            try:
                st.position = int(f.get("position") or 0)
            except ValueError:
                st.position = 0
            if not st.question or not st.answers:
                flash("Нужны вопрос и хотя бы один ответ")
                return redirect(request.url)
            db.session.add(st)
            db.session.commit()
            flash("Вопрос сохранён")
            return redirect(url_for("admin_event"))
        return render_template("admin/step.html", st=st)

    @app.post("/admin/step/<int:sid>/delete")
    @require_admin
    def admin_step_delete(sid):
        check_csrf()
        db.session.delete(db.get_or_404(QuestStep, sid))
        db.session.commit()
        flash("Удалено")
        return redirect(url_for("admin_event"))

    # ----- админка: Telegram и настройки
    @app.route("/admin/telegram", methods=["GET", "POST"])
    @require_admin
    def admin_telegram():
        if request.method == "POST":
            check_csrf()
            res = T.set_webhook(site_url() + "/tg/webhook")
            flash("Webhook включён ✅" if res and res.get("ok")
                  else f"Не получилось: {(res or {}).get('description', 'нет BOT_TOKEN')}")
            return redirect(url_for("admin_telegram"))
        info = T.api("getWebhookInfo") if T.enabled() else None
        misses = MissYou.query.order_by(MissYou.created_at.desc()).limit(10).all()
        return render_template("admin/telegram.html", enabled=T.enabled(), info=(info or {}).get("result"),
                               her_link=T.start_link("her") if T.enabled() else None,
                               my_link=T.start_link("me") if T.enabled() else None,
                               her_linked=bool(T.chat_id("her")), me_linked=bool(T.chat_id("me")),
                               expected=site_url() + "/tg/webhook", misses=misses, names={"her": T.HER_NAME, "me": T.MY_NAME})

    @app.route("/admin/settings", methods=["GET", "POST"])
    @require_admin
    def admin_settings():
        if request.method == "POST":
            check_csrf()
            raw = request.form.get("together_since", "").strip()
            try:
                KV.set("together_since", date.fromisoformat(raw).isoformat() if raw else None)
            except ValueError:
                flash("Неверная дата")
                return redirect(url_for("admin_settings"))
            KV.set("together_text", request.form.get("together_text", "").strip()[:60] or None)
            flash("Сохранено")
            return redirect(url_for("admin_settings"))
        days, text_ = together()
        since = KV.get("together_since") or TOGETHER_SINCE.isoformat()
        return render_template("admin/settings.html", days=days, together_text=text_, since=since)

    # ----- админка: записки
    @app.get("/admin/notes")
    @require_admin
    def admin_notes():
        queued = (Note.query.filter(Note.published_on.is_(None))
                  .order_by(Note.scheduled_for.is_(None), Note.scheduled_for, Note.id).all())
        published = Note.query.filter(Note.published_on.isnot(None)).order_by(Note.published_on.desc()).all()
        return render_template("admin/notes.html", queued=queued, published=published,
                               queue_left=N.queue_left(),
                               note_time="%02d:%02d" % N.note_time())

    @app.route("/admin/note/new", methods=["GET", "POST"])
    @app.route("/admin/note/<int:nid>", methods=["GET", "POST"])
    @require_admin
    def admin_note_edit(nid=None):
        note = db.get_or_404(Note, nid) if nid else Note()
        if request.method == "POST":
            check_csrf()
            f = request.form
            note.text = f.get("text", "").strip()
            d = f.get("scheduled_for", "").strip()
            try:
                note.scheduled_for = date.fromisoformat(d) if d else None
            except ValueError:
                note.scheduled_for = None
            apply_media(note, f)
            if not (note.text or note.image or note.audio):
                flash("Пустую записку не сохраняю")
                return redirect(request.url)
            db.session.add(note)
            db.session.commit()
            flash("Записка сохранена")
            return redirect(url_for("admin_notes"))
        return render_template("admin/note_edit.html", note=note)

    @app.post("/admin/note/<int:nid>/delete")
    @require_admin
    def admin_note_delete(nid):
        check_csrf()
        note = db.get_or_404(Note, nid)
        S.delete(note.image)
        S.delete(note.audio)
        db.session.delete(note)
        db.session.commit()
        flash("Удалено")
        return redirect(url_for("admin_notes"))


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
