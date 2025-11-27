"""
===============================================================================
THIS SCRIPT IS DESIGNED TO RUN AS A CONTINUOUSLY RUNNING BACKGROUND SERVICE.
USE A SYSTEMD USER SERVICE, DOCKER CONTAINER, OR SUPERVISORD TO KEEP IT ALIVE.
===============================================================================
"""

import asyncio
import signal
from datetime import datetime, timedelta, timezone

from equity_research.omniconf import config, logger
from equity_research.data_fetcher.yfinance_client import YFinanceClient
from equity_research.database.manager import DBManager
from equity_research.database.models import INTERVAL_MODELS


SHUTDOWN = False


def _setup_signal_handlers():
    """
    Attach SIGINT/SIGTERM handlers for graceful shutdown when run under systemd.
    """
    loop = asyncio.get_event_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_shutdown)
        except NotImplementedError:
            # Windows or environments where signal handlers aren't supported
            pass


def _request_shutdown():
    global SHUTDOWN
    SHUTDOWN = True
    logger.info("Shutdown signal received. Stopping after current cycle...")


async def run_one_fetch_cycle(client: YFinanceClient):
    """
    Runs a single fetch loop for all tickers/intervals.
    Factored out for readability and testability.
    """
    TICKERS = config.yf_tickers
    INTERVALS = config.yf_intervals

    start_time = datetime.now(timezone.utc)
    logger.info(f"--- Starting fetch cycle at {start_time.isoformat()} ---")

    tasks = []

    for ticker in TICKERS:
        for interval in INTERVALS:
            model = INTERVAL_MODELS[interval]

            latest_ts = await client.get_latest_timestamp_utc(ticker, model)
            skip_duration = timedelta(hours=config.yf_fetch_skip_hours)

            if latest_ts is None:
                logger.info(f"[{ticker}@{interval}] No data found. Scheduling fetch.")
                tasks.append(client.fetch_and_save_data(ticker, interval))
                continue

            age = start_time - latest_ts
            if age > skip_duration:
                logger.info(
                    f"[{ticker}@{interval}] Data stale ({age} old > {config.yf_fetch_skip_hours}h). Fetching…"
                )
                tasks.append(client.fetch_and_save_data(ticker, interval))
            else:
                logger.debug(
                    f"[{ticker}@{interval}] Up-to-date ({age} old ≤ {config.yf_fetch_skip_hours}h). Skipping."
                )

    if not tasks:
        logger.info("Nothing to fetch this cycle.")
        return

    logger.info(f"Executing {len(tasks)} concurrent fetch tasks…")
    await asyncio.gather(*tasks)
    logger.info("Fetch cycle completed.")


async def main_fetcher():
    """
    Main long-running service loop.
    Safe, production-ready, and continuously operating.
    """
    db_manager = DBManager(db_path=config.yf_db_path)
    client = None

    try:
        logger.info("Ensuring database is initialized...")
        db_manager.create_db()

        client = YFinanceClient(db_manager=db_manager)

        sleep_seconds = config.yf_poll_interval_seconds

        while not SHUTDOWN:
            try:
                await run_one_fetch_cycle(client)
            except Exception as e:
                logger.exception(f"Unhandled error in fetch cycle: {e}")
                logger.warning("Applying 30-second backoff before retry.")
                await asyncio.sleep(30)
                continue  # Continue main loop

            # Normal sleep between cycles
            logger.info(f"Sleeping {sleep_seconds}s before next cycle...")
            await asyncio.sleep(sleep_seconds)

    finally:
        # Ensures database is closed even on force kill when Python gets chance to run cleanup
        try:
            db_manager.close()
            logger.info("Database connection closed.")
        except Exception:
            logger.exception("Failed to close DB cleanly.")

        logger.info("Fetcher exiting gracefully.")


if __name__ == "__main__":
    try:
        _setup_signal_handlers()
        asyncio.run(main_fetcher())
    except KeyboardInterrupt:
        logger.info("Fetcher interrupted by user.")
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
