from __future__ import annotations

import json
import re
import statistics
from pathlib import Path
from urllib.parse import quote_plus

SOURCES = [
    ("ebay_sold", "eBay Sold"),
    ("ebay_active", "eBay Active"),
    ("facebook", "Facebook Marketplace"),
    ("mercari", "Mercari"),
    ("swappa", "Swappa"),
    ("backmarket", "Back Market"),
    ("other", "Other"),
]


def search_links(query: str) -> dict[str, str]:
    q = quote_plus(query.strip())
    return {
        "eBay Active": f"https://www.ebay.com/sch/i.html?_nkw={q}",
        "eBay Sold": f"https://www.ebay.com/sch/i.html?_nkw={q}&LH_Sold=1&LH_Complete=1",
        "Facebook Marketplace": f"https://www.facebook.com/marketplace/search/?query={q}",
        "Mercari": f"https://www.mercari.com/search/?keyword={q}",
        "Google Shopping": f"https://www.google.com/search?tbm=shop&q={q}",
        "Swappa": f"https://swappa.com/search?q={q}",
        "Back Market": f"https://www.backmarket.com/en-us/search?q={q}",
        "Craigslist": f"https://www.craigslist.org/search/sss?query={q}",
    }


def parse_prices(text: str) -> list[float]:
    """Parse comma/newline/space separated prices while tolerating $, commas and notes.

    Best results: one price per line or comma separated, e.g. $249, $259, 235.
    Values <= 0 and implausibly high accidental numbers are discarded.
    """
    if not text:
        return []
    # Currency-looking numbers first. Protect thousands separators.
    cleaned = text.replace("$", "")
    matches = re.findall(r"(?<![A-Za-z])\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|(?<![A-Za-z])\d{4,7}(?:\.\d{1,2})?", cleaned)
    out: list[float] = []
    for token in matches:
        try:
            value = float(token.replace(",", ""))
        except ValueError:
            continue
        if 0 < value <= 1_000_000:
            out.append(value)
    return out


def summarize_record(record: dict, safety_discount: float = 0.10) -> dict:
    by_source: dict[str, list[float]] = {}
    for key, _label in SOURCES:
        vals = parse_prices(str(record.get(key, "") or ""))
        if vals:
            by_source[key] = vals

    sold = by_source.get("ebay_sold", [])
    active = [v for key, vals in by_source.items() if key != "ebay_sold" for v in vals]
    all_values = sold + active

    if not all_values:
        return {
            "count": 0, "source_count": 0, "median": 0.0, "p25": 0.0, "p75": 0.0,
            "expected": 0.0, "confidence": 0, "method": "No comps entered", "by_source": by_source,
        }

    ordered = sorted(all_values)
    p25 = ordered[max(0, int((len(ordered) - 1) * 0.25))]
    p75 = ordered[min(len(ordered) - 1, int((len(ordered) - 1) * 0.75))]

    # Actual sold prices are stronger than asking prices. If there are at least 3 sold comps,
    # anchor on them. Otherwise use the full market median and apply the user's safety haircut.
    if len(sold) >= 3:
        anchor = statistics.median(sold)
        expected = anchor * (1 - max(0.0, safety_discount) / 2)
        method = "eBay sold median with half safety haircut"
    else:
        anchor = statistics.median(all_values)
        expected = anchor * (1 - max(0.0, safety_discount))
        method = "all entered comps median with safety haircut"

    source_count = len(by_source)
    spread = (p75 - p25) / anchor if anchor else 1.0
    confidence = min(95, 30 + min(35, len(all_values) * 5) + min(20, source_count * 7) + (10 if len(sold) >= 3 else 0))
    if spread > 0.60:
        confidence -= 20
    elif spread > 0.35:
        confidence -= 10
    confidence = max(5, int(round(confidence)))

    return {
        "count": len(all_values), "source_count": source_count, "median": float(anchor),
        "p25": float(p25), "p75": float(p75), "expected": float(expected),
        "confidence": confidence, "method": method, "by_source": by_source,
    }


def load_store(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text())
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_store(path: str | Path, data: dict) -> None:
    p = Path(path)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True))
    tmp.replace(p)
