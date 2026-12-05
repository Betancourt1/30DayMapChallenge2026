"""Day 23 — Olor: Dónde huele más a petricor en México.

Renders a true full-bleed (edge-to-edge) editorial map of Mexico's 5-year
(2021–2025) annual petrichor event climatology derived from NOAA PSL CPC
Global Unified daily precipitation and maximum temperature (0.5°), projected
in Mexico Lambert Conformal Conic (EPSG:6372).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = [
    "Helvetica Neue",
    "Avenir Next",
    "Arial",
    "DejaVu Sans",
]
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import BoundaryNorm, ListedColormap
import numpy as np
from pyproj import Transformer
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt
from shapely import contains_xy
from shapely.geometry import MultiPolygon, Polygon

DAY_DIR = Path(__file__).resolve().parent
RAW_DIR = DAY_DIR / "data" / "raw"
PROCESSED_DIR = DAY_DIR / "data" / "processed"
OUTPUT_DIR = DAY_DIR / "output"

MEX_CRS = "EPSG:6372"  # Mexico ITRF2008 / Lambert Conformal Conic

# Monochrome black & white chrome — only the petrichor symbology carries color
WHITE = "#FFFFFF"
BLACK = "#000000"
BG_COLOR = WHITE
OCEAN_COLOR = WHITE
NEIGHBOR_FILL = WHITE
NEIGHBOR_EDGE = BLACK
STATE_EDGE = WHITE
COAST_EDGE = BLACK
TEXT_DARK = BLACK
TEXT_MUTED = BLACK
TEXT_LIGHT = BLACK
ACCENT_TEAL = BLACK

# 6 discrete 3-day bands (3–6, 6–9, 9–12, 12–15, 15–18, 18–21 días/año)
LEVELS = [3, 6, 9, 12, 15, 18, 21]
PETRICHOR_CMAP = ListedColormap(
    [
        "#EFE3C6",  # 3–6: dry sand
        "#DFBF87",  # 6–9: warm ochre
        "#B9BD82",  # 9–12: dry sage
        "#73A582",  # 12–15: damp moss
        "#327B7B",  # 15–18: rain teal
        "#133F4D",  # 18–21: deep geosmin slate-teal
    ],
    name="petrichor_mex_steps",
)

# Curated map cities: (exact NE name, state substring, display label, dx_pt, dy_pt, ha, va, highlight)
MAP_CITIES = [
    ("Tampico", "Tamaulipas", "Tampico", 9, 5, "left", "bottom", True),
    ("Cancún", "Quintana Roo", "Cancún", 4, 9, "center", "bottom", True),
    ("Mérida", "Yucatán", "Mérida", -9, 7, "right", "bottom", True),
    ("Monterrey", "Nuevo León", "Monterrey", -9, 6, "right", "bottom", False),
    ("Mexico City", "Distrito Federal", "CDMX", -10, -2, "right", "top", False),
    ("Oaxaca", "Oaxaca", "Oaxaca", -9, -8, "right", "top", False),
    ("Villahermosa", "Tabasco", "Villahermosa", 9, -8, "left", "top", False),
    ("Guadalajara", "Jalisco", "Guadalajara", -10, -5, "right", "top", False),
    ("Tepic", "Nayarit", "Tepic", -10, 4, "right", "bottom", True),
    ("Acapulco", "Guerrero", "Acapulco", -9, -8, "right", "top", False),
    ("Tijuana", "Baja California", "Tijuana", -9, 4, "right", "bottom", False),
    ("Mexicali", "Baja California", "Mexicali", 9, 4, "left", "bottom", False),
    ("Hermosillo", "Sonora", "Hermosillo", 9, 3, "left", "bottom", False),
    ("Ciudad Juárez", "Chihuahua", "Cd. Juárez", 9, 4, "left", "bottom", False),
]


def _polygon_to_mpl_path(geom: Polygon | MultiPolygon) -> MplPath:
    """Convert a Shapely Polygon or MultiPolygon into a Matplotlib Path for clipping."""
    polys = [geom] if isinstance(geom, Polygon) else list(geom.geoms)
    verts = []
    codes = []
    for poly in polys:
        for ring in [poly.exterior, *poly.interiors]:
            coords = np.asarray(ring.coords, dtype=float)
            if len(coords) < 3:
                continue
            verts.append(coords)
            ring_codes = np.full(len(coords), MplPath.LINETO, dtype=np.uint8)
            ring_codes[0] = MplPath.MOVETO
            ring_codes[-1] = MplPath.CLOSEPOLY
            codes.append(ring_codes)
    return MplPath(np.vstack(verts), np.concatenate(codes))


def _fill_nearest(arr: np.ndarray) -> np.ndarray:
    mask = ~np.isfinite(arr)
    if not np.any(mask):
        return arr.copy()
    _, idx = distance_transform_edt(mask, return_indices=True)
    return arr[tuple(idx)]


def _find_city(cities: list[dict], name: str, state_sub: str) -> dict:
    for c in cities:
        if c["name"] == name and state_sub.lower() in c["state"].lower():
            return c
    raise KeyError(f"City not found: {name} ({state_sub})")


def _halo(width: float = 3.2, color: str = BG_COLOR, alpha: float = 0.92):
    return [pe.withStroke(linewidth=width, foreground=color, alpha=alpha)]


def render(raw_dir: Path = RAW_DIR, output_dir: Path = OUTPUT_DIR) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    npz = np.load(PROCESSED_DIR / "mexico_petrichor_grid.npz")
    with open(PROCESSED_DIR / "mexico_petrichor_summary.json", encoding="utf-8") as f:
        summary = json.load(f)

    lats = npz["lats"]
    lons = npz["lons"]
    annual_pet = npz["annual_petrichor"]

    # Load Natural Earth 10m admin-1 states
    states_all = gpd.read_file(f"zip://{raw_dir / 'ne_10m_admin_1_states_provinces.zip'}")
    mex_states = states_all[states_all["adm0_a3"] == "MEX"].to_crs(MEX_CRS)
    neighbors = states_all[
        states_all["adm0_a3"].isin(["USA", "GTM", "BLZ", "CUB", "HND", "SLV", "NIC"])
    ].to_crs(MEX_CRS)

    mex_union = mex_states.union_all()
    minx, miny, maxx, maxy = mex_union.bounds

    # True full-bleed figure: 14.4 x 9.6 in (3:2) at 240 DPI -> 3456 x 2304 px
    fig_w, fig_h = 14.4, 9.6
    target_aspect = fig_w / fig_h

    pad_x_left = (maxx - minx) * 0.085
    pad_x_right = (maxx - minx) * 0.095
    pad_y_top = (maxy - miny) * 0.085
    pad_y_bot = (maxy - miny) * 0.095

    x0, x1 = minx - pad_x_left, maxx + pad_x_right
    y0, y1 = miny - pad_y_bot, maxy + pad_y_top
    cur_w, cur_h = x1 - x0, y1 - y0
    if cur_w / cur_h < target_aspect:
        extra_w = (cur_h * target_aspect - cur_w) / 2.0
        x0 -= extra_w
        x1 += extra_w
    else:
        extra_h = (cur_w / target_aspect - cur_h) / 2.0
        y0 -= extra_h
        y1 += extra_h
    xlim = (x0, x1)
    ylim = (y0, y1)

    # Interpolate 0.5° grid smoothly onto a high-res projected grid
    pet_filled = _fill_nearest(annual_pet)
    if lats[0] > lats[-1]:
        lats_asc = lats[::-1]
        pet_asc = pet_filled[::-1, :]
    else:
        lats_asc = lats
        pet_asc = pet_filled

    interp = RegularGridInterpolator(
        (lats_asc, lons),
        pet_asc,
        method="cubic",
        bounds_error=False,
        fill_value=np.nan,
    )

    # Build a crisp 20 km x 20 km metric grid in EPSG:6372
    cell_m = 20_000.0
    gx0 = np.floor(minx / cell_m) * cell_m
    gx1 = np.ceil(maxx / cell_m) * cell_m
    gy0 = np.floor(miny / cell_m) * cell_m
    gy1 = np.ceil(maxy / cell_m) * cell_m

    xs = np.arange(gx0, gx1, cell_m)
    ys = np.arange(gy0, gy1, cell_m)
    cx_grid, cy_grid = np.meshgrid(xs + cell_m * 0.5, ys + cell_m * 0.5)
    cx_flat = cx_grid.ravel()
    cy_flat = cy_grid.ravel()

    # Keep 20x20 km cells whose center lies inside Mexico
    in_mex_mask = contains_xy(mex_union, cx_flat, cy_flat)
    cx_in = cx_flat[in_mex_mask]
    cy_in = cy_flat[in_mex_mask]

    to_wgs = Transformer.from_crs(MEX_CRS, "EPSG:4326", always_xy=True)
    to_mex = Transformer.from_crs("EPSG:4326", MEX_CRS, always_xy=True)
    cell_lon, cell_lat = to_wgs.transform(cx_in, cy_in)
    cell_vals = interp(np.column_stack([cell_lat, cell_lon]))
    cell_vals = np.clip(cell_vals, LEVELS[0], LEVELS[-1])

    # Build square polygons for PolyCollection
    half = cell_m * 0.5
    x_l = cx_in - half
    x_r = cx_in + half
    y_b = cy_in - half
    y_t = cy_in + half
    verts = np.stack(
        [
            np.column_stack([x_l, y_b]),
            np.column_stack([x_r, y_b]),
            np.column_stack([x_r, y_t]),
            np.column_stack([x_l, y_t]),
        ],
        axis=1,
    )

    fig = plt.figure(figsize=(fig_w, fig_h), dpi=240, facecolor=OCEAN_COLOR)

    # Edge-to-edge map axes occupying 100% of the canvas
    ax_map = fig.add_axes([0.0, 0.0, 1.0, 1.0], facecolor=OCEAN_COLOR)
    ax_map.set_xlim(xlim)
    ax_map.set_ylim(ylim)
    ax_map.set_aspect("equal", adjustable="box")
    for spine in ax_map.spines.values():
        spine.set_visible(False)
    ax_map.set_xticks([])
    ax_map.set_yticks([])

    # Subtle graticule in WGS84 projected to EPSG:6372
    for lon_g in range(-125, -75, 5):
        glats = np.linspace(8, 40, 160)
        glons = np.full_like(glats, float(lon_g))
        px, py = to_mex.transform(glons, glats)
        ax_map.plot(px, py, color=BLACK, alpha=0.08, lw=0.5, ls=":", zorder=1)
    for lat_g in range(10, 40, 5):
        glons = np.linspace(-125, -75, 160)
        glats = np.full_like(glons, float(lat_g))
        px, py = to_mex.transform(glons, glats)
        ax_map.plot(px, py, color=BLACK, alpha=0.08, lw=0.5, ls=":", zorder=1)

    # Neighboring countries (white fill, delicate black outline)
    neighbors.dissolve(by="adm0_a3").plot(
        ax=ax_map,
        facecolor=NEIGHBOR_FILL,
        edgecolor=NEIGHBOR_EDGE,
        linewidth=0.6,
        alpha=0.22,
        zorder=2,
    )

    # 20x20 km discrete square mosaic over Mexico (no cell outlines)
    norm = BoundaryNorm(LEVELS, ncolors=PETRICHOR_CMAP.N, clip=True)
    pc = PolyCollection(
        verts,
        cmap=PETRICHOR_CMAP,
        norm=norm,
        edgecolors="face",
        linewidths=0.15,
        antialiased=False,
        zorder=3,
    )
    pc.set_array(cell_vals)
    ax_map.add_collection(pc)

    # Subtle state borders and crisp national outline over the 20x20 km grid
    mex_states.plot(
        ax=ax_map,
        facecolor="none",
        edgecolor=BLACK,
        linewidth=0.45,
        alpha=0.28,
        zorder=4,
    )
    gpd.GeoSeries([mex_union], crs=MEX_CRS).boundary.plot(
        ax=ax_map,
        color=COAST_EDGE,
        linewidth=0.85,
        alpha=0.75,
        zorder=5,
    )
    ax_map.set_xlabel("")
    ax_map.set_ylabel("")

    # Subtle ocean labels
    for lbl, lon_l, lat_l in [
        ("GOLFO DE MÉXICO", -93.4, 24.1),
        ("OCÉANO PACÍFICO", -111.5, 18.0),
        ("MAR CARIBE", -85.4, 19.2),
    ]:
        ox, oy = to_mex.transform(lon_l, lat_l)
        ax_map.text(
            ox,
            oy,
            lbl,
            fontsize=8.2,
            color=BLACK,
            alpha=0.32,
            fontstyle="italic",
            ha="center",
            va="center",
            zorder=4,
        )

    # Curated cities on map
    all_cities = summary["cities_all"]
    for name, st_sub, label, dx, dy, ha, va, is_hi in MAP_CITIES:
        c = _find_city(all_cities, name, st_sub)
        cx, cy = to_mex.transform(c["lon"], c["lat"])
        val = c["petrichor_days_yr"]

        if is_hi:
            ax_map.scatter(
                cx,
                cy,
                s=46,
                facecolor=BG_COLOR,
                edgecolor=TEXT_DARK,
                linewidth=1.45,
                zorder=8,
            )
            ax_map.scatter(cx, cy, s=11, facecolor=TEXT_DARK, edgecolor="none", zorder=9)
        else:
            ax_map.scatter(
                cx,
                cy,
                s=28,
                facecolor=BG_COLOR,
                edgecolor=TEXT_DARK,
                linewidth=1.05,
                zorder=7,
            )

        txt = f"{label}  {val:.1f}"
        ax_map.annotate(
            txt,
            xy=(cx, cy),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=9.6 if is_hi else 8.7,
            fontweight="bold" if is_hi else "normal",
            color=TEXT_DARK,
            ha=ha,
            va=va,
            path_effects=_halo(3.3, BG_COLOR, 0.92),
            zorder=10,
        )

    # Two concise editorial annotations on the ocean space explaining the physical contrast
    g_x, g_y = to_mex.transform(-92.8, 26.3)
    ax_map.text(
        g_x,
        g_y,
        "Vertiente del Golfo y Noreste\n"
        "Lluvias intermitentes todo el año\n"
        "(tormentas de verano + nortes)\n"
        "separadas por días secos cálidos.",
        fontsize=8.6,
        color=BLACK,
        ha="center",
        va="center",
        linespacing=1.36,
        bbox=dict(
            boxstyle="round,pad=0.52",
            facecolor=WHITE,
            edgecolor=BLACK,
            linewidth=0.75,
            alpha=0.96,
        ),
        zorder=9,
    )

    p_x, p_y = to_mex.transform(-112.4, 20.8)
    ax_map.text(
        p_x,
        p_y,
        "Occidente y Pacífico\n"
        "Monzón concentrado: meses sin lluvia\n"
        "seguidos de lluvias casi diarias,\n"
        "con pocas ventanas de transición.",
        fontsize=8.6,
        color=BLACK,
        ha="center",
        va="center",
        linespacing=1.36,
        bbox=dict(
            boxstyle="round,pad=0.52",
            facecolor=WHITE,
            edgecolor=BLACK,
            linewidth=0.75,
            alpha=0.96,
        ),
        zorder=9,
    )

    # Floating Header — top-right over US / northern Gulf negative space
    fig.text(
        0.968,
        0.942,
        "30 DAY MAP CHALLENGE  ·  DÍA 23: OLOR",
        fontsize=9.0,
        fontweight="bold",
        color=BLACK,
        ha="right",
        va="top",
        path_effects=_halo(3.2, WHITE, 0.95),
    )
    fig.text(
        0.968,
        0.916,
        "Dónde huele más a petricor\nen México",
        fontsize=25.0,
        fontweight="bold",
        color=BLACK,
        ha="right",
        va="top",
        linespacing=1.08,
        path_effects=_halo(4.0, WHITE, 0.95),
    )
    fig.text(
        0.968,
        0.822,
        "Promedio anual de días con lluvia ligera a moderada (1–20 mm)\n"
        "tras al menos 4 días secos y temperatura ≥ 12 °C  ·  NOAA CPC (2021–2025)",
        fontsize=9.8,
        color=BLACK,
        alpha=0.72,
        ha="right",
        va="top",
        linespacing=1.35,
        path_effects=_halo(3.2, WHITE, 0.95),
    )

    # Floating Colorbar + Sources — bottom-left over vast empty Pacific Ocean
    cax = fig.add_axes([0.036, 0.095, 0.295, 0.020])
    cb = fig.colorbar(
        pc,
        cax=cax,
        orientation="horizontal",
        boundaries=LEVELS,
        ticks=LEVELS,
        drawedges=True,
    )
    cb.outline.set_edgecolor(BLACK)
    cb.outline.set_linewidth(0.75)
    cb.dividers.set_color(BLACK)
    cb.dividers.set_linewidth(0.6)
    cb.set_ticklabels([str(v) for v in LEVELS[:-1]] + [f"{LEVELS[-1]} días/año"])
    cb.ax.tick_params(labelsize=8.6, colors=BLACK, length=3.5, pad=3)
    cb.ax.set_title(
        "Días con condiciones de petricor al año",
        fontsize=9.6,
        fontweight="bold",
        color=BLACK,
        loc="left",
        pad=7,
    )

    fig.text(
        0.036,
        0.052,
        "Proxy meteorológico basado en Joung & Buie (2015): lluvia ligera sobre suelo seco libera aerosoles de geosmina; "
        "aguaceros continuos saturan el suelo (r = 0.29 vs. lluvia anual).",
        fontsize=7.7,
        color=BLACK,
        alpha=0.72,
        ha="left",
        va="top",
        path_effects=_halo(2.4, WHITE, 0.95),
    )
    fig.text(
        0.036,
        0.031,
        "Fuentes: NOAA PSL CPC Global Unified Daily Precip & Tmax (0.5°, 2021–2025, remuestreado a malla de 20×20 km) · "
        "Natural Earth 10m · Proyección: EPSG:6372 (México LCC).",
        fontsize=7.5,
        color=BLACK,
        alpha=0.58,
        ha="left",
        va="top",
        path_effects=_halo(2.4, WHITE, 0.95),
    )

    out_path = output_dir / "day23-mexico-petricor.png"
    fig.savefig(out_path, dpi=240, facecolor=OCEAN_COLOR)
    plt.close(fig)
    print(f"Rendered {out_path}")
    return out_path


if __name__ == "__main__":
    if "--check" in sys.argv:
        req = [
            PROCESSED_DIR / "mexico_petrichor_grid.npz",
            PROCESSED_DIR / "mexico_petrichor_summary.json",
            RAW_DIR / "ne_10m_admin_1_states_provinces.zip",
        ]
        missing = [str(p) for p in req if not p.exists()]
        if missing:
            print("Missing required files:", ", ".join(missing), file=sys.stderr)
            sys.exit(1)
        print("All required inputs present.")
        sys.exit(0)
    render()
