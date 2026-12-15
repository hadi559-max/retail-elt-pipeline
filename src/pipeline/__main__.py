"""Command line entry point: python -m pipeline <step>.

Steps: generate, extract, land, load, all. Airflow calls the same functions.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from pipeline.extract.landing import land_drops
from pipeline.extract.store_api import extract_orders
from pipeline.load.postgres import load_new_files
from pipeline.storage import store_from_env


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="pipeline")
    p.add_argument("step", choices=["generate", "extract", "land", "load", "all"])
    p.add_argument("--data-dir", default="data/generated", help="where generated sources live")
    p.add_argument("--as-of", help="simulated run time, e.g. 2026-11-30T23:59:59Z")
    p.add_argument("--up-to-month", help="land monthly drop files up to YYYY-MM")
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if a.step == "generate":
        from pipeline.generator.world import generate

        print(json.dumps(generate(Path(a.data_dir), seed=a.seed), indent=1)[:2000])
        return
    store = store_from_env()
    if a.step in ("extract", "all"):
        print(extract_orders(store, as_of=a.as_of))
    if a.step in ("land", "all"):
        r = land_drops(store, Path(a.data_dir) / "drops", up_to_month=a.up_to_month)
        print({"landed": len(r["landed"]), "skipped": r["skipped"]})
    if a.step in ("load", "all"):
        res = load_new_files(store)
        print({"files": len(res), "rows": sum(r.rows for r in res)})


if __name__ == "__main__":
    main()
