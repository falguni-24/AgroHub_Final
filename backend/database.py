import os
import shutil
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DB_PATH = os.path.join(BASE_DIR, "agriculture.db")

if os.environ.get("VERCEL") or not os.access(BASE_DIR, os.W_OK):
    DB_PATH = "/tmp/agriculture.db"
    if os.path.exists(SRC_DB_PATH) and not os.path.exists(DB_PATH):
        try:
            shutil.copy2(SRC_DB_PATH, DB_PATH)
        except Exception:
            pass
else:
    DB_PATH = SRC_DB_PATH

DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """Yield a SQLAlchemy database session and close it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
