"""Build classified CDMX rental-restrictions dataset for Day 20 (Hexagons).

Reads raw Mercado Libre CDMX rental listings (day20/data/raw/mercadolibre_cdmx_rentas.json),
classifies convivencia, financial/legal, and home-office / office-use rules cleanly,
and writes processed CSV, GeoJSON, and summary statistics to day20/data/processed/.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Point

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROC_DIR = BASE_DIR / "data" / "processed"
DAY03_CDMX = BASE_DIR.parent / "day03" / "data" / "raw" / "limites_inegi_cdmx.geojson"


def norm(s: str | None) -> str:
    s = (s or "").lower()
    for a, b in [("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u")]:
        s = s.replace(a, b)
    return s


PATTERNS: dict[str, re.Pattern[str]] = {
    "no_mascotas_texto": re.compile(
        r"\b(?:no|sin)\s+(?:se\s+aceptan?\s+|se\s+permiten?\s+|se\s+admiten?\s+|admite[n]?\s+)?"
        r"(?:mascotas?|perros?|perritos?|gatos?)\b"
        r"|\bmascotas?\s*[:\-]?\s*no\b"
        r"|\bno\s+pet\s*friendly\b"
    ),
    "mascota_restringida": re.compile(
        r"\bmascota(?:s)?\s+(?:pequen[oa]s?|chica[s]?|de\s+raza\s+pequen|sujeta\s+a\s+aprobacion"
        r"|a\s+consideracion|previa\s+autorizacion)\b"
        r"|\brazas\s+prohibidas\b"
        r"|\bno\s+se\s+aceptan\s+mas\s+de\s+(?:una|dos)\s+mascotas?\b"
        r"|\banimales\s+salvajes\b"
    ),
    "pet_pequena_peso": re.compile(
        r"\bmascota(?:s)?\s+(?:pequen[oa]s?|chica[s]?|de\s+raza\s+pequen)\b|\bpeso\s+maximo\b|\bmenos\s+de\s+\d+\s*kg"
    ),
    "pet_razas_prohibidas": re.compile(
        r"\brazas\s+prohibidas\b|\banimales\s+salvajes\b|\bpit\s*bull\b"
    ),
    "pet_max_1_2": re.compile(
        r"\bno\s+se\s+aceptan\s+mas\s+de\s+(?:una|dos|1|2)\s+mascotas?\b|\bsolo\s+(?:una|1|dos|2)\s+mascota"
    ),
    "pet_autorizacion": re.compile(
        r"\bmascota(?:s)?\s+(?:sujeta\s+a\s+aprobacion|a\s+consideracion|previa\s+autorizacion)\b"
    ),
    "no_ninos": re.compile(
        r"\b(?:no|sin)\s+(?:se\s+aceptan?\s+|se\s+permiten?\s+|se\s+admiten?\s+)?ni[ñn]os?\b"
        r"|\bno\s+menores\b"
        r"|\bsolo\s+adultos\b"
        r"|\bno\s+es\s+recomendable\s+para\s+ni[ñn]os\b"
    ),
    "no_fumar": re.compile(
        r"\bno\s+(?:fumar|fumadores|se\s+permite\s+fumar)\b"
        r"|\bprohibido\s+fumar\b"
        r"|\blibres?\s+de\s+humo\b"
        r"|\bsin\s+fumar\b"
    ),
    "no_visitas_fiestas": re.compile(
        r"\bno\s+(?:se\s+aceptan?\s+|se\s+permiten?\s+)?(?:visitas|fiestas|reuniones)\b"
        r"|\bsin\s+(?:visitas|fiestas)\b"
    ),
    "no_roomies": re.compile(
        r"\bno\s+(?:se\s+aceptan?\s+|se\s+permiten?\s+)?(?:roomies?|rommies?|compartir|compartido|estudiantes)\b"
        r"|\bno\s+se\s+comparte\b"
        r"|\bno\s+para\s+compartir\b"
    ),
    "no_airbnb": re.compile(
        r"\bno\s+(?:se\s+permite\s+|se\s+acepta\s+|para\s+)?(?:airbnb|subarrendar|subarriendo|renta\s+corta)\b"
        r"|\bprohibido\s+(?:airbnb|subarrendar)\b"
    ),
    "solo_genero": re.compile(
        r"\b(?:solo|unicamente|exclusivo\s+para)\s+(?:mujeres|damas|chicas|senoritas|hombres|caballeros)\b"
    ),
    "limite_personas": re.compile(
        r"\bmaximo\s+(?:para\s+)?(?:1|2|3|4|una|dos|tres|cuatro)\s+(?:persona|ocupante)"
        r"|\b(?:solo|unicamente)\s+(?:para\s+)?(?:1|una)\s+persona\b"
        r"|\b(?:no|sin)\s+parejas\b"
    ),
    "no_discapacidad": re.compile(
        r"\b(?:no|tampoco)\s+(?:se\s+aceptan?\s+)?personas?\s+con\s+discapacidad\b"
    ),
    "no_home_office": re.compile(
        r"\b(?:no|sin)\s+(?:se\s+permite\s+|se\s+acepta\s+)?(?:hacer\s+)?home\s*office\b"
        r"|\bprohibid[oa]\s+(?:el\s+)?home\s*office\b"
        r"|\bno\s+(?:se\s+permite\s+)?trabaj\w*\s+(?:desde|en)\s+casa\b"
        r"|\btrabaj\w*\s+fuera\s+de\s+casa\b"
    ),
    "promociona_home_office": re.compile(
        r"\bhome\s*office\b|\bteletrabajo\b|\btrabaj\w*\s+(?:desde|en)\s+casa\b|\btrabajo\s+remoto\b"
    ),
    "no_oficina_comercial": re.compile(
        r"\bno\s+(?:se\s+permite[n]?\s+|se\s+acepta[n]?\s+|se\s+renta\s+para\s+)?(?:oficinas?|consultorios?|negocios?|uso\s+comercial|clinicas|anexos)\b"
        r"|\b(?:solo|unicamente|exclusivamente)\s+(?:para\s+)?uso\s+(?:de\s+suelo\s+)?habitacional\b"
        r"|\buso\s+(?:de\s+suelo\s+)?exclusivamente\s+habitacional\b"
    ),
    "aval_bien_raiz": re.compile(
        r"\b(?:aval|fiador)\s+(?:con\s+)?(?:bien\s+raiz|propiedad|inmueble)\b"
    ),
    "poliza_juridica": re.compile(r"\bpoliza\s+juridica\b"),
    "comprobante_ingresos": re.compile(
        r"\bcomprob(?:ante|ar)\s+(?:de\s+)?ingresos\b"
        r"|\b3\s*(?:a\s*1|veces)\s*(?:el\s+valor\s+de\s+la\s+renta|la\s+renta)\b"
    ),
}


def ensure_cdmx_boundary() -> Path:
    dest = RAW_DIR / "cdmx_alcaldias.geojson"
    if not dest.exists() and DAY03_CDMX.exists():
        g = gpd.read_file(DAY03_CDMX)
        cdmx = g[g["cvegeo"].astype(str).str.startswith("09")].copy()
        cdmx.to_file(dest, driver="GeoJSON")
    return dest


def main() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    ensure_cdmx_boundary()

    raw_path = RAW_DIR / "mercadolibre_cdmx_rentas.json"
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    records = raw["records"]

    rows: list[dict] = []
    counts: Counter[str] = Counter()

    for r in records:
        if r.get("lat") is None or r.get("lon") is None:
            continue
        txt = norm((r.get("title") or "") + " . " + (r.get("description") or ""))
        flags = {k: bool(pat.search(txt)) for k, pat in PATTERNS.items()}

        # Guard against "telefono oficina" false positive
        if flags["no_oficina_comercial"] and "telefono oficina" in txt:
            cleaned = txt.replace("telefono oficina", "")
            flags["no_oficina_comercial"] = bool(PATTERNS["no_oficina_comercial"].search(cleaned))

        # Guard against "promociona_home_office" if actually prohibited
        if flags["no_home_office"]:
            flags["promociona_home_office"] = False

        no_mascotas_ml = bool(r.get("ml_admite_mascotas_no"))
        no_mascotas = no_mascotas_ml or flags["no_mascotas_texto"]

        atipica_keys = [
            "no_ninos",
            "no_fumar",
            "no_visitas_fiestas",
            "no_roomies",
            "no_airbnb",
            "solo_genero",
            "limite_personas",
            "no_discapacidad",
            "no_home_office",
            "no_oficina_comercial",
        ]
        any_atipica = any(flags[k] for k in atipica_keys)
        any_convivencia = no_mascotas or flags["mascota_restringida"] or any_atipica
        any_financiera = any(flags[k] for k in ["aval_bien_raiz", "poliza_juridica", "comprobante_ingresos"])

        convivencia_score = int(no_mascotas) + int(flags["mascota_restringida"]) + sum(int(flags[k]) for k in atipica_keys)

        row = {
            "id": r["id"],
            "property_type": r["property_type"],
            "alcaldia": r.get("alcaldia") or "",
            "lat": float(r["lat"]),
            "lon": float(r["lon"]),
            "price": r.get("price"),
            "currency": r.get("currency") or "",
            "rooms": r.get("rooms"),
            "floor_size_m2": r.get("floor_size_m2"),
            "title": r.get("title") or "",
            "url": r.get("url") or "",
            "no_mascotas_ml": int(no_mascotas_ml),
            "no_mascotas_texto": int(flags["no_mascotas_texto"]),
            "no_mascotas": int(no_mascotas),
            "mascota_restringida": int(flags["mascota_restringida"]),
            "pet_pequena_peso": int(flags["pet_pequena_peso"]),
            "pet_razas_prohibidas": int(flags["pet_razas_prohibidas"]),
            "pet_max_1_2": int(flags["pet_max_1_2"]),
            "pet_autorizacion": int(flags["pet_autorizacion"]),
            "no_ninos": int(flags["no_ninos"]),
            "no_fumar": int(flags["no_fumar"]),
            "no_visitas_fiestas": int(flags["no_visitas_fiestas"]),
            "no_roomies": int(flags["no_roomies"]),
            "no_airbnb": int(flags["no_airbnb"]),
            "solo_genero": int(flags["solo_genero"]),
            "limite_personas": int(flags["limite_personas"]),
            "no_discapacidad": int(flags["no_discapacidad"]),
            "no_home_office": int(flags["no_home_office"]),
            "promociona_home_office": int(flags["promociona_home_office"]),
            "no_oficina_comercial": int(flags["no_oficina_comercial"]),
            "aval_bien_raiz": int(flags["aval_bien_raiz"]),
            "poliza_juridica": int(flags["poliza_juridica"]),
            "comprobante_ingresos": int(flags["comprobante_ingresos"]),
            "any_atipica": int(any_atipica),
            "any_convivencia": int(any_convivencia),
            "any_financiera": int(any_financiera),
            "convivencia_score": convivencia_score,
        }
        rows.append(row)

        for k in [
            "no_mascotas",
            "no_mascotas_ml",
            "no_mascotas_texto",
            "mascota_restringida",
            "no_ninos",
            "no_fumar",
            "no_visitas_fiestas",
            "no_roomies",
            "no_airbnb",
            "solo_genero",
            "limite_personas",
            "no_discapacidad",
            "no_home_office",
            "promociona_home_office",
            "no_oficina_comercial",
            "aval_bien_raiz",
            "poliza_juridica",
            "comprobante_ingresos",
            "any_atipica",
            "any_convivencia",
            "any_financiera",
        ]:
            counts[k] += row[k]

    csv_path = PROC_DIR / "cdmx_restricciones.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    gdf = gpd.GeoDataFrame(
        rows,
        geometry=[Point(r["lon"], r["lat"]) for r in rows],
        crs="EPSG:4326",
    )
    geojson_path = PROC_DIR / "cdmx_restricciones.geojson"
    gdf.to_file(geojson_path, driver="GeoJSON")

    summary = {
        "total_listings": len(rows),
        "retrieved_at_utc": raw.get("retrieved_at_utc"),
        "counts": dict(counts),
        "percentages": {k: round(100.0 * v / len(rows), 2) for k, v in counts.items()},
    }
    summary_path = PROC_DIR / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Processed {len(rows)} listings -> {csv_path.name}, {geojson_path.name}")
    for k, v in counts.items():
        print(f"  {k:24s}: {v:4d} ({100*v/len(rows):5.2f}%)")


if __name__ == "__main__":
    main()
