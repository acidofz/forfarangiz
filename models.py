from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Envelope(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)        # "Открой, когда грустно"
    emoji = db.Column(db.String(16), default="💌")
    body = db.Column(db.Text, default="")                    # письмо
    image = db.Column(db.String(255))                        # имя файла в uploads/
    audio = db.Column(db.String(255))                        # голосовое
    music_url = db.Column(db.String(500))                    # ссылка на песню
    position = db.Column(db.Integer, default=0)
    published = db.Column(db.Boolean, default=False)         # видно ли ей
    open_count = db.Column(db.Integer, default=0)
    first_opened_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Note(db.Model):
    """Записка дня."""
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, default="")
    image = db.Column(db.String(255))
    audio = db.Column(db.String(255))
    scheduled_for = db.Column(db.Date)       # конкретная дата, иначе — из очереди
    published_on = db.Column(db.Date)        # в какой день реально вышла
    seen_at = db.Column(db.DateTime)         # открыла на сайте
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class KV(db.Model):
    """Настройки и служебные значения (chat_id в Telegram, дата счётчика и т.п.)."""
    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text)

    @staticmethod
    def get(key, default=None):
        row = db.session.get(KV, key)
        return row.value if row and row.value is not None else default

    @staticmethod
    def set(key, value):
        row = db.session.get(KV, key) or KV(key=key)
        row.value = None if value is None else str(value)
        db.session.add(row)
        db.session.commit()


class MissYou(db.Model):
    """Нажатия «Скучаю»."""
    id = db.Column(db.Integer, primary_key=True)
    sender = db.Column(db.String(8), nullable=False)      # "her" | "me"
    delivered = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SharedItem(db.Model):
    """Общее пространство: хотелки, фильмы, планы."""
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(8), nullable=False)        # "wish" | "movie" | "plan"
    text = db.Column(db.String(300), nullable=False)
    link = db.Column(db.String(500))
    plan_date = db.Column(db.Date)
    done = db.Column(db.Boolean, default=False)
    author = db.Column(db.String(8), nullable=False)      # "her" | "me"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    done_at = db.Column(db.DateTime)


class SharedPhoto(db.Model):
    """Общий фотоальбом."""
    id = db.Column(db.Integer, primary_key=True)
    path = db.Column(db.String(255), nullable=False)
    caption = db.Column(db.String(200))
    author = db.Column(db.String(8), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Moment(db.Model):
    """Лента «Наша история» для страницы 100 дней."""
    id = db.Column(db.Integer, primary_key=True)
    day = db.Column(db.Date)                              # можно без даты
    title = db.Column(db.String(120), nullable=False)
    text = db.Column(db.Text, default="")
    image = db.Column(db.String(255))
    position = db.Column(db.Integer, default=0)
    published = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class QuestStep(db.Model):
    """Вопросы второго квеста (100 дней). Ответы хранятся только в базе."""
    id = db.Column(db.Integer, primary_key=True)
    quest = db.Column(db.String(16), nullable=False, default="100")
    position = db.Column(db.Integer, default=0)
    question = db.Column(db.String(300), nullable=False)
    answers = db.Column(db.Text, nullable=False)          # по одному варианту на строку
    hint = db.Column(db.String(300))
    success = db.Column(db.String(200))


class Reason(db.Model):
    """«100 причин, почему я тебя люблю» — открываются после квеста «100 дней»."""
    id = db.Column(db.Integer, primary_key=True)
    position = db.Column(db.Integer, default=0)
    text = db.Column(db.Text, nullable=False)


DEFAULT_ENVELOPES = [
    ("Открой, когда грустно", "🌧️"),
    ("Открой, когда скучаешь по мне", "🫂"),
    ("Открой, когда злишься на меня", "😤"),
    ("Открой, когда не можешь уснуть", "🌙"),
    ("Открой, когда устала", "☕"),
    ("Открой, когда хочешь улыбнуться", "🌸"),
    ("Открой, когда сомневаешься в себе", "💪"),
    ("Открой в свой день рождения", "🎂"),
]
