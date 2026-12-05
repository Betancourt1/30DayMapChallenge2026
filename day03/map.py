"""Render urban expansion polygon maps by time period for Torreón, CDMX, Guadalajara, and Chihuahua.

Usage:
    uv run --locked python day03/map.py
    uv run --locked python day03/map.py --check
"""

from __future__ import annotations

import html
import json
import math
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

DAY = Path(__file__).resolve().parent

WIDTH, HEIGHT = 1080, 1200
MAP_X, MAP_Y, MAP_W, MAP_H = 40, 110, 1000, 930

FONT_FAMILY = "ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, monospace"

# Rampa cromática luminosa y cálida (sin negros ni tonos lodosos: del carmín profundo al ámbar y oro)
RAMP_LUMINOUS_13 = [
    ("#9f1239", "#881337"),  # carmín profundo
    ("#b91c1c", "#991b1b"),  # rubí / carmesí
    ("#dc2626", "#b91c1c"),  # rojo vivo
    ("#e11d48", "#be123c"),  # rosa coral
    ("#ea580c", "#c2410c"),  # naranja rojizo
    ("#f97316", "#ea580c"),  # naranja cálido
    ("#fb923c", "#f97316"),  # mandarina
    ("#f59e0b", "#d97706"),  # ámbar dorado
    ("#eab308", "#ca8a04"),  # oro
    ("#facc15", "#eab308"),  # amarillo soleado
    ("#fde047", "#eab308"),  # amarillo luminoso
    ("#fef08a", "#facc15"),  # limón suave
    ("#fef9c3", "#fde047"),  # crema claro
]

CITY_SPECS = {
    "torreon": {
        "title": "TORREÓN",
        "subtitle": "Expansión histórica de la mancha urbana por periodo (1880–2019)",
        "source": "IMPLAN Torreón (Crecimiento Histórico Urbano) · Límites: INEGI Marco Geoestadístico 2020",
        "scale_km": 2.5,
        "pad_m": 900.0,
        "stroke_width": 0.20,
    },
    "cdmx": {
        "title": "CIUDAD DE MÉXICO",
        "subtitle": "Expansión de la huella urbana en la cuenca del Valle de México por periodo (1975–2020)",
        "source": "DLR WSF Evolution + Comisión Europea JRC (GHSL R2023A) · Límites: INEGI Marco Geoestadístico 2020",
        "scale_km": 10.0,
        "pad_m": 1200.0,
        "stroke_width": 0.08,
    },
    "gdl": {
        "title": "GUADALAJARA",
        "subtitle": "Expansión de la huella urbana metropolitana por periodo (1975–2020)",
        "source": "DLR WSF Evolution + Comisión Europea JRC (GHSL R2023A) · Límites: INEGI Marco Geoestadístico 2020",
        "scale_km": 5.0,
        "pad_m": 1000.0,
        "stroke_width": 0.08,
    },
    "chihuahua": {
        "title": "CHIHUAHUA",
        "subtitle": "Tres siglos de expansión de la mancha urbana por periodo (1722–2005)",
        "source": "IMPLAN Chihuahua (IDE Datos Abiertos) · Límites: INEGI Marco Geoestadístico 2020",
        "scale_km": 5.0,
        "pad_m": 1200.0,
        "stroke_width": 0.45,
    },
}


def sample_palette(n: int) -> list[tuple[str, str]]:
    if n <= 1:
        return [RAMP_LUMINOUS_13[0]]
    out: list[tuple[str, str]] = []
    max_idx = len(RAMP_LUMINOUS_13) - 1
    for i in range(n):
        idx = round(i * max_idx / (n - 1))
        out.append(RAMP_LUMINOUS_13[idx])
    return out


def ring_to_cmd(ring: list[list[float]], to_screen) -> str:
    pts: list[str] = []
    prev = ""
    for pt in ring:
        x, y = to_screen(pt[0], pt[1])
        s = f"{x:.1f},{y:.1f}"
        if s != prev:
            pts.append(s)
            prev = s
    if len(pts) < 3:
        return ""
    return "M " + " L ".join(pts) + " Z"


def render_boundary_paths(boundary_path: Path | None, to_screen) -> tuple[list[str], list[str]]:
    if not boundary_path or not boundary_path.exists():
        return [], []
    data = json.loads(boundary_path.read_text(encoding="utf-8"))
    fills: list[str] = []
    strokes: list[str] = []
    for ft in data.get("features", []):
        geom = ft.get("geometry")
        if not geom:
            continue
        coords = geom["coordinates"]
        polys = [coords] if geom["type"] == "Polygon" else coords if geom["type"] == "MultiPolygon" else []
        cmds: list[str] = []
        for poly in polys:
            for ring in poly:
                cmd = ring_to_cmd(ring, to_screen)
                if cmd:
                    cmds.append(cmd)
        if cmds:
            d_str = " ".join(cmds)
            fills.append(f'<path d="{d_str}" fill="#ffffff" stroke="none"/>')
            strokes.append(
                f'<path d="{d_str}" fill="none" stroke="#94a3b8" stroke-width="0.9" '
                f'stroke-dasharray="5,4" stroke-linejoin="round" opacity="0.85"/>'
            )
    return fills, strokes


