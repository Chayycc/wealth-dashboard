# Wealth Dashboard

A personal finance dashboard built with Flask, Chart.js, and SQLite. Tracks US stock holdings with live prices, Thai investment funds, monthly budget, bucket savings system, FIRE planning, and Thai tax calculations.

## Features

- **Overview** — total portfolio snapshot, projected year-end value, income and savings KPIs
- **Portfolio** — Thai fund cards (editable), US stock holdings via yfinance, allocation vs target charts, DCA tracking
- **Budget** — monthly income/savings/expenses table with editable cells, net cash flow chart
- **Bucket System** — Emergency Fund / Travel Fund / DCA Cash progress tracking
- **FIRE Planning** — compound interest projection with 3 scenarios, Coast FIRE, Freedom Ratio, Asset Liberty levels
- **Tax Planning** — Thai income tax calculator with bracket breakdown and ESG deduction benefit
- **AI Chat** — portfolio-aware assistant using Ollama / OpenRouter / MiniMax / Anthropic

## Architecture

Two Flask apps that can run independently or together:

| App | File | Port | Purpose |
|-----|------|------|---------|
| US Portfolio | `app.py` | 8080 | US stock holdings, live prices via yfinance, CRUD API |
| Wealth Dashboard | `wealth_app.py` | 5001 | Full dashboard UI, reads an Excel file for Thai fund / budget data |

`wealth_app.py` proxies the portfolio data from `app.py` at `/api/us-portfolio` to avoid browser CORS restrictions.

## Setup

### 1. Clone and configure

```bash
git clone <repo>
cd wealth-dashboard
cp .env.example .env
# Edit .env with your values
```

### 2. Install dependencies

```bash
pip3 install flask yfinance anthropic pandas openpyxl
```

Or let the apps self-install on first run.

### 3. Prepare your data

**For the US Portfolio app (`app.py`):**

The database (`portfolio.db`) is created automatically on first run. Add your holdings via the API or the UI after launch.

**For the Wealth Dashboard (`wealth_app.py`):**

This app reads an Excel file with sheets named `Monthly Budget`, `Portfolio`, `Emergency Fund`, and `Tax Planning`. Set the path in `.env`:

```
WEALTH_XLSX_PATH=/path/to/your/wealth_management_portfolio.xlsx
```

The Excel schema expected by `wealth_app.py` is documented in [`EXCEL_SCHEMA.md`](EXCEL_SCHEMA.md) (see below for sheet structure).

### 4. Run

**US Portfolio app (terminal 1):**

```bash
python3 app.py
# Opens http://localhost:8080
```

**Wealth Dashboard (terminal 2):**

```bash
python3 wealth_app.py
# Opens http://localhost:5001
```

Or use the macOS launcher:

```bash
chmod +x "💰 เปิด Wealth Dashboard.command"
open "💰 เปิด Wealth Dashboard.command"
```

## AI Chat

The chat feature builds a portfolio snapshot as context and sends it to the configured AI provider. Set at least one key in `.env`. Provider priority:

1. **Ollama** — auto-detected if running locally on port 11434
2. **OpenRouter** — free tier models available
3. **MiniMax** — MiniMax-Text-01
4. **Anthropic** — claude-haiku-4-5

## API Reference (app.py)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/portfolio` | Portfolio summary with market values |
| POST | `/api/update-prices` | Fetch live prices from yfinance |
| GET | `/api/holdings` | List all holdings |
| POST | `/api/holdings` | Add a holding |
| PUT | `/api/holdings/<ticker>` | Update a holding |
| DELETE | `/api/holdings/<ticker>` | Delete a holding |
| GET | `/api/transactions` | List transactions (filter by ticker/year/month) |
| POST | `/api/transactions` | Add a transaction (auto-updates holding) |
| DELETE | `/api/transactions/<id>` | Delete a transaction |
| GET | `/api/history?ticker=AAPL&timeframe=3mo` | Price history for charts |
| GET | `/api/settings` | Get settings (fx_rate, cash_usd, API keys) |
| PUT | `/api/settings` | Update settings |
| POST | `/api/chat` | AI portfolio chat |

## Excel Schema

`wealth_app.py` expects an `.xlsx` file with these sheets:

- **Monthly Budget** — rows for income, savings/investment, fixed costs, variable costs; columns C–N are Jan–Dec, column O is annual total, column P is monthly target
- **Portfolio** — rows 3–7 are fund holdings (name, type, target %, cost, value, P&L, P&L %, actual %, blank, DCA monthly, note); rows 12–23 are monthly DCA breakdown
- **Emergency Fund** — rows 5, 10, 15 are bucket rows (name, bank, current, monthly, blank, target)
- **Tax Planning** — rows for gross income and deduction items; see `wealth_app.py` line-by-line for exact row indices

## Notes

- **portfolio.db** is excluded from this repository. It is created fresh on first run with the example holding in `app.py`. Replace the example holding in `init_db()` or add your positions via the UI.
- All monetary values in the UI are stored in localStorage and never sent to any server.
- The eye icon in the header blurs all monetary values for privacy.
