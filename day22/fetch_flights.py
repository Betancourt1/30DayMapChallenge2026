"""Fetch and cache real round-trip flight fare snapshots from Kayak Explore for 5 global hubs."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import requests

DAY_DIR = Path(__file__).resolve().parent
RAW_DIR = DAY_DIR / "data" / "raw"
PROCESSED_DIR = DAY_DIR / "data" / "processed"

EXPLORE_URL = "https://www.kayak.com/s/horizon/exploreapi/destinations"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

# Five contrasting global hubs with approximate coordinates (lat, lon)
HUBS = [
    {
        "code": "MEX",
        "city": "Ciudad de México",
        "country": "México",
        "region": "América Latina / Norte",
        "lat": 19.4363,
        "lon": -99.0721,
    },
    {
        "code": "LON",
        "city": "Londres",
        "country": "Reino Unido",
        "region": "Europa",
        "lat": 51.5072,
        "lon": -0.1276,
    },
    {
        "code": "NBO",
        "city": "Nairobi",
        "country": "Kenia",
        "region": "África Subsahariana",
        "lat": -1.3192,
        "lon": 36.9278,
    },
    {
        "code": "DEL",
        "city": "Nueva Delhi",
        "country": "India",
        "region": "Sur de Asia",
        "lat": 28.5562,
        "lon": 77.1000,
    },
    {
        "code": "EZE",
        "city": "Buenos Aires",
        "country": "Argentina",
        "region": "Cono Sur",
        "lat": -34.8222,
        "lon": -58.5358,
    },
]


def fetch_hub(code: str, refresh: bool = False) -> tuple[Path, dict]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = RAW_DIR / f"kayak_explore_{code}.json"
    prov_path = RAW_DIR / f"kayak_explore_{code}.json.provenance.json"

    if raw_path.exists() and prov_path.exists() and not refresh:
        data = json.loads(raw_path.read_text(encoding="utf-8"))
        return raw_path, data

    params = {
        "airport": code,
        "topRightCornerLat": 85,
        "topRightCornerLon": 180,
        "bottomLeftCornerLat": -85,
        "bottomLeftCornerLon": -180,
        "zoomLevel": 2,
        "currency": "USD",
    }
    resp = requests.get(EXPLORE_URL, params=params, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    raw_bytes = resp.content
    data = resp.json()

    raw_path.write_bytes(raw_bytes)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    prov = {
        "source": "Kayak Explore public destinations endpoint",
        "url": resp.url,
        "origin_code": code,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "bytes": len(raw_bytes),
        "sha256": sha256,
        "destination_count": len(data.get("destinations", [])),
    }
    prov_path.write_text(json.dumps(prov, indent=2), encoding="utf-8")
    return raw_path, data


def extract_clean_records(hub: dict, raw_data: dict) -> list[dict]:
    records: list[dict] = []
    seen_airports: set[str] = set()
    for item in raw_data.get("destinations", []):
        fi = item.get("flightInfo") or {}
        price = fi.get("priceUSD")
        if price is None:
            price = fi.get("price")
        if price is None or not isinstance(price, (int, float)) or price <= 0:
            continue
        if fi.get("priceless") or fi.get("predicted"):
            continue

        airport = item.get("airport") or {}
        lat = airport.get("latitude")
        lon = airport.get("longitude")
        if lat is None or lon is None:
            continue

        city_obj = item.get("city") or {}
        country_obj = item.get("country") or {}
        airport_code = airport.get("shortName") or city_obj.get("name") or f"{lat:.2f},{lon:.2f}"
        if airport_code in seen_airports:
            continue
        seen_airports.add(airport_code)

        records.append(
            {
                "airport_code": airport_code,
                "city": city_obj.get("name") or "",
                "country": country_obj.get("name") or "",
                "lat": float(lat),
                "lon": float(lon),
                "price_usd": float(price),
                "days": item.get("days"),
                "departd": item.get("departd"),
                "returnd": item.get("returnd"),
                "airline": item.get("airline"),
                "stops": item.get("flightMaxStops"),
                "duration_min": item.get("flightMaxDuration"),
            }
        )
    return records


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Kayak Explore (round-trip economy fares in USD, cached snapshot)",
        "hubs": [],
    }

    for i, hub in enumerate(HUBS):
        _, raw_data = fetch_hub(hub["code"])
        records = extract_clean_records(hub, raw_data)
        prices = sorted(r["price_usd"] for r in records)
        n = len(prices)
        median = prices[n // 2] if n else None
        p10 = prices[int(n * 0.10)] if n else None
        p90 = prices[int(n * 0.90)] if n else None

        hub_entry = {
            **hub,
            "destination_count": n,
            "min_usd": prices[0] if n else None,
            "p10_usd": p10,
            "median_usd": median,
            "p90_usd": p90,
            "max_usd": prices[-1] if n else None,
            "destinations": records,
        }
        bundle["hubs"].append(hub_entry)
        print(
            f"{hub['code']} ({hub['city']}): {n} valid destinations | "
            f"min=${prices[0]:.0f}, p10=${p10:.0f}, median=${median:.0f}, "
            f"p90=${p90:.0f}, max=${prices[-1]:.0f}"
        )
        if i < len(HUBS) - 1:
            time.sleep(0.5)

    out_path = PROCESSED_DIR / "flight_fares.json"
    out_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved processed dataset to {out_path}")


if __name__ == "__main__":
    main()
