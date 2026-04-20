#!/usr/bin/env python3
"""
📊 US Portfolio Dashboard — Web App
Run: python3 app.py  OR  double-click run_dashboard.command
Open: http://localhost:5000
"""
import sys, os, threading

def ensure(pkg, mod=None):
    import importlib
    try:
        importlib.import_module(mod or pkg)
    except ImportError:
        print(f"  Installing {pkg}...")
        os.system(f'{sys.executable} -m pip install {pkg} --break-system-packages -q')

ensure('flask')
ensure('yfinance')
ensure('anthropic')

from flask import Flask, jsonify, request, render_template
import sqlite3
from datetime import datetime
import yfinance as yf

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, 'portfolio.db')

# ── Load .env if present ──────────────────────────────────────────────────────
_env_path = os.path.join(BASE_DIR, '.env')
if os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith('#') and '=' in _line:
                _k, _v = _line.split('=', 1)
                os.environ[_k.strip()] = _v.strip().strip('"').strip("'")

# ─── Database ────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.executescript('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS holdings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT UNIQUE NOT NULL,
            shares REAL DEFAULT 0,
            avg_cost REAL DEFAULT 0,
            theme TEXT DEFAULT '',
            action TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            date TEXT NOT NULL,
            shares REAL NOT NULL,
            price_per_share REAL NOT NULL,
            total_usd REAL NOT NULL,
            notes TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS prices (
            ticker TEXT PRIMARY KEY,
            price REAL,
            prev_close REAL,
            change_pct REAL,
            updated_at TEXT
        );
    ''')

    fx_rate_default  = os.environ.get('DEFAULT_FX_RATE', '31')
    cash_usd_default = os.environ.get('DEFAULT_CASH_USD', '0')
    c.execute("INSERT OR IGNORE INTO settings VALUES ('fx_rate', ?)", (fx_rate_default,))
    c.execute("INSERT OR IGNORE INTO settings VALUES ('cash_usd', ?)", (cash_usd_default,))

    # Example holdings — replace with your own or add via the UI
    initial_holdings = [
        ('AAPL', 0, 0, 'Technology', 'Hold'),
    ]
    for h in initial_holdings:
        c.execute(
            "INSERT OR IGNORE INTO holdings (ticker,shares,avg_cost,theme,action) VALUES (?,?,?,?,?)", h
        )

    conn.commit()
    conn.close()

# ─── Helpers ──────────────────────────────────────────────────────────────────

def get_settings_dict(conn):
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r['key']: r['value'] for r in rows}

# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')

# Settings
@app.route('/api/settings', methods=['GET'])
def get_settings():
    conn = get_db()
    s = get_settings_dict(conn)
    conn.close()
    return jsonify(s)

@app.route('/api/settings', methods=['PUT'])
def update_settings():
    data = request.json
    conn = get_db()
    for key, val in data.items():
        conn.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, str(val)))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

# Portfolio overview
@app.route('/api/portfolio', methods=['GET'])
def get_portfolio():
    conn = get_db()
    s = get_settings_dict(conn)
    fx   = float(s.get('fx_rate', 31))
    cash = float(s.get('cash_usd', 0))

    holdings = conn.execute("SELECT * FROM holdings ORDER BY ticker").fetchall()
    prices   = {r['ticker']: dict(r) for r in conn.execute("SELECT * FROM prices")}

    result = []
    total_cost = total_mv = 0.0

    for h in holdings:
        ticker   = h['ticker']
        shares   = h['shares']
        avg_cost = h['avg_cost']
        cost_usd = round(shares * avg_cost, 2)

        pd_      = prices.get(ticker, {})
        price    = pd_.get('price') or 0
        chg_pct  = pd_.get('change_pct') or 0

        mv_usd   = round(shares * price, 2) if price else None
        pnl_usd  = round(mv_usd - cost_usd, 2) if mv_usd is not None else None
        pnl_pct  = round(pnl_usd / cost_usd * 100, 2) if (pnl_usd is not None and cost_usd) else None

        total_cost += cost_usd
        if mv_usd:
            total_mv += mv_usd

        result.append({
            'ticker':     ticker,
            'shares':     shares,
            'avg_cost':   avg_cost,
            'cost_usd':   cost_usd,
            'cost_thb':   round(cost_usd * fx, 0),
            'price':      price,
            'change_pct': chg_pct,
            'mv_usd':     mv_usd,
            'mv_thb':     round(mv_usd * fx, 0) if mv_usd else None,
            'pnl_usd':    pnl_usd,
            'pnl_thb':    round(pnl_usd * fx, 0) if pnl_usd is not None else None,
            'pnl_pct':    pnl_pct,
            'theme':      h['theme'],
            'action':     h['action'],
            'updated_at': pd_.get('updated_at'),
        })

    conn.close()
    pnl_total   = round(total_mv - total_cost, 2)
    grand_total = total_mv + cash

    return jsonify({
        'holdings': result,
        'summary': {
            'total_mv_usd':    round(total_mv, 2),
            'total_mv_thb':    round(total_mv * fx, 0),
            'total_cost_usd':  round(total_cost, 2),
            'total_cost_thb':  round(total_cost * fx, 0),
            'total_pnl_usd':   pnl_total,
            'total_pnl_thb':   round(pnl_total * fx, 0),
            'total_pnl_pct':   round(pnl_total / total_cost * 100, 2) if total_cost else 0,
            'cash_usd':        cash,
            'cash_thb':        round(cash * fx, 0),
            'grand_total_usd': round(grand_total, 2),
            'grand_total_thb': round(grand_total * fx, 0),
            'fx_rate':         fx,
        }
    })

# Update prices
@app.route('/api/update-prices', methods=['POST'])
def update_prices():
    conn  = get_db()
    tickers = [r['ticker'] for r in conn.execute("SELECT ticker FROM holdings")]
    updated, errors = [], []
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    for ticker in tickers:
        try:
            fi    = yf.Ticker(ticker).fast_info
            price = round(float(fi.last_price or 0), 2)
            prev  = round(fi.previous_close, 2) if fi.previous_close else None
            open_ = round(fi.open, 2) if fi.open else None
            chg   = round((price - open_) / open_ * 100, 2) if open_ else None
            conn.execute(
                "INSERT OR REPLACE INTO prices (ticker,price,prev_close,change_pct,updated_at) VALUES (?,?,?,?,?)",
                (ticker, price, prev, chg, now)
            )
            updated.append({'ticker': ticker, 'price': price, 'change_pct': chg})
        except Exception as e:
            errors.append({'ticker': ticker, 'error': str(e)})

    conn.commit()
    conn.close()
    return jsonify({'updated': updated, 'errors': errors, 'timestamp': now})

# Holdings CRUD
@app.route('/api/holdings', methods=['GET'])
def get_holdings():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM holdings ORDER BY ticker")]
    conn.close()
    return jsonify(rows)

@app.route('/api/holdings', methods=['POST'])
def add_holding():
    data   = request.json
    ticker = (data.get('ticker') or '').upper().strip()
    if not ticker:
        return jsonify({'error': 'Ticker required'}), 400
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO holdings (ticker,shares,avg_cost,theme,action) VALUES (?,?,?,?,?)",
            (ticker, data.get('shares', 0), data.get('avg_cost', 0),
             data.get('theme', ''), data.get('action', ''))
        )
        conn.commit()
        conn.close()
        return jsonify({'ok': True, 'ticker': ticker})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': f'{ticker} already exists'}), 409

@app.route('/api/holdings/<ticker>', methods=['PUT'])
def update_holding(ticker):
    data = request.json
    conn = get_db()
    conn.execute(
        "UPDATE holdings SET shares=?,avg_cost=?,theme=?,action=? WHERE ticker=?",
        (data.get('shares'), data.get('avg_cost'),
         data.get('theme'), data.get('action'), ticker.upper())
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/holdings/<ticker>', methods=['DELETE'])
def delete_holding(ticker):
    conn = get_db()
    conn.execute("DELETE FROM holdings WHERE ticker=?", (ticker.upper(),))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

# Transactions CRUD
@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    conn   = get_db()
    s      = get_settings_dict(conn)
    fx     = float(s.get('fx_rate', 31))

    ticker_f = request.args.get('ticker')
    year_f   = request.args.get('year')
    month_f  = request.args.get('month')

    q, p = "SELECT * FROM transactions WHERE 1=1", []
    if ticker_f and ticker_f != 'ALL':
        q += " AND ticker=?"; p.append(ticker_f.upper())
    if year_f:
        q += " AND strftime('%Y',date)=?"; p.append(year_f)
    if month_f:
        q += " AND strftime('%m',date)=?"; p.append(month_f.zfill(2))
    q += " ORDER BY date DESC, id DESC"

    txns = [dict(r) for r in conn.execute(q, p)]
    conn.close()

    for t in txns:
        t['total_thb'] = round(t['total_usd'] * fx, 0)
    return jsonify(txns)

@app.route('/api/transactions', methods=['POST'])
def add_transaction():
    data   = request.json
    txn_type = (data.get('type') or 'Buy').strip()
    ticker = (data.get('ticker') or '').upper().strip()
    # Cash deposit: ticker defaults to "CASH"
    if not ticker:
        if txn_type == 'Cash':
            ticker = 'CASH'
        else:
            return jsonify({'error': 'Ticker is required'}), 400
    if not data.get('date') or not data.get('shares') or not data.get('price_per_share'):
        return jsonify({'error': 'Missing required fields (date / shares / price)'}), 400

    shares = float(data['shares'])
    price  = float(data['price_per_share'])
    total  = round(shares * price, 2)

    conn = get_db()

    # ── Save transaction record ──────────────────────────
    conn.execute(
        "INSERT INTO transactions (ticker,date,shares,price_per_share,total_usd,notes) VALUES (?,?,?,?,?,?)",
        (ticker, data['date'], shares, price, total, data.get('notes', ''))
    )

    # ── Auto-update Portfolio holdings ───────────────────
    if txn_type in ('Buy', 'Sell') and ticker != 'CASH':
        existing = conn.execute(
            "SELECT shares, avg_cost FROM holdings WHERE ticker=?", (ticker,)
        ).fetchone()

        if txn_type == 'Buy':
            if existing:
                old_shares = existing['shares']
                old_cost   = existing['avg_cost']
                new_shares = old_shares + shares
                # Weighted average cost
                new_cost   = round((old_shares * old_cost + shares * price) / new_shares, 4)
                conn.execute(
                    "UPDATE holdings SET shares=?, avg_cost=? WHERE ticker=?",
                    (new_shares, new_cost, ticker)
                )
            else:
                # New holding — add with basic defaults
                conn.execute(
                    "INSERT INTO holdings (ticker, shares, avg_cost, theme, action) VALUES (?,?,?,?,?)",
                    (ticker, shares, price, 'New', 'Hold')
                )

        elif txn_type == 'Sell':
            if existing:
                new_shares = round(existing['shares'] - shares, 6)
                if new_shares <= 0:
                    conn.execute("DELETE FROM holdings WHERE ticker=?", (ticker,))
                else:
                    conn.execute(
                        "UPDATE holdings SET shares=? WHERE ticker=?",
                        (new_shares, ticker)
                    )

    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'total_usd': total, 'type': txn_type, 'ticker': ticker})

@app.route('/api/transactions/<int:txn_id>', methods=['DELETE'])
def delete_transaction(txn_id):
    conn = get_db()
    conn.execute("DELETE FROM transactions WHERE id=?", (txn_id,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

# ─── Price History (for Indicator page) ──────────────────────────────────────
# Timeframe → (yf_period, yf_interval, date_fmt)
TIMEFRAME_MAP = {
    '1m':  ('2d',  '1m',  '%H:%M'),
    '5m':  ('5d',  '5m',  '%m/%d %H:%M'),
    '15m': ('30d', '15m', '%m/%d %H:%M'),
    '1wk': ('3y',  '1wk', '%Y-%m-%d'),
    '1mo': ('10y', '1mo', '%Y-%m'),
    '3mo': ('3mo', '1d',  '%Y-%m-%d'),
    '6mo': ('6mo', '1d',  '%Y-%m-%d'),
    '1y':  ('1y',  '1d',  '%Y-%m-%d'),
}

@app.route('/api/history', methods=['GET'])
def get_history():
    ticker    = request.args.get('ticker', '').upper().strip()
    timeframe = request.args.get('timeframe', '3mo')

    if not ticker:
        return jsonify({'error': 'Ticker required'}), 400

    tf = TIMEFRAME_MAP.get(timeframe, TIMEFRAME_MAP['3mo'])
    yf_period, yf_interval, date_fmt = tf

    try:
        import yfinance as yf
        tk   = yf.Ticker(ticker)
        hist = tk.history(period=yf_period, interval=yf_interval)

        if hist.empty:
            return jsonify({'error': f'No data for {ticker}'}), 404

        ohlcv = []
        for ts, row in hist.iterrows():
            try:
                import pandas as pd
                ts_obj   = pd.Timestamp(ts)
                date_str = ts_obj.strftime(date_fmt)
                ohlcv.append({
                    't': date_str,
                    'o': round(float(row['Open']),  4),
                    'h': round(float(row['High']),  4),
                    'l': round(float(row['Low']),   4),
                    'c': round(float(row['Close']), 4),
                    'v': int(float(row['Volume']))
                })
            except Exception:
                continue

        return jsonify({
            'ticker':    ticker,
            'timeframe': timeframe,
            'ohlcv':     ohlcv,
            'dates':     [d['t'] for d in ohlcv],
            'prices':    [d['c'] for d in ohlcv],
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─── Claude Chat ─────────────────────────────────────────────────────────────

@app.route('/api/chat', methods=['POST'])
def chat():
    import urllib.request, json as _json
    data = request.json or {}
    messages = data.get('messages', [])
    if not messages:
        return jsonify({'error': 'No messages provided'}), 400

    conn = get_db()
    s    = get_settings_dict(conn)

    # Provider priority: Ollama (local) → OpenRouter → MiniMax → Anthropic
    openrouter_key = s.get('openrouter_api_key', '').strip() or os.environ.get('OPENROUTER_API_KEY', '')
    minimax_key    = s.get('minimax_api_key', '').strip()    or os.environ.get('MINIMAX_API_KEY', '')
    anthropic_key  = s.get('anthropic_api_key', '').strip()  or os.environ.get('ANTHROPIC_API_KEY', '')
    ollama_model   = s.get('ollama_model', '').strip()       or os.environ.get('OLLAMA_MODEL', '')

    # Auto-detect Ollama if running locally
    if not ollama_model:
        try:
            import urllib.request as _ur
            _ur.urlopen('http://localhost:11434/api/tags', timeout=1)
            ollama_model = 'llama3.1'
        except Exception:
            pass

    if ollama_model:        provider = 'ollama'
    elif openrouter_key:    provider = 'openrouter'
    elif minimax_key:       provider = 'minimax'
    elif anthropic_key:     provider = 'anthropic'
    else:                   provider = None
    if not provider:
        conn.close()
        return jsonify({'error': 'NO_API_KEY'}), 400

    fx   = float(s.get('fx_rate', 31))
    cash = float(s.get('cash_usd', 0))

    holdings = conn.execute("SELECT * FROM holdings ORDER BY ticker").fetchall()
    prices   = {r['ticker']: dict(r) for r in conn.execute("SELECT * FROM prices")}
    conn.close()

    lines = []
    total_cost = total_mv = 0.0
    for h in holdings:
        ticker   = h['ticker']
        shares   = h['shares']
        avg_cost = h['avg_cost']
        cost_usd = shares * avg_cost
        pd_      = prices.get(ticker, {})
        price    = pd_.get('price') or 0
        mv_usd   = shares * price if price else 0
        pnl_usd  = mv_usd - cost_usd if price else 0
        pnl_pct  = (pnl_usd / cost_usd * 100) if cost_usd else 0
        total_cost += cost_usd
        total_mv   += mv_usd
        lines.append(
            f"- {ticker}: {shares} shares @ avg ${avg_cost:.2f} | "
            f"current ${price:.2f} | MV ${mv_usd:.2f} | "
            f"P&L ${pnl_usd:+.2f} ({pnl_pct:+.1f}%) | "
            f"theme: {h['theme']} | action: {h['action']}"
        )

    portfolio_text = "\n".join(lines) if lines else "(no holdings)"
    total_pnl   = total_mv - total_cost
    pnl_pct_t   = (total_pnl / total_cost * 100) if total_cost else 0
    grand_total  = total_mv + cash

    system_prompt = (
        "You are an expert stock market analyst embedded in the user's personal US portfolio dashboard.\n\n"
        f"Portfolio snapshot (USD):\n{portfolio_text}\n\n"
        f"Summary:\n"
        f"- Total invested: ${total_cost:,.2f}\n"
        f"- Total market value: ${total_mv:,.2f}\n"
        f"- Total P&L: ${total_pnl:+,.2f} ({pnl_pct_t:+.1f}%)\n"
        f"- Cash: ${cash:,.2f}  |  Grand total: ${grand_total:,.2f}\n"
        f"- USD/THB rate: {fx}\n\n"
        "Guidelines: Answer in the same language the user writes (Thai or English). "
        "Be concise and actionable, reference actual holdings when relevant. "
        "Clarify that views are not formal investment advice. "
        "IMPORTANT: When responding in Thai, always use female particles — use 'ค่ะ' and 'คะ' instead of 'ครับ', "
        "and refer to yourself as 'หนู' or 'เรา' instead of 'ผม'. Maintain a polite, friendly female tone throughout."
    )

    try:
        if provider == 'ollama':
            # Ollama — OpenAI-compatible local API, no auth needed
            payload = _json.dumps({
                "model": ollama_model,
                "stream": False,
                "messages": [{"role": "system", "content": system_prompt}] + messages
            }).encode()
            req = urllib.request.Request(
                "http://localhost:11434/v1/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                result = _json.loads(resp.read())
            reply = result['choices'][0]['message']['content']

        elif provider == 'openrouter':
            import ssl as _ssl, urllib.error as _ue
            ctx = _ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode    = _ssl.CERT_NONE
            # Free model fallback chain
            or_models = [
                "nvidia/nemotron-3-super-120b-a12b:free",
                "google/gemma-4-31b-it:free",
                "arcee-ai/trinity-large-preview:free",
                "nvidia/nemotron-nano-12b-v2-vl:free",
            ]
            reply = None
            last_err = None
            for or_model in or_models:
                payload = _json.dumps({
                    "model": or_model,
                    "max_tokens": 1024,
                    "messages": [{"role": "system", "content": system_prompt}] + messages
                }).encode()
                req = urllib.request.Request(
                    "https://openrouter.ai/api/v1/chat/completions",
                    data=payload,
                    headers={
                        "Authorization": f"Bearer {openrouter_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": os.environ.get('APP_URL', 'http://localhost:8080'),
                        "X-Title": os.environ.get('APP_NAME', 'Portfolio Dashboard')
                    }
                )
                try:
                    with urllib.request.urlopen(req, timeout=60, context=ctx) as resp:
                        result = _json.loads(resp.read())
                    reply = result['choices'][0]['message']['content']
                    break
                except _ue.HTTPError as he:
                    body = he.read()
                    last_err = body.decode()
                    if he.code == 429 or b'429' in body or b'rate' in body.lower():
                        continue  # try next model
                    raise
            if reply is None:
                raise Exception(f"All models rate-limited. Last error: {last_err}")

        elif provider == 'minimax':
            import ssl
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode    = ssl.CERT_NONE
            payload = _json.dumps({
                "model": "MiniMax-Text-01",
                "max_tokens": 1024,
                "messages": [{"role": "system", "content": system_prompt}] + messages
            }).encode()
            req = urllib.request.Request(
                "https://api.minimax.chat/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {minimax_key}",
                    "Content-Type": "application/json"
                }
            )
            with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
                result = _json.loads(resp.read())
            reply = result['choices'][0]['message']['content']

        else:
            # Anthropic Claude
            import anthropic as ant
            client = ant.Anthropic(api_key=anthropic_key)
            resp = client.messages.create(
                model='claude-haiku-4-5',
                max_tokens=1024,
                system=system_prompt,
                messages=messages
            )
            reply = resp.content[0].text

        return jsonify({'reply': reply, 'provider': provider})

    except Exception as e:
        err = str(e)
        if 'AuthenticationError' in type(e).__name__ or '401' in err:
            return jsonify({'error': 'INVALID_API_KEY'}), 401
        return jsonify({'error': err}), 500


# ─── Main ──────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    init_db()
    print("\n╔══════════════════════════════════════════╗")
    print("║  📊  US Portfolio Dashboard  v1.0        ║")
    print("║  Open: http://localhost:8080              ║")
    print("║  Press Ctrl+C to stop                    ║")
    print("╚══════════════════════════════════════════╝\n")
    threading.Timer(1.5, lambda: __import__('webbrowser').open('http://localhost:8080')).start()
    app.run(debug=False, host='0.0.0.0', port=8080)
