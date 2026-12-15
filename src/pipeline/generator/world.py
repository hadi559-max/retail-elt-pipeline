"""Synthetic source-system generator for Brightvale (fictional).

It builds a deterministic, realistic world and writes it out the way real source
systems hand data over:

* ``store_api/orders.jsonl.gz``   - order records served by the mock store API
* ``drops/distributors/*.csv``    - monthly distributor shipment files (EDI-style)
* ``drops/marketplace/*.csv``     - monthly marketplace settlement reports
* ``drops/erp/*.csv``             - product master, cost history, opex, plan
* ``drops/crm/*.csv``             - field-force call logs, promotions, marketing spend
* ``drops/wms/*.csv``             - month-end inventory snapshots
* ``ground_truth.json``           - the business stories and data problems planted on purpose

The business stories are what the AI variance investigator is expected to find.
The data problems are what the dbt tests are expected to catch.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .catalog import (
    CATEGORIES,
    CHANNEL_PRICE_FACTOR,
    CHANNEL_SHARE,
    DEPARTMENTS,
    DISTRIBUTOR_NAMES,
    END,
    MARKETING_CHANNELS,
    PRODUCT_NAMES,
    START,
    TERRITORIES,
)

SEED = 42
MONTHLY_UNITS_BASE = 52_000  # company-wide units per month at start of 2024


@dataclass
class World:
    products: pd.DataFrame
    cost_history: pd.DataFrame
    price_history: pd.DataFrame
    distributors: pd.DataFrame
    reps: pd.DataFrame
    accounts: pd.DataFrame
    promotions: pd.DataFrame
    demand: pd.DataFrame  # month x sku x territory x channel units and prices


# ---------------------------------------------------------------------------
# Business stories planted in the data (ground truth for the AI investigator)
# ---------------------------------------------------------------------------
STORIES = [
    {
        "id": "S1",
        "month": "2026-09",
        "title": "Pacific Northwest lost a retail chain account",
        "detail": "Cascade Wholesale's largest chain customer delisted the brand. Retail volume in territory T10 drops about 38% from September 2026.",
        "dimension": "territory", "member": "T10", "effect": "volume",
    },
    {
        "id": "S2",
        "month": "2026-10",
        "title": "Fall Immunity Push price cut",
        "detail": "Immunity products sold 15% cheaper online and on the marketplace in October and November 2026. Volume rose about 25%, but revenue per unit and margin fell.",
        "dimension": "category", "member": "Immunity", "effect": "price",
    },
    {
        "id": "S3",
        "month": "2026-08",
        "title": "Marketplace mix shift to low-margin Starter Kits",
        "detail": "Starter Kits on the marketplace grow steadily from August 2026, pulling gross margin percentage down through mix.",
        "dimension": "category", "member": "Starter Kits", "effect": "mix",
    },
    {
        "id": "S4",
        "month": "2026-10",
        "title": "Freight surcharge",
        "detail": "Carrier fuel surcharges push freight and logistics costs up about 40% from October 2026.",
        "dimension": "department", "member": "Freight & Logistics", "effect": "opex",
    },
    {
        "id": "S5",
        "month": "2026-11",
        "title": "Texas field rep vacancies",
        "detail": "Two of the Texas territory reps left in November 2026. Field calls fall about 60% and retail volume about 14%.",
        "dimension": "territory", "member": "T06", "effect": "volume",
    },
]

DATA_PROBLEMS = [
    "Store API repeats the last few records of a page now and then (at-least-once delivery), so raw orders contain duplicates.",
    "Store API returns HTTP 503 on about 3% of calls; the extractor must retry.",
    "About 2% of orders are returned or cancelled days later; the change arrives as a newer version of the same order.",
    "Some online orders carry lowercase or missing state codes.",
    "One distributor renamed the ship_date column to ship_dt from June 2026 (schema drift).",
    "One distributor file was re-sent under a new name with identical content.",
    "Marketplace settlement files show prices as text like '$12.99' and some SKUs with trailing spaces.",
    "Distributor credit memos arrive as negative quantities.",
]


def _months() -> list[pd.Timestamp]:
    return list(pd.date_range(START, END, freq="MS"))


def _story_factor(month: pd.Timestamp, territory: str, category: str, channel: str) -> tuple[float, float]:
    """Return (volume multiplier, price multiplier) from the planted stories."""
    vol, price = 1.0, 1.0
    ym = month.strftime("%Y-%m")
    if territory == "T10" and channel == "Retail" and ym >= "2026-09":
        vol *= 0.62
    if category == "Immunity" and channel in ("Online Store", "Marketplace") and ym in ("2026-10", "2026-11"):
        price *= 0.85
        vol *= 1.25
    if category == "Starter Kits" and channel == "Marketplace" and ym >= "2026-08":
        steps = (month.year - 2026) * 12 + month.month - 8 + 1
        vol *= 1.0 + 0.35 * steps
    if territory == "T06" and channel == "Retail" and ym == "2026-11":
        vol *= 0.86
    return vol, price


def build_world(seed: int = SEED) -> World:
    rng = np.random.default_rng(seed)

    # --- products --------------------------------------------------------
    CATEGORY_CODES = {"Immunity": "IMM", "Sleep & Calm": "SLP", "Active Nutrition": "ACT", "Skin & Hair": "SKN", "Starter Kits": "KIT"}
    rows = []
    for cat, spec in CATEGORIES.items():
        code = CATEGORY_CODES[cat]
        for i, name in enumerate(PRODUCT_NAMES[cat], start=1):
            lo, hi = spec["price"]
            price = round(rng.uniform(lo, hi) * 2) / 2 - 0.01
            launch = date(2024, 1, 1) if i <= 6 else date(2025, 4 if i == 7 else 9, 1)
            rows.append({
                "sku": f"BV-{code}-{i:03d}",
                "product_name": name,
                "category": cat,
                "list_price": round(price, 2),
                "pop_weight": float(rng.gamma(2.0, 1.0)),
                "launch_date": launch,
            })
    products = pd.DataFrame(rows)

    # list price history: +4% on most products in March 2025, +3% on Active Nutrition in Feb 2026
    ph = []
    for p in products.itertuples():
        ph.append({"sku": p.sku, "valid_from": date(2024, 1, 1), "list_price": p.list_price})
        p2 = round(p.list_price * 1.04, 2)
        ph.append({"sku": p.sku, "valid_from": date(2025, 3, 1), "list_price": p2})
        if p.category == "Active Nutrition":
            ph.append({"sku": p.sku, "valid_from": date(2026, 2, 1), "list_price": round(p2 * 1.03, 2)})
    price_history = pd.DataFrame(ph)

    # standard cost history: supplier increases in Jul 2025 (+6%) and Jan 2026 (+3%)
    ch = []
    for p in products.itertuples():
        base = p.list_price * CATEGORIES[p.category]["cost_share"] * rng.uniform(0.92, 1.08)
        ch.append({"sku": p.sku, "valid_from": date(2024, 1, 1), "unit_cost": round(base, 2)})
        ch.append({"sku": p.sku, "valid_from": date(2025, 7, 1), "unit_cost": round(base * 1.06, 2)})
        ch.append({"sku": p.sku, "valid_from": date(2026, 1, 1), "unit_cost": round(base * 1.06 * 1.03, 2)})
    cost_history = pd.DataFrame(ch)

    # --- distributors, reps, accounts ----------------------------------------
    terr_ids = list(TERRITORIES)
    dist_rows = []
    pinned = {"Cascade Wholesale": "T10", "Lone Star Health Supply": "T06"}  # story anchors
    others = [n for n in DISTRIBUTOR_NAMES if n not in pinned]
    for i, name in enumerate(DISTRIBUTOR_NAMES):
        terr = pinned.get(name) or terr_ids[others.index(name) % len(terr_ids)]
        dist_rows.append({"distributor_id": f"D{i + 1:02d}", "distributor_name": name, "territory_id": terr})
    distributors = pd.DataFrame(dist_rows)

    first = ["Avery", "Jordan", "Riley", "Morgan", "Casey", "Taylor", "Quinn", "Reese", "Skyler", "Drew",
             "Rowan", "Emerson", "Hayden", "Parker", "Sage", "Blake", "Cameron", "Dakota", "Elliot", "Finley",
             "Harper", "Jamie", "Kendall", "Logan"]
    last = ["Nguyen", "Patel", "Garcia", "Kim", "Okafor", "Silva", "Brooks", "Lopez", "Reyes", "Chen",
            "Murphy", "Santos", "Ward", "Bennett", "Diaz", "Foster", "Hughes", "Price", "Ross", "Stone",
            "Tran", "Vega", "Wells", "Young"]
    rep_rows = []
    rid = 1
    for t in terr_ids:
        n = 2 if TERRITORIES[t]["weight"] >= 0.08 else 1
        if t == "T06":
            n = 3
        for _ in range(n):
            rep_rows.append({
                "rep_id": f"R{rid:03d}",
                "rep_name": f"{first[rid % len(first)]} {last[(rid * 7) % len(last)]}",
                "territory_id": t,
                "hire_date": date(2023, 1 + rid % 12, 1),
                "exit_date": date(2026, 10, 31) if (t == "T06" and len([r for r in rep_rows if r["territory_id"] == "T06"]) < 2) else None,
            })
            rid += 1
    reps = pd.DataFrame(rep_rows)

    acct_rows = []
    aid = 1
    for d in distributors.itertuples():
        n = int(20 + TERRITORIES[d.territory_id]["weight"] * 300)
        for _ in range(n):
            acct_rows.append({
                "account_id": f"A{aid:04d}",
                "account_name": f"{rng.choice(['Corner', 'Main Street', 'Village', 'Family', 'Park', 'Market', 'Wellness', 'Green'])} "
                                f"{rng.choice(['Pharmacy', 'Health Store', 'Grocer', 'Drug', 'Natural Foods', 'Apothecary'])} #{aid}",
                "distributor_id": d.distributor_id,
                "territory_id": d.territory_id,
                "state": rng.choice(TERRITORIES[d.territory_id]["states"]),
            })
            aid += 1
    accounts = pd.DataFrame(acct_rows)

    # --- promotions (each one has a real effect in the data) -----------------
    promotions = pd.DataFrame([
        {"promo_id": "P01", "promo_name": "New Year Reset", "category": "Active Nutrition", "channel": "Online Store", "start_date": date(2024, 1, 2), "end_date": date(2024, 1, 31), "discount_pct": 0.15, "territory_id": None},
        {"promo_id": "P02", "promo_name": "Spring Glow", "category": "Skin & Hair", "channel": "Retail", "start_date": date(2024, 4, 1), "end_date": date(2024, 4, 30), "discount_pct": 0.10, "territory_id": None},
        {"promo_id": "P03", "promo_name": "Sleep Week", "category": "Sleep & Calm", "channel": "Online Store", "start_date": date(2024, 9, 9), "end_date": date(2024, 9, 22), "discount_pct": 0.20, "territory_id": None},
        {"promo_id": "P04", "promo_name": "Holiday Kits", "category": "Starter Kits", "channel": "Marketplace", "start_date": date(2024, 11, 25), "end_date": date(2024, 12, 20), "discount_pct": 0.15, "territory_id": None},
        {"promo_id": "P05", "promo_name": "New Year Reset", "category": "Active Nutrition", "channel": "Online Store", "start_date": date(2025, 1, 2), "end_date": date(2025, 1, 31), "discount_pct": 0.15, "territory_id": None},
        {"promo_id": "P06", "promo_name": "Southeast Retail Blitz", "category": "Immunity", "channel": "Retail", "start_date": date(2025, 2, 1), "end_date": date(2025, 2, 28), "discount_pct": 0.08, "territory_id": "T04"},
        {"promo_id": "P07", "promo_name": "Summer Active", "category": "Active Nutrition", "channel": "Retail", "start_date": date(2025, 6, 1), "end_date": date(2025, 6, 30), "discount_pct": 0.12, "territory_id": None},
        {"promo_id": "P08", "promo_name": "Back to School Immunity", "category": "Immunity", "channel": "Online Store", "start_date": date(2025, 8, 15), "end_date": date(2025, 9, 7), "discount_pct": 0.15, "territory_id": None},
        {"promo_id": "P09", "promo_name": "Holiday Kits", "category": "Starter Kits", "channel": "Marketplace", "start_date": date(2025, 11, 24), "end_date": date(2025, 12, 19), "discount_pct": 0.15, "territory_id": None},
        {"promo_id": "P10", "promo_name": "Sleep Week", "category": "Sleep & Calm", "channel": "Online Store", "start_date": date(2026, 3, 9), "end_date": date(2026, 3, 22), "discount_pct": 0.20, "territory_id": None},
        {"promo_id": "P11", "promo_name": "Midwest Retail Blitz", "category": "Skin & Hair", "channel": "Retail", "start_date": date(2026, 5, 1), "end_date": date(2026, 5, 31), "discount_pct": 0.10, "territory_id": "T07"},
        {"promo_id": "P12", "promo_name": "Fall Immunity Push", "category": "Immunity", "channel": "Online Store", "start_date": date(2026, 10, 1), "end_date": date(2026, 11, 30), "discount_pct": 0.15, "territory_id": None},
        {"promo_id": "P13", "promo_name": "Fall Immunity Push", "category": "Immunity", "channel": "Marketplace", "start_date": date(2026, 10, 1), "end_date": date(2026, 11, 30), "discount_pct": 0.15, "territory_id": None},
    ])

    # --- monthly demand cube -------------------------------------------------
    months = _months()
    recs = []
    for mi, m in enumerate(months):
        trend = 1.0 + 0.008 * mi  # ~10% a year underlying growth
        for p in products.itertuples():
            if m.date() < p.launch_date:
                continue
            spec = CATEGORIES[p.category]
            season = 1.0 + spec["amp"] * math.cos(2 * math.pi * (m.month - spec["peak"]) / 12)
            ramp = min(1.0, 0.3 + 0.1 * ((m.year - p.launch_date.year) * 12 + m.month - p.launch_date.month))
            list_price = price_history[(price_history.sku == p.sku) & (price_history.valid_from <= m.date())].iloc[-1].list_price
            for t, tspec in TERRITORIES.items():
                for ch, share in CHANNEL_SHARE.items():
                    base = MONTHLY_UNITS_BASE * p.pop_weight / products.pop_weight.sum() * tspec["weight"] * share
                    story_vol, price_f = _story_factor(m, t, p.category, ch)
                    vol_f = 1.0
                    promo_disc = 0.0
                    for pr in promotions.itertuples():
                        if pr.category == p.category and pr.channel == ch and (pr.territory_id in (None, t) or pd.isna(pr.territory_id)):
                            ms, me = pd.Timestamp(pr.start_date), pd.Timestamp(pr.end_date)
                            overlap = max(0, (min(me, m + pd.offsets.MonthEnd(0)) - max(ms, m)).days + 1)
                            if overlap and pr.promo_id not in ("P12", "P13"):
                                frac = overlap / m.days_in_month
                                promo_disc = max(promo_disc, pr.discount_pct * frac)
                                vol_f *= 1 + 1.8 * pr.discount_pct * frac
                    planned_units = base * season * trend * ramp * vol_f  # what the forecast expected
                    planned_price = list_price * CHANNEL_PRICE_FACTOR[ch] * (1 - promo_disc)
                    units = planned_units * story_vol * rng.lognormal(0, 0.07)
                    net_price = planned_price * price_f
                    recs.append((m, p.sku, p.category, t, ch, max(0, units), float(list_price), float(net_price),
                                 planned_units, float(planned_price)))
    demand = pd.DataFrame(recs, columns=["month", "sku", "category", "territory_id", "channel", "units", "list_price", "net_price",
                                         "planned_units", "planned_price"])
    return World(products, cost_history, price_history, distributors, reps, accounts, promotions, demand)


# ---------------------------------------------------------------------------
# Writers: turn the world into source-system extracts
# ---------------------------------------------------------------------------
def _write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, quoting=csv.QUOTE_MINIMAL)


CA_ZIP3 = {"CA-N": (940, 961), "CA-S": (900, 935)}


def _state_for(territory: str, rng: np.random.Generator) -> str:
    st = rng.choice(TERRITORIES[territory]["states"])
    return "CA" if st.startswith("CA-") else st


def _ship_to(territory: str, rng: np.random.Generator) -> tuple[str, str]:
    """State code plus a 3-digit ZIP prefix. California is split into two territories by ZIP."""
    st = str(rng.choice(TERRITORIES[territory]["states"]))
    if st in CA_ZIP3:
        lo, hi = CA_ZIP3[st]
        return "CA", f"{int(rng.integers(lo, hi + 1)):03d}"
    return st, f"{int(rng.integers(100, 1000)):03d}"


def territory_zip_map() -> pd.DataFrame:
    rows = []
    for t, v in TERRITORIES.items():
        for st in v["states"]:
            lo, hi = CA_ZIP3.get(st, (0, 999))
            rows.append({"state": st[:2], "zip3_from": f"{lo:03d}", "zip3_to": f"{hi:03d}", "territory_id": t})
    return pd.DataFrame(rows)


def write_store_orders(w: World, out: Path, rng: np.random.Generator) -> int:
    """Online Store orders, one JSON object per order version."""
    d = w.demand[w.demand.channel == "Online Store"]
    price_lookup = d.set_index(["month", "sku", "territory_id"])["net_price"]
    list_lookup = d.set_index(["month", "sku", "territory_id"])["list_price"]
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    oid = 100000
    cust_pool = {t: [f"C{t[1:]}{i:05d}" for i in range(4000)] for t in TERRITORIES}
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for (m, t), g in d.groupby(["month", "territory_id"]):
            units = g.units.to_numpy()
            total = units.sum()
            if total <= 0:
                continue
            probs = units / total
            avg_units_per_order = (5 / 3) * (13 / 6)  # mean lines per order x mean quantity per line
            n_orders = rng.poisson(total / avg_units_per_order)
            days = rng.integers(0, m.days_in_month, n_orders)
            skus = g.sku.to_numpy()
            for k in range(n_orders):
                oid += 1
                created = datetime(m.year, m.month, 1) + timedelta(days=int(days[k]), seconds=int(rng.integers(0, 86400)))
                n_lines = int(rng.choice([1, 1, 1, 2, 2, 3]))
                chosen = rng.choice(len(skus), size=n_lines, replace=False, p=probs)
                lines = []
                for c in chosen:
                    sku = skus[c]
                    qty = int(rng.choice([1, 1, 2, 2, 3, 4]))
                    lp = float(list_lookup[(m, sku, t)])
                    np_ = float(price_lookup[(m, sku, t)])
                    lines.append({"sku": sku, "quantity": qty, "unit_list_price": round(lp, 2), "unit_discount": round(lp - np_, 2)})
                state, zip3 = _ship_to(t, rng)
                r = rng.random()
                if r < 0.004:
                    state = None
                elif r < 0.02:
                    state = state.lower()
                order = {
                    "order_id": f"SO-{oid}",
                    "customer": {"customer_id": str(rng.choice(cust_pool[t])), "ship_state": state, "ship_zip3": zip3},
                    "created_at": created.isoformat() + "Z",
                    "updated_at": created.isoformat() + "Z",
                    "status": "completed",
                    "currency": "USD",
                    "shipping_fee": 0.0 if sum(li["quantity"] * li["unit_list_price"] for li in lines) > 50 else 5.95,
                    "lines": lines,
                }
                f.write(json.dumps(order) + "\n")
                n += 1
                if rng.random() < 0.02:  # late change: return or cancellation
                    later = created + timedelta(days=int(rng.integers(3, 21)), seconds=int(rng.integers(0, 86400)))
                    order = dict(order, status=str(rng.choice(["returned", "cancelled"], p=[0.7, 0.3])), updated_at=later.isoformat() + "Z")
                    f.write(json.dumps(order) + "\n")
                    n += 1
    return n


def write_distributor_files(w: World, out_dir: Path, rng: np.random.Generator) -> int:
    d = w.demand[w.demand.channel == "Retail"].merge(w.distributors, on="territory_id")
    # split territory volume across its distributors
    counts = w.distributors.groupby("territory_id").size()
    files = 0
    for (m, dist_id), g in d.groupby(["month", "distributor_id"]):
        n_d = counts[g.territory_id.iloc[0]]
        weeks = pd.date_range(m, m + pd.offsets.MonthEnd(0), freq="W-MON")
        rows = []
        for r in g.itertuples():
            per_week = r.units / n_d / max(1, len(weeks))
            for wk in weeks:
                q = int(rng.poisson(per_week))
                if q == 0:
                    continue
                rows.append({"ship_date": wk.date().isoformat(), "distributor_id": dist_id, "sku": r.sku,
                             "quantity": q, "unit_price": round(r.net_price, 2), "doc_type": "INVOICE",
                             "doc_no": f"{dist_id}-{wk:%y%m%d}-{len(rows) + 1:04d}"})
            if rng.random() < 0.03:  # credit memo for damaged goods
                rows.append({"ship_date": weeks[-1].date().isoformat() if len(weeks) else m.date().isoformat(),
                             "distributor_id": dist_id, "sku": r.sku, "quantity": -int(rng.integers(2, 12)),
                             "unit_price": round(r.net_price, 2), "doc_type": "CREDIT", "doc_no": f"{dist_id}-CM-{rng.integers(10000, 99999)}"})
        df = pd.DataFrame(rows)
        if df.empty:
            continue
        if dist_id == "D01" and m >= pd.Timestamp("2026-06-01"):
            df = df.rename(columns={"ship_date": "ship_dt"})  # schema drift
        path = out_dir / f"shipments_{dist_id}_{m:%Y-%m}.csv"
        _write_csv(path, df)
        files += 1
        if dist_id == "D05" and m == pd.Timestamp("2026-08-01"):  # identical file re-sent
            _write_csv(out_dir / f"shipments_{dist_id}_{m:%Y-%m}_resend.csv", df)
            files += 1
    return files


def write_marketplace_files(w: World, out_dir: Path, rng: np.random.Generator) -> int:
    d = w.demand[w.demand.channel == "Marketplace"]
    files = 0
    for m, g in d.groupby("month"):
        rows = []
        for r in g.itertuples():
            q = int(rng.poisson(r.units))
            if q == 0:
                continue
            sku = r.sku + ("  " if rng.random() < 0.01 else "")
            unit = round(r.net_price, 2)
            gross = round(q * unit, 2)
            st, zip3 = _ship_to(r.territory_id, rng)
            rows.append({"settlement_month": f"{m:%Y-%m}", "seller_sku": sku, "ship_state": st, "ship_zip3": zip3,
                         "units_sold": q, "item_price": f"${unit:.2f}", "gross_sales": f"${gross:,.2f}",
                         "marketplace_fee": f"${gross * 0.15:,.2f}"})
        _write_csv(out_dir / f"settlement_{m:%Y-%m}.csv", pd.DataFrame(rows))
        files += 1
    return files


def write_erp(w: World, out_dir: Path, rng: np.random.Generator) -> None:
    prod = w.products[["sku", "product_name", "category", "launch_date"]].copy()
    current = w.price_history.sort_values("valid_from").groupby("sku").tail(1)[["sku", "list_price"]]
    prod = prod.merge(current, on="sku")
    _write_csv(out_dir / "products.csv", prod)
    _write_csv(out_dir / "product_price_history.csv", w.price_history)
    _write_csv(out_dir / "product_cost_history.csv", w.cost_history)
    terr = pd.DataFrame([{"territory_id": k, "territory_name": v["name"], "region": v["region"],
                          "states": "|".join(s[:2] for s in v["states"])} for k, v in TERRITORIES.items()])
    _write_csv(out_dir / "territories.csv", terr)
    _write_csv(out_dir / "territory_zip_map.csv", territory_zip_map())
    _write_csv(out_dir / "distributors.csv", w.distributors)
    _write_csv(out_dir / "retail_accounts.csv", w.accounts)

    # monthly revenue proxy for cost drivers
    rev = w.demand.assign(rev=w.demand.units * w.demand.net_price).groupby("month").rev.sum()

    # opex
    opex = []
    mkt = []
    for m, r in rev.items():
        mi = (m.year - 2024) * 12 + m.month - 1
        active = w.reps[(pd.to_datetime(w.reps.hire_date) <= m) & (w.reps.exit_date.isna() | (pd.to_datetime(w.reps.exit_date) >= m))]
        field = len(active) * 6200 + r * 0.012
        freight = r * 0.064 * (1.4 if m >= pd.Timestamp("2026-10-01") else 1.0)
        ga = 118000 * (1 + 0.004 * mi)
        mk_total = r * 0.085 * (1.15 if m.month in (1, 11) else 1.0)
        split = rng.dirichlet([4, 3, 2.5, 1.5, 1])
        for ch, s in zip(MARKETING_CHANNELS, split):
            mkt.append({"month": f"{m:%Y-%m}", "marketing_channel": ch, "spend_usd": round(mk_total * s, 2)})
        for dept, amt in zip(DEPARTMENTS, [field, mk_total, freight, ga]):
            opex.append({"month": f"{m:%Y-%m}", "department": dept, "amount_usd": round(amt * rng.lognormal(0, 0.02), 2)})
    _write_csv(out_dir / "opex_monthly.csv", pd.DataFrame(opex))
    _write_csv(out_dir.parent / "crm" / "marketing_spend.csv", pd.DataFrame(mkt))

    # plan: set at the start of each year from the demand forecast (promotions included,
    # the 2026 stories not foreseen), with a 3% stretch target on volume.
    d = w.demand[w.demand.month.dt.year >= 2025]
    g = (d.assign(plan_units=d.planned_units * 1.03, plan_net_revenue=d.planned_units * 1.03 * d.planned_price)
         .groupby(["month", "territory_id", "category", "channel"])[["plan_units", "plan_net_revenue"]].sum().reset_index())
    plan = [{"month": f"{r.month:%Y-%m}", "territory_id": r.territory_id, "category": r.category, "channel": r.channel,
             "plan_units": round(r.plan_units), "plan_net_revenue": round(r.plan_net_revenue, 2)} for r in g.itertuples()]
    _write_csv(out_dir / "sales_plan_monthly.csv", pd.DataFrame(plan))
    # opex plan: built from the same forecast as the sales plan, with the usual cost ratios.
    # Rep exits and the freight surcharge were not known when the plan was set.
    plan_rev = (d.planned_units * 1.03 * d.planned_price).groupby(d.month).sum()
    oplan = []
    for m, r in plan_rev.items():
        mi = (m.year - 2024) * 12 + m.month - 1
        year_start = pd.Timestamp(year=m.year, month=1, day=1)
        planned_reps = w.reps[(pd.to_datetime(w.reps.hire_date) <= m)
                              & (w.reps.exit_date.isna() | (pd.to_datetime(w.reps.exit_date) >= year_start))]
        amounts = {
            DEPARTMENTS[0]: len(planned_reps) * 6200 + r * 0.012,
            DEPARTMENTS[1]: r * 0.085 * (1.15 if m.month in (1, 11) else 1.0),
            DEPARTMENTS[2]: r * 0.064,
            DEPARTMENTS[3]: 118000 * (1 + 0.004 * mi),
        }
        for dept, amt in amounts.items():
            oplan.append({"month": f"{m:%Y-%m}", "department": dept, "plan_amount_usd": round(amt, 2)})
    _write_csv(out_dir / "opex_plan_monthly.csv", pd.DataFrame(oplan))


def write_crm(w: World, out_dir: Path, rng: np.random.Generator) -> None:
    _write_csv(out_dir / "promotions.csv", w.promotions)
    _write_csv(out_dir / "field_reps.csv", w.reps)
    accounts_by_terr = {t: g.account_id.to_numpy() for t, g in w.accounts.groupby("territory_id")}
    for m in _months():
        rows = []
        days = pd.bdate_range(m, m + pd.offsets.MonthEnd(0))
        for rep in w.reps.itertuples():
            if pd.Timestamp(rep.hire_date) > m or (rep.exit_date is not None and not pd.isna(rep.exit_date) and pd.Timestamp(rep.exit_date) < m):
                continue
            for day in days:
                for _ in range(int(rng.poisson(6))):
                    rows.append({"call_date": day.date().isoformat(), "rep_id": rep.rep_id,
                                 "account_id": rng.choice(accounts_by_terr[rep.territory_id]),
                                 "call_type": rng.choice(["In-person", "In-person", "In-person", "Virtual"]),
                                 "outcome": rng.choice(["Order taken", "Follow-up", "No decision", "Merch check"], p=[0.35, 0.3, 0.2, 0.15])})
        _write_csv(out_dir / f"field_calls_{m:%Y-%m}.csv", pd.DataFrame(rows))


def write_wms(w: World, out_dir: Path, rng: np.random.Generator) -> None:
    units = w.demand.groupby(["month", "sku"]).units.sum().unstack(fill_value=0)
    for i, m in enumerate(units.index):
        nxt = units.iloc[min(i + 1, len(units) - 1)]
        rows = []
        for sku, u in nxt.items():
            for wh, share in (("Reno DC", 0.45), ("Columbus DC", 0.55)):
                cover = rng.uniform(0.9, 2.2)
                rows.append({"snapshot_date": (m + pd.offsets.MonthEnd(0)).date().isoformat(), "warehouse": wh, "sku": sku,
                             "on_hand_units": int(u * share * cover)})
        _write_csv(out_dir / f"inventory_{m:%Y-%m}.csv", pd.DataFrame(rows))


def generate(out_root: Path, seed: int = SEED) -> dict:
    out_root = Path(out_root)
    rng = np.random.default_rng(seed + 1)
    w = build_world(seed)
    stats = {
        "store_order_versions": write_store_orders(w, out_root / "store_api" / "orders.jsonl.gz", rng),
        "distributor_files": write_distributor_files(w, out_root / "drops" / "distributors", rng),
        "marketplace_files": write_marketplace_files(w, out_root / "drops" / "marketplace", rng),
    }
    write_erp(w, out_root / "drops" / "erp", rng)
    write_crm(w, out_root / "drops" / "crm", rng)
    write_wms(w, out_root / "drops" / "wms", rng)
    (out_root / "ground_truth.json").write_text(json.dumps({"stories": STORIES, "data_problems": DATA_PROBLEMS}, indent=2))
    return stats
