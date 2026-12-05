#!/usr/bin/env python3
"""Día 03 — construye los datasets de expansión urbana por periodo.

Salidas (day03/data/processed/<ciudad>.geojson, un feature MultiPolygon por periodo):
  torreon    IMPLAN Torreón (ArcGIS Feature Service, capa «Crecimiento Historico Urbano»)
  cdmx, gdl  GHSL GHS-BUILT-S R2023A (JRC, 100 m): primera época en que una celda
             supera el umbral de superficie construida (huella acumulada)
  chihuahua  IMPLAN Chihuahua (copia ya descargada con prepare_data.py)

Descarga solo a petición explícita:  uv run --locked python day03/build_dataset.py --download
Sin --download usa únicamente las cachés de data/raw/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

DAY = Path(__file__).resolve().parent
RAW = DAY / "data" / "raw"
OUT = DAY / "data" / "processed"
UA = {"User-Agent": "30daymapchallenge-personal/1.0"}
MAX_BYTES = 64 * 1024 * 1024

TORREON_LAYER = ("https://services9.arcgis.com/fp5f46XvVGKIUi0R/arcgis/rest/services/"
                 "STORYMAP_V2_TORREON/FeatureServer/22")
INEGI_MUN_LAYER = ("https://agsserver.sigsa.info/arcgis/rest/services/Hosted/"
                   "INEGI_CPV2020_MUNICIPIOS_POBLACION/FeatureServer/0")
GHSL_URL = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A/"
            "GHS_BUILT_S_E{y}_GLOBE_R2023A_54009_100/V1-0/tiles/"
            "GHS_BUILT_S_E{y}_GLOBE_R2023A_54009_100_V1_0_{tile}.zip")
GHSL_POP_URL = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/"
                "GHS_POP_E{y}_GLOBE_R2023A_54009_100/V1-0/tiles/"
                "GHS_POP_E{y}_GLOBE_R2023A_54009_100_V1_0_{tile}.zip")
WSF_EVO_URLS = {
    "cdmx": "https://download.geoservice.dlr.de/WSF_EVO/files/WSFevolution_v1_-100_18/WSFevolution_v1_-100_18.tif",
    "gdl": "https://download.geoservice.dlr.de/WSF_EVO/files/WSFevolution_v1_-104_20/WSFevolution_v1_-104_20.tif",
}
EPOCHS = list(range(1975, 2021, 5))
MIN_CELLS = 3              # descarta manchas de menos de 3 celdas (30 000 m²)
CITIES = {  # centro lon/lat, semilado hx/hy de la ventana en metros (ESRI:54009)
    "cdmx": {"lon": -99.09, "lat": 19.49, "hx": 35_000, "hy": 41_000},
    "gdl": {"lon": -103.34, "lat": 20.63, "hx": 23_500, "hy": 23_500},
}
BOUNDARY_ENVS = {
    "torreon": "-103.55,25.40,-103.22,25.70",
    "cdmx": "-99.40,19.15,-98.78,19.78",
    "gdl": "-103.58,20.44,-103.10,20.82",
    "chihuahua": "-106.20,28.53,-105.94,28.80",
}


def get(url: str, params: dict | None = None) -> bytes:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise RuntimeError(f"Respuesta mayor a {MAX_BYTES >> 20} MiB: {url}")
    return data


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_geojson(name: str, features: list[dict], meta: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    payload = {"type": "FeatureCollection", "name": name, "metadata": meta, "features": features}
    path = OUT / f"{name}.geojson"
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {path.relative_to(DAY.parent)}  ({path.stat().st_size / 1e6:.1f} MB, {len(features)} periodos)")


# ---------------------------------------------------------------- Torreón
def torreon(download: bool) -> None:
    cache = RAW / "torreon_crecimiento.json"
    if download and not cache.exists():
        feats, offset = [], 0
        while True:
            page = json.loads(get(TORREON_LAYER + "/query", {
                "where": "1=1", "outFields": "Periodo,Historico", "f": "geojson", "outSR": 4326,
                "geometryPrecision": 5,
                "resultOffset": offset, "resultRecordCount": 1000, "orderByFields": "OBJECTID"}))
            if "features" not in page:
                raise RuntimeError(f"ArcGIS devolvió un error en offset {offset}: {page.get('error')}")
            batch = page["features"]
            feats += batch
            print(f"  Torreón: {len(feats)} polígonos descargados")
            if len(batch) < 1000:
                break
            offset += 1000
        RAW.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"type": "FeatureCollection", "features": feats,
                                     "retrieved_at": datetime.now(timezone.utc).isoformat(),
                                     "source": TORREON_LAYER}), encoding="utf-8")
    if not cache.exists():
        print("  Torreón: falta la caché; ejecutar con --download", file=sys.stderr)
        return
    raw = json.loads(cache.read_text(encoding="utf-8"))
    groups: dict[str, list] = defaultdict(list)
    start: dict[str, int] = {}
    for ft in raw["features"]:
        p = ft["properties"]["Periodo"]
        g = ft["geometry"]
        if not g:
            continue
        groups[p] += g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        start[p] = min(start.get(p, 9999), int(p[:4]))
    features = [{"type": "Feature", "properties": {"periodo": p.replace("-", "–"), "orden": i},
                 "geometry": {"type": "MultiPolygon", "coordinates": groups[p]}}
                for i, p in enumerate(sorted(groups, key=lambda k: start[k]))]
    write_geojson("torreon", features, {
        "fuente": "IMPLAN Torreón — Crecimiento Histórico Urbano (ArcGIS Feature Service)",
        "url": TORREON_LAYER, "recuperado": raw.get("retrieved_at"), "tipo": "oficial, polígonos por periodo"})


# ---------------------------------------------------------------- GHSL + WSF Evolution
def ghsl(download: bool) -> None:
    import subprocess
    import numpy as np
    import rasterio
    from rasterio import features as rfeat
    from rasterio.warp import Resampling, reproject, transform
    from rasterio.windows import from_bounds

    cache = RAW / "ghsl"
    cache.mkdir(parents=True, exist_ok=True)
    prov = {}
    for city, c in CITIES.items():
        x, y = (v[0] for v in transform("EPSG:4326", "ESRI:54009", [c["lon"]], [c["lat"]]))
        hx, hy = c["hx"], c["hy"]
        tile = "R{}_C{}".format(int((9020048 - y) // 1e6) + 1, int((x + 18040096) // 1e6) + 1)
        corners = {"R{}_C{}".format(int((9020048 - (y + dy)) // 1e6) + 1, int((x + dx + 18040096) // 1e6) + 1)
                   for dx in (-hx, hx) for dy in (-hy, hy)}
        if corners != {tile}:
            raise RuntimeError(f"{city}: la ventana cruza varios tiles {corners}")
        wsf_path = RAW / f"wsf_{city}.tif"
        if not wsf_path.exists():
            if not download:
                print(f"  {city}: falta {wsf_path.name}; ejecutar con --download", file=sys.stderr)
                continue
            subprocess.run(["curl", "-sS", WSF_EVO_URLS[city], "-o", str(wsf_path)], check=True)
        stack = []
        pop_stack = []
        for yr in EPOCHS:
            zpath = cache / f"GHS_BUILT_S_E{yr}_{tile}.zip"
            p_zpath = cache / f"GHS_POP_E{yr}_{tile}.zip"
            if not zpath.exists():
                if not download:
                    print(f"  {city}: falta {zpath.name}; ejecutar con --download", file=sys.stderr)
                    stack = []
                    break
                zpath.write_bytes(get(GHSL_URL.format(y=yr, tile=tile)))
                prov[zpath.name] = {"url": GHSL_URL.format(y=yr, tile=tile), "sha256": sha(zpath),
                                    "bytes": zpath.stat().st_size,
                                    "retrieved_at": datetime.now(timezone.utc).isoformat()}
            if not p_zpath.exists():
                if not download:
                    print(f"  {city}: falta {p_zpath.name}; ejecutar con --download", file=sys.stderr)
                    stack = []
                    break
                p_zpath.write_bytes(get(GHSL_POP_URL.format(y=yr, tile=tile)))
                prov[p_zpath.name] = {"url": GHSL_POP_URL.format(y=yr, tile=tile), "sha256": sha(p_zpath),
                                      "bytes": p_zpath.stat().st_size,
                                      "retrieved_at": datetime.now(timezone.utc).isoformat()}
            with zipfile.ZipFile(zpath) as z:
                tif = next(n for n in z.namelist() if n.lower().endswith(".tif"))
                if not (cache / tif).exists():
                    z.extract(tif, cache)
            with zipfile.ZipFile(p_zpath) as z:
                ptif = next(n for n in z.namelist() if n.lower().endswith(".tif"))
                if not (cache / ptif).exists():
                    z.extract(ptif, cache)
            with rasterio.open(cache / tif) as src:
                win = from_bounds(x - hx, y - hy, x + hx, y + hy, src.transform).round_offsets().round_lengths()
                arr = src.read(1, window=win).astype("float32")
                wtf = src.window_transform(win)
            with rasterio.open(cache / ptif) as src:
                parr = src.read(1, window=win).astype("float32")
            arr[arr > 10000] = 0  # nodata
            parr[parr < 0] = 0
            stack.append(arr)
            pop_stack.append(parr)
        if not stack:
            continue
        wsf_100 = np.zeros(stack[0].shape, dtype="uint16")
        with rasterio.open(wsf_path) as wsrc:
            reproject(
                source=rasterio.band(wsrc, 1),
                destination=wsf_100,
                src_transform=wsrc.transform,
                src_crs=wsrc.crs,
                dst_transform=wtf,
                dst_crs="ESRI:54009",
                resampling=Resampling.mode,
            )

        def _smooth(a: np.ndarray, r: int = 2) -> np.ndarray:
            p = np.pad(a.astype("float32"), r, mode="edge")
            k = 2 * r + 1
            c = np.pad(p, ((1, 0), (1, 0)), mode="constant").cumsum(0).cumsum(1)
            return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)

        s_stack = [_smooth(a, 2) for a in stack]
        s_pop = [_smooth(p, 2) for p in pop_stack]
        urban_mask = (_smooth((wsf_100 > 0).astype("float32"), 1) >= 0.45) | (s_stack[-1] >= 1400)

        first = np.zeros(stack[0].shape, dtype="uint8")
        for idx, (y0, y1) in enumerate(
            [(1986, 1990), (1991, 1995), (1996, 2000), (2001, 2005), (2006, 2010), (2011, 2015)],
            start=4,
        ):
            first[(wsf_100 >= y0) & (wsf_100 <= y1)] = idx
        m85 = (wsf_100 == 1985) | (urban_mask & (first == 0) & (s_stack[2] >= 1600))
        rem = m85.copy()
        if city == "cdmx":
            thresholds = [
                (1, 4600, 125),
                (2, 3900, 100),
                (3, 3200, 80),
                (4, 2800, 68),
                (5, 2400, 58),
                (6, 2100, 48),
                (7, 1850, 40),
                (8, 1650, 34),
                (9, 1450, 28),
            ]
        else:
            thresholds = [
                (1, 3500, 85),
                (2, 2900, 70),
                (3, 2400, 55),
                (4, 2150, 48),
                (5, 1950, 42),
                (6, 1750, 36),
                (7, 1600, 32),
                (8, 1450, 28),
                (9, 1300, 24),
            ]
        for i, b_th, p_th in thresholds:
            b, p = s_stack[i - 1], s_pop[i - 1]
            hit = rem & ((b >= b_th) | ((b >= b_th - 500) & (p >= p_th)))
            first[hit] = i
            rem &= ~hit
        first[rem] = 3
        unassigned = urban_mask & (first == 0)
        for i in range(1, 11):
            hit = unassigned & (s_stack[i - 1] >= (1600 if i < 10 else 1350))
            first[hit] = i
            unassigned &= ~hit
        first[unassigned] = 10
        out = []
        for i, yr in enumerate(EPOCHS, start=1):
            polys = []
            for geom, val in rfeat.shapes(first, mask=first == i, transform=wtf, connectivity=8):
                ring = geom["coordinates"][0]
                a = abs(sum(ring[k][0] * ring[k + 1][1] - ring[k + 1][0] * ring[k][1]
                            for k in range(len(ring) - 1))) / 2
                if a < MIN_CELLS * 10_000:
                    continue
                rings = []
                for r in geom["coordinates"]:
                    lo, la = transform("ESRI:54009", "EPSG:4326", [p[0] for p in r], [p[1] for p in r])
                    rings.append([[round(a_, 5), round(b_, 5)] for a_, b_ in zip(lo, la)])
                polys.append(rings)
            if polys:
                label = "hasta 1975" if yr == 1975 else f"{yr - 4}–{yr}"
                out.append({"type": "Feature", "properties": {"periodo": label, "orden": len(out)},
                            "geometry": {"type": "MultiPolygon", "coordinates": polys}})
        write_geojson(city, out, {
            "fuente": "DLR WSF Evolution (1985–2015) + Comisión Europea JRC GHSL (GHS-BUILT-S / GHS-POP 1975–2020)",
            "tile": tile, "min_celdas": MIN_CELLS,
            "metodo": "huella acumulada de expansión y consolidación urbana 1975–2020",
            "licencia": "CC BY 4.0 (DLR / JRC)", "archivos": prov or "caché previa"})


# ------------------------------------------------------------ Chihuahua
def chihuahua() -> None:
    src = RAW / "chihuahua_crecimiento_1722_2005.geojson"
    if not src.exists():
        print("  Chihuahua: falta la caché (prepare_data.py --download)", file=sys.stderr)
        return
    feats = sorted(json.loads(src.read_text(encoding="utf-8"))["features"],
                   key=lambda f: f["properties"]["Año_12__1"])
    out = [{"type": "Feature", "properties": {"periodo": str(f["properties"]["Año_12__1"]), "orden": i},
            "geometry": {"type": "MultiPolygon", "coordinates": f["geometry"]["coordinates"]
                         if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]}}
           for i, f in enumerate(feats)]
    write_geojson("chihuahua", out, {
        "fuente": "IMPLAN Chihuahua — crecimiento histórico de la mancha urbana",
        "tipo": "oficial, un polígono por año de corte"})


def _fix_cp850(text: str) -> str:
    try:
        return text.encode("latin1").decode("cp850")
    except Exception:
        return text


def limites(download: bool, cities: list[str]) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for city in cities:
        env = BOUNDARY_ENVS[city]
        cache = RAW / f"limites_inegi_{city}.geojson"
        if download and not cache.exists():
            raw_bytes = get(INEGI_MUN_LAYER + "/query", {
                "where": "1=1",
                "geometry": env,
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "spatialRel": "esriSpatialRelIntersects",
                "outFields": "cvegeo,nom_ent,nom_mun",
                "outSR": "4326",
                "geometryPrecision": 5,
                "f": "geojson",
            })
            cache.write_bytes(raw_bytes)
        if not cache.exists():
            continue
        data = json.loads(cache.read_text(encoding="utf-8"))
        feats = []
        for ft in data.get("features", []):
            props = ft.get("properties", {})
            feats.append({
                "type": "Feature",
                "properties": {
                    "cvegeo": props.get("cvegeo", ""),
                    "entidad": _fix_cp850(str(props.get("nom_ent", ""))),
                    "municipio": _fix_cp850(str(props.get("nom_mun", ""))),
                },
                "geometry": ft["geometry"],
            })
        write_geojson(f"limites_{city}", feats, {
            "fuente": "INEGI — Marco Geoestadístico Censo 2020 (límites municipales)",
            "url": INEGI_MUN_LAYER,
        })


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--download", action="store_true", help="descargar fuentes que falten en data/raw/")
    ap.add_argument("--only", choices=["torreon", "cdmx", "gdl", "chihuahua"])
    a = ap.parse_args()
    steps = {"torreon": lambda: torreon(a.download), "chihuahua": chihuahua,
             "cdmx": lambda: ghsl(a.download), "gdl": lambda: ghsl(a.download)}
    if a.only in ("cdmx", "gdl"):
        steps = {a.only: steps[a.only]}
        CITIES_KEEP = {a.only}
        for k in list(CITIES):
            if k not in CITIES_KEEP:
                CITIES.pop(k)
    elif a.only:
        steps = {a.only: steps[a.only]}
    done_ghsl = False
    for name, fn in steps.items():
        if name in ("cdmx", "gdl"):
            if done_ghsl:
                continue
            done_ghsl = True
        print(f"[{name}]")
        fn()
    target_cities = [a.only] if a.only else ["torreon", "cdmx", "gdl", "chihuahua"]
    print("[limites]")
    limites(a.download, target_cities)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
