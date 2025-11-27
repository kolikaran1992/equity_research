DROP VIEW IF EXISTS price_data_1y;

CREATE VIEW price_data_1y AS WITH ordered AS (
    SELECT
        ticker,
        STRFTIME('%Y', timestamp) AS year,
        timestamp,
        open,
        high,
        low,
        close,
        volume,
        ROW_NUMBER() OVER (
            PARTITION BY ticker,
            STRFTIME('%Y', timestamp)
            ORDER BY
                timestamp ASC
        ) AS rn_open,
        ROW_NUMBER() OVER (
            PARTITION BY ticker,
            STRFTIME('%Y', timestamp)
            ORDER BY
                timestamp DESC
        ) AS rn_close
    FROM
        price_data_1d
)
SELECT
    ticker,
    year,
    -- Open = first timestamp row
    MAX(
        CASE
            WHEN rn_open = 1 THEN open
        END
    ) AS open,
    MAX(high) AS high,
    MIN(low) AS low,
    -- Close = last timestamp row
    MAX(
        CASE
            WHEN rn_close = 1 THEN close
        END
    ) AS close,
    SUM(volume) AS volume,
    -- Canonical timestamp representing that year
    year || '-01-01' AS timestamp
FROM
    ordered
GROUP BY
    ticker,
    year
ORDER BY
    ticker,
    year;