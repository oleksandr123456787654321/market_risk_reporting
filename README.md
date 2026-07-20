# Market Risk Reporting

A project built around SQL and Python: pulling data out of a database,
computing some standard risk numbers, and turning it into a report.

## What it does

1. Builds a small SQLite database simulating 5 trading desks, each holding
   a position in a real market instrument (real historical prices via
   yfinance, synthetic position sizes and PnL on top)
2. Uses SQL (joins, grouping, a subquery, date functions) to pull:
   - a daily PnL snapshot by desk
   - a monthly PnL rollup by desk
   - historical 95% Value at Risk (VaR) by desk
3. Turns the SQL output into charts with matplotlib

## The desks

| Desk | Instruments |
|---|---|
| Rates | TLT, IEF (Treasury ETFs) |
| FX | EUR/USD, GBP/USD |
| Equities | AAPL, MSFT, JPM |
| Credit | LQD, HYG (corporate bond ETFs) |
| Commodities | GLD, USO |

## Database schema

Four tables: `instruments` (reference data), `market_prices` (real daily
prices), `positions` (synthetic holdings, one per instrument), `pnl` (daily
profit/loss, calculated as `quantity × price change`).

## Results

### Daily snapshot

![Daily PnL](outputs/daily_pnl_snapshot.png)

### Monthly PnL by desk

![Monthly PnL](outputs/monthly_pnl_by_desk.png)

### 95% Value at Risk by desk

![VaR](outputs/var_by_desk.png)

| Desk | 95% VaR |
|---|---|
| Equities | -$112,792 |
| Commodities | -$49,316 |
| Rates | -$10,631 |
| Credit | -$5,072 |
| FX | -$108 |

VaR here just means: on the worst 5% of days, how much did this desk
typically lose? Equities is clearly the riskiest desk in this dataset,
which matches what the PnL charts already show.

## Known limitation

The FX Desk barely shows up in any chart, since position sizes are randomly
generated without adjusting for the fact that EUR/USD trades near 1.05–1.10
while a stock like Apple trades near $200. Left as-is rather than fixed —
worth flagging as a known gap in the data.

## Running it

```bash
pip install -r requirements.txt
python database.py   # builds and populates the database
python report.py     # runs the SQL and generates the charts
```

## Stack

Python, SQLite, pandas, NumPy, Matplotlib, yfinance
