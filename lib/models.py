from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy

# Create db instance - will be initialized with app in main.py
db = SQLAlchemy()


# ============= MODELS =============

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)  # Telegram user ID
    username = db.Column(db.String(100))
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.now)
    flashcard_mode = db.Column(db.String(20), default='word_first')  # 'translation_first' or 'word_first'


class Word(db.Model):
    __tablename__ = 'words'
    id = db.Column(db.Integer, primary_key=True)
    word = db.Column(db.String(200), nullable=False)
    translation = db.Column(db.String(200), nullable=False)
    details = db.Column(db.Text, nullable=True)  # Additional word details (gender, forms, examples, etc.)
    word_type = db.Column(db.String(50), nullable=True)  # en_noun, ett_noun, verb, etc.
    example_swedish = db.Column(db.Text, nullable=True)  # Example sentence in Swedish
    example_english = db.Column(db.Text, nullable=True)  # Example sentence translation


class UserWordProgress(db.Model):
    __tablename__ = 'user_word_progress'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    word_id = db.Column(db.Integer, db.ForeignKey('words.id'), nullable=False)
    level = db.Column(db.Integer, default=0, nullable=False)
    next_review_at = db.Column(db.DateTime, nullable=False)
    last_review_at = db.Column(db.DateTime)
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)

    __table_args__ = (db.UniqueConstraint('user_id', 'word_id', name='unique_user_word'),)


# ============= INTERVALS =============

# Maximum mastery level for words
MAX_MASTERY_LEVEL = 4

INTERVALS = {
    0: timedelta(minutes=1),
    1: timedelta(days=1),
    2: timedelta(days=3),
    3: timedelta(days=7),
    MAX_MASTERY_LEVEL: timedelta(days=21),
}
