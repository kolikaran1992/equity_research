from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterable

from equity_research.database.config import get_engine, Base
from equity_research.omniconf import config, logger
import sqlparse


DB_PATH = Path(config.yf_db_path)


def load_sql_files(path: Path) -> Iterable[str]:
    """
    Load all .sql files from a directory or a single SQL file.

    Args:
        path: Path to .sql file or directory containing .sql files.

    Returns:
        Iterable of SQL string contents.

    Raises:
        FileNotFoundError: If path does not exist or contains no .sql files.
    """

    if not path.exists():
        raise FileNotFoundError(f"SQL path does not exist: {path}")

    if path.is_file():
        if not path.suffix.lower() == ".sql":
            raise ValueError(f"Provided file is not a .sql file: {path}")
        return [path.read_text()]

    # Directory, load all *.sql
    sql_files = sorted(path.glob("*.sql"))
    if not sql_files:
        raise FileNotFoundError(f"No .sql files found in directory: {path}")

    return [p.read_text() for p in sql_files]


def execute_sql(engine, sql_text: str) -> None:
    """
    Execute SQL which may contain multiple statements.
    SQLite only allows one statement per execute, so we split safely.
    """
    statements = [stmt.strip() for stmt in sqlparse.split(sql_text) if stmt.strip()]

    for idx, stmt in enumerate(statements, start=1):
        try:
            with engine.begin() as conn:
                conn.exec_driver_sql(stmt)
            logger.info(f"Executed SQL statement #{idx}")
        except Exception as e:
            logger.exception(f"Error executing SQL statement #{idx}: {stmt[:120]}...")
            raise RuntimeError(f"Failed to execute SQL statement #{idx}") from e


def setup_database() -> None:
    """
    Sets up database tables + views with robust error handling.
    """
    logger.info("Initializing database setup...")

    try:
        engine = get_engine(str(DB_PATH))
    except Exception as e:
        logger.exception("Failed to create database engine.")
        raise

    try:
        logger.info("Creating tables...")
        Base.metadata.create_all(engine)

        logger.info("Loading view SQL files...")
        sql_path = Path(config.non_physical_views_path)
        # sql_statements = load_sql_files(sql_path)

        logger.info(f"Creating views...")
        sql_texts = load_sql_files(sql_path)
        for sql_text in sql_texts:
            execute_sql(engine, sql_text)

        logger.info("Database schema + views created successfully.")

    except Exception:
        logger.exception("Database setup failed.")
        raise

    finally:
        # Ensure engine is disposed (frees connections)
        try:
            engine.dispose()
            logger.info("Database engine disposed.")
        except Exception:
            logger.warning("Engine disposal failed.", exc_info=True)


if __name__ == "__main__":
    try:
        setup_database()
    except Exception:
        logger.error("Fatal error during database setup.", exc_info=True)
        sys.exit(1)
