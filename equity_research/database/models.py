from sqlalchemy import Column, Integer, String, DateTime, Float, UniqueConstraint, MetaData
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime, timezone
from equity_research.omniconf import config

Base = declarative_base()
INTERVALS = config.yf_intervals

# Dynamically generate table names for unique constraints
metadata = MetaData()

def now_utc():
    return datetime.now(timezone.utc)

class PriceDataMixin:
    id = Column(Integer, primary_key=True)
    ticker = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(Integer)


def create_price_model(interval: str):
    """Dynamically creates a PriceData model for a given interval."""
    tablename = f'price_data_{interval}'
    unique_constraint_name = f'_ticker_timestamp_{interval}_uc'

    # Use type() to create a new class dynamically
    # The third argument is a dictionary of class attributes
    Model = type(
        f'PriceData{interval.upper()}', 
        (PriceDataMixin, Base), # Inherit from PriceDataMixin and Base
        {
            '__tablename__': tablename,
            '__table_args__': (
                UniqueConstraint('ticker', 'timestamp', name=unique_constraint_name),
            )
        }
    )
    return Model


# Create a dictionary mapping interval strings to their dynamically generated model classes
INTERVAL_MODELS = {interval: create_price_model(interval) for interval in INTERVALS}

# Export all model classes for use in other parts of the application
# The names must be explicitly defined for other files to import them
# We will use the model map instead, so we only export Base and INTERVAL_MODELS

# Old explicit imports (e.g. PriceData1M) are now replaced by using INTERVAL_MODELS in other files
