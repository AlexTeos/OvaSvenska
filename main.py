import argparse
import os

from flask import Flask
from flask_cors import CORS

from lib.models import db, User, Word, UserWordProgress, INTERVALS, MAX_MASTERY_LEVEL


# Configuration
app = Flask(__name__, template_folder='templates')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///flashcards.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)
CORS(app)


# Import routes from app package
from app import register_routes

# Register all routes
register_routes(app, db)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--host', default='0.0.0.0')
    p.add_argument('--port', type=int, default=5432)
    args = p.parse_args()

    # Auto-init database on first run
    if not os.path.exists('flashcards.db'):
        with app.app_context():
            from app import init_db
            init_db(db, Word)

    app.run(debug=True, host=args.host, port=args.port)

