"""Scrape CDMX rental listings (departamentos, casas, cuartos) from Mercado Libre map view.

Extracts coordinates (lat/lon), full description text, price, attributes, and
alcaldía from the embedded __NORDIC_RENDERING_CTX__ JSON on public listing pages.
Saves raw JSON + CSV into day20/data/raw/.
"""

from __future__ import annotations

import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-MX,es;q=0.9",
}

ALCALDIAS = [
    "alvaro-obregon",
    "azcapotzalco",
    "benito-juarez",
    "coyoacan",
    "cuajimalpa-de-morelos",
    "cuauhtemoc",
    "gustavo-a-madero",
    "iztacalco",
    "iztapalapa",
    "la-magdalena-contreras",
    "miguel-hidalgo",
    "milpa-alta",
    "tlahuac",
    "tlalpan",
    "venustiano-carranza",
    "xochimilco",
]

CTX_RE = re.compile(r'id="__NORDIC_RENDERING_CTX__"[^>]*>(.*?)</script>', re.S)


def parse_nordic_state(html: str) -> dict | None:
    m = CTX_RE.search(html)
    if not m:
        return None
    ctx = m.group(1)
    start = ctx.find("{")
    if start == -1:
        return None
    obj, _ = json.JSONDecoder().raw_decode(ctx, start)
    return obj.get("appProps", {}).get("pageProps", {}).get("initialState", {})


def extract_page_items(ps: dict, property_type: str, alcaldia_slug: str | None) -> tuple[list[dict], int]:
    results = ps.get("results") or []
    schema_list = (
        ps.get("seo", {}).get("schema", {}).get("product_list") or []
    )
    schema_by_id = {item.get("id"): item for item in schema_list if item.get("id")}

    pag = ps.get("map_configuration", {}).get("pagination", {})
    page_count = int(pag.get("page_count") or 1)

    items: list[dict] = []
    for entry in results:
        poly = entry.get("polycard")
        if not poly:
            continue
        meta = poly.get("metadata") or {}
        item_id = meta.get("id")
        if not item_id:
            continue

        lat_raw = meta.get("latitude")
        lon_raw = meta.get("longitude")
        try:
            lat = float(lat_raw) if lat_raw not in (None, "") else None
            lon = float(lon_raw) if lon_raw not in (None, "") else None
        except (TypeError, ValueError):
            lat, lon = None, None

        title = ""
        price = None
        currency = None
        location_text = ""
        attributes_texts: list[str] = []

        for comp in poly.get("components") or []:
            ctype = comp.get("type")
            if ctype == "title":
                title = (comp.get("title") or {}).get("text", "")
            elif ctype == "price":
                cp = (comp.get("price") or {}).get("current_price") or {}
                price = cp.get("value")
                currency = cp.get("currency")
            elif ctype == "location":
                location_text = (comp.get("location") or {}).get("text", "")
            elif ctype == "attributes_list":
                attributes_texts = (comp.get("attributes_list") or {}).get("texts") or []

        sc = schema_by_id.get(item_id, {})
        description = sc.get("description") or ""
        if not title:
            title = sc.get("name") or ""
        if price is None:
            offered = sc.get("item_offered") or {}
            price = offered.get("price")
            currency = offered.get("price_currency")

        addr = sc.get("address") or {}
        alcaldia = addr.get("address_locality") or ""
        url = (sc.get("item_offered") or {}).get("url") or meta.get("url") or ""
        if url and not url.startswith("http"):
            url = "https://" + url.lstrip("/")

        floor_size = (sc.get("floor_size") or {}).get("value")
        rooms = sc.get("number_of_rooms")
        date_posted = sc.get("date_posted") or ""

        items.append(
            {
                "id": item_id,
                "property_type": property_type,
                "alcaldia": alcaldia,
                "alcaldia_slug": alcaldia_slug or "",
                "location_text": location_text,
                "lat": lat,
                "lon": lon,
                "price": price,
                "currency": currency or "",
                "rooms": rooms,
                "floor_size_m2": floor_size,
                "attributes": " | ".join(attributes_texts),
                "title": title,
                "description": description,
                "date_posted": date_posted,
                "url": url,
            }
        )

    return items, page_count


