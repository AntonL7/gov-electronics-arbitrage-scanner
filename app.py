from __future__ import annotations

import os
import hmac
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from demo_data import DEMO_COMPS, DEMO_LISTINGS
from govauctions_client import GovAuctionsError, search_listings
from market_comps import SOURCES, load_store, save_store, search_links, summarize_record
from valuation import (
    classify_deal, economics, estimated_buyer_premium, infer_listing_quantity,
    normalize_listing, product_query, research_priority, source_key
)

load_dotenv()


def _setting(name: str, default=""):
    """Read Streamlit Cloud secrets first, then local environment variables."""
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        # Local runs normally have no .streamlit/secrets.toml, which is fine.
        pass
    return os.getenv(name, default)


def _bool_setting(name: str, default: bool = False) -> bool:
    value = _setting(name, default)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


APP_VERSION = "V1.6 — All-Source Bulk-Lot Research"
STORE_PATH = Path(__file__).with_name("comp_store.json")
GOVAUCTIONS_API_KEY = str(_setting("GOVAUCTIONS_API_KEY", "") or "").strip()
if GOVAUCTIONS_API_KEY.upper().startswith("PASTE_YOUR_"):
    GOVAUCTIONS_API_KEY = ""
CLOUD_DEPLOYMENT = _bool_setting("CLOUD_DEPLOYMENT", False)
APP_PASSWORD = str(_setting("APP_PASSWORD", "") or "").strip()

st.set_page_config(page_title="Government Electronics Arbitrage Scanner", page_icon="📡", layout="wide")
st.markdown("""
<style>
.block-container {padding-top:1.35rem; padding-bottom:2.5rem; max-width:1750px;}
[data-testid="stSidebar"] {min-width:290px; max-width:290px;}
.hero {font-size:.92rem;opacity:.76;margin-top:-.55rem;margin-bottom:.75rem}
.good {border-left:5px solid #2e7d32;padding:.65rem .8rem;background:rgba(46,125,50,.10);border-radius:.4rem}
.warn {border-left:5px solid #d4a017;padding:.65rem .8rem;background:rgba(212,160,23,.10);border-radius:.4rem}
.bad {border-left:5px solid #c62828;padding:.65rem .8rem;background:rgba(198,40,40,.10);border-radius:.4rem}
.need {border-left:5px solid #7e57c2;padding:.65rem .8rem;background:rgba(126,87,194,.10);border-radius:.4rem}
.small {font-size:.86rem;opacity:.75}
</style>
""", unsafe_allow_html=True)

# Optional lightweight password gate for a public Streamlit URL. If you instead
# use Streamlit's built-in private sharing, leave APP_PASSWORD unset.
if APP_PASSWORD and not st.session_state.get("_scanner_authenticated", False):
    st.title("🔐 Government Electronics Arbitrage Scanner")
    st.caption("This shared scanner is password protected.")
    entered = st.text_input("Password", type="password")
    if st.button("Open scanner", type="primary", use_container_width=True):
        if hmac.compare_digest(entered, APP_PASSWORD):
            st.session_state["_scanner_authenticated"] = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()

st.title("📡 Government Electronics Arbitrage Scanner")
st.markdown('<div class="hero">Scan every GovAuctions source your API returns, push large recognizable electronics lots to the top, enter observed resale comps, and calculate profit + maximum safe bid.</div>', unsafe_allow_html=True)

