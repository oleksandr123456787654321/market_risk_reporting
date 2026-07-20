"""
database.py
------------
Creates the risk_data.db schema and populates it with:
- instruments (reference data across 5 desks)
- market_prices (real historical prices via yfinance)
- positions (synthetic holdings per instrument)
- pnl (daily P&L derived from real price moves)
"""

import os
import sqlite3
import numpy as np
import pandas as pd
import yfinance as yf

DB_PATH = 'data/risk_data.db'
START_DATE = '2024-07-01'
END_DATE = '2025-07-01'

INSTRUMENTS = {
    'TLT':      ('20+ Year Treasury ETF', 'Rates',       'Rates Desk'),
    'IEF':      ('7-10 Year Treasury ETF', 'Rates',      'Rates Desk'),
    'EURUSD=X': ('EUR/USD', 'FX',                        'FX Desk'),
    'GBPUSD=X': ('GBP/USD', 'FX',                        'FX Desk'),
    'AAPL':     ('Apple', 'Equities',                    'Equities Desk'),
    'MSFT':     ('Microsoft', 'Equities',                'Equities Desk'),
    'JPM':      ('JPMorgan', 'Equities',                 'Equities Desk'),
    'LQD':      ('Investment Grade Corp Bond ETF', 'Credit', 'Credit Desk'),
    'HYG':      ('High Yield Corp Bond ETF', 'Credit',   'Credit Desk'),
    'GLD':      ('Gold ETF', 'Commodities',              'Commodities Desk'),
    'USO':      ('Oil ETF', 'Commodities',               'Commodities Desk'),
}

# Simplification: all instruments are USD-denominated or USD-quoted (the FX
# pairs are quoted in USD terms). A real risk system would track underlying
# currency exposure separately and report multi-currency FX risk.
CURRENCY_DEFAULT = 'USD'


def create_schema(cursor):
    cursor.executescript("""
    DROP TABLE IF EXISTS pnl;
    DROP TABLE IF EXISTS positions;
    DROP TABLE IF EXISTS market_prices;
    DROP TABLE IF EXISTS instruments;

    CREATE TABLE instruments (
        instrument_id   TEXT PRIMARY KEY,
        name            TEXT NOT NULL,
        asset_class     TEXT NOT NULL,
        desk            TEXT NOT NULL,
        currency        TEXT NOT NULL
    );

    CREATE TABLE market_prices (
        instrument_id   TEXT NOT NULL,
        price_date      TEXT NOT NULL,
        price           REAL NOT NULL,
        PRIMARY KEY (instrument_id, price_date),
        FOREIGN KEY (instrument_id) REFERENCES instruments(instrument_id)
    );

    CREATE TABLE positions (
        position_id     INTEGER PRIMARY KEY AUTOINCREMENT,
        instrument_id   TEXT NOT NULL,
        desk            TEXT NOT NULL,
        quantity        REAL NOT NULL,
        open_date       TEXT NOT NULL,
        FOREIGN KEY (instrument_id) REFERENCES instruments(instrument_id)
    );

    CREATE TABLE pnl (
        position_id     INTEGER NOT NULL,
        pnl_date        TEXT NOT NULL,
        daily_pnl       REAL NOT NULL,
        market_value    REAL NOT NULL,
        PRIMARY KEY (position_id, pnl_date),
        FOREIGN KEY (position_id) REFERENCES positions(position_id)
    );
    """)


def populate_instruments(cursor):
    rows = [
        (ticker, name, asset_class, desk, CURRENCY_DEFAULT)
        for ticker, (name, asset_class, desk) in INSTRUMENTS.items()
    ]
    cursor.executemany(
        "INSERT INTO instruments VALUES (?, ?, ?, ?, ?)", rows
    )


def fetch_and_store_prices(cursor):
    tickers = list(INSTRUMENTS.keys())
    data = yf.download(tickers, start=START_DATE, end=END_DATE)['Close']

    price_rows = []
    for ticker in tickers:
        series = data[ticker].dropna()
        for date, price in series.items():
            price_rows.append((ticker, date.strftime('%Y-%m-%d'), float(price)))

    cursor.executemany(
        "INSERT INTO market_prices VALUES (?, ?, ?)", price_rows
    )
    return data  # return the raw price DataFrame, reused for positions/pnl


def generate_positions_and_pnl(cursor, price_data):
    np.random.seed(42)
    position_rows = []
    pnl_rows = []
    position_id = 1

    for ticker, (name, asset_class, desk) in INSTRUMENTS.items():
        prices = price_data[ticker].dropna()
        open_date = prices.index[0].strftime('%Y-%m-%d')

        # Random but plausible position size per instrument
        quantity = np.random.randint(1000, 10000)

        position_rows.append((position_id, ticker, desk, quantity, open_date))

        # Daily PnL = quantity * price change; market value = quantity * price
        daily_changes = prices.diff().dropna()
        for date, change in daily_changes.items():
            daily_pnl = quantity * change
            market_value = quantity * prices.loc[date]
            pnl_rows.append((position_id, date.strftime('%Y-%m-%d'),
                              float(daily_pnl), float(market_value)))

        position_id += 1

    cursor.executemany(
        "INSERT INTO positions VALUES (?, ?, ?, ?, ?)", position_rows
    )
    cursor.executemany(
        "INSERT INTO pnl VALUES (?, ?, ?, ?)", pnl_rows
    )


def main():
    os.makedirs('data', exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    create_schema(cursor)
    populate_instruments(cursor)
    price_data = fetch_and_store_prices(cursor)
    generate_positions_and_pnl(cursor, price_data)

    conn.commit()

    # Quick sanity check
    for table in ['instruments', 'market_prices', 'positions', 'pnl']:
        count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count} rows")

    conn.close()
    print(f"\nDatabase ready at {DB_PATH}")


if __name__ == '__main__':
    main()