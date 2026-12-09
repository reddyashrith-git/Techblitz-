import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'techblitz-secure-session-key-2026')
    
    # SQLite default, easily swappable to PostgreSQL or MySQL
    database_url = os.environ.get(
        'DATABASE_URL',
        f"sqlite:///{BASE_DIR / 'instance' / 'database.db'}"
    )
    if database_url.startswith('sqlite:///') and not database_url.startswith('sqlite:////'):
        sqlite_path = database_url[len('sqlite:///'):]
        database_url = f"sqlite:///{(BASE_DIR / sqlite_path).resolve().as_posix()}"
    SQLALCHEMY_DATABASE_URI = database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Uploads directory for Excel/CSV imports
    UPLOAD_FOLDER = str(BASE_DIR / 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload size
    ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}
    
    # Admin Credentials
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')
    
    # AI Question Generation Configuration (Optional)
    AI_PROVIDER = os.environ.get('AI_PROVIDER', 'template')  # 'openai', 'gemini', 'template'
    AI_API_KEY = os.environ.get('AI_API_KEY', '')
    AI_MODEL = os.environ.get('AI_MODEL', '')
    
    # Proctoring Defaults
    DEFAULT_MAX_VIOLATIONS = 3
    VIOLATION_WARNING_SECONDS = 20
    POLL_INTERVAL_MS = 2500