with st.sidebar:
    st.header("Connection")
    demo_mode = st.toggle(
        "Demo mode",
        value=not bool(GOVAUCTIONS_API_KEY),
        help="Uses sample auctions and sample manual comps. No credentials needed.",
    )
    gov_key = GOVAUCTIONS_API_KEY
    if demo_mode:
        st.caption("Demo mode needs no credentials.")
    elif gov_key:
        st.success("GovAuctions API key configured securely.")
        st.caption("The key is stored server-side and is never displayed to visitors.")
    else:
        st.error("GovAuctions API key is not configured.")
        st.caption("For Streamlit Cloud, add GOVAUCTIONS_API_KEY under App → Settings → Secrets.")

    if APP_PASSWORD and st.session_state.get("_scanner_authenticated", False):
        if st.button("Sign out", use_container_width=True):
            st.session_state["_scanner_authenticated"] = False
            st.rerun()

    st.divider()
    st.header("What to scan")
    state = st.text_input("State", value="", max_chars=2, placeholder="All states").strip().upper()
    keyword = st.text_input("Keyword", value="", placeholder="e.g. Dell Latitude").strip()
    max_bid_filter = st.number_input("Maximum current bid", min_value=0.0, value=80000.0, step=1000.0)
    pages = st.slider("Pages to scan", 1, 10, 3, help="Up to 100 sanctioned GovAuctions listings per API page.")
    min_lot_qty = st.number_input("Minimum lot quantity", min_value=1, max_value=10000, value=1, step=1, help="Set this to 5, 10, 20, etc. when you only want bulk lots.")
    research_sort = st.selectbox("Research queue", ["Best research priority", "Biggest quantity", "Lowest bid per unit", "Highest current bid"], index=0)

    st.divider()
    st.header("Deal assumptions")
    target_profit = st.slider("Target return", 0, 100, 30, 5, help="Drives Maximum Safe Bid.") / 100
    resale_discount = st.slider("Safety haircut on comps", 0, 40, 10, 1, help="Applied more lightly when 3+ eBay Sold prices are entered.") / 100
    selling_fee = st.slider("Selling fees", 0, 25, 14, 1) / 100
    freight = st.number_input("Pickup / freight per lot", min_value=0.0, value=400.0, step=50.0)
    refurb_per = st.number_input("Testing / refurb per unit", min_value=0.0, value=20.0, step=5.0)
    with st.expander("Advanced assumptions"):
        use_source_premium = st.toggle("Use source-level buyer-premium estimates", value=True, help="Uses 0% for GSA, ~10% GovDeals, ~7% Public Surplus where recognized. Always verify the individual lot terms.")
        buyer_premium = st.slider("Fallback buyer premium", 0, 25, 10, 1) / 100
        watch_band = st.slider("WATCH starts at % of max safe bid", 50, 100, 85, 5) / 100
        low_confidence_cutoff = st.slider("Low-confidence cutoff", 0, 100, 55, 5)
        min_comp_count = st.slider("Minimum comps for confidence", 1, 12, 3, 1)

    st.divider()
    st.header("Opportunity filters")
    min_profit = st.number_input("Minimum projected profit", min_value=-1000000.0, value=1000.0, step=250.0)
    min_roi = st.slider("Minimum projected ROI", -100, 300, 25, 5)
    credit_capacity = st.number_input("Available capital / credit", min_value=0.0, value=80000.0, step=5000.0)

if demo_mode:
    st.warning("🧪 **DEMO DATA.** Marketplace prices shown in demo are hypothetical samples. Live mode uses your manual comps from the real marketplace searches.")

if CLOUD_DEPLOYMENT:
    st.info("**Shared-cloud mode:** marketplace searches are opened normally and are not scraped. Your comp entries stay in your own Streamlit session; export them if you want to keep them for another visit.")
else:
    st.info("**No eBay API:** this app does not scrape eBay/Facebook/Mercari. It opens normal search pages for you; you enter the prices you observe. Local entries are saved in `comp_store.json`.")


def apply_filters(raw):
    rows = [normalize_listing(x) for x in raw]
    rows = [x for x in rows if x["current_bid"] <= max_bid_filter]
    rows = [x for x in rows if infer_listing_quantity(x) >= int(min_lot_qty)]
    if keyword:
        rows = [x for x in rows if keyword.lower() in x["title"].lower()]
    if state:
        rows = [x for x in rows if x["state"].upper() == state]
    return rows


def scan_lots():
    if demo_mode:
        return apply_filters(DEMO_LISTINGS)
    if not gov_key:
        raise GovAuctionsError("Configure GOVAUCTIONS_API_KEY in Streamlit Secrets (or local .env), or turn Demo mode on.")
    raw = search_listings(
        gov_key, category="electronics", state=state, keyword=keyword,
        price_max=max_bid_filter if max_bid_filter else None, limit=100, pages=pages,
    )
    return apply_filters(raw)

scan_signature = (demo_mode, state, keyword.lower(), float(max_bid_filter), int(pages), int(min_lot_qty))
if st.button("🔎 Scan electronics", type="primary", use_container_width=True):
    try:
        with st.spinner("Scanning government electronics..."):
            st.session_state.lots = scan_lots()
            st.session_state.scan_signature = scan_signature
    except Exception as exc:
        st.error(str(exc)); st.stop()

if demo_mode and ("lots" not in st.session_state or st.session_state.get("scan_signature") != scan_signature):
    st.session_state.lots = scan_lots()
    st.session_state.scan_signature = scan_signature

