# Flask app package
__all__ = ['init_db', 'register_routes']


def init_db(db=None, Word=None):
    """Initialize database and create tables"""
    if db is None or Word is None:
        from main import db as _db, Word as _Word
    else:
        _db, _Word = db, Word
    from .init_db import init_db as _init_db
    return _init_db(_db, _Word)


def register_routes(app, db):
    """Register all routes with the Flask app"""
    from .routes import register_routes as _register_routes
    return _register_routes(app, db)
