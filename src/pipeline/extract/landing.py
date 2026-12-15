"""Pick up partner file drops (distributors, marketplace, ERP, CRM, WMS).

In production these arrive on SFTP or an S3 drop bucket. Here they sit in a
folder. Each new file is copied once into `landing/<source>/<file name>`;
files already landed are skipped, so the step is safe to rerun.
"""

from __future__ import annotations

import logging
from pathlib import Path

from pipeline.storage import ObjectStore

log = logging.getLogger(__name__)
SOURCES = ("distributors", "marketplace", "erp", "crm", "wms")


def land_drops(store: ObjectStore, drop_root: str | Path, up_to_month: str | None = None) -> dict:
    """Copy new drop files into the landing zone.

    `up_to_month` (YYYY-MM) lets a backfill or a demo replay history month by
    month: monthly files dated later than it are left for a later run.
    """
    drop_root = Path(drop_root)
    landed, skipped = [], 0
    for source in SOURCES:
        for path in sorted((drop_root / source).glob("*.csv")):
            month = _file_month(path.name)
            if up_to_month and month and month > up_to_month:
                continue
            key = f"landing/{source}/{path.name}"
            if store.exists(key):
                skipped += 1
                continue
            store.put_bytes(key, path.read_bytes())
            landed.append(key)
    log.info("landed %d new files, %d already present", len(landed), skipped)
    return {"landed": landed, "skipped": skipped}


def _file_month(name: str) -> str | None:
    import re

    m = re.search(r"(\d{4}-\d{2})", name)
    return m.group(1) if m else None