def scrape_query(
    session: requests.Session,
    base_url: str,
    property_type: str,
    alcaldia_slug: str | None,
    delay: float = 0.55,
) -> list[dict]:
    collected: list[dict] = []
    page = 1
    max_pages = 20

    while page <= max_pages:
        if page == 1:
            url = f"{base_url}_DisplayType_M"
        else:
            offset = (page - 1) * 100 + 1
            url = f"{base_url}_Desde_{offset}_DisplayType_M_NoIndex_True"

        try:
            resp = session.get(url, timeout=20)
        except requests.RequestException as exc:
            print(f"  [WARN] request error on {url}: {exc}")
            break

        if resp.status_code != 200:
            print(f"  [WARN] status {resp.status_code} on {url}")
            break

        ps = parse_nordic_state(resp.text)
        if not ps:
            print(f"  [WARN] could not parse state on {url}")
            break

        page_items, page_count = extract_page_items(ps, property_type, alcaldia_slug)
        if page == 1:
            max_pages = min(page_count, 20)

        if not page_items:
            break

        collected.extend(page_items)
        if page >= max_pages:
            break

        page += 1
        time.sleep(delay)

    return collected


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update(HEADERS)

    all_by_id: dict[str, dict] = {}
    started_at = datetime.now(timezone.utc).isoformat()

    print("=== Scraping departamentos by alcaldía ===")
    for slug in ALCALDIAS:
        base_url = f"https://inmuebles.mercadolibre.com.mx/departamentos/renta/distrito-federal/{slug}/"
        items = scrape_query(session, base_url, "departamento", slug)
        new_count = 0
        for it in items:
            if it["id"] not in all_by_id:
                all_by_id[it["id"]] = it
                new_count += 1
        print(f"  {slug:25s}: fetched={len(items):4d}, new={new_count:4d}, total_unique={len(all_by_id)}")
        time.sleep(0.5)

    for cat, ptype in [("casas", "casa"), ("cuartos", "cuarto")]:
        print(f"=== Scraping {cat} (all CDMX) ===")
        base_url = f"https://inmuebles.mercadolibre.com.mx/{cat}/renta/distrito-federal/"
        items = scrape_query(session, base_url, ptype, None)
        new_count = 0
        for it in items:
            if it["id"] not in all_by_id:
                all_by_id[it["id"]] = it
                new_count += 1
        print(f"  {cat:25s}: fetched={len(items):4d}, new={new_count:4d}, total_unique={len(all_by_id)}")
        time.sleep(0.5)

    records = list(all_by_id.values())
    with_geo = sum(1 for r in records if r["lat"] is not None and r["lon"] is not None)
    with_desc = sum(1 for r in records if r["description"])

    out_json = RAW_DIR / "mercadolibre_cdmx_rentas.json"
    payload = {
        "source": "Mercado Libre México (inmuebles.mercadolibre.com.mx, _DisplayType_M)",
        "retrieved_at_utc": started_at,
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_records": len(records),
        "with_coordinates": with_geo,
        "with_description": with_desc,
        "records": records,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    out_csv = RAW_DIR / "mercadolibre_cdmx_rentas.csv"
    fieldnames = [
        "id",
        "property_type",
        "alcaldia",
        "alcaldia_slug",
        "location_text",
        "lat",
        "lon",
        "price",
        "currency",
        "rooms",
        "floor_size_m2",
        "attributes",
        "title",
        "description",
        "date_posted",
        "url",
    ]
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(
        f"\nDONE! Saved {len(records)} unique listings "
        f"({with_geo} with lat/lon, {with_desc} with description) to:\n"
        f"  {out_json}\n  {out_csv}"
    )


if __name__ == "__main__":
    main()