if "lots" not in st.session_state:
    st.markdown("### Start here")
    st.write("Leave **Demo mode ON** and click **Scan electronics**. Then open **Comp Workbench** to see the no-API comparison flow.")
    st.stop()

if not demo_mode and st.session_state.get("scan_signature") != scan_signature:
    st.warning("Scan filters changed. Click **Scan electronics** to refresh the government listings.")

lots = st.session_state.get("lots", [])
if not lots:
    st.warning("No matching lots. Clear State/Keyword or raise Maximum current bid.")
    st.stop()

if CLOUD_DEPLOYMENT:
    if "_comp_store" not in st.session_state:
        st.session_state["_comp_store"] = {}
    store = st.session_state["_comp_store"]
else:
    store = load_store(STORE_PATH)


def _persist_store() -> None:
    if CLOUD_DEPLOYMENT:
        st.session_state["_comp_store"] = store
    else:
        save_store(STORE_PATH, store)


# Cloud storage is intentionally session-scoped so one visitor cannot overwrite
# another visitor's research. Export/import gives cloud users portable persistence.
with st.sidebar.expander("Comp data", expanded=False):
    if CLOUD_DEPLOYMENT:
        st.caption("Cloud comps are private to this browser session and may disappear when the session/app restarts.")
    else:
        st.caption("Local comps persist in comp_store.json.")
    st.download_button(
        "⬇️ Export comps JSON",
        data=json.dumps(store, indent=2, sort_keys=True).encode("utf-8"),
        file_name="electronics_comp_research.json",
        mime="application/json",
        use_container_width=True,
    )
    uploaded_comps = st.file_uploader("Import comps JSON", type=["json"], key="comp_json_upload")
    if uploaded_comps is not None and st.button("Import selected file", use_container_width=True):
        try:
            incoming = json.loads(uploaded_comps.getvalue().decode("utf-8"))
            if not isinstance(incoming, dict):
                raise ValueError("JSON must contain an object/dictionary.")
            store.update(incoming)
            _persist_store()
            st.success(f"Imported {len(incoming)} saved lot record(s).")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not import comps: {exc}")
    if store and st.button("Clear my comps", use_container_width=True):
        store.clear()
        _persist_store()
        st.rerun()


def comp_record_for(lot_id: str) -> dict:
    if demo_mode and lot_id in DEMO_COMPS and lot_id not in store:
        return DEMO_COMPS[lot_id].copy()
    return (store.get(lot_id) or {}).copy()


def calculate(lot: dict) -> dict:
    qty = infer_listing_quantity(lot)
    rec = comp_record_for(lot["id"])
    summary = summarize_record(rec, resale_discount)
    if use_source_premium:
        premium_pct, premium_basis = estimated_buyer_premium(lot.get("source", ""), buyer_premium)
    else:
        premium_pct, premium_basis = buyer_premium, "manual fallback"
    econ = economics(
        current_bid=lot["current_bid"], quantity=qty,
        expected_unit_resale=summary["expected"], buyer_premium_pct=premium_pct,
        freight=freight, refurbishment_per_unit=refurb_per,
        selling_fee_pct=selling_fee, target_profit_pct=target_profit,
    )
    deal = classify_deal(
        econ, confidence=summary["confidence"], comp_count=summary["count"],
        watch_ratio=watch_band, confidence_cutoff=low_confidence_cutoff,
        minimum_comp_count=min_comp_count,
    )
    all_in = econ.purchase_price + econ.buyer_premium + econ.pickup_freight + econ.refurbishment
    return {
        "lot": lot, "qty": qty, "record": rec, "summary": summary, "econ": econ, "deal": deal,
        "all_in": all_in, "fit": all_in <= credit_capacity,
        "research_score": research_priority(lot), "premium_pct": premium_pct, "premium_basis": premium_basis,
    }

calcs = [calculate(lot) for lot in lots]
opp = [x for x in calcs if x["deal"]["code"] in {"BUY", "WATCH"} and x["econ"].net_profit >= min_profit and x["econ"].roi_pct >= min_roi and x["fit"]]

c1,c2,c3,c4,c5 = st.columns(5)
c1.metric("Lots scanned", len(calcs))
c2.metric("🟢 Buy zones", sum(x["deal"]["code"]=="BUY" for x in calcs))
c3.metric("🟡 Watch", sum(x["deal"]["code"]=="WATCH" for x in calcs))
c4.metric("🟣 Need comps", sum(x["deal"]["code"]=="NEEDS_COMPS" for x in calcs))
c5.metric("Shortlist", len(opp))

