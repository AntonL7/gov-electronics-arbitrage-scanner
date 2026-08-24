from __future__ import annotations

from typing import Any, Dict, List, Optional
import requests

API_BASE = "https://govauctions.app/api/v1"


class GovAuctionsError(RuntimeError):
    pass


def _get(api_key: str, path: str, params: Optional[dict] = None, timeout: int = 25) -> Dict[str, Any]:
    r = requests.get(
        f"{API_BASE}{path}",
        params=params or {},
        headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
        timeout=timeout,
    )
    if not r.ok:
        try:
            detail = r.json()
        except Exception:
            detail = r.text[:500]
        raise GovAuctionsError(f"GovAuctions API {r.status_code}: {detail}")
    return r.json()


def _extract_items(payload: Any) -> List[dict]:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for key in ("items", "listings", "results", "data"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            for inner in ("items", "listings", "results"):
                v2 = value.get(inner)
                if isinstance(v2, list):
                    return v2
    return []


def search_listings(
    api_key: str,
    *,
    category: str = "electronics",
    state: str = "",
    keyword: str = "",
    price_min: float | None = None,
    price_max: float | None = None,
    limit: int = 100,
    pages: int = 3,
    source: str = "",
) -> List[dict]:
    """Fetch live GovAuctions listings.

    V1.6 deliberately does NOT force source=gsa. Omitting the source parameter lets
    the GovAuctions API return every source available to the user's API plan/
    endpoint. A source may still be supplied explicitly for troubleshooting.
    """
    all_items: List[dict] = []
    limit = max(1, min(int(limit), 100))
    pages = max(1, min(int(pages), 50))
    for page in range(pages):
        params: Dict[str, Any] = {
            "country": "US",
            "category": category,
            "active": "true",
            "limit": limit,
            "offset": page * limit,
        }
        if source:
            params["source"] = source.strip()
        if state:
            params["state"] = state.upper().strip()
        if keyword:
            params["q"] = keyword.strip()
        if price_min is not None:
            params["priceMin"] = price_min
        if price_max is not None:
            params["priceMax"] = price_max
        payload = _get(api_key, "/listings", params=params)
        items = _extract_items(payload)
        if not items:
            break
        all_items.extend(items)
        if len(items) < limit:
            break

    # Dedupe defensively across pages/sources.
    seen = set()
    out = []
    for item in all_items:
        key = str(item.get("id") or item.get("listingId") or item.get("lotId") or item.get("sourceUrl") or item.get("url") or item)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def get_usage(api_key: str) -> dict:
    return _get(api_key, "/usage")


def get_comps(api_key: str, query: str, state: str = "") -> dict:
    params = {"q": query, "category": "electronics", "country": "US"}
    if state:
        params["state"] = state.upper().strip()
    return _get(api_key, "/comps", params=params)
