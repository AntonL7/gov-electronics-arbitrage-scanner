from market_comps import parse_prices, summarize_record
from valuation import economics, classify_deal, infer_quantity, product_query

assert infer_quantity("Lot of 20 Lenovo ThinkPad T14") == 20
assert "Lot of" not in product_query("Lot of 20 Lenovo ThinkPad T14 Gen 2 i5")
assert parse_prices("$249, 259\n235") == [249.0, 259.0, 235.0]

s = summarize_record({"ebay_sold":"200, 210, 220", "facebook":"230, 240"}, 0.10)
assert s["count"] == 5
assert s["expected"] > 0
assert s["confidence"] >= 50

e = economics(current_bid=1100, quantity=20, expected_unit_resale=210, buyer_premium_pct=0,
              freight=400, refurbishment_per_unit=20, selling_fee_pct=.14, target_profit_pct=.30)
d = classify_deal(e, confidence=85, comp_count=5)
assert d["code"] in {"BUY","WATCH"}

missing = economics(current_bid=100, quantity=1, expected_unit_resale=0, buyer_premium_pct=0,
                   freight=0, refurbishment_per_unit=0, selling_fee_pct=.14, target_profit_pct=.30)
assert classify_deal(missing, confidence=0, comp_count=0)["code"] == "NEEDS_COMPS"
print("All V1.5 core tests passed")
