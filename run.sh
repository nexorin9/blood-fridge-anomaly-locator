#!/bin/bash
# Blood Fridge Anomaly Locator - Quick Start Script (Linux/Mac)
#
# Usage: ./run.sh

echo "===================================================="
echo "Blood Fridge Anomaly Locator - Quick Start"
echo "===================================================="

echo ""
echo "[1/3] Generating example data..."
python scripts/generate_examples.py
if [ $? -ne 0 ]; then
    echo "Failed to generate example data"
    exit 1
fi

echo ""
echo "[2/3] Building TypeScript..."
npm run build
if [ $? -ne 0 ]; then
    echo "TypeScript build failed"
    exit 1
fi

echo ""
echo "[3/3] Running Python detection cycle..."
python -m src.main cycle --with-anomaly
if [ $? -ne 0 ]; then
    echo "Python detection failed"
    exit 1
fi

echo ""
echo "===================================================="
echo "All systems ready!"
echo ""
echo "To start the web server:"
echo "  npm run start:server"
echo ""
echo "Then open in browser:"
echo "  http://localhost:3000/fridge_dashboard"
echo "  http://localhost:3000/locate_result"
echo "===================================================="

echo ""
echo "Tip: To run continuous monitoring, use:"
echo "  python -m src.main continuous 60"
echo ""