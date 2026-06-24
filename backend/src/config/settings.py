import os
from dotenv import load_dotenv


_DOTENV_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
)

load_dotenv(dotenv_path=_DOTENV_PATH, override=True)

class Config:
    # Use MySQL for production/local if configured in .env, fallback to default
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "mysql+pymysql://root:LSQ123456@localhost/crofinben?charset=utf8mb4")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.getenv("SECRET_KEY", "your_secret_key_here")
    DEBUG = True
