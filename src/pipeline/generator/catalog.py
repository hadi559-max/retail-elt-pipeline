"""Static reference data for Brightvale, a fictional US consumer wellness company.

Everything here is made up for the demo. Geography uses real US state codes so
maps and territory roll-ups look familiar, but no real company, product or
distributor is represented.
"""

from __future__ import annotations

# 12 sales territories rolled up into 4 regions.
TERRITORIES: dict[str, dict] = {
    "T01": {"name": "New England", "region": "Northeast", "states": ["MA", "CT", "RI", "NH", "VT", "ME"], "weight": 0.07},
    "T02": {"name": "Mid-Atlantic", "region": "Northeast", "states": ["NY", "NJ", "PA"], "weight": 0.13},
    "T03": {"name": "Capital", "region": "South", "states": ["VA", "MD", "DC", "DE", "WV"], "weight": 0.07},
    "T04": {"name": "Southeast", "region": "South", "states": ["GA", "NC", "SC", "TN"], "weight": 0.09},
    "T05": {"name": "Florida", "region": "South", "states": ["FL"], "weight": 0.07},
    "T06": {"name": "Texas", "region": "South", "states": ["TX", "OK", "LA", "AR"], "weight": 0.11},
    "T07": {"name": "Great Lakes", "region": "Midwest", "states": ["IL", "IN", "MI", "OH", "WI"], "weight": 0.12},
    "T08": {"name": "Heartland", "region": "Midwest", "states": ["MN", "IA", "MO", "KS", "NE", "ND", "SD", "KY"], "weight": 0.06},
    "T09": {"name": "Mountain", "region": "West", "states": ["CO", "UT", "AZ", "NM", "NV", "ID", "MT", "WY"], "weight": 0.08},
    "T10": {"name": "Pacific Northwest", "region": "West", "states": ["WA", "OR", "AK"], "weight": 0.06},
    "T11": {"name": "NorCal", "region": "West", "states": ["CA-N", "HI"], "weight": 0.06},
    "T12": {"name": "SoCal", "region": "West", "states": ["CA-S"], "weight": 0.08},
}

# Category -> (list price range, cost share of list, seasonality peak month)
CATEGORIES: dict[str, dict] = {
    "Immunity": {"price": (14.0, 32.0), "cost_share": 0.34, "peak": 11, "amp": 0.35},
    "Sleep & Calm": {"price": (16.0, 38.0), "cost_share": 0.31, "peak": 1, "amp": 0.10},
    "Active Nutrition": {"price": (22.0, 48.0), "cost_share": 0.42, "peak": 1, "amp": 0.25},
    "Skin & Hair": {"price": (12.0, 36.0), "cost_share": 0.28, "peak": 5, "amp": 0.12},
    "Starter Kits": {"price": (24.0, 40.0), "cost_share": 0.58, "peak": 12, "amp": 0.30},
}

PRODUCT_NAMES: dict[str, list[str]] = {
    "Immunity": ["Elderberry Gummies", "Vitamin C 1000", "Zinc + D3 Melts", "Daily Defense Capsules", "Echinacea Tea", "Immune Shot 6-Pack", "Kids Immune Chews", "Throat Soothe Lozenges"],
    "Sleep & Calm": ["Magnesium Glycinate", "Melatonin 3mg", "Ashwagandha Calm", "Lavender Sleep Spray", "Night Recovery Tea", "L-Theanine Focus", "Calm Gummies", "Deep Sleep Blend"],
    "Active Nutrition": ["Whey Isolate Vanilla", "Plant Protein Cocoa", "Electrolyte Sticks", "Creatine Monohydrate", "Collagen Peptides", "Pre-Workout Citrus", "BCAA Recovery", "Protein Bar 12-Pack"],
    "Skin & Hair": ["Biotin Hair Gummies", "Vitamin E Serum", "Hyaluronic Capsules", "Mineral Sunscreen SPF30", "Night Repair Cream", "Collagen Glow Drink", "Scalp Tonic", "Hand Repair Balm"],
    "Starter Kits": ["Wellness Starter Kit", "Sleep Starter Kit", "Immunity Trio Bundle", "Active Starter Bundle", "Glow Starter Kit", "Family Health Box", "Travel Wellness Kit", "Gift Sampler"],
}

CHANNELS = ["Online Store", "Retail", "Marketplace"]
CHANNEL_SHARE = {"Online Store": 0.32, "Retail": 0.53, "Marketplace": 0.15}
# Net price as a share of list price, before promotions
CHANNEL_PRICE_FACTOR = {"Online Store": 0.95, "Retail": 0.58, "Marketplace": 0.82}

DISTRIBUTOR_NAMES = [
    "Harborline Supply", "Keystone Wellness Dist.", "Bluegrass Health Partners", "Palmetto Wholesale",
    "Lone Star Health Supply", "Prairie Point Distribution", "Lakeshore Wholesale", "Summit Ridge Supply",
    "Cascade Wholesale", "Golden Coast Distribution", "Redwood Health Supply", "Sunbelt Health Dist.",
    "Atlantic Crest Supply", "Magnolia Wholesale", "Great Plains Health", "Desert Bloom Supply",
    "Northstar Distribution", "Tidewater Health Supply", "Copper Canyon Wholesale", "Pinecrest Distributors",
]

DEPARTMENTS = ["Field Sales", "Marketing", "Freight & Logistics", "General & Admin"]

MARKETING_CHANNELS = ["Paid Search", "Paid Social", "Retail Media", "Influencer", "Email & CRM"]

START = "2024-01-01"
END = "2026-11-30"
