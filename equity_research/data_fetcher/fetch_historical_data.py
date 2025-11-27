import argparse
import pandas as pd
from equity_research.omniconf import logger, config
from equity_research.database.manager import DBManager

VALID_INTERVALS = config.yf_intervals


def get_historical_data_df(
    start_date: str, end_date: str, interval: str, ticker: str
) -> pd.DataFrame:
    """
    Synchronously fetches historical stock price data for a given ticker and
    date range from the database and returns it as a Pandas DataFrame.

    Args:
        start_date (str): The start date for the query (YYYY-MM-DD format).
        end_date (str): The end date for the query (YYYY-MM-DD format).
        interval (str): The data interval (e.g., '1d', '1h').
        ticker (str): The stock ticker symbol.

    Returns:
        pd.DataFrame: A DataFrame containing the historical data.
    """
    if interval not in VALID_INTERVALS:
        logger.error(f"Invalid interval: {interval}. Must be one of {VALID_INTERVALS}")
        return pd.DataFrame()  # Return empty DataFrame on error

    try:
        db_manager = DBManager(db_path=config.yf_db_path)

        # Table name is dynamically generated as 'price_data_{interval}'
        table_name = f"price_data_{interval}"

        # Construct the SQL query
        sql_query = f"""
        SELECT 
            ticker, 
            timestamp, 
            open, 
            high, 
            low, 
            close, 
            volume
        FROM 
            {table_name}
        WHERE 
            ticker = :ticker AND 
            timestamp BETWEEN :start_date AND :end_date
        ORDER BY 
            timestamp ASC
        """

        params = {"ticker": ticker, "start_date": start_date, "end_date": end_date}

        logger.info(
            f"Querying data for {ticker} ({interval}) from {start_date} to {end_date}..."
        )

        df = db_manager.query_to_df(sql=sql_query, params=params)

        logger.info(f"Retrieved {len(df)} records for {ticker}.")

        df["timestamp"] = pd.to_datetime(df["timestamp"])

        return df

    except Exception as e:
        logger.error(f"An error occurred during data fetching: {e}")
        return pd.DataFrame()


def get_all_tickers_in_interval(interval: str = "1d") -> list[str]:
    """
    Synchronously fetches all unique ticker symbols from the specified interval's table.
    Defaults to the '1d' (daily) table.

    Args:
        interval (str): The data interval (e.g., '1d', '1h'). Defaults to '1d'.

    Returns:
        list[str]: A list of unique ticker symbols.
    """
    if interval not in VALID_INTERVALS:
        logger.error(f"Invalid interval: {interval}. Must be one of {VALID_INTERVALS}")
        return []

    try:
        db_manager = DBManager(db_path=config.yf_db_path)
        table_name = f"price_data_{interval}"

        # SQL query to select all distinct ticker names
        sql_query = f"""
        SELECT DISTINCT 
            ticker
        FROM 
            {table_name}
        ORDER BY 
            ticker ASC
        """

        logger.info(f"Querying all unique tickers from the '{interval}' table...")

        df = db_manager.query_to_df(sql=sql_query)

        if df.empty:
            logger.warning(f"No tickers found in the table '{table_name}'.")
            return []

        # Extract the list of tickers from the DataFrame
        tickers = df["ticker"].tolist()

        logger.info(f"Found {len(tickers)} unique tickers.")
        return tickers

    except Exception as e:
        logger.error(f"An error occurred while fetching tickers: {e}")
        return []
