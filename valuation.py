from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Any, Dict, Iterable


QTY_PATTERNS = [
    re.compile(r"\b(?:lot\s+of|qty\.?|quantity\s*[:=-]?|lot\s*[:=-]?)\s*\(?\s*(\d{1,5})\s*\)?", re.I),
    re.compile(r"^\s*(\d{1,5})\s*[xX]\b"),
    re.compile(r"\b(\d{1,5})\s*[xX]\s+(?:apple|dell|hp|lenovo|acer|cisco|laptop|computer|monitor|ipad|iphone|chromebook)", re.I),
    # Common government-auction wording: "38 Lenovo Laptops", "40 Dell Desktops".
    re.compile(r"^\s*(\d{1,5})\s+(?:apple|dell|hp|lenovo|acer|cisco|laptops?|computers?|desktops?|monitors?|ipads?|iphones?|chromebooks?)\b", re.I),
]

STOPWORDS = {
    "lot", "of", "used", "new", "the", "and", "with", "without", "for", "sale", "as", "is",
    "surplus", "equipment", "electronics", "computer", "computers", "misc", "miscellaneous", "qty",
    "quantity", "each", "various", "assorted", "total", "items", "item", "no", "read", "description",
}

MODEL_TOKEN = re.compile(r"\b(?:[A-Z]{1,5}[- ]?\d{2,5}[A-Z0-9-]*|\d{3,4}[A-Z]{0,3}|M[1-4]|A\d{4})\b", re.I)


def fnum(v: Any, default: float = 0.0) -> float:
    if isinstance(v, dict):
        for k in ("value", "amount", "price"):
            if k in v:
                return fnum(v[k], default)
    try:
        if v in (None, ""):
            return default
        return float(str(v).replace("$", "").replace(",", "").strip())
    except Exception:
        return default


def first(d: dict, keys: Iterable[str], default=None):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


def normalize_listing(raw: dict) -> Dict[str, Any]:
    title = str(first(raw, [
        "title", "listingTitle", "listing_title", "lotTitle", "lot_title",
        "itemName", "item_name", "name", "headline", "shortTitle", "description"
    ], "Untitled lot"))
    current_bid = fnum(first(raw, [
        "currentBid", "current_bid", "currentPrice", "current_price",
        "highBid", "high_bid", "price", "bid", "amount"
    ], 0))
    loc = first(raw, ["location", "itemLocation", "item_location", "address"], "")
    if isinstance(loc, dict):
        parts = [loc.get(x) for x in ("city", "state", "postalCode") if loc.get(x)]
        location = ", ".join(map(str, parts))
    else:
        location = str(loc or "")
    state = str(first(raw, ["state", "region"], ""))
    if not state and isinstance(loc, dict):
        state = str(loc.get("state") or "")
    return {
        "id": str(first(raw, ["id", "listingId", "lotId", "saleNumber"], "")),
        "title": title,
        "current_bid": current_bid,
        "location": location,
        "state": state,
        "end_date": str(first(raw, ["endDate", "end_date", "endsAt", "ends_at", "endTime", "closeDate", "close_at", "auctionEnd", "expiresAt"], "")),
        "condition": str(first(raw, ["condition", "itemCondition", "item_condition"], "")),
        "source_url": str(first(raw, ["sourceUrl", "source_url", "url", "listingUrl", "listing_url", "webUrl"], "")),
        "source": str(first(raw, ["source", "platform", "sourcePlatform", "source_platform", "marketplace", "auctionPlatform"], "Unknown")),
        "quantity_hint": int(fnum(first(raw, ["quantity", "qty", "itemCount", "item_count", "unitCount", "unit_count"], 0), 0)),
        "raw": raw,
    }


def infer_quantity(title: str) -> int:
    for pat in QTY_PATTERNS:
        m = pat.search(title or "")
        if m:
            try:
                q = int(m.group(1))
                if 1 <= q <= 10000:
                    return q
            except Exception:
                pass
    return 1


