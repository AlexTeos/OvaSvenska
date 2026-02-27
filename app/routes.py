import logging
from datetime import datetime, timedelta
from flask import request, jsonify, render_template, send_from_directory
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


def register_routes(app, db):
    """Register all routes with the Flask app"""
    # Import models from main (to avoid circular import)
    from main import User, Word, UserWordProgress, INTERVALS, MAX_MASTERY_LEVEL

    def parse_exclude_ids(exclude_word_id, exclude_word_ids_str):
        """Parse exclude word IDs from request parameters.

        Args:
            exclude_word_id: Single exclude ID as integer or string
            exclude_word_ids_str: Comma-separated list of exclude IDs

        Returns:
            List of word IDs to exclude
        """
        exclude_ids = []
        if exclude_word_id and not isinstance(exclude_word_id, str):
            exclude_ids = [exclude_word_id]
        elif exclude_word_ids_str and ',' in exclude_word_ids_str:
            exclude_ids = [int(x) for x in exclude_word_ids_str.split(',') if x.strip()]
        elif exclude_word_id:
            exclude_ids = [exclude_word_id]
        return exclude_ids

    def build_word_response(word, level=None):
        """Build JSON response for a word card.

        Args:
            word: Word model instance
            level: Optional progress level

        Returns:
            Dictionary with word data
        """
        return {
            'word_id': word.id,
            'word': word.word,
            'translation': word.translation,
            'details': word.details,
            'word_type': word.word_type,
            'example_swedish': word.example_swedish,
            'example_english': word.example_english,
            'level': level
        }

    def get_ready_for_review(user_id, exclude_ids, now):
        """Get a card that's ready for review.

        Args:
            user_id: User ID
            exclude_ids: List of word IDs to exclude
            now: Current datetime

        Returns:
            Tuple of (progress_obj, word) or None
        """
        query = db.session.query(UserWordProgress, Word)\
            .join(Word, UserWordProgress.word_id == Word.id)\
            .filter(UserWordProgress.user_id == user_id)\
            .filter(UserWordProgress.next_review_at <= now)\
            .filter(UserWordProgress.is_deleted == False)

        if exclude_ids:
            query = query.filter(Word.id.notin_(exclude_ids))

        return query.order_by(UserWordProgress.next_review_at.asc()).first()

    def get_new_word(user_id, exclude_ids):
        """Get a new word that hasn't been started yet.

        Args:
            user_id: User ID
            exclude_ids: List of word IDs to exclude

        Returns:
            Word model instance or None
        """
        new_word_query = db.session.query(Word)\
            .outerjoin(UserWordProgress,
                (UserWordProgress.word_id == Word.id) &
                (UserWordProgress.user_id == user_id))\
            .filter(UserWordProgress.id.is_(None))\
            .filter(Word.id.notin_(
                db.session.query(UserWordProgress.word_id)
                    .filter_by(user_id=user_id)
                    .filter(UserWordProgress.is_deleted == True)
            ))

        if exclude_ids:
            new_word_query = new_word_query.filter(Word.id.notin_(exclude_ids))

        return new_word_query.order_by(Word.id).first()

    def validate_user(user_id):
        """Validate user exists and return user instance.

        Args:
            user_id: User ID to validate

        Returns:
            Tuple of (user, error_response) where error_response is None if valid
        """
        if not user_id:
            return None, (jsonify({'error': 'user_id required'}), 400)

        user = db.session.get(User, user_id)
        if not user:
            return None, (jsonify({'error': 'User not found'}), 404)

        return user, None

    def validate_boolean(value, field_name):
        """Validate that a value is a boolean.

        Args:
            value: Value to validate
            field_name: Name of the field for error message

        Returns:
            Tuple of (bool_value, error_response) where error_response is None if valid
        """
        if value is None:
            return None, (jsonify({'error': f'{field_name} required'}), 400)
        if not isinstance(value, bool):
            return None, (jsonify({'error': f'{field_name} must be a boolean'}), 400)
        return value, None

    def validate_string(value, field_name, allowed_values=None):
        """Validate that a value is a string and optionally check against allowed values.

        Args:
            value: Value to validate
            field_name: Name of the field for error message
            allowed_values: Optional list of allowed string values

        Returns:
            Tuple of (string_value, error_response) where error_response is None if valid
        """
        if not value:
            return None, (jsonify({'error': f'{field_name} required'}), 400)
        if not isinstance(value, str):
            return None, (jsonify({'error': f'{field_name} must be a string'}), 400)
        if allowed_values and value not in allowed_values:
            return None, (jsonify({'error': f'Invalid {field_name}. Must be one of: {", ".join(allowed_values)}'}), 400)
        return value, None


    @app.route("/")
    def web():
        return render_template('index.html')


    @app.route('/<page_name>')
    def serve_page(page_name):
        # Don't process files with extensions (like .xml, .json, .txt)
        if '.' in page_name and not page_name.endswith('.html'):
            from flask import abort
            abort(404)
        if not page_name.endswith('.html'):
            page_name = page_name + '.html'
        try:
            return render_template(page_name)
        except Exception:
            from flask import abort
            abort(404)


    @app.route('/data/<path:filename>')
    def data_file(filename):
        import os
        data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
        return send_from_directory(data_dir, filename)


    @app.route('/favicon.ico')
    def favicon():
        return ('', 204)


    # ============= API: USER =============

    @app.route('/api/user', methods=['POST'])
    def create_or_get_user():
        """Create a new user or get existing by Telegram ID"""
        data = request.get_json()
        telegram_id = data.get('id')
        username = data.get('username')
        first_name = data.get('first_name')
        last_name = data.get('last_name')

        if not telegram_id:
            return jsonify({'error': 'Telegram ID required'}), 400

        try:
            user = db.session.get(User, telegram_id)

            if not user:
                # Create new user
                user = User(
                    id=telegram_id,
                    username=username,
                    first_name=first_name,
                    last_name=last_name
                )
                db.session.add(user)
                db.session.commit()
                logger.info(f"Created new user: {telegram_id}")

            # Set default mode if not set
            if not user.flashcard_mode:
                user.flashcard_mode = 'word_first'
                db.session.commit()

            return jsonify({
                'id': user.id,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'flashcard_mode': user.flashcard_mode or 'word_first'
            }), 200
        except SQLAlchemyError as e:
            db.session.rollback()
            logger.error(f"Database error in create_or_get_user: {e}")
            return jsonify({'error': 'Internal server error'}), 500


    # ============= API: CARDS =============

    @app.route('/api/cards/next', methods=['GET'])
    def get_next_card():
        """Get the next card for review based on word order and readiness"""
        user_id = request.args.get('user_id')
        exclude_word_id = request.args.get('exclude', type=int)
        exclude_word_ids_str = request.args.get('exclude', type=str)  # Can be comma-separated list

        user, error = validate_user(user_id)
        if error:
            return error

        now = datetime.now()
        exclude_ids = parse_exclude_ids(exclude_word_id, exclude_word_ids_str)

        # Try to find a word ready for review
        progress = get_ready_for_review(user_id, exclude_ids, now)
        if progress:
            progress_obj, word = progress
            return jsonify(build_word_response(word, progress_obj.level))

        # If no ready cards, get a new word
        new_word = get_new_word(user_id, exclude_ids)
        if new_word:
            return jsonify(build_word_response(new_word, level=None))

        # No cards ready
        return jsonify({'error': 'No cards ready for review'}), 404


    @app.route('/api/cards/<int:word_id>/review', methods=['POST'])
    def review_card(word_id):
        """Submit a review (correct/incorrect) and update progress"""
        try:
            data = request.get_json()
            user_id = data.get('user_id')
            correct = data.get('correct')

            user, error = validate_user(user_id)
            if error:
                return error

            correct, error = validate_boolean(correct, 'correct')
            if error:
                return error

            progress = db.session.query(UserWordProgress).filter_by(
                user_id=user_id,
                word_id=word_id
            ).first()

            # Create progress if it doesn't exist (first time answering this word)
            if not progress:
                progress = UserWordProgress(
                    user_id=user_id,
                    word_id=word_id,
                    level=0,
                    next_review_at=datetime.now()
                )
                db.session.add(progress)

            # Update level based on correctness
            if correct:
                progress.level = min(progress.level + 1, MAX_MASTERY_LEVEL)
            else:
                progress.level = 0  # reset to 0

            # Calculate next review time using current timestamp
            now = datetime.now()
            interval = INTERVALS.get(progress.level, timedelta(hours=1))
            progress.last_review_at = now
            progress.next_review_at = now + interval

            db.session.commit()

            return jsonify({
                'word_id': word_id,
                'level': progress.level,
                'next_review_at': progress.next_review_at.isoformat()
            })
        except SQLAlchemyError as e:
            db.session.rollback()
            logger.error(f"Database error in review_card: {e}")
            return jsonify({'error': 'Internal server error'}), 500


    @app.route('/api/cards/<int:word_id>/delete', methods=['POST'])
    def delete_card(word_id):
        """Delete/skip a card by marking it as deleted"""
        try:
            data = request.get_json()
            user_id = data.get('user_id')

            if not user_id:
                return jsonify({'error': 'user_id required'}), 400

            user, error = validate_user(user_id)
            if error:
                return error

            progress = db.session.query(UserWordProgress).filter_by(
                user_id=user_id,
                word_id=word_id
            ).first()

            # Create progress if it doesn't exist
            if not progress:
                progress = UserWordProgress(
                    user_id=user_id,
                    word_id=word_id,
                    level=0,
                    next_review_at=datetime.now(),
                    is_deleted=True
                )
                db.session.add(progress)
            else:
                # Mark as deleted
                progress.is_deleted = True
                progress.last_review_at = datetime.now()

            db.session.commit()

            return jsonify({
                'word_id': word_id,
                'is_deleted': True
            }), 200
        except SQLAlchemyError as e:
            db.session.rollback()
            logger.error(f"Database error in delete_card: {e}")
            return jsonify({'error': 'Internal server error'}), 500


    # ============= API: SETTINGS =============

    @app.route('/api/settings/flashcard-mode', methods=['POST'])
    def set_flashcard_mode():
        """Set flashcard display mode"""
        try:
            data = request.get_json()
            user_id = data.get('user_id')
            mode = data.get('mode')

            user, error = validate_user(user_id)
            if error:
                return error

            mode, error = validate_string(mode, 'mode', ['translation_first', 'word_first'])
            if error:
                return error

            user.flashcard_mode = mode
            db.session.commit()

            return jsonify({'mode': user.flashcard_mode}), 200
        except SQLAlchemyError as e:
            db.session.rollback()
            logger.error(f"Database error in set_flashcard_mode: {e}")
            return jsonify({'error': 'Internal server error'}), 500


    @app.route('/api/settings/reset-progress', methods=['POST'])
    def reset_progress():
        """Reset all progress for a user"""
        try:
            data = request.get_json()
            user_id = data.get('user_id')
            confirm = data.get('confirm')

            user, error = validate_user(user_id)
            if error:
                return error

            if not confirm:
                return jsonify({'error': 'confirmation required'}), 400

            # Delete all progress for this user
            db.session.query(UserWordProgress).filter_by(user_id=user_id).delete()
            db.session.commit()

            return jsonify({'message': 'Progress reset successfully'}), 200
        except SQLAlchemyError as e:
            db.session.rollback()
            logger.error(f"Database error in reset_progress: {e}")
            return jsonify({'error': 'Internal server error'}), 500


    # ============= API: STATS =============

    @app.route('/api/stats', methods=['GET'])
    def get_stats():
        """Get user statistics"""
        user_id = request.args.get('user_id')

        user, error = validate_user(user_id)
        if error:
            return error

        # Total words in database
        total_words = db.session.query(Word).count()

        # User's progress
        user_progress = db.session.query(UserWordProgress).filter_by(user_id=user_id).all()

        # Count mastered words (max level, not deleted)
        mastered_count = sum(1 for p in user_progress if p.level == MAX_MASTERY_LEVEL and not p.is_deleted)

        # Count words ready for review (not deleted)
        now = datetime.now()
        ready_for_review = db.session.query(UserWordProgress)\
            .filter_by(user_id=user_id)\
            .filter(UserWordProgress.next_review_at <= now)\
            .filter(UserWordProgress.is_deleted == False)\
            .count()

        # Words remaining (not mastered, excluding deleted)
        words_remaining = total_words - mastered_count

        # Count unique words reviewed today (with last_review_at = today, not deleted)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        reviewed_today = db.session.query(UserWordProgress)\
            .filter_by(user_id=user_id)\
            .filter(UserWordProgress.last_review_at >= today_start)\
            .filter(UserWordProgress.is_deleted == False)\
            .distinct(UserWordProgress.word_id)\
            .count()

        return jsonify({
            'reviewed_today': reviewed_today,
            'words_remaining': words_remaining,
            'words_mastered': mastered_count,
            'words_due': ready_for_review
        }), 200

    @app.route('/api/stats/levels', methods=['GET'])
    def get_stats_levels():
        """Get word count by level for a user"""
        user_id = request.args.get('user_id')

        user, error = validate_user(user_id)
        if error:
            return error

        # Count words by level (exclude deleted words)
        level_counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}

        user_progress = db.session.query(UserWordProgress).filter_by(user_id=user_id).all()
        for progress in user_progress:
            # Skip deleted words
            if progress.is_deleted:
                continue
            if progress.level in level_counts:
                level_counts[progress.level] += 1

        # Total words in database
        total_words = db.session.query(Word).count()

        # Words not started (no progress)
        words_not_started = total_words - len(user_progress)

        return jsonify({
            'by_level': level_counts,
            'not_started': words_not_started,
            'total': total_words
        }), 200

