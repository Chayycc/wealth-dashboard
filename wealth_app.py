#!/usr/bin/env python3
"""💰 Wealth Management Dashboard — reads from Excel"""
import sys, os, json, math

def ensure(pkg, mod=None):
    import importlib
    try: importlib.import_module(mod or pkg)
    except ImportError: os.system(f'{sys.executable} -m pip install {pkg} --break-system-packages -q')

ensure('flask'); ensure('pandas'); ensure('openpyxl')

from flask import Flask, render_template
import pandas as pd

app = Flask(__name__)
BASE = os.path.dirname(os.path.abspath(__file__))
XLSX = os.environ.get('WEALTH_XLSX_PATH', os.path.join(BASE, '..', 'wealth_management_portfolio.xlsx'))

def v(x):
    try:
        if x is None: return 0
        f = float(x)
        return 0 if math.isnan(f) else f
    except: return 0

def pct(x):
    try: return float(str(x).replace('%', '').strip())
    except: return 0

def load():
    # ── Monthly Budget ──────────────────────────────────────────────────────
    B = pd.read_excel(XLSX, sheet_name='Monthly Budget', header=None)
    def row(r): return [v(B.iloc[r, c]) for c in range(2, 14)]
    def rowfull(r):
        return {'values': row(r), 'annual': v(B.iloc[r, 14]), 'target': v(B.iloc[r, 15])}

    budget = {
        'months': ['ม.ค.','ก.พ.','มี.ค.','เม.ย.','พ.ค.','มิ.ย.','ก.ค.','ส.ค.','ก.ย.','ต.ค.','พ.ย.','ธ.ค.'],
        'income':   row(5),
        'savings':  row(14),
        'fixed':    row(22),
        'variable': row(28),
        'expenses': row(29),
        'net':      row(30),
        'annual_income':  v(B.iloc[5, 14]),
        'annual_savings': v(B.iloc[14, 14]),
        # ── รายละเอียดทุก row ─────────────────────────────────────────────
        'detail': {
            'income': [
                {'label': 'เงินเดือน (net หลังภาษี)', 'cat': 'รายรับ', **rowfull(3)},
                {'label': 'โบนัส / อื่นๆ',            'cat': 'รายรับ', **rowfull(4)},
            ],
            'savings': [
                {'label': 'US Stock / กองทุนผสม',      'cat': 'ลงทุน',  **rowfull(7)},
                {'label': 'Thai ESG',                  'cat': 'ลงทุน',  **rowfull(8)},
                {'label': 'Emergency Fund (MMF)',       'cat': 'ออม',    **rowfull(9)},
                {'label': 'Travel Fund 1',             'cat': 'ออม',    **rowfull(10)},
                {'label': 'Travel Fund 2',             'cat': 'ออม',    **rowfull(11)},
                {'label': 'Travel Fund (ค่าธรรมเนียม)','cat': 'ออม',    **rowfull(12)},
                {'label': 'กองทุนอื่น (ถ้ามี)',         'cat': 'ลงทุน',  **rowfull(13)},
            ],
            'fixed': [
                {'label': 'ประกันรถ',                  'cat': 'รถ',       **rowfull(16)},
                {'label': 'ผ่อนรถ / ค่าประกันรถ',      'cat': 'รถ',       **rowfull(17)},
                {'label': 'Mom Payment',               'cat': 'ครอบครัว', **rowfull(18)},
                {'label': 'ประกันชีวิต',               'cat': 'ประกัน',   **rowfull(19)},
                {'label': 'มือถือ + Subscription',     'cat': 'สื่อสาร',  **rowfull(20)},
                {'label': 'ค่าโรงแรม',                 'cat': 'ท่องเที่ยว',**rowfull(21)},
            ],
            'variable': [
                {'label': 'อาหาร / เที่ยว',            'cat': 'ชีวิต',  **rowfull(24)},
                {'label': 'Shopping',                  'cat': 'ชีวิต',  **rowfull(25)},
                {'label': 'ท่องเที่ยว (จาก Travel Fund)','cat':'ชีวิต', **rowfull(26)},
                {'label': 'ค่าใช้จ่ายอื่นๆ',           'cat': 'ชีวิต',  **rowfull(27)},
            ],
            'totals': {
                'income':   {'label':'รวมรายรับ',         **rowfull(5)},
                'savings':  {'label':'รวมออม+ลงทุน',      **rowfull(14)},
                'fixed':    {'label':'รวมคงที่',           **rowfull(22)},
                'variable': {'label':'รวมผันแปร',         **rowfull(28)},
                'expenses': {'label':'รวมรายจ่ายทั้งหมด', **rowfull(29)},
                'net':      {'label':'Net Cash Flow',     **rowfull(30)},
            }
        }
    }

    # ── Portfolio ────────────────────────────────────────────────────────────
    P = pd.read_excel(XLSX, sheet_name='Portfolio', header=None)

    holdings = []
    for i in range(2, 7):
        r = P.iloc[i]
        pp = v(r[6])
        holdings.append({
            'name': str(r[0]),
            'type': str(r[1]) if str(r[1]) != 'nan' else '',
            'target_pct': pct(r[2]),
            'cost': v(r[3]),
            'value': v(r[4]),
            'pnl': v(r[5]),
            'pnl_pct': round(pp * 100, 2) if pp else 0,
            'actual_pct': round(v(r[7]) * 100, 2) if v(r[7]) else 0,
            'dca': v(r[9]),
            'note': str(r[10]) if str(r[10]) != 'nan' else '',
        })

    dca_monthly = []
    for i in range(12):
        r = P.iloc[11 + i]
        dca_monthly.append({
            'month': str(r[0]),
            'us': v(r[1]), 'mixed': v(r[2]),
            'esg': v(r[3]), 'ef': v(r[4]), 'travel': v(r[5]),
            'total': v(r[6]),
        })

    tp = v(P.iloc[7, 6])
    portfolio = {
        'holdings': holdings,
        'total_cost':    v(P.iloc[7, 3]),
        'total_value':   v(P.iloc[7, 4]),
        'total_pnl':     v(P.iloc[7, 5]),
        'total_pnl_pct': round(tp * 100, 2),
        'dca_monthly':   dca_monthly,
    }

    # ── Emergency Fund (Buckets) ─────────────────────────────────────────────
    E = pd.read_excel(XLSX, sheet_name='Emergency Fund', header=None)
    buckets = {
        'ef':     {'name': 'Emergency Fund', 'desc': 'เป้า 3 เดือน',
                   'current': v(E.iloc[4,3]),  'target': v(E.iloc[4,5]),  'monthly': v(E.iloc[4,4]),  'bank': str(E.iloc[4,2])},
        'travel': {'name': 'Travel Fund',     'desc': 'เป้า 120k–180k/ปี',
                   'current': v(E.iloc[9,3]),  'target': v(E.iloc[9,5]),  'monthly': v(E.iloc[9,4]),  'bank': str(E.iloc[9,2])},
        'dca':    {'name': 'DCA Cash',        'desc': 'รอจังหวะลง US',
                   'current': v(E.iloc[14,3]), 'target': 0,                'monthly': v(E.iloc[14,4]), 'bank': str(E.iloc[14,2])},
    }

    # ── Tax Planning ─────────────────────────────────────────────────────────
    T = pd.read_excel(XLSX, sheet_name='Tax Planning', header=None)
    er = v(T.iloc[41,1])
    tax = {
        'gross':           v(T.iloc[3,1]),
        'expense_deduct':  v(T.iloc[4,1]),
        'personal_deduct': v(T.iloc[5,1]),
        'sso':             v(T.iloc[6,1]),
        'esg':             v(T.iloc[9,1]),
        'life_ins':        v(T.iloc[10,1]),
        'health_ins':      v(T.iloc[11,1]),
        'total_deductions':v(T.iloc[12,1]),
        'net_taxable':     v(T.iloc[13,1]),
        'estimated_tax':   v(T.iloc[14,1]),
        'wht_paid':        v(T.iloc[38,1]),
        'refund':          v(T.iloc[40,1]),
        'effective_rate':  round(er * 100, 2),
    }

    return {'budget': budget, 'portfolio': portfolio, 'buckets': buckets, 'tax': tax}

@app.route('/api/us-portfolio')
def us_portfolio_proxy():
    """Proxy to US Portfolio dashboard at :8080 — avoids browser CORS restriction"""
    import urllib.request, json as _json
    try:
        with urllib.request.urlopen('http://localhost:8080/api/portfolio', timeout=5) as r:
            data = _json.loads(r.read())
        return data, 200, {'Content-Type': 'application/json'}
    except Exception as e:
        return {'error': str(e)}, 502

@app.route('/')
def index():
    try:
        data = load()
    except Exception as e:
        data = {'error': str(e)}
    return render_template('wealth.html', data=json.dumps(data, ensure_ascii=False))

if __name__ == '__main__':
    import threading
    print('\n╔══════════════════════════════════════╗')
    print('║  💰  Wealth Management Dashboard    ║')
    print('║  http://localhost:5001              ║')
    print('║  Ctrl+C เพื่อหยุด                  ║')
    print('╚══════════════════════════════════════╝\n')
    threading.Timer(1.5, lambda: __import__('webbrowser').open('http://localhost:5001')).start()
    app.run(debug=False, host='0.0.0.0', port=5001)
