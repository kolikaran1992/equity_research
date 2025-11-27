from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from pathlib import Path
from equity_research.omniconf import config
from equity_research.database.models import Base


def get_engine(db_path=None):
    """Create an SQLAlchemy engine for SQLite."""
    db_path = db_path or config.base_db_file
    Path(db_path).parent.mkdir(exist_ok=True, parents=True)
    return create_engine(f"sqlite:///{db_path}", echo=False)


def get_session(engine):
    """Return a new SQLAlchemy session."""
    Session = sessionmaker(bind=engine)
    return Session()
