#!/bin/bash
pkill -f "streamlit run app.py" 2>/dev/null || true
echo "Scanner stopped. You can close this window."
sleep 2
