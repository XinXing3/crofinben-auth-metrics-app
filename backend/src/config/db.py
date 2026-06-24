from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

_DOTENV_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
)
load_dotenv(dotenv_path=_DOTENV_PATH, override=True)

DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://root:LSQ123456@localhost/crofinben?charset=utf8mb4")

engine = create_engine(DATABASE_URL, echo=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
