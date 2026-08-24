DEMO_LISTINGS = [
    {
        "id": "demo-lenovo-t14",
        "title": "DEMO Lot of 20 Lenovo ThinkPad T14 Gen 2 i5 16GB 256GB SSD Laptops",
        "currentBid": 1100,
        "location": {"city": "Newark", "state": "NJ"},
        "condition": "Used",
        "endDate": "2026-08-27T19:30:00Z",
        "sourceUrl": "https://gsaauctions.gov/",
    },
    {
        "id": "demo-dell-7400",
        "title": "Lot of 25 Dell Latitude 7400 i5 8GB 256GB SSD Laptops",
        "currentBid": 2950,
        "location": {"city": "Albany", "state": "NY"},
        "condition": "Used",
        "endDate": "2026-08-27T18:00:00Z",
        "sourceUrl": "https://gsaauctions.gov/",
    },
    {
        "id": "demo-iphone-14",
        "title": "Lot of 10 Apple iPhone 14 Plus 128GB Unlocked",
        "currentBid": 2350,
        "location": {"city": "New York", "state": "NY"},
        "condition": "Used",
        "endDate": "2026-08-26T17:00:00Z",
        "sourceUrl": "https://gsaauctions.gov/",
    },
    {
        "id": "demo-cisco-9300",
        "title": "Qty 8 Cisco Catalyst C9300-48P Network Switches",
        "currentBid": 3800,
        "location": {"city": "Baltimore", "state": "MD"},
        "condition": "Used",
        "endDate": "2026-08-29T20:00:00Z",
        "sourceUrl": "https://gsaauctions.gov/",
    },
    {
        "id": "demo-macbook-air",
        "title": "Lot of 18 Apple MacBook Air A2337 M1 8GB 256GB",
        "currentBid": 6100,
        "location": {"city": "Philadelphia", "state": "PA"},
        "condition": "Used",
        "endDate": "2026-08-28T16:30:00Z",
        "sourceUrl": "https://gsaauctions.gov/",
    },
]

# These are clearly labeled demo values only. They preload the no-API comp workbench
# so the user can see exactly how manual marketplace comparison affects valuation.
DEMO_COMPS = {
    "demo-lenovo-t14": {
        "ebay_sold": "219, 229, 235, 239, 245",
        "ebay_active": "249, 255, 259",
        "facebook": "230, 250",
        "mercari": "239, 248",
    },
    "demo-dell-7400": {
        "ebay_sold": "185, 195, 205, 210",
        "ebay_active": "215, 225, 239",
        "facebook": "190, 205",
    },
    "demo-iphone-14": {
        "ebay_sold": "315, 320, 329, 335",
        "ebay_active": "339, 349, 359",
        "mercari": "325, 345",
    },
    "demo-cisco-9300": {
        "ebay_sold": "610, 635, 650",
        "ebay_active": "695, 710, 725",
        "other": "620, 675",
    },
    "demo-macbook-air": {
        "ebay_sold": "460, 475, 489, 499",
        "ebay_active": "505, 519, 525",
        "facebook": "475, 500",
    },
}
