from sqlalchemy import text


def init_db(db, Word):
    """Initialize database and create tables"""
    db.create_all()
    add_is_deleted_column(db)


def add_is_deleted_column(db):
    """Add is_deleted column to user_word_progress table if it doesn't exist"""
    with db.engine.connect() as conn:
        # Check if column already exists (works for SQLite, PostgreSQL)
        result = conn.execute(text(
            "SELECT COUNT(*) FROM pragma_table_info('user_word_progress') WHERE name='is_deleted'"
        )).fetchone()

        if result and result[0] == 0:
            # Column doesn't exist, add it
            conn.execute(text(
                "ALTER TABLE user_word_progress ADD COLUMN is_deleted BOOLEAN DEFAULT 0"
            ))
            conn.commit()
