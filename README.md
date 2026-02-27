# Swedish Practice

Interactive Swedish language learning app with flashcards and exercises.

## Features

- **Flashcards** - Spaced repetition system for vocabulary learning (5 levels)
- **Verb exercises** - Learn and practice Swedish verb forms
- **Noun endings** - Practice noun gender and declension
- **Prepositions** - Fill-in-the-blank preposition exercises
- **Pronouns** - Practice Swedish pronoun usage

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the server:
```bash
python main.py
```

3. Open `http://localhost:5432` in your browser

## Project Structure

```
svenska/
├── main.py           # Flask app entry point
├── lib/
│   └── models.py     # Database models and intervals
├── app/
│   ├── __init__.py   # App package init
│   ├── init_db.py    # Database initialization
│   └── routes.py     # API routes
├── templates/        # HTML templates
├── static/           # Static assets (CSS, JS)
├── data/             # JSON data files
└── venv/             # Virtual environment (ignored)
```

## Database

Uses SQLite. Database file `flashcards.db` is automatically created on first run.

## API Endpoints

- `POST /api/user` - Create/get user by Telegram ID
- `GET /api/cards/next` - Get next card for review
- `POST /api/cards/<id>/review` - Submit review answer
- `POST /api/cards/<id>/delete` - Skip/delete a card
- `POST /api/settings/flashcard-mode` - Set display mode
- `POST /api/settings/reset-progress` - Reset user progress
- `GET /api/stats` - Get user statistics
- `GET /api/stats/levels` - Get word count by level
