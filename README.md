# Government Electronics Arbitrage Scanner V1.5 — Streamlit Cloud Ready

V1.5 keeps the V1.4 no-eBay-API workflow and adds safe, simple free sharing through Streamlit Community Cloud.

## What it does

- Scans sanctioned GovAuctions electronics listings using a server-side GovAuctions API key.
- Does **not** scrape eBay, Facebook Marketplace, Mercari or the other comparison sites.
- Opens one-click marketplace searches and lets you enter observed comparable prices.
- Calculates conservative resale value, projected profit, ROI and Maximum Safe Bid.
- Labels lots as BUY ZONE, WATCH, OVERPRICED, LOSS, LOW CONFIDENCE or NEEDS COMPS.
- Keeps the GovAuctions API key hidden from app visitors.
- Supports optional password protection for a public Streamlit URL.
- Uses per-visitor session comp storage in cloud mode, with JSON export/import.
- Keeps normal `comp_store.json` persistence when run locally on your Mac.

## Local Mac use

1. Unzip the folder.
2. Double-click `run.command`.
3. Demo mode requires no credentials.
4. For live local mode, create a `.env` based on `.env.example` and put your GovAuctions API key there.

## Free online sharing

Open **`DEPLOY_TO_STREAMLIT.md`** and follow the short deployment steps.

The key files are already included:

- `requirements.txt`
- `.gitignore`
- `.streamlit/config.toml`
- `STREAMLIT_SECRETS_COPY_THIS.txt`
- cloud-safe secret handling in `app.py`

## Cloud security behavior

The app reads `GOVAUCTIONS_API_KEY` from Streamlit Secrets. It never displays that key in the sidebar. For easiest private sharing, use Streamlit's viewer-email access. For a public link, optionally set `APP_PASSWORD` in Secrets.

## Important

This is decision-support software and does not place bids or make purchases. Marketplace asking prices are not guaranteed sale prices. Verify the exact product, quantity, condition, fees, tax, pickup/freight, payment rules and resale demand before committing capital.
