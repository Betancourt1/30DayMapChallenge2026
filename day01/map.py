"""Render the selected point-only Day 01 design offline.

    uv run --locked python day01/map.py
    uv run --locked python day01/map.py --check
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import html
import json
import math
import os
from pathlib import Path
import runpy
import tempfile

DAY = Path(__file__).resolve().parent
WIDTH, HEIGHT = 1180, 620
BOUNDS = (-119.5, 13.7, -85.5, 33.8)
RADIUS = 1.15
DATA_FILES = ("bibliotecas.csv", "bibliotecas.geojson", "registros.csv", "revision.csv")
CSS = """
*{box-sizing:border-box}html{-webkit-font-smoothing:antialiased;font-synthesis:none}
body{margin:0;padding:24px;background:oklch(0.92 0.006 80);color:oklch(0.255 0.018 30);font:16px/1.5 ui-monospace,'SFMono-Regular',Menlo,Consolas,'Liberation Mono',monospace}
main{max-width:1240px;margin:auto;padding:32px 40px 22px;background:oklch(0.98 0 0);box-shadow:0 2px 5px oklch(0 0 0 / 0.035),0 16px 45px oklch(0 0 0 / 0.06)}
h1,p{margin:0}h1{font-size:38px;font-weight:500;line-height:1.15;letter-spacing:-0.035em;text-wrap:balance}
.map{margin:18px -12px 0}.map svg{display:block;width:100%;height:auto}
.legend{display:flex;align-items:center;gap:8px;margin-top:12px;font-size:13px}
.legend-dot{width:5px;height:5px;flex:none;border-radius:50%;background:oklch(0.31 0.025 30)}
.sources{margin-top:18px;padding-top:12px;color:oklch(0.45 0.025 30);font-size:12px;line-height:1.6;font-variant-numeric:tabular-nums}
::selection{background:oklch(0.8 0.05 85);color:oklch(0.2 0.02 85)}
@media(max-width:700px){body{padding:12px}main{padding:24px 22px 18px}h1{font-size:28px}}
@media print{body{padding:0}main{max-width:none;box-shadow:none;break-inside:avoid}}
"""


def project(lon: float, lat: float) -> tuple[float, float]:
    phi1, phi2, phi0 = map(math.radians, (17.5, 29.5, 24))
    n = math.log(math.cos(phi1) / math.cos(phi2)) / math.log(math.tan(math.pi / 4 + phi2 / 2) / math.tan(math.pi / 4 + phi1 / 2))
    f = math.cos(phi1) * math.tan(math.pi / 4 + phi1 / 2) ** n / n
    rho0 = f / math.tan(math.pi / 4 + phi0 / 2) ** n
    rho = f / math.tan(math.pi / 4 + math.radians(lat) / 2) ** n
    theta = n * math.radians(lon + 102)
    return rho * math.sin(theta), rho0 - rho * math.cos(theta)


class View:
    def __init__(self):
        west, south, east, north = BOUNDS
        edges = []
        for i in range(61):
            t = i / 60
            edges.extend([(west + (east - west) * t, south), (west + (east - west) * t, north),
                          (west, south + (north - south) * t), (east, south + (north - south) * t)])
        projected = [project(*point) for point in edges]
        minx, maxx = min(x for x, _ in projected), max(x for x, _ in projected)
        miny, maxy = min(y for _, y in projected), max(y for _, y in projected)
        self.scale = min((WIDTH - 40) / (maxx - minx), (HEIGHT - 40) / (maxy - miny))
        self.center = ((minx + maxx) / 2, (miny + maxy) / 2)

    def point(self, lon: float, lat: float) -> tuple[float, float]:
        x, y = project(lon, lat)
        return WIDTH / 2 + (x - self.center[0]) * self.scale, HEIGHT / 2 - (y - self.center[1]) * self.scale


def load_dataset(processed_dir: Path) -> tuple[list[dict], dict]:
    manifest = json.loads((processed_dir / "manifest.json").read_text(encoding="utf-8"))
    for name in DATA_FILES:
        path = processed_dir / name
        expected = manifest["archivos"][name]
        if path.stat().st_size != expected["bytes"] or hashlib.sha256(path.read_bytes()).hexdigest() != expected["sha256"]:
            raise ValueError(f"Dataset alterado: {name}; ejecutar build_dataset.py antes de renderizar.")
    payload = json.loads((processed_dir / "bibliotecas.geojson").read_text(encoding="utf-8"))
    features = payload["features"]
    if payload.get("type") != "FeatureCollection" or not isinstance(features, list):
        raise ValueError("Se esperaba un GeoJSON FeatureCollection.")
    if not features or len(features) != manifest["calidad"]["cartografiables"]:
        raise ValueError("No hay puntos cartografiables o su recuento no coincide con el manifiesto.")
    identities = set()
    west, south, east, north = BOUNDS
    for feature in features:
        geometry = feature["geometry"]
        coordinates = geometry["coordinates"]
        identity = feature["id"]
        if not isinstance(identity, str) or not identity or identity in identities:
            raise ValueError("ID ausente o repetido en el subconjunto cartografiable.")
        if feature.get("type") != "Feature" or geometry.get("type") != "Point" or not isinstance(coordinates, list) or len(coordinates) != 2:
            raise ValueError("Cada registro debe tener geometría Point de dos coordenadas.")
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in coordinates):
            raise ValueError("Coordenadas no numéricas o no finitas.")
        lon, lat = coordinates
        if not (west <= lon <= east and south <= lat <= north):
            raise ValueError(f"El encuadre omitiría el registro {identity}.")
        identities.add(identity)
    return features, manifest


def map_svg(features: list[dict]) -> str:
    view = View()
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="map-title" data-feature-count="{len(features)}">',
             f'<title id="map-title">Bibliotecas registradas en México: {len(features)} puntos.</title>',
             '<g class="library-points" aria-hidden="true" fill="oklch(0.31 0.025 30)">']
    for feature in features:
        x, y = view.point(*feature["geometry"]["coordinates"])
        properties = feature["properties"]
        title = f'{properties["biblioteca"]} — {properties["municipio"]}, {properties["estado"]}'
        parts.append(f'<circle data-id="{html.escape(feature["id"], quote=True)}" cx="{x:.3f}" cy="{y:.3f}" r="{RADIUS}"><title>{html.escape(title)}</title></circle>')
    return "".join(parts) + '</g></svg>'


def document(features: list[dict], manifest: dict) -> str:
    acquired = manifest["adquisicion"].get("fetched_at")
    acquired_label = datetime.fromisoformat(acquired).astimezone(timezone.utc).strftime("%Y-%m-%d UTC") if acquired else "fecha no acreditada (archivo local)"
    dates = manifest["fechas_modificacion_registro"]
    years = [str(dates[key])[:4] for key in ("minima", "maxima") if dates[key]]
    record_years = "–".join(dict.fromkeys(years)) if years else "no disponibles"
    count = f"{len(features):,}".replace(",", "\u2009")
    review = manifest["calidad"]["revision"]
    return f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Bibliotecas públicas registradas en México</title><style>{CSS}</style></head>
<body><main><h1>Bibliotecas públicas registradas en México</h1><div class="map">{map_svg(features)}</div><div class="legend"><span class="legend-dot"></span><span>1 punto = 1 registro</span></div>
<div class="sources"><p>SIC/RNBP · Descarga: {html.escape(acquired_label)} · {count} registros · {review} sin coordenadas válidas.</p><p>Modificación: {html.escape(record_years)} · Lambert cónica conforme.</p></div></main></body></html>'''


def render(raw_dir: Path, output_dir: Path) -> None:
    features, manifest = load_dataset(raw_dir.parent / "processed")
    content = document(features, manifest)
    output_dir.mkdir(parents=True, exist_ok=True)
    staged = None
    try:
        with tempfile.NamedTemporaryFile(dir=output_dir, prefix=".map-", mode="w", encoding="utf-8", delete=False) as handle:
            staged = Path(handle.name)
            handle.write(content)
        os.replace(staged, output_dir / "day01-bibliotecas.html")
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Comprobar solo estructura y procedencia del CSV original, sin renderizar")
    args = parser.parse_args()
    helper = runpy.run_path(str(DAY.parent / "scripts/daily_starter.py"))
    try:
        if args.check:
            config = helper["load_config"](DAY)
            return 0 if helper["check_inputs"](DAY, config) else 1
        output_dir = DAY / "output"
        render(DAY / "data/raw", output_dir)
        print(f"OK: {output_dir / 'day01-bibliotecas.html'}")
        return 0
    except (OSError, ValueError, KeyError, TypeError, helper["StarterError"]) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
