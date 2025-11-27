import yfinance as yf
import pandas as pd
import asyncio
from datetime import datetime, timezone
import pytz
from equity_research.utils.rate_limiter import AsyncRateLimiter
from equity_research.database.manager import DBManager
from equity_research.database.models import INTERVAL_MODELS
from equity_research.omniconf import config, logger


class YFinanceClient:
    def __init__(self, db_manager: DBManager):
        # Initialize rate limiter with values from config
        max_calls = config.yf_rate_limit_calls
        period = config.yf_rate_limit_period
        self.rate_limiter = AsyncRateLimiter(
            max_calls=max_calls, period=period, strict=True, jitter_percent=0.1
        )
        self.db_manager = db_manager

    async def get_latest_timestamp_utc(self, ticker: str, model):
        """Finds the max timestamp (UTC) for a ticker in the database table.
        Returns None if no data exists."""

        # This query must be run in a separate thread to avoid blocking the event loop
        def get_max_ts():
            with self.db_manager.get_session() as session:
                max_ts = (
                    session.query(model.timestamp)
                    .filter(model.ticker == ticker)
                    .order_by(model.timestamp.desc())
                    .first()
                )
                return max_ts[0].replace(tzinfo=timezone.utc) if max_ts else None

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, get_max_ts)

    def _transform_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardizes Yahoo Finance DataFrame for database insertion."""
        if df.empty:
            return df

        # --- FIX: Flatten MultiIndex Columns if they exist ---
        if isinstance(df.columns, pd.MultiIndex):
            # Yahoo Finance often returns a MultiIndex (e.g., ('Close', 'TICKER')) even for a single ticker.
            # Flatten to use the first level (e.g., 'Close') as the column name.
            df.columns = df.columns.get_level_values(0)

        # Convert index (timestamp) to UTC and remove timezone info for DB storage
        if df.index.tz is not None:
            df.index = df.index.tz_convert(timezone.utc).tz_localize(None)
        else:
            # Handle case where index might be naive (shouldn't happen with yfinance but for robustness)
            df.index = df.index.tz_localize(timezone.utc).tz_localize(None)

        df = df.rename(
            columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )
        df = df.drop(
            columns=["Adj Close", "Dividends", "Stock Splits"], errors="ignore"
        )
        df["timestamp"] = df.index
        return df

    async def fetch_and_save_data(self, ticker: str, interval: str):
        try:
            model = INTERVAL_MODELS[interval]

            # logger.info(f"[TASK] {ticker}@{interval}: Starting fetch.")

            # 1. Determine start date for fetch (from database)
            latest_ts = await self.get_latest_timestamp_utc(ticker, model)

            # yfinance `start` parameter is inclusive, so we add the smallest duration to avoid re-fetching the last bar
            start_date = latest_ts.strftime("%Y-%m-%d") if latest_ts else None

            logger.debug(
                f"[TASK] {ticker}@{interval}: Latest DB timestamp is {latest_ts}. Fetching from {start_date}"
            )

            await self.rate_limiter.acquire()

            # 2. Asynchronously fetch data from yfinance
            # yfinance is not async, so we run it in a thread pool
            def yf_download_blocking():
                # We use `auto_adjust=False` to get raw Open/High/Low/Close
                # Setting start=None and end=None will fetch all data up to 'now'
                return yf.download(
                    tickers=ticker,
                    start=start_date,
                    interval=interval,
                    prepost=False,  # We only care about regular hours
                    actions=False,  # No need for dividends/splits in the OHLCV data
                    auto_adjust=True,
                    progress=False,  # Suppress output
                    period="max",  # If start_date is None, this fetches all data
                    # cache=self.cache_dir,
                )

            loop = asyncio.get_event_loop()
            df = await loop.run_in_executor(None, yf_download_blocking)

            # 3. Process and save data
            if df.empty:
                logger.info(
                    f"[TASK] {ticker}@{interval}: No new data found or fetch failed."
                )
                return f"No new data for {ticker}@{interval}"

            df = self._transform_df(
                df.loc[df.index.tz_localize(None) > latest_ts.replace(tzinfo=None)]
                if latest_ts
                else df
            )
            df["ticker"] = ticker

            if df.empty:
                logger.info(
                    f"[TASK] {ticker}@{interval}: New data was fetched, but all rows were already present."
                )
                return f"Already up to date for {ticker}@{interval}"

            logger.info(
                f"[TASK] {ticker}@{interval}: Found {len(df)} new records. Saving to DB."
            )

            # 4. Asynchronously insert data into the database
            def insert_blocking():
                self.db_manager.insert_dataframe(
                    df=df, model=model, if_exists="append", index=False
                )

            await loop.run_in_executor(None, insert_blocking)

            logger.info(
                f"[TASK] {ticker}@{interval}: Successfully saved {len(df)} records."
            )
            return f"Successfully fetched and saved {len(df)} records for {ticker}@{interval}"
        except Exception as e:
            logger.exception(
                f"[FAIL] {ticker}@{interval}: Failed to fetch and save data."
            )
            raise