def render_city_svg(city: str, geojson_path: Path, boundary_path: Path | None = None) -> str:
    spec = CITY_SPECS[city]
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    features = sorted(data["features"], key=lambda ft: ft["properties"].get("orden", 0))

    all_lons: list[float] = []
    all_lats: list[float] = []
    for ft in features:
        geom = ft["geometry"]
        coords = geom["coordinates"]
        polys = [coords] if geom["type"] == "Polygon" else coords
        for poly in polys:
            for ring in poly:
                for pt in ring:
                    all_lons.append(pt[0])
                    all_lats.append(pt[1])

    lon_min, lon_max = min(all_lons), max(all_lons)
    lat_min, lat_max = min(all_lats), max(all_lats)
    lon0, lat0 = (lon_min + lon_max) / 2.0, (lat_min + lat_max) / 2.0

    kx = 111320.0 * math.cos(math.radians(lat0))
    ky = 110850.0

    def to_metric(lon: float, lat: float) -> tuple[float, float]:
        return (lon - lon0) * kx, (lat - lat0) * ky

    xs_m = [(lon - lon0) * kx for lon in all_lons]
    ys_m = [(lat - lat0) * ky for lat in all_lats]
    pad = spec["pad_m"]
    xmin, xmax = min(xs_m) - pad, max(xs_m) + pad
    ymin, ymax = min(ys_m) - pad, max(ys_m) + pad
    range_x = xmax - xmin
    range_y = ymax - ymin

    scale = min(MAP_W / range_x, MAP_H / range_y)
    offset_x = MAP_X + (MAP_W - range_x * scale) / 2.0 - xmin * scale
    offset_y = MAP_Y + (MAP_H - range_y * scale) / 2.0 + ymax * scale

    def to_screen(lon: float, lat: float) -> tuple[float, float]:
        xm, ym = to_metric(lon, lat)
        return offset_x + xm * scale, offset_y - ym * scale

    b_fills, b_strokes = render_boundary_paths(boundary_path, to_screen)
    colors = sample_palette(len(features))

    # Dibujar del periodo más reciente al más antiguo para preservar visible el núcleo histórico
    svg_polys: list[str] = []
    sw = spec["stroke_width"]
    for idx in range(len(features) - 1, -1, -1):
        ft = features[idx]
        periodo = str(ft["properties"]["periodo"])
        fill_c, stroke_c = colors[idx]
        geom = ft["geometry"]
        coords = geom["coordinates"]
        polys = [coords] if geom["type"] == "Polygon" else coords
        cmds: list[str] = []
        for poly in polys:
            for ring in poly:
                cmd = ring_to_cmd(ring, to_screen)
                if cmd:
                    cmds.append(cmd)
        if cmds:
            d_str = " ".join(cmds)
            svg_polys.append(
                f'<path d="{d_str}" fill="{fill_c}" stroke="{stroke_c}" stroke-width="{sw}" '
                f'stroke-linejoin="round" data-period="{html.escape(periodo)}">'
                f'<title>Periodo: {html.escape(periodo)}</title></path>'
            )

    # Barra de tiempo horizontal inferior (leyenda por periodos)
    n_periods = len(features)
    bar_x = MAP_X
    bar_y = MAP_Y + MAP_H + 34
    bar_w = MAP_W
    seg_w = bar_w / n_periods
    legend_items: list[str] = []

    for i, ft in enumerate(features):
        periodo = str(ft["properties"]["periodo"]).replace("hasta ", "≤ ")
        fill_c, stroke_c = colors[i]
        sx = bar_x + i * seg_w
        cx = sx + seg_w / 2.0
        legend_items.append(
            f'<g>'
            f'<rect x="{sx:.1f}" y="{bar_y}" width="{seg_w - 3:.1f}" height="18" '
            f'fill="{fill_c}" stroke="{stroke_c}" stroke-width="0.8" rx="2"/>'
            f'<text x="{cx:.1f}" y="{bar_y + 34}" font-size="11" font-weight="bold" '
            f'fill="#2a211b" text-anchor="middle">{html.escape(periodo)}</text>'
            f'</g>'
        )

    # Escala gráfica dentro del mapa (esquina inferior derecha)
    scale_km = spec["scale_km"]
    scale_px = scale_km * 1000.0 * scale
    scale_x = MAP_X + MAP_W - scale_px - 28
    scale_y = MAP_Y + MAP_H - 26
    half_label = f"{scale_km / 2:g} km"
    full_label = f"{scale_km:g} km"

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" style="background-color:#f8fafc; font-family:{FONT_FAMILY};">
  <defs>
    <filter id="shadow" x="-3%" y="-3%" width="106%" height="106%">
      <feDropShadow dx="0" dy="2" stdDeviation="3" flood-opacity="0.05"/>
    </filter>
    <clipPath id="map-clip">
      <rect x="{MAP_X}" y="{MAP_Y}" width="{MAP_W}" height="{MAP_H}" rx="8"/>
    </clipPath>
  </defs>

  <!-- Fondo sólido gris claro casi blanco para toda la lámina (elimina transparencia y evita fondos oscuros) -->
  <rect width="{WIDTH}" height="{HEIGHT}" fill="#f8fafc"/>

  <!-- Encabezado superior limpio -->
  <text x="{MAP_X}" y="42" font-size="11.5" font-weight="bold" fill="#64748b" letter-spacing="1">#30DAYMAPCHALLENGE · DÍA 03: POLYGONS</text>
  <text x="{MAP_X}" y="72" font-size="28" font-weight="bold" fill="#0f172a" letter-spacing="-0.5">{html.escape(spec["title"])}</text>
  <text x="{MAP_X}" y="94" font-size="13.5" fill="#475569">{html.escape(spec["subtitle"])}</text>

  <!-- Lienzo principal del mapa (gris claro moderno y neutro, sin tonos crema) -->
  <rect x="{MAP_X}" y="{MAP_Y}" width="{MAP_W}" height="{MAP_H}" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="1.2" rx="8" filter="url(#shadow)"/>

  <!-- Fondo territorial municipal -->
  <g id="territorial-fill" clip-path="url(#map-clip)">
    {"".join(b_fills)}
  </g>

  <!-- Polígonos de expansión urbana coloreados por periodo -->
  <g id="urban-polygons" clip-path="url(#map-clip)">
    {"".join(svg_polys)}
  </g>

  <!-- Delimitación territorial encima para lectura de bordes -->
  <g id="territorial-boundaries" clip-path="url(#map-clip)">
    {"".join(b_strokes)}
  </g>

  <!-- Norte y escala gráfica -->
  <g transform="translate({MAP_X + MAP_W - 36}, {MAP_Y + 42})">
    <circle cx="0" cy="-8" r="18" fill="#ffffff" fill-opacity="0.95" stroke="#e2e8f0" stroke-width="1"/>
    <polygon points="0,-20 5,-2 0,-6 -5,-2" fill="#0f172a"/>
    <text x="0" y="7" font-size="9.5" font-weight="bold" fill="#0f172a" text-anchor="middle">N</text>
  </g>

  <g transform="translate({scale_x:.1f}, {scale_y:.1f})">
    <rect x="-12" y="-22" width="{scale_px + 24:.1f}" height="32" rx="4" fill="#ffffff" fill-opacity="0.95" stroke="#e2e8f0" stroke-width="0.8"/>
    <line x1="0" y1="0" x2="{scale_px:.1f}" y2="0" stroke="#334155" stroke-width="2"/>
    <line x1="0" y1="-4" x2="0" y2="4" stroke="#334155" stroke-width="1.2"/>
    <line x1="{scale_px / 2:.1f}" y1="-3" x2="{scale_px / 2:.1f}" y2="3" stroke="#334155" stroke-width="1"/>
    <line x1="{scale_px:.1f}" y1="-4" x2="{scale_px:.1f}" y2="4" stroke="#334155" stroke-width="1.2"/>
    <text x="0" y="-8" font-size="10" fill="#334155" text-anchor="middle">0</text>
    <text x="{scale_px / 2:.1f}" y="-8" font-size="10" fill="#334155" text-anchor="middle">{half_label}</text>
    <text x="{scale_px:.1f}" y="-8" font-size="10" fill="#334155" text-anchor="middle">{full_label}</text>
  </g>

  <!-- Leyenda cronológica por periodo en el tiempo -->
  <text x="{MAP_X}" y="{ MAP_Y + MAP_H + 24 }" font-size="11" font-weight="bold" fill="#475569" letter-spacing="0.8">PERIODO DE EXPANSIÓN URBANA</text>
  <g transform="translate({MAP_X + MAP_W - 250}, {MAP_Y + MAP_H + 14})">
    <line x1="0" y1="6" x2="24" y2="6" stroke="#94a3b8" stroke-width="1.4" stroke-dasharray="5,4"/>
    <text x="32" y="10" font-size="11" fill="#64748b">Delimitación territorial (INEGI)</text>
  </g>
  <g id="period-legend">
    {"".join(legend_items)}
  </g>

  <!-- Pie de fuente -->
  <text x="{MAP_X}" y="{HEIGHT - 18}" font-size="10.5" fill="#64748b">Fuente: {html.escape(spec["source"])}</text>
  <text x="{MAP_X + MAP_W}" y="{HEIGHT - 18}" font-size="10.5" fill="#64748b" text-anchor="end">Coordenadas métricas locales · {lat0:.2f}° N, {abs(lon0):.2f}° O</text>