source_counts = Counter((x["lot"].get("source") or "Unknown") for x in calcs)
source_text = " · ".join(f"{name}: {count}" for name, count in source_counts.most_common(8))
st.caption(f"Sources returned by your API: {source_text}")
known_source_keys = {source_key(name) for name in source_counts if source_key(name) not in {"unknown", ""}}
if known_source_keys and all("gsa" in k for k in known_source_keys):
    st.warning("Your current API response appears to contain only GSA listings. V1.6 no longer forces GSA; if GovDeals/Public Surplus still do not appear, that limitation is coming from the GovAuctions API/plan rather than this scanner.")
elif not known_source_keys:
    st.caption("The API response did not expose recognizable source labels for this scan, so platform-specific payment rules must be verified from each source-auction link.")

opp_tab, research_tab, work_tab, all_tab, math_tab = st.tabs(["⭐ Best Opportunities", "🔥 Research First", "🧭 Comp Workbench", "📋 All Scanned Lots", "⚙️ Assumptions & Math"])

with opp_tab:
    if not opp:
        st.info("No verified BUY/WATCH lots pass your filters yet. Price promising lots in **Comp Workbench**; they will move here automatically if the math works.")
    else:
        opp = sorted(opp, key=lambda x: (x["deal"]["code"]=="BUY", x["econ"].net_profit), reverse=True)
        for x in opp[:12]:
            lot,econ,summary,deal=x["lot"],x["econ"],x["summary"],x["deal"]
            st.markdown(f"### {deal['label']} — {lot['title']}")
            a,b,c,d,e = st.columns(5)
            a.metric("Current bid", f"${econ.purchase_price:,.0f}")
            b.metric("Max safe bid", f"${econ.max_safe_bid:,.0f}", f"${econ.max_safe_bid-econ.purchase_price:,.0f} room")
            c.metric("Projected profit", f"${econ.net_profit:,.0f}")
            d.metric("ROI", f"{econ.roi_pct:.1f}%")
            e.metric("Comp confidence", f"{summary['confidence']}%")
            st.caption(f"{x['qty']} unit(s) · expected resale ${summary['expected']:,.0f}/unit · {summary['count']} comps · {lot['location']}")
            if lot["source_url"]:
                st.link_button("Open auction", lot["source_url"])
            st.divider()

with research_tab:
    st.subheader("Bulk lots worth researching first")
    st.caption("This is a research-priority ranking, not a profitability verdict. It favors larger recognizable lots with useful model detail and lower bid/unit.")
    needs = [x for x in calcs if x["deal"]["code"] == "NEEDS_COMPS"]
    if research_sort == "Biggest quantity":
        needs = sorted(needs, key=lambda x: (x["qty"], x["research_score"]), reverse=True)
    elif research_sort == "Lowest bid per unit":
        needs = sorted(needs, key=lambda x: (x["lot"]["current_bid"] / max(1, x["qty"]), -x["qty"]))
    elif research_sort == "Highest current bid":
        needs = sorted(needs, key=lambda x: x["lot"]["current_bid"], reverse=True)
    else:
        needs = sorted(needs, key=lambda x: (x["research_score"], x["qty"]), reverse=True)
    if not needs:
        st.success("No unpriced lots remain in this scan.")
    else:
        rows=[]
        for x in needs[:100]:
            lot=x["lot"]
            rows.append({
                "Priority": x["research_score"], "Qty": x["qty"], "Bid": lot["current_bid"],
                "Bid/unit": lot["current_bid"] / max(1, x["qty"]), "Auction": lot["title"],
                "Source": lot.get("source") or "Unknown", "Location": lot["location"],
            })
        rdf=pd.DataFrame(rows)
        st.dataframe(rdf, use_container_width=True, hide_index=True, column_config={
            "Bid": st.column_config.NumberColumn(format="$%.0f"),
            "Bid/unit": st.column_config.NumberColumn(format="$%.0f"),
            "Priority": st.column_config.ProgressColumn(min_value=0, max_value=100),
        })
        top=needs[0]
        st.info(f"Start with: **{top['lot']['title']}** — {top['qty']} units, ${top['lot']['current_bid']/max(1,top['qty']):,.0f} current bid/unit, source {top['lot'].get('source') or 'Unknown'}.")

