# Government Electronics Arbitrage Scanner V1.6 — All-Source Bulk-Lot Research

V1.6 keeps the no-eBay-API + Streamlit Cloud workflow and fixes the scanner so it no longer forces `source=gsa`. It requests every GovAuctions source available to your API response and prioritizes large recognizable electronics lots for research.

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


## What changed in V1.6

- Removed the accidental hard-coded `source=gsa` request.
- Shows the source mix returned by your GovAuctions API after each scan.
- Adds **Research First** for bulk electronics lots.
- Adds **Minimum lot quantity** and research-queue sorting.
- Improves quantity detection for titles like `38 Lenovo Laptops` and explicit API quantity fields.
- Adds source/platform, bid per unit and research priority to the tables.
- Uses source-level buyer-premium estimates for recognized GSA/GovDeals/Public Surplus lots, with a user fallback. Verify every listing's actual terms.
- Stops applying the GSA credit-card ceiling to non-GSA listings; other sources are marked **verify source payment rules**.

If a V1.6 live scan still returns only GSA, the scanner will warn you. That would indicate the current GovAuctions API response/plan is limiting source coverage, rather than a GSA-only filter in this code.