</svg>'''
    return svg


def _write_atomic(path: Path, content: str) -> None:
    staged = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=".map-", mode="w", encoding="utf-8", delete=False
        ) as handle:
            staged = Path(handle.name)
            handle.write(content)
        os.replace(staged, path)
    finally:
        if staged is not None and staged.exists():
            staged.unlink(missing_ok=True)


def render(raw_dir: Path, output_dir: Path) -> None:
    raw_chih = raw_dir / "chihuahua_crecimiento_1722_2005.geojson"
    if not raw_chih.exists():
        raise FileNotFoundError(f"Falta el archivo de datos raw: {raw_chih}")

    processed_dir = raw_dir.parent / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)

    rendered_svgs: dict[str, str] = {}
    cities_to_render = ["torreon", "cdmx", "gdl", "chihuahua"]

    for city in cities_to_render:
        geo_path = processed_dir / f"{city}.geojson"
        lim_path = processed_dir / f"limites_{city}.geojson"
        if not geo_path.exists():
            if city == "chihuahua":
                # Fallback directo en caso de invocarse sólo con raw_chih
                raw_feats = sorted(
                    json.loads(raw_chih.read_text(encoding="utf-8"))["features"],
                    key=lambda f: f["properties"]["Año_12__1"],
                )
                tmp_payload = {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "properties": {"periodo": str(f["properties"]["Año_12__1"]), "orden": i},
                            "geometry": f["geometry"],
                        }
                        for i, f in enumerate(raw_feats)
                    ],
                }
                processed_dir.mkdir(parents=True, exist_ok=True)
                geo_path.write_text(json.dumps(tmp_payload), encoding="utf-8")
            else:
                continue

        svg_str = render_city_svg(city, geo_path, lim_path if lim_path.exists() else None)
        rendered_svgs[city] = svg_str
        target_svg = output_dir / f"day03-{city}.svg"
        _write_atomic(target_svg, svg_str)
        target_png = output_dir / f"day03-{city}.png"
        for cmd in [
            ["/opt/homebrew/bin/rsvg-convert", "--background-color=white", str(target_svg), "-o", str(target_png)],
            ["rsvg-convert", "--background-color=white", str(target_svg), "-o", str(target_png)],
            ["magick", "-background", "white", "-flatten", str(target_svg), str(target_png)],
        ]:
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                break
            except Exception:
                pass

    # Mantener también el alias histórico para Chihuahua si se consulta directamente
    if "chihuahua" in rendered_svgs:
        _write_atomic(output_dir / "day03-chihuahua-expansion.svg", rendered_svgs["chihuahua"])
        ch_png = output_dir / "day03-chihuahua-expansion.png"
        try:
            subprocess.run(
                ["/opt/homebrew/bin/rsvg-convert", "--background-color=white",
                 str(output_dir / "day03-chihuahua-expansion.svg"), "-o", str(ch_png)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass

    # HTML interactivo con las tres ciudades solicitadas (Torreón, CDMX, GDL) + Chihuahua
    cards_html = "\n".join(
        f'<section class="card" id="{c}">{rendered_svgs[c]}</section>'
        for c in ["torreon", "cdmx", "gdl", "chihuahua"]
        if c in rendered_svgs
    )
    html_content = f'''<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Día 03: Polígonos · Expansión urbana por periodo (Torreón, CDMX, Guadalajara)</title>
  <style>
    body {{ margin: 0; padding: 32px 20px; background: #f8fafc; font-family: system-ui, sans-serif; }}
    .grid {{ max-width: 1120px; margin: 0 auto; display: flex; flex-direction: column; gap: 36px; }}
    .card {{ background: #ffffff; box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06); border: 1px solid #e2e8f0; border-radius: 10px; overflow: hidden; }}
    svg {{ display: block; width: 100%; height: auto; }}
  </style>
</head>
<body>
  <main class="grid">
    {cards_html}
  </main>
</body>
</html>'''
    _write_atomic(output_dir / "day03-expansion-urbana.html", html_content)


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