with work_tab:
    st.subheader("1. Pick a lot")
    work_calcs = list(calcs)
    if research_sort == "Biggest quantity":
        work_calcs = sorted(work_calcs, key=lambda x: (x["qty"], x["research_score"]), reverse=True)
    elif research_sort == "Lowest bid per unit":
        work_calcs = sorted(work_calcs, key=lambda x: (x["lot"]["current_bid"] / max(1, x["qty"]), -x["qty"]))
    elif research_sort == "Highest current bid":
        work_calcs = sorted(work_calcs, key=lambda x: x["lot"]["current_bid"], reverse=True)
    else:
        work_calcs = sorted(work_calcs, key=lambda x: (x["deal"]["code"] == "NEEDS_COMPS", x["research_score"], x["qty"]), reverse=True)
    options = {f"P{x['research_score']:02d} | Qty {x['qty']} | {x['lot'].get('source') or 'Unknown'} | ${x['lot']['current_bid']:,.0f} | {x['lot']['title']}": x for x in work_calcs}
    selected_label = st.selectbox("Auction", list(options.keys()))
    x = options[selected_label]
    lot = x["lot"]
    q_default = product_query(lot["title"])
    q_key = f"q_{lot['id']}"
    if q_key not in st.session_state:
        st.session_state[q_key] = q_default
    query = st.text_input("Product search", key=q_key, help="Edit this if the auction title has extra words or the exact model is unclear.")

    a,b,c,d,e = st.columns(5)
    a.metric("Current bid", f"${lot['current_bid']:,.0f}")
    b.metric("Quantity", x["qty"])
    c.metric("Bid / unit", f"${lot['current_bid']/max(1,x['qty']):,.0f}")
    d.metric("Source", lot.get("source") or "Unknown")
    e.metric("Location", lot["location"] or "—")
    st.caption(f"Ends: {lot['end_date'][:16].replace('T',' ') if lot['end_date'] else '—'} · research priority {x['research_score']}/100")
    if lot["source_url"]:
        st.link_button("🏛️ Open source auction", lot["source_url"], use_container_width=True)

    st.subheader("2. Open resale searches")
    st.caption("Open several, look for the same model/spec/condition, then copy the realistic prices into the boxes below.")
    links = search_links(query)
    names = list(links)
    for start in range(0, len(names), 4):
        cols = st.columns(4)
        for col, name in zip(cols, names[start:start+4]):
            with col:
                st.link_button(name, links[name], use_container_width=True)

    st.subheader("3. Enter the prices you actually see")
    st.caption("Use one price per line or comma-separated. Skip obvious mismatches, parts-only listings, locked phones, broken units, or different specs.")
    rec = comp_record_for(lot["id"])
    with st.form(f"comp_form_{lot['id']}"):
        col1,col2 = st.columns(2)
        inputs = {}
        for idx,(key,label) in enumerate(SOURCES):
            target = col1 if idx % 2 == 0 else col2
            with target:
                inputs[key] = st.text_area(label, value=str(rec.get(key, "") or ""), height=78, placeholder="e.g. 249, 259, 235")
        notes = st.text_input("Notes (optional)", value=str(rec.get("notes", "") or ""), placeholder="e.g. charger included; Grade B; no drives")
        saved = st.form_submit_button("💾 Save comps & recalculate", type="primary", use_container_width=True)
    if saved:
        record = {**inputs, "notes": notes, "query": query, "title": lot["title"]}
        store[lot["id"]] = record
        _persist_store()
        st.success("Saved. Recalculating…")
        st.rerun()

    # Current valuation for the selected lot
    x = calculate(lot)
    econ,summary,deal = x["econ"],x["summary"],x["deal"]
    st.subheader("4. Verdict")
    css = {"BUY":"good","WATCH":"warn","OVERPRICED":"bad","LOSS":"bad","LOW_CONFIDENCE":"warn","NEEDS_COMPS":"need"}.get(deal["code"],"need")
    st.markdown(f'<div class="{css}"><b>{deal["label"]}</b> — {deal["reason"]}</div>', unsafe_allow_html=True)
    k1,k2,k3,k4,k5 = st.columns(5)
    k1.metric("Expected resale / unit", f"${summary['expected']:,.0f}" if summary["count"] else "—")
    k2.metric("Current bid", f"${econ.purchase_price:,.0f}")
    k3.metric("Max safe bid", f"${econ.max_safe_bid:,.0f}" if summary["count"] else "—")
    k4.metric("Projected profit", f"${econ.net_profit:,.0f}" if summary["count"] else "—")
    k5.metric("Projected ROI", f"{econ.roi_pct:.1f}%" if summary["count"] else "—")
    if summary["count"]:
        st.caption(f"Valuation method: {summary['method']} · {summary['count']} prices across {summary['source_count']} source(s) · confidence {summary['confidence']}% · entered median ${summary['median']:,.0f}")
    st.caption(f"Buyer-premium assumption used: {x['premium_pct']*100:.1f}% ({x['premium_basis']}). Verify the individual auction terms before bidding.")
    skey = source_key(lot.get("source", ""))
    if "gsa" in skey:
        if lot["current_bid"] <= 24999.99:
            st.success("Payment check: this GSA bid is within the $24,999.99 card transaction ceiling; issuer approval still applies.")
        else:
            st.warning("Payment check: this GSA bid exceeds the $24,999.99 card transaction ceiling. Plan on another payment method.")
    else:
        st.info(f"Payment check: {lot.get('source') or 'this source'} has source/seller-specific payment rules. Verify card limits, buyer premium and payment deadline on the source auction before bidding.")

