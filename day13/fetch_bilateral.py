"""Fetch bilateral partner breakdowns for the top 15 importers of each HS waste code."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import time
import requests

RAW_DIR = Path(__file__).resolve().parent / "data" / "raw"
HS_CODES = ["3825", "8549", "2620", "3915"]
TOP_N_IMPORTERS = 15
BATCH_SIZE = 3
SLEEP_SECONDS = 3.0


def fetch_json_cached(url: str, dest: Path) -> dict:
    if dest.exists():
        return json.loads(dest.read_text(encoding="utf-8"))
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return resp.json()


def get_top_reporters(world_csv: Path, top_n: int = TOP_N_IMPORTERS) -> list[str]:
    text = world_csv.read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    rows.sort(key=lambda r: float(r.get("netWgt") or r.get("primaryValue") or 0), reverse=True)
    seen: list[str] = []
    for r in rows:
        code = (r.get("reporterCode") or "").strip()
        if code and code not in seen:
            seen.append(code)
        if len(seen) >= top_n:
            break
    return seen


def fetch_batch(cmd_code: str, reporters: list[str]) -> list[dict]:
    url = (
        f"https://comtradeapi.un.org/public/v1/preview/C/A/HS"
        f"?period=2023&cmdCode={cmd_code}&flowCode=M"
        f"&reporterCode={','.join(reporters)}"
        f"&partner2Code=0&motCode=0&customsCode=C00&format=CSV"
    )
    for attempt in range(4):
        resp = requests.get(url, timeout=30)
        if resp.status_code == 429:
            wait = SLEEP_SECONDS * (attempt + 2)
            print(f"  429 rate-limited on {cmd_code} ({reporters}), sleeping {wait:.1f}s...")
            time.sleep(wait)
            continue
        resp.raise_for_status()
        text = resp.text.lstrip("\ufeff")
        if not text.strip():
            return []
        return list(csv.DictReader(io.StringIO(text)))
    raise RuntimeError(f"Failed to fetch {cmd_code} for {reporters} after retries.")


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fetch_json_cached(
        "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json",
        RAW_DIR / "comtrade_reporters.json",
    )
    fetch_json_cached(
        "https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json",
        RAW_DIR / "comtrade_partners.json",
    )

    for code in HS_CODES:
        out_csv = RAW_DIR / f"comtrade_{code}_bilateral.csv"
        if out_csv.exists():
            print(f"SKIP {out_csv.name} (already cached)")
            continue
        world_csv = RAW_DIR / f"comtrade_{code}_world.csv"
        top_reporters = get_top_reporters(world_csv)
        print(f"HS {code}: fetching bilateral flows for top {len(top_reporters)} importers...")

        all_rows: list[dict] = []
        fieldnames: list[str] | None = None
        for i in range(0, len(top_reporters), BATCH_SIZE):
            batch = top_reporters[i : i + BATCH_SIZE]
            rows = fetch_batch(code, batch)
            if rows and fieldnames is None:
                fieldnames = list(rows[0].keys())
            for r in rows:
                p_code = (r.get("partnerCode") or "").strip()
                r_code = (r.get("reporterCode") or "").strip()
                if p_code and p_code != "0" and p_code != r_code:
                    all_rows.append(r)
            print(f"  batch {batch} -> {len(rows)} raw rows")
            time.sleep(SLEEP_SECONDS)

        if not fieldnames:
            raise RuntimeError(f"No rows returned for HS {code}")

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)
        payload = buf.getvalue().encode("utf-8")
        out_csv.write_bytes(payload)

        prov = {
            "source": "UN Comtrade Public Preview API (period=2023, flowCode=M)",
            "cmd_code": code,
            "top_reporters": top_reporters,
            "row_count": len(all_rows),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        (RAW_DIR / f"comtrade_{code}_bilateral.csv.provenance.json").write_text(
            json.dumps(prov, indent=2), encoding="utf-8"
        )
        print(f"  SAVED {out_csv.name} ({len(all_rows)} bilateral rows)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
