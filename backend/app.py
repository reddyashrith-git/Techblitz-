import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from flask import Flask
from config import Config
from models import db
from data.seed import seed_database
from sqlalchemy import text


def ensure_techblitz_2_migrations(app):
    with app.app_context():
        db.create_all()
        engine = db.engine
        with engine.begin() as connection:
            test_columns = {
                'organization_id': 'INTEGER',
                'category': "VARCHAR(100) DEFAULT 'General'",
                'instructions': "TEXT DEFAULT ''",
                'visibility': "VARCHAR(30) DEFAULT 'PUBLIC'",
                'status': "VARCHAR(30) DEFAULT 'ACTIVE'",
                'access_code': 'VARCHAR(32)',
                'access_link': 'VARCHAR(64)',
                'start_at': 'DATETIME',
                'end_at': 'DATETIME',
                'max_attempts': 'INTEGER DEFAULT 1',
                'passing_percentage': 'FLOAT DEFAULT 40.0',
                'negative_marking': 'BOOLEAN DEFAULT 0',
                'negative_marks': 'FLOAT DEFAULT 0.0',
                'marks_per_question': 'FLOAT DEFAULT 1.0',
                'total_questions': 'INTEGER',
                'automatic_submission': 'BOOLEAN DEFAULT 1',
                'fullscreen_required': 'BOOLEAN DEFAULT 1',
                'tab_switch_detection': 'BOOLEAN DEFAULT 1',
                'copy_paste_restricted': 'BOOLEAN DEFAULT 1',
                'results_visible': 'BOOLEAN DEFAULT 0',
            }
            existing_test_columns = {
                row[1] for row in connection.execute(text("PRAGMA table_info(tests)")).all()
            } if engine.dialect.name == 'sqlite' else set()
            for column, column_type in test_columns.items():
                if engine.dialect.name == 'sqlite' and column not in existing_test_columns:
                    connection.execute(text(f"ALTER TABLE tests ADD COLUMN {column} {column_type}"))

            existing_question_columns = {
                row[1] for row in connection.execute(text("PRAGMA table_info(questions)")).all()
            } if engine.dialect.name == 'sqlite' else set()
            for column, column_type in {
                'organization_id': 'INTEGER',
                'question_bank_id': 'INTEGER',
            }.items():
                if engine.dialect.name == 'sqlite' and column not in existing_question_columns:
                    connection.execute(text(f"ALTER TABLE questions ADD COLUMN {column} {column_type}"))

            existing_registration_columns = {
                row[1] for row in connection.execute(text("PRAGMA table_info(registrations)")).all()
            } if engine.dialect.name == 'sqlite' else set()
            if engine.dialect.name == 'sqlite' and 'organization_id' not in existing_registration_columns:
                connection.execute(text("ALTER TABLE registrations ADD COLUMN organization_id INTEGER"))
            if engine.dialect.name == 'sqlite' and 'candidate_organization' not in existing_registration_columns:
                connection.execute(text("ALTER TABLE registrations ADD COLUMN candidate_organization VARCHAR(180) DEFAULT ''"))

            existing_candidate_columns = {
                row[1] for row in connection.execute(text("PRAGMA table_info(candidates)")).all()
            } if engine.dialect.name == 'sqlite' else set()
            if engine.dialect.name == 'sqlite' and 'candidate_organization' not in existing_candidate_columns:
                connection.execute(text("ALTER TABLE candidates ADD COLUMN candidate_organization VARCHAR(180) DEFAULT ''"))

def create_app(config_class=Config):
    app = Flask(
        __name__,
        template_folder='../frontend/templates',
        static_folder='../frontend/static',
        instance_path=str(BACKEND_DIR.parent / 'instance')
    )
    app.config.from_object(config_class)

    # Ensure required directories exist
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.instance_path, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    ensure_techblitz_2_migrations(app)

    # Register blueprints
    from routes.auth import auth_bp
    from routes.candidate import candidate_bp
    from routes.admin import admin_bp
    from routes.api import api_bp
    from routes.organizer import organizer_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(candidate_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(organizer_bp)

    # Auto-seed database tables on first launch
    with app.app_context():
        seed_database()

    return app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5050))
    print(f"Starting TECHBLITZ platform on http://127.0.0.1:{port}")
    app.run(host='0.0.0.0', port=port, debug=False)