with all_tab:
    table=[]
    rank={"BUY":0,"WATCH":1,"LOW_CONFIDENCE":2,"NEEDS_COMPS":3,"OVERPRICED":4,"LOSS":5}
    for x in calcs:
        lot,econ,summary,deal=x["lot"],x["econ"],x["summary"],x["deal"]
        table.append({
            "Verdict":deal["label"], "Priority":x["research_score"], "Auction":lot["title"], "Source":lot.get("source") or "Unknown", "Qty":x["qty"],
            "Bid":econ.purchase_price, "Bid/unit":econ.purchase_price/max(1,x["qty"]), "Comp $/unit":summary["expected"] if summary["count"] else None,
            "Max safe bid":econ.max_safe_bid if summary["count"] else None,
            "Profit":econ.net_profit if summary["count"] else None, "ROI %":econ.roi_pct if summary["count"] else None,
            "Comps":summary["count"], "Confidence %":summary["confidence"], "Location":lot["location"],
            "_rank":rank.get(deal["code"],9),
        })
    df=pd.DataFrame(table).sort_values(["_rank","Priority","Qty"], ascending=[True,False,False]).drop(columns=["_rank"])
    st.dataframe(df, use_container_width=True, hide_index=True, column_config={
        "Priority":st.column_config.ProgressColumn(min_value=0, max_value=100),
        "Bid":st.column_config.NumberColumn(format="$%.0f"),
        "Bid/unit":st.column_config.NumberColumn(format="$%.0f"),
        "Comp $/unit":st.column_config.NumberColumn(format="$%.0f"),
        "Max safe bid":st.column_config.NumberColumn(format="$%.0f"),
        "Profit":st.column_config.NumberColumn(format="$%.0f"),
        "ROI %":st.column_config.NumberColumn(format="%.1f%%"),
    })
    st.download_button("⬇️ Download current scan CSV", df.to_csv(index=False).encode(), "government_electronics_scan.csv", "text/csv", use_container_width=True)

with math_tab:
    st.subheader("How V1.6 values a lot")
    st.markdown("""
1. V1.6 asks GovAuctions for **all sources available to your API response**; it no longer forces GSA-only results.
2. The Research First score pushes larger recognizable electronics lots toward the top. It is not a profit estimate.
3. You open normal marketplace searches and enter realistic comparable prices.
4. If **3+ eBay Sold** prices are entered, the scanner anchors primarily on their median. Otherwise it uses the median of all entered prices.
5. It applies your **safety haircut** to avoid treating asking prices as guaranteed sale prices.
6. Revenue = conservative resale price × quantity.
7. It subtracts selling fees, buyer premium, freight and testing/refurbishment.
8. **Maximum Safe Bid** is the highest auction bid that still preserves your selected target return.
9. Minimum profit/ROI settings only filter the shortlist; they never change the underlying verdict.
""")
    st.caption("This is decision-support software, not an appraisal. Verify model/specs, locks, batteries, drives, condition, quantity, freight, taxes/premiums, payment rules and actual resale demand before bidding.")

st.caption(f"{APP_VERSION} · eBay/Facebook/Mercari are opened as normal browser searches; the app does not automate or scrape those services.")