def product_query(title: str) -> str:
    # Keep brand/model/spec-ish words and remove auction boilerplate/quantity.
    clean = re.sub(r"\([^)]*\)", " ", title or "")
    clean = re.sub(r"\b(?:lot\s+of|qty\.?|quantity)\s*[:=-]?\s*\d+\b", " ", clean, flags=re.I)
    clean = re.sub(r"^\s*\d+\s*[xX]\s*", "", clean)
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9+./\"-]*", clean)
    kept = []
    for tok in tokens:
        low = tok.lower().strip("-./\"")
        if not low or low in STOPWORDS:
            continue
        kept.append(tok)
        if len(kept) >= 11:
            break
    return " ".join(kept).strip() or title[:80]



def infer_listing_quantity(lot: Dict[str, Any]) -> int:
    hint = int(lot.get("quantity_hint") or 0)
    if 1 <= hint <= 10000:
        return hint
    return infer_quantity(str(lot.get("title") or ""))


def source_key(source: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (source or "").lower())


def estimated_buyer_premium(source: str, fallback_pct: float = 0.10) -> tuple[float, str]:
    """Conservative source-level estimate; listing terms always control."""
    key = source_key(source)
    if "gsa" in key:
        return 0.0, "GSA default estimate"
    if "govdeals" in key:
        return 0.10, "GovDeals median estimate"
    if "publicsurplus" in key:
        return 0.07, "Public Surplus median estimate"
    return max(0.0, fallback_pct), "fallback estimate"


def research_priority(lot: Dict[str, Any]) -> int:
    """Score lots for manual resale research before comps exist.

    This is not a profitability score. It simply pushes recognizable bulk lots
    with useful model detail and low-ish bid/unit toward the top of the queue.
    """
    title = str(lot.get("title") or "")
    low = title.lower()
    qty = infer_listing_quantity(lot)
    bid = max(0.0, fnum(lot.get("current_bid"), 0))
    per = bid / max(1, qty)
    score = 0
    if qty >= 5: score += 15
    if qty >= 10: score += 15
    if qty >= 25: score += 15
    if qty >= 50: score += 10
    if any(b in low for b in ("dell", "lenovo", "thinkpad", "latitude", "optiplex", "apple", "macbook", "ipad", "iphone", "hp ", "elitebook", "probook", "cisco")):
        score += 20
    if MODEL_TOKEN.search(title):
        score += 10
    if any(s in low for s in ("gb", "ssd", "ram", "gen ", "core i", "m1", "m2", "m3", "m4")):
        score += 10
    if per <= 50: score += 20
    elif per <= 150: score += 15
    elif per <= 300: score += 10
    elif per <= 600: score += 5
    return min(100, score)


def ebay_query(title: str) -> str:
    """Backward-compatible alias. V1.4 does not call the eBay API."""
    return product_query(title)

def match_confidence(title: str, ebay_items: list[dict]) -> int:
    if not ebay_items:
        return 0
    q = product_query(title).lower()
    q_tokens = {x for x in re.findall(r"[a-z0-9]+", q) if len(x) >= 2}
    if not q_tokens:
        return 20
    model_tokens = {x.lower() for x in MODEL_TOKEN.findall(title or "")}
    scores = []
    for item in ebay_items[:30]:
        t = str(item.get("title", "")).lower()
        t_tokens = set(re.findall(r"[a-z0-9]+", t))
        overlap = len(q_tokens & t_tokens) / max(1, len(q_tokens))
        model_bonus = 0.15 if model_tokens and any(m.replace(" ", "").lower() in t.replace(" ", "") for m in model_tokens) else 0
        scores.append(min(1.0, overlap + model_bonus))
    best = sorted(scores, reverse=True)[: min(5, len(scores))]
    avg = sum(best) / len(best)
    count_bonus = min(0.15, len(ebay_items) / 200)
    return int(round(min(0.98, avg + count_bonus) * 100))


@dataclass
class Economics:
    quantity: int
    purchase_price: float
    buyer_premium: float
    pickup_freight: float
    refurbishment: float
    selling_fees: float
    revenue: float
    net_profit: float
    roi_pct: float
    max_safe_bid: float
    card_eligible: bool
    card_amount: float
    wire_required: float

    def dict(self):
        return asdict(self)


