"""
02_clean/01_load.py
Streaming cryptographic verification (MD5 & SHA-256) and schema audit
of the immutable raw City of Palo Alto EV Charging Station Usage dataset.
Writes: 04_output/provenance.json
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "01_raw" / "paloalto_ev_sessions.csv"
OUT_DIR = ROOT / "04_output"
PROV_PATH = OUT_DIR / "provenance.json"

EXPECTED_ROWS = 259415
EXPECTED_COLS = 33


def compute_hashes(path: Path, chunk_size: int = 1024 * 1024) -> dict:
    md5 = hashlib.md5()
    sha256 = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            md5.update(chunk)
            sha256.update(chunk)
            size += len(chunk)
    return {
        "file_bytes": size,
        "md5": md5.hexdigest(),
        "sha256": sha256.hexdigest(),
    }


def main():
    if not RAW_PATH.exists():
        raise FileNotFoundError(f"Raw dataset missing: {RAW_PATH}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    hashes = compute_hashes(RAW_PATH)

    df = pd.read_csv(RAW_PATH, low_memory=False)
    n_rows, n_cols = df.shape
    if n_rows != EXPECTED_ROWS or n_cols != EXPECTED_COLS:
        raise ValueError(
            f"Unexpected raw dimensions: got ({n_rows}, {n_cols}), "
            f"expected ({EXPECTED_ROWS}, {EXPECTED_COLS})"
        )

    start_dt = pd.to_datetime(df["Start Date"], format="mixed", errors="coerce")
    provenance = {
        "dataset_name": "City of Palo Alto Electric Vehicle Charging Station Usage (2011-2020)",
        "source_file": str(RAW_PATH.relative_to(ROOT)).replace("\\", "/"),
        "verified_utc": datetime.now(timezone.utc).isoformat(),
        "row_count": int(n_rows),
        "col_count": int(n_cols),
        "columns": list(df.columns),
        "min_start_date": str(start_dt.min()),
        "max_start_date": str(start_dt.max()),
        "port_types": df["Port Type"].value_counts(dropna=False).to_dict(),
        "fee_nonzero_rows": int((pd.to_numeric(df["Fee"], errors="coerce") > 0).sum()),
        **hashes,
    }

    with PROV_PATH.open("w", encoding="utf-8") as f:
        json.dump(provenance, f, indent=2)

    print(
        f"[01_load] Verified {RAW_PATH.name}: {n_rows:,} rows x {n_cols} cols | "
        f"bytes={hashes['file_bytes']:,} | MD5={hashes['md5'][:12]}..."
    )


if __name__ == "__main__":
    main()
