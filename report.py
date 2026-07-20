"""
report.py
----------
Runs SQL queries against risk_data.db and produces the PnL-by-desk report:
- a single-day PnL snapshot (the "daily report")
- a monthly PnL rollup (the "monthly report")
Both charts share a consistent color scheme per desk.
"""

import os
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

DB_PATH = 'data/risk_data.db'
OUTPUT_DIR = 'outputs'

# Fixed color per desk so both charts look like the same product
DESK_COLORS = {
    'Commodities Desk': '#1f77b4',
    'Credit Desk':      '#ff7f0e',
    'Equities Desk':    '#2ca02c',
    'FX Desk':          '#d62728',
    'Rates Desk':       '#9467bd',
}


def get_connection():
    return sqlite3.connect(DB_PATH)


def daily_pnl_by_desk(conn):
    """Full daily PnL history by desk (used for later risk analysis, e.g. VaR)."""
    query = """
        SELECT
            p.desk,
            pnl.pnl_date,
            SUM(pnl.daily_pnl) AS total_pnl
        FROM pnl
        JOIN positions p ON pnl.position_id = p.position_id
        GROUP BY p.desk, pnl.pnl_date
        ORDER BY pnl.pnl_date, p.desk;
    """
    return pd.read_sql_query(query, conn)


def daily_snapshot_pnl(conn):
    """PnL by desk for the single most recent date in the dataset."""
    query = """
        SELECT
            p.desk,
            pnl.pnl_date,
            SUM(pnl.daily_pnl) AS total_pnl
        FROM pnl
        JOIN positions p ON pnl.position_id = p.position_id
        WHERE pnl.pnl_date = (SELECT MAX(pnl_date) FROM pnl)
        GROUP BY p.desk, pnl.pnl_date
        ORDER BY p.desk;
    """
    return pd.read_sql_query(query, conn)


def monthly_pnl_by_desk(conn):
    query = """
        SELECT
            p.desk,
            strftime('%Y-%m', pnl.pnl_date) AS month,
            SUM(pnl.daily_pnl) AS total_pnl
        FROM pnl
        JOIN positions p ON pnl.position_id = p.position_id
        GROUP BY p.desk, month
        ORDER BY month, p.desk;
    """
    return pd.read_sql_query(query, conn)


def compute_var_by_desk(daily_df, confidence_level=0.95):
    """Historical VaR per desk: the loss level such that only
    (1 - confidence_level) of days were worse than it."""
    percentile = (1 - confidence_level) * 100  # 95% confidence -> 5th percentile

    var_by_desk = (
        daily_df.groupby('desk')['total_pnl']
        .apply(lambda x: np.percentile(x, percentile))
        .reset_index()
        .rename(columns={'total_pnl': 'var_95'})
    )
    return var_by_desk


def plot_daily_snapshot(daily_snapshot_df):
    as_of_date = daily_snapshot_df['pnl_date'].iloc[0]
    desks = daily_snapshot_df['desk']
    colors = [DESK_COLORS[d] for d in desks]

    plt.figure(figsize=(10, 7))
    plt.bar(desks, daily_snapshot_df['total_pnl'], color=colors, width=0.6)
    plt.axhline(0, color='black', linewidth=0.8)
    plt.xlabel('Desk')
    plt.ylabel('PnL ($)')
    plt.title(f'Daily PnL by Desk — {as_of_date}')
    plt.xticks(rotation=20)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'daily_pnl_snapshot.png'), dpi=150, bbox_inches='tight')


def plot_monthly_pnl(monthly_df):
    pivot = monthly_df.pivot(index='month', columns='desk', values='total_pnl')
    pivot = pivot[DESK_COLORS.keys()]  # enforce consistent column order
    colors = [DESK_COLORS[d] for d in pivot.columns]

    pivot.plot(kind='bar', figsize=(12, 7), width=0.8, color=colors)
    plt.xlabel('Month')
    plt.ylabel('Total PnL ($)')
    plt.title('Monthly PnL by Desk')
    plt.legend(title='Desk', bbox_to_anchor=(1.02, 1), loc='upper left')
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'monthly_pnl_by_desk.png'), dpi=150, bbox_inches='tight')


def plot_var_by_desk(var_df):
    var_df = var_df.set_index('desk').loc[DESK_COLORS.keys()].reset_index()
    colors = [DESK_COLORS[d] for d in var_df['desk']]

    plt.figure(figsize=(10, 7))
    plt.bar(var_df['desk'], var_df['var_95'], color=colors, width=0.6)
    plt.axhline(0, color='black', linewidth=0.8)
    plt.xlabel('Desk')
    plt.ylabel('95% VaR ($)')
    plt.title('Historical 95% Value at Risk by Desk (1-Year Window)')
    plt.xticks(rotation=20)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'var_by_desk.png'), dpi=150, bbox_inches='tight')


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    conn = get_connection()

    daily_snapshot_df = daily_snapshot_pnl(conn)
    daily_df = daily_pnl_by_desk(conn)
    monthly_df = monthly_pnl_by_desk(conn)

    print("Daily PnL snapshot (most recent date):")
    print(daily_snapshot_df)

    print("\nMonthly PnL by desk:")
    print(monthly_df)

    plot_daily_snapshot(daily_snapshot_df)
    plot_monthly_pnl(monthly_df)

    var_df = compute_var_by_desk(daily_df)
    print("\n95% VaR by desk:")
    print(var_df)
    plot_var_by_desk(var_df)

    conn.close()
    plt.show()


if __name__ == '__main__':
    main()