def economics(
    *,
    current_bid: float,
    quantity: int,
    expected_unit_resale: float,
    buyer_premium_pct: float,
    freight: float,
    refurbishment_per_unit: float,
    selling_fee_pct: float,
    target_profit_pct: float,
    card_cap: float = 24999.99,
) -> Economics:
    q = max(1, int(quantity))
    bid = max(0.0, current_bid)
    premium = bid * max(0.0, buyer_premium_pct)
    revenue = max(0.0, expected_unit_resale) * q
    refurb = max(0.0, refurbishment_per_unit) * q
    selling_fees = revenue * max(0.0, selling_fee_pct)
    all_in = bid + premium + max(0.0, freight) + refurb
    net = revenue - selling_fees - all_in
    roi = (net / all_in * 100.0) if all_in > 0 else 0.0

    # Solve for bid such that net profit equals target_profit_pct * total acquisition cost.
    # revenue - selling_fees - freight - refurb - bid*(1+premium) = target * [freight+refurb+bid*(1+premium)]
    fixed = max(0.0, freight) + refurb
    usable = revenue - selling_fees
    target = max(0.0, target_profit_pct)
    denom = (1.0 + max(0.0, buyer_premium_pct)) * (1.0 + target)
    max_bid = max(0.0, (usable - fixed * (1.0 + target)) / denom) if denom else 0.0

    # GSA's current public guidance: max credit-card purchase $24,999.99, one card per transaction.
    card_eligible = bid <= card_cap
    card_amount = min(bid, card_cap)
    wire_required = max(0.0, bid - card_cap) if bid > card_cap else 0.0

    return Economics(q, bid, premium, max(0.0, freight), refurb, selling_fees, revenue, net, roi, max_bid,
                     card_eligible, card_amount, wire_required)


def classify_deal(
    econ: Economics,
    *,
    confidence: int,
    comp_count: int,
    watch_ratio: float = 0.85,
    confidence_cutoff: int = 60,
    minimum_comp_count: int = 3,
) -> dict:
    """Classify a lot independently of display filters.

    The max-safe-bid already incorporates the user's target return. Display
    filters (minimum profit/ROI) should never turn an overpriced deal into a
    positive verdict.
    """
    if comp_count <= 0:
        return {
            "code": "NEEDS_COMPS",
            "label": "🟣 NEEDS COMPS",
            "reason": "No resale prices have been entered yet. Open Comp Workbench and add comparable prices.",
        }

    if econ.net_profit <= 0:
        return {
            "code": "LOSS",
            "label": "⚫ LOSS",
            "reason": f"Conservative resale math projects a ${abs(econ.net_profit):,.0f} loss at the current bid.",
        }

    if econ.max_safe_bid <= 0 or econ.purchase_price > econ.max_safe_bid:
        over = max(0.0, econ.purchase_price - econ.max_safe_bid)
        return {
            "code": "OVERPRICED",
            "label": "🔴 OVERPRICED",
            "reason": f"Current bid is ${over:,.0f} above the ${econ.max_safe_bid:,.0f} maximum safe bid for your target return.",
        }

    if confidence < confidence_cutoff or comp_count < minimum_comp_count:
        return {
            "code": "LOW_CONFIDENCE",
            "label": "⚠️ LOW CONFIDENCE",
            "reason": f"Only {comp_count} comparable listing(s) and {confidence}% match confidence. Verify the exact model and condition manually.",
        }

    ratio = econ.purchase_price / econ.max_safe_bid if econ.max_safe_bid > 0 else 1.0
    watch_ratio = min(1.0, max(0.0, watch_ratio))
    room = max(0.0, econ.max_safe_bid - econ.purchase_price)
    if ratio >= watch_ratio:
        return {
            "code": "WATCH",
            "label": "🟡 WATCH",
            "reason": f"Still below max safe bid, but only ${room:,.0f} of bidding room remains.",
        }

    return {
        "code": "BUY",
        "label": "🟢 BUY ZONE",
        "reason": f"Current bid is ${room:,.0f} below the maximum safe bid under the current assumptions.",
    }
