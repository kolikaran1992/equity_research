from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
import pandas as pd
from equity_research.database.config import (
    get_engine,
    get_session as get_session_factory,
    Base,
)


class DBManager:
    def __init__(self, db_path=None):
        self.engine = get_engine(db_path)
        # get_session is a factory function that returns a Session class
        self.SessionLocal = get_session_factory(self.engine)

    def get_session(self) -> Session:
        """Returns a new session instance. Used for threading/concurrent access."""
        return self.SessionLocal

    def create_db(self):
        """Create all tables defined in Base's metadata."""
        Base.metadata.create_all(self.engine)

    def drop_db(self):
        """Drop all tables defined in Base's metadata."""
        Base.metadata.drop_all(self.engine)

    def list_tables(self):
        """List all existing tables."""
        inspector = inspect(self.engine)
        return inspector.get_table_names()

    def drop_table(self, model):
        """Drop a specific table corresponding to the given ORM model.

        Parameters
        ----------
        model : Declarative model class
            The SQLAlchemy ORM model class whose table should be dropped."""
        model.__table__.drop(self.engine)

    def insert_record(self, record):
        """Insert a new record (ORM object)."""
        with self.get_session() as session:
            session.add(record)
            session.commit()

    def insert_dataframe(
        self,
        df: pd.DataFrame,
        model: Base,
        if_exists: str = "append",
        index: bool = False,
    ):
        """Bulk insert a Pandas DataFrame into the specified table using SQLAlchemy engine.

        This method is preferred for high-volume data insertion.

        Parameters
        ----------
        df : pd.DataFrame
            The DataFrame to insert.
        model : Declarative model class
            The SQLAlchemy ORM model class to insert into (provides the table name).
        if_exists : str, optional
            How to behave if the table already exists. {'fail', 'replace', 'append'}, by default 'append'
        index : bool, optional
            Whether to include the DataFrame index as a column, by default False
        """
        table_name = model.__tablename__
        # Use a transaction for fast insertion
        with self.engine.begin() as connection:
            df.to_sql(table_name, con=connection, if_exists=if_exists, index=index)

    def delete_record(self, model, record_id):
        """Delete a record by primary key."""
        with self.get_session() as session:
            record = session.query(model).get(record_id)
            if record:
                session.delete(record)
                session.commit()

    def query_all(self, model):
        """Return all records of a model."""
        with self.get_session() as session:
            return session.query(model).all()

    def query_filter(self, model, **filters):
        """Filter records by given conditions."""
        with self.get_session() as session:
            return session.query(model).filter_by(**filters).all()

    def delete_all_from_table(self, model):
        """Delete all rows from a table."""
        with self.get_session() as session:
            session.query(model).delete()
            session.commit()

    def query_to_df(self, sql: str, params: dict = None) -> pd.DataFrame:
        """Execute a raw SQL query and return results as a Pandas DataFrame.

        Parameters
        ----------
        sql : str
            SQL query (can include placeholders like :param)
        params : dict, optional
            Query parameters (passed safely to SQLAlchemy)

        Returns
        -------
        pandas.DataFrame"""
        with self.engine.connect() as connection:
            return pd.read_sql(text(sql), con=connection, params=params)

    def close(self):
        """The engine and session pool will close automatically on garbage collection,
        but we can add a placeholder for explicit cleanup if needed later.
        """
        # No need to explicitly close the engine in this simple setup
        pass
