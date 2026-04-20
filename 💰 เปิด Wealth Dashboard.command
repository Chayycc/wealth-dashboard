#!/bin/bash
# 💰 Wealth Management Dashboard — launcher
cd "$(dirname "$0")"

# Kill any old instance on port 5001
lsof -ti:5001 | xargs kill -9 2>/dev/null
sleep 0.5

echo ""
echo "╔══════════════════════════════════════╗"
echo "║  💰  Wealth Management Dashboard    ║"
echo "║  http://localhost:5001              ║"
echo "╚══════════════════════════════════════╝"
echo ""

python3 wealth_app.py
