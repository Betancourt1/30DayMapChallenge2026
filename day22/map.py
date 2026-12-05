"""Day 22 — Proyección Acimutal Equicosto (Azimuthal Equicost Projection).

Five global hubs on a shared USD radial scale: bearing from the origin is preserved,
while radial distance is warped by a smooth spherical RBF field fitted to real
round-trip economy airfares.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import runpy
import zipfile

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = ["Helvetica Neue", "Avenir Next", "Arial", "DejaVu Sans"]
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Circle, FancyBboxPatch
import numpy as np
from scipy.interpolate import RBFInterpolator
from shapely.geometry import MultiPolygon, Polygon

DAY_DIR = Path(__file__).resolve().parent
FARES_PATH = DAY_DIR / "data" / "processed" / "flight_fares.json"

# Shared radial scale across all 5 hubs (USD, round-trip economy)
MAX_RADIUS_USD = 2300.0
RINGS_USD = [500, 1000, 1500, 2000]
ORIGIN_TAPER_DEG = 4.5       # smooth taper so r(origin) = 0 without a center hole
ANTIPODE_CUTOFF_DEG = 166.0  # avoid antipodal wrap-around artifacts
GATEWAY_MIN_SEP_KM = 650.0   # spatial clustering radius to keep cheapest regional gateway
RBF_SMOOTHING = 0.015

# Editorial palette
BG_COLOR = "#F6F3EC"
OCEAN_COLOR = "#E7ECEE"
OCEAN_EDGE = "#B6C2C7"
LAND_FILL = "#C5D0BF"
LAND_EDGE = "#73836E"
GRATICULE_COLOR = "#8C9CA3"
RING_COLOR = "#8E999E"
TEXT_DARK = "#1E2428"
TEXT_MUTED = "#5A656B"
ACCENT_ORIGIN = "#B83A2D"

COST_EFF_CMAP = LinearSegmentedColormap.from_list(
    "cost_eff",
    ["#0E7C7B", "#3EA89F", "#E3B23C", "#D96B27", "#A82424"],
)

# Curated cities to annotate per hub (exact city names from Kayak dataset, with display label)
HIGHLIGHT_CITIES: dict[str, list[tuple[str, str]]] = {
    "LON": [
        ("Madrid", "Madrid"),
        ("New York", "Nueva York"),
        ("Bangkok", "Bangkok"),
        ("Hong Kong", "Hong Kong"),
        ("Cairo", "El Cairo"),
        ("Nairobi", "Nairobi"),
        ("Mexico City", "CDMX"),
    ],
    "MEX": [
        ("Los Angeles", "Los Ángeles"),
        ("New York", "Nueva York"),
        ("Madrid", "Madrid"),
        ("Buenos Aires", "Buenos Aires"),
        ("Zurich", "Zúrich"),
        ("Lima", "Lima"),
        ("Tokyo", "Tokio"),
    ],
    "DEL": [
        ("Bangkok", "Bangkok"),
        ("Paris", "París"),
        ("Tokyo", "Tokio"),
        ("Nairobi", "Nairobi"),
        ("London", "Londres"),
        ("New York", "Nueva York"),
        ("Sydney", "Sídney"),
    ],
    "NBO": [
        ("Johannesburg", "Johannesburgo"),
        ("Cairo", "El Cairo"),
        ("New Delhi", "Nueva Delhi"),
        ("Rome", "Roma"),
        ("London", "Londres"),
        ("Accra", "Acra"),
        ("New York", "Nueva York"),
    ],
    "EZE": [
        ("Bogotá", "Bogotá"),
        ("Miami", "Miami"),
        ("Mexico City", "CDMX"),
        ("Madrid", "Madrid"),
        ("New York", "Nueva York"),
        ("Paris", "París"),
        ("Tokyo", "Tokio"),
    ],
}

# Extended callouts for standalone single-city posters (larger canvas)
SINGLE_HIGHLIGHT_CITIES: dict[str, list[tuple[str, str]]] = {
    "LON": [
        ("Madrid", "Madrid"),
        ("Paris", "París"),
        ("New York", "Nueva York"),
        ("Cairo", "El Cairo"),
        ("Bangkok", "Bangkok"),
        ("Hong Kong", "Hong Kong"),
        ("Nairobi", "Nairobi"),
        ("Mexico City", "CDMX"),
        ("Tokyo", "Tokio"),
        ("Buenos Aires", "Buenos Aires"),
    ],
    "MEX": [
        ("Los Angeles", "Los Ángeles"),
        ("Miami", "Miami"),
        ("New York", "Nueva York"),
        ("Zurich", "Zúrich"),
        ("Madrid", "Madrid"),
        ("Buenos Aires", "Buenos Aires"),
        ("Lima", "Lima"),
        ("Santiago", "Santiago"),
        ("Tokyo", "Tokio"),
        ("Paris", "París"),
    ],
    "DEL": [
        ("Bangkok", "Bangkok"),
        ("Singapore", "Singapur"),
        ("Geneva", "Ginebra"),
        ("Paris", "París"),
        ("Cairo", "El Cairo"),
        ("Nairobi", "Nairobi"),
        ("Tokyo", "Tokio"),
        ("London", "Londres"),
        ("New York", "Nueva York"),
        ("Sydney", "Sídney"),
    ],
    "NBO": [
        ("Johannesburg", "Johannesburgo"),
        ("Cape Town", "Ciudad del Cabo"),
        ("Cairo", "El Cairo"),
        ("New Delhi", "Nueva Delhi"),
        ("Rome", "Roma"),
        ("London", "Londres"),
        ("Paris", "París"),
        ("Accra", "Acra"),
        ("New York", "Nueva York"),
        ("Bangkok", "Bangkok"),
    ],
    "EZE": [
        ("Santiago", "Santiago"),
        ("Lima", "Lima"),
        ("Bogotá", "Bogotá"),
        ("Miami", "Miami"),
        ("Mexico City", "CDMX"),
        ("New York", "Nueva York"),
        ("Madrid", "Madrid"),
        ("Paris", "París"),
        ("London", "Londres"),
        ("Tokyo", "Tokio"),
    ],
}


def latlon_to_xyz(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    lat_r = np.radians(lat)
    lon_r = np.radians(lon)
    return np.column_stack(
        [
            np.cos(lat_r) * np.cos(lon_r),
            np.cos(lat_r) * np.sin(lon_r),
            np.sin(lat_r),
        ]
    )


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def azimuth_and_distance(
    lat0: float, lon0: float, lats: np.ndarray, lons: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return (azimuth_rad_clockwise_from_north, angular_distance_rad)."""
    phi0 = math.radians(lat0)
    lam0 = math.radians(lon0)
    phi = np.radians(lats)
    lam = np.radians(lons)
    dlam = lam - lam0

    cos_c = np.sin(phi0) * np.sin(phi) + np.cos(phi0) * np.cos(phi) * np.cos(dlam)
    c = np.arccos(np.clip(cos_c, -1.0, 1.0))

    y = np.sin(dlam) * np.cos(phi)
    x = np.cos(phi0) * np.sin(phi) - np.sin(phi0) * np.cos(phi) * np.cos(dlam)
    theta = np.arctan2(y, x)  # clockwise from North: x_plot = r*sin(theta), y_plot = r*cos(theta)
    return theta, c


def clean_hub_destinations(hub: dict) -> list[dict]:
    """Deduplicate by city (keep cheapest valid fare) and drop <150 km / extreme outliers."""
    by_city: dict[tuple[str, str], dict] = {}
    for d in hub["destinations"]:
        km = haversine_km(hub["lat"], hub["lon"], d["lat"], d["lon"])
        price = float(d["price_usd"])
        if km < 150.0 or price <= 0 or price > 3200.0:
            continue
        key = (d["city"], d["country"])
        if key not in by_city or price < by_city[key]["price_usd"]:
            by_city[key] = {
                **d,
                "km": km,
                "usd_per_1000km": price / (km / 1000.0),
            }
    return list(by_city.values())


def select_regional_gateways(
    destinations: list[dict], min_sep_km: float = GATEWAY_MIN_SEP_KM
) -> list[dict]:
    """Select cheapest gateway city per ~650 km region so secondary airports don't inflate continents."""
    ordered = sorted(destinations, key=lambda d: d["price_usd"])
    gateways: list[dict] = []
    for d in ordered:
        if all(
            haversine_km(d["lat"], d["lon"], g["lat"], g["lon"]) >= min_sep_km
            for g in gateways
        ):
            gateways.append(d)
    return gateways


class AzimuthalEquicostProjection:
    """Unified spherical-RBF radial cost projection applied equally to land, graticules, and cities."""

    def __init__(self, lat0: float, lon0: float, destinations: list[dict]) -> None:
        self.lat0 = lat0
        self.lon0 = lon0
        self.gateways = select_regional_gateways(destinations)
        lats = np.array([d["lat"] for d in self.gateways], dtype=float)
        lons = np.array([d["lon"] for d in self.gateways], dtype=float)
        prices = np.array([d["price_usd"] for d in self.gateways], dtype=float)
        xyz = latlon_to_xyz(lats, lons)
        self.rbf = RBFInterpolator(
            xyz, prices, kernel="thin_plate_spline", smoothing=RBF_SMOOTHING
        )

    def project(self, lats: np.ndarray, lons: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Project (lats, lons) -> (x_usd, y_usd, angular_dist_deg)."""
        theta, c_rad = azimuth_and_distance(self.lat0, self.lon0, lats, lons)
        c_deg = np.degrees(c_rad)
        xyz = latlon_to_xyz(lats, lons)
        raw_cost = self.rbf(xyz)
        taper = 1.0 - np.exp(-c_deg / ORIGIN_TAPER_DEG)
        r = np.clip(raw_cost * taper, 0.0, MAX_RADIUS_USD * 1.15)
        x = r * np.sin(theta)
        y = r * np.cos(theta)
        return x, y, c_deg


def densify_ring(coords: np.ndarray, max_step_deg: float = 1.8) -> np.ndarray:
    """Densify a lon/lat coordinate ring so curved arcs warp smoothly."""
    out_lon: list[float] = []
    out_lat: list[float] = []
    n = len(coords)
    for i in range(n - 1):
        lon1, lat1 = coords[i]
        lon2, lat2 = coords[i + 1]
        dist = math.hypot(lon2 - lon1, lat2 - lat1)
        steps = max(1, int(math.ceil(dist / max_step_deg)))
        for s in range(steps):
            t = s / steps
            out_lon.append(lon1 + t * (lon2 - lon1))
            out_lat.append(lat1 + t * (lat2 - lat1))
    out_lon.append(coords[-1][0])
    out_lat.append(coords[-1][1])
    return np.column_stack([out_lon, out_lat])


def load_land_rings(raw_dir: Path) -> list[np.ndarray]:
    """Load Natural Earth 110m land rings (excluding Antarctica < -60 deg) and densify."""
    zip_path = raw_dir / "ne_110m_land.zip"
    gdf = gpd.read_file(f"zip://{zip_path}")
    rings: list[np.ndarray] = []
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            continue
        polys = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
        for poly in polys:
            if not isinstance(poly, Polygon):
                continue
            coords = np.asarray(poly.exterior.coords)
            # Exclude Antarctica (no scheduled commercial airfares, wraps antipode)
            if np.max(coords[:, 1]) < -60.0:
                continue
            rings.append(densify_ring(coords, max_step_deg=1.8))
    return rings


def build_graticule_lines() -> list[tuple[np.ndarray, np.ndarray]]:
    """Generate latitude/longitude graticule polylines (excluding polar caps > 75 deg / < -60 deg)."""
    lines: list[tuple[np.ndarray, np.ndarray]] = []
    # Parallels
    for lat in range(-60, 76, 30):
        lons = np.linspace(-180, 180, 181)
        lats = np.full_like(lons, float(lat))
        lines.append((lats, lons))
    # Meridians
    for lon in range(-180, 180, 30):
        lats = np.linspace(-60, 75, 91)
        lons = np.full_like(lats, float(lon))
        lines.append((lats, lons))
    return lines


def draw_hub_panel(
    ax: plt.Axes,
    hub: dict,
    destinations: list[dict],
    land_rings: list[np.ndarray],
    graticules: list[tuple[np.ndarray, np.ndarray]],
    norm_eff: Normalize,
    *,
    highlights: list[tuple[str, str]] | None = None,
    show_panel_header: bool = True,
    dot_size: float = 11.0,
    label_fontsize: float = 6.7,
    ring_fontsize: float = 6.8,
) -> None:
    proj = AzimuthalEquicostProjection(hub["lat"], hub["lon"], destinations)

    ax.set_aspect("equal")
    lim = MAX_RADIUS_USD * 1.07
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.axis("off")

    # Circular ocean clip disk
    disk = Circle(
        (0.0, 0.0),
        MAX_RADIUS_USD,
        facecolor=OCEAN_COLOR,
        edgecolor=OCEAN_EDGE,
        linewidth=1.2,
        zorder=1,
    )
    ax.add_patch(disk)

    # Warped graticules clipped to the disk
    grat_segments = []
    for glats, glons in graticules:
        gx, gy, gc = proj.project(glats, glons)
        # Split wherever angular distance approaches antipode or jump is large
        valid = gc < ANTIPODE_CUTOFF_DEG
        seg: list[tuple[float, float]] = []
        for idx in range(len(gx)):
            if valid[idx]:
                if seg and math.hypot(gx[idx] - seg[-1][0], gy[idx] - seg[-1][1]) > 500:
                    if len(seg) > 1:
                        grat_segments.append(seg)
                    seg = [(gx[idx], gy[idx])]
                else:
                    seg.append((gx[idx], gy[idx]))
            else:
                if len(seg) > 1:
                    grat_segments.append(seg)
                seg = []
        if len(seg) > 1:
            grat_segments.append(seg)

    lc = LineCollection(
        grat_segments,
        colors=GRATICULE_COLOR,
        linewidths=0.45,
        alpha=0.28,
        zorder=2,
    )
    lc.set_clip_path(disk)
    ax.add_collection(lc)

    # Warped land polygons clipped to disk
    warped_polys = []
    for ring in land_rings:
        rx, ry, rc = proj.project(ring[:, 1], ring[:, 0])
        if np.any(rc > ANTIPODE_CUTOFF_DEG):
            # Skip rings crossing directly through the antipode singularity
            if np.mean(rc > ANTIPODE_CUTOFF_DEG) > 0.15:
                continue
        # Guard against huge single-segment jumps
        diffs = np.hypot(np.diff(rx), np.diff(ry))
        if np.max(diffs) > 950.0:
            continue
        warped_polys.append(np.column_stack([rx, ry]))

    pc = PolyCollection(
        warped_polys,
        facecolors=LAND_FILL,
        edgecolors=LAND_EDGE,
        linewidths=0.45,
        alpha=0.92,
        zorder=3,
    )
    pc.set_clip_path(disk)
    ax.add_collection(pc)

    # Concentric USD cost rings
    ring_label_ang = math.radians(34)
    placed_boxes: list[tuple[float, float]] = [(0.0, 0.0)]
    for r_usd in RINGS_USD:
        ring_patch = Circle(
            (0.0, 0.0),
            r_usd,
            facecolor="none",
            edgecolor=RING_COLOR,
            linewidth=0.75,
            linestyle=(0, (3, 3)),
            alpha=0.65,
            zorder=4,
        )
        ax.add_patch(ring_patch)
        lx = r_usd * math.sin(ring_label_ang)
        ly = r_usd * math.cos(ring_label_ang)
        placed_boxes.append((lx, ly))
        ax.text(
            lx,
            ly,
            f"${r_usd:,}",
            fontsize=ring_fontsize,
            color="#4C585E",
            ha="center",
            va="center",
            zorder=8,
            bbox=dict(boxstyle="round,pad=0.14", fc=OCEAN_COLOR, ec="none", alpha=0.85),
        )

    # Cardinal compass ticks outside rim
    for label, ang_deg in [("N", 0), ("E", 90), ("S", 180), ("O", 270)]:
        a = math.radians(ang_deg)
        ax.text(
            (MAX_RADIUS_USD + 88) * math.sin(a),
            (MAX_RADIUS_USD + 88) * math.cos(a),
            label,
            fontsize=ring_fontsize + 0.4,
            fontweight="bold",
            color=TEXT_MUTED,
            ha="center",
            va="center",
            zorder=6,
        )

    # Plot regional gateway cities using the EXACT SAME projection, colored by actual fare (USD)
    gws = proj.gateways
    dlats = np.array([d["lat"] for d in gws], dtype=float)
    dlons = np.array([d["lon"] for d in gws], dtype=float)
    dprices = np.array([d["price_usd"] for d in gws], dtype=float)
    dx_all, dy_all, dc_all = proj.project(dlats, dlons)
    dr_all = np.hypot(dx_all, dy_all)

    in_bounds = (dr_all <= MAX_RADIUS_USD) & (dc_all < ANTIPODE_CUTOFF_DEG)
    sc = ax.scatter(
        dx_all[in_bounds],
        dy_all[in_bounds],
        c=dprices[in_bounds],
        cmap=COST_EFF_CMAP,
        norm=norm_eff,
        s=dot_size * 1.15,
        alpha=0.82,
        edgecolors="white",
        linewidths=0.35,
        zorder=5,
    )
    sc.set_clip_path(disk)

    # Origin marker at (0, 0)
    ax.scatter(
        [0.0],
        [0.0],
        s=dot_size * 5.2,
        color=ACCENT_ORIGIN,
        edgecolors="white",
        linewidths=1.5,
        zorder=10,
    )

    # Highlighted callout cities projected with the EXACT SAME function (always on their territory)
    # When multiple cities share a name (e.g., Sydney, Australia vs. Sydney, Canada), keep the cheapest hub.
    by_name: dict[str, dict] = {}
    for d in sorted(destinations, key=lambda x: x["price_usd"]):
        by_name.setdefault(d["city"], d)
    city_list = highlights if highlights is not None else HIGHLIGHT_CITIES.get(hub["code"], [])
    box_w = 460 if not show_panel_header else 520
    box_h = 235 if not show_panel_header else 265
    for raw_name, disp_name in city_list:
        rec = by_name.get(raw_name)
        if not rec:
            continue
        px_arr, py_arr, pc_arr = proj.project(
            np.array([rec["lat"]]), np.array([rec["lon"]])
        )
        px, py, pc_deg = float(px_arr[0]), float(py_arr[0]), float(pc_arr[0])
        if math.hypot(px, py) > MAX_RADIUS_USD * 0.98 or pc_deg >= ANTIPODE_CUTOFF_DEG:
            continue

        ax.scatter(
            [px],
            [py],
            s=dot_size * 2.5,
            color=COST_EFF_CMAP(norm_eff(rec["price_usd"])),
            edgecolors=TEXT_DARK,
            linewidths=0.85,
            zorder=9,
        )

        # Search candidate offsets around the point to avoid overlapping any box or ring label
        base_ang = math.atan2(py, px) if (px != 0 or py != 0) else 0.0
        best_pos = (px + 220 * math.cos(base_ang), py + 220 * math.sin(base_ang))
        found_clean = False
        for dist_off in (200, 300, 410, 530):
            for deg_delta in (0, 28, -28, 58, -58, 92, -92, 130, -130, 170):
                ang = base_ang + math.radians(deg_delta)
                cx = px + dist_off * math.cos(ang)
                cy = py + dist_off * math.sin(ang)
                if math.hypot(cx, cy) > MAX_RADIUS_USD * 0.91:
                    continue
                conflict = any(
                    abs(cx - ox) < box_w and abs(cy - oy) < box_h for ox, oy in placed_boxes
                )
                if not conflict:
                    best_pos = (cx, cy)
                    found_clean = True
                    break
            if found_clean:
                break

        tx, ty = best_pos
        placed_boxes.append((tx, ty))
        ax.annotate(
            f"{disp_name}\n${int(round(rec['price_usd'])):,}",
            xy=(px, py),
            xytext=(tx, ty),
            fontsize=label_fontsize,
            fontweight="bold",
            color=TEXT_DARK,
            ha="center",
            va="center",
            linespacing=1.08,
            zorder=11,
            arrowprops=dict(arrowstyle="-", color="#455056", lw=0.7, shrinkA=2, shrinkB=2),
            bbox=dict(
                boxstyle="round,pad=0.22",
                fc="#FCFBF7",
                ec="#C5BFB2",
                lw=0.6,
                alpha=0.95,
            ),
        )

    if show_panel_header:
        prices_arr = np.array([d["price_usd"] for d in destinations])
        med = float(np.median(prices_arr))
        p10 = float(np.percentile(prices_arr, 10))
        ax.text(
            0.0,
            MAX_RADIUS_USD * 1.155,
            f"{hub['city']} ({hub['code']})",
            fontsize=12.8,
            fontweight="bold",
            color=TEXT_DARK,
            ha="center",
            va="bottom",
        )
        ax.text(
            0.0,
            MAX_RADIUS_USD * 1.095,
            f"Mediana: ${med:,.0f}  ·  10% más barato: ≤ ${p10:,.0f}  ·  n = {len(destinations)} ciudades",
            fontsize=7.6,
            color=TEXT_MUTED,
            ha="center",
            va="bottom",
        )


def draw_summary_panel(
    ax: plt.Axes,
    hubs_clean: list[tuple[dict, list[dict]]],
    norm_eff: Normalize,
) -> None:
    """Sixth panel: projection anatomy, color scale, and inequality comparison."""
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")

    card = FancyBboxPatch(
        (0.25, 0.25),
        9.5,
        9.5,
        boxstyle="round,pad=0.18,rounding_size=0.25",
        facecolor="#EFECE3",
        edgecolor="#D2CCC0",
        linewidth=1.0,
    )
    ax.add_patch(card)

    ax.text(
        0.75,
        9.42,
        "Cómo funciona esta proyección",
        fontsize=11.5,
        fontweight="bold",
        color=TEXT_DARK,
        va="top",
    )
    explanation = (
        "Cada disco redefine la distancia desde una ciudad de origen:\n"
        "en lugar de kilómetros, el mapa mide lo que cuesta llegar\n"
        "en avión. Así, el tamaño del planeta cambia según el lugar\n"
        "desde donde se despega:\n"
        "  • Ángulo (θ): rumbo geográfico verdadero desde el origen.\n"
        "  • Radio (r): costo real de un vuelo redondo (USD), con\n"
        "    escala idéntica en los 5 discos (borde = $2,300 USD).\n"
        "  • Continentes, retícula y ciudades: proyectados con una\n"
        "    misma superficie ajustada al hub más barato por región."
    )
    ax.text(
        0.75,
        8.86,
        explanation,
        fontsize=7.85,
        color="#333C40",
        va="top",
        linespacing=1.34,
    )

    # Mini inequality comparison chart: p10, median, p90 across the 5 hubs
    ax.text(
        0.75,
        5.12,
        "Brecha de acceso: rango de tarifas (p10 · mediana · p90)",
        fontsize=8.6,
        fontweight="bold",
        color=TEXT_DARK,
        va="top",
    )

    short_labels = {
        "LON": "LON · Londres",
        "DEL": "DEL · N. Delhi",
        "MEX": "MEX · CDMX",
        "EZE": "EZE · B. Aires",
        "NBO": "NBO · Nairobi",
    }
    bar_left = 2.85
    bar_right = 9.10
    max_bar_usd = 2500.0

    # Vertical grid lines for mini chart
    for val in [0, 500, 1000, 1500, 2000]:
        vx = bar_left + (val / max_bar_usd) * (bar_right - bar_left)
        ax.plot([vx, vx], [2.28, 4.55], color="#C8C2B6", lw=0.6, ls="--", zorder=1)
        ax.text(vx, 2.14, f"${val:,}", fontsize=6.6, color=TEXT_MUTED, ha="center", va="top")

    # Sort by p10 ascending to make the inequality gradient unmistakable
    ordered = sorted(
        hubs_clean,
        key=lambda item: float(np.percentile([d["price_usd"] for d in item[1]], 10)),
    )
    y_positions = np.linspace(4.28, 2.52, len(ordered))
    for y_pos, (hub, dests) in zip(y_positions, ordered):
        arr = np.array([d["price_usd"] for d in dests])
        p10, med, p90 = np.percentile(arr, [10, 50, 90])
        x10 = bar_left + (min(p10, max_bar_usd) / max_bar_usd) * (bar_right - bar_left)
        x50 = bar_left + (min(med, max_bar_usd) / max_bar_usd) * (bar_right - bar_left)
        x90 = bar_left + (min(p90, max_bar_usd) / max_bar_usd) * (bar_right - bar_left)

        ax.text(
            bar_left - 0.16,
            y_pos,
            short_labels.get(hub["code"], hub["code"]),
            fontsize=7.5,
            fontweight="bold",
            color=TEXT_DARK,
            ha="right",
            va="center",
        )
        ax.plot([x10, x90], [y_pos, y_pos], color="#9AA6AC", lw=3.0, solid_capstyle="round", zorder=2)
        ax.scatter([x10], [y_pos], s=26, color="#0E7C7B", zorder=4)
        ax.scatter([x50], [y_pos], s=36, color=ACCENT_ORIGIN, edgecolors="white", lw=0.7, zorder=5)
        ax.text(x10, y_pos + 0.14, f"${p10:.0f}", fontsize=6.2, color="#0E7C7B", ha="center", va="bottom")
        ax.text(x50, y_pos + 0.14, f"${med:.0f}", fontsize=6.4, fontweight="bold", color=ACCENT_ORIGIN, ha="center", va="bottom")

    # Colorbar legend for city dots (round-trip fare in USD)
    ax.text(
        0.75,
        1.72,
        "Color de cada hub destino: tarifa de vuelo redondo (USD)",
        fontsize=8.0,
        fontweight="bold",
        color=TEXT_DARK,
        va="top",
    )
    grad = np.linspace(0, 1, 256).reshape(1, -1)
    ax.imshow(
        grad,
        aspect="auto",
        cmap=COST_EFF_CMAP,
        extent=[0.75, 9.25, 1.05, 1.38],
        zorder=3,
    )
    ax.text(0.75, 0.95, "$100 USD\n(más barato)", fontsize=6.7, color="#0E7C7B", ha="left", va="top")
    ax.text(5.0, 0.95, "$1,000", fontsize=6.7, color=TEXT_MUTED, ha="center", va="top")
    ax.text(9.25, 0.95, "≥ $2,000 USD\n(más caro)", fontsize=6.7, color="#A82424", ha="right", va="top")


def render_single_hub(
    hub: dict,
    destinations: list[dict],
    land_rings: list[np.ndarray],
    graticules: list[tuple[np.ndarray, np.ndarray]],
    norm_eff: Normalize,
    retrieved: str,
    output_dir: Path,
) -> Path:
    """Render a standalone high-resolution equicost poster for one city."""
    fig = plt.figure(figsize=(10.5, 11.8), dpi=240, facecolor=BG_COLOR)

    # Main globe axes centered cleanly
    ax = fig.add_axes([0.05, 0.145, 0.90, 0.72])
    draw_hub_panel(
        ax,
        hub,
        destinations,
        land_rings,
        graticules,
        norm_eff,
        highlights=SINGLE_HIGHLIGHT_CITIES.get(hub["code"]),
        show_panel_header=False,
        dot_size=18.0,
        label_fontsize=8.2,
        ring_fontsize=8.2,
    )

    prices_arr = np.array([d["price_usd"] for d in destinations])
    p10, med, p90 = np.percentile(prices_arr, [10, 50, 90])

    # Header
    fig.text(
        0.055,
        0.958,
        f"El mundo desde {hub['city']} ({hub['code']})",
        fontsize=20.5,
        fontweight="bold",
        color=TEXT_DARK,
        ha="left",
        va="top",
    )
    fig.text(
        0.055,
        0.916,
        "Proyección Acimutal Equicosto · Rumbo geográfico real, radio = tarifa de vuelo redondo (USD)",
        fontsize=10.3,
        color="#3D474D",
        ha="left",
        va="top",
    )
    fig.text(
        0.055,
        0.888,
        f"Mediana: ${med:,.0f} USD   ·   10% más barato: ≤ ${p10:,.0f}   ·   p90: ${p90:,.0f}   ·   n = {len(destinations)} ciudades   ·   Borde = $2,300 USD",
        fontsize=8.8,
        color=TEXT_MUTED,
        ha="left",
        va="top",
    )

    # Bottom colorbar legend
    cax = fig.add_axes([0.16, 0.088, 0.68, 0.018])
    grad = np.linspace(0, 1, 256).reshape(1, -1)
    cax.imshow(grad, aspect="auto", cmap=COST_EFF_CMAP)
    cax.set_xticks([])
    cax.set_yticks([])
    for sp in cax.spines.values():
        sp.set_edgecolor("#C5BFB2")
        sp.set_linewidth(0.7)

    fig.text(
        0.50,
        0.114,
        "Color de cada hub destino: tarifa de vuelo redondo (USD)",
        fontsize=8.4,
        fontweight="bold",
        color=TEXT_DARK,
        ha="center",
        va="bottom",
    )
    fig.text(0.16, 0.079, "$100 USD (más barato)", fontsize=7.6, color="#0E7C7B", ha="left", va="top")
    fig.text(0.50, 0.079, "$1,000", fontsize=7.6, color=TEXT_MUTED, ha="center", va="top")
    fig.text(0.84, 0.079, "≥ $2,000 USD (más caro)", fontsize=7.6, color="#A82424", ha="right", va="top")

    # Footer
    fig.text(
        0.055,
        0.018,
        (
            f"Datos: Kayak Explore (captura {retrieved}, clase económica ida y vuelta) y Natural Earth 1:110m (excl. Antártida < 60°S).\n"
            "Proyección unificada (RBF esférica ajustada al hub más barato cada 650 km) aplicada por igual a continentes, retícula y ciudades."
        ),
        fontsize=7.2,
        color=TEXT_MUTED,
        ha="left",
        va="bottom",
        linespacing=1.35,
    )
    fig.text(
        0.945,
        0.022,
        "#30DayMapChallenge · Día 22",
        fontsize=8.0,
        fontweight="bold",
        color=TEXT_MUTED,
        ha="right",
        va="bottom",
    )

    out_path = output_dir / f"day22-equicost-{hub['code'].lower()}.png"
    fig.savefig(out_path, dpi=240, facecolor=BG_COLOR)
    plt.close(fig)
    print(f"Rendered {out_path}")
    return out_path


def render(raw_dir: Path, output_dir: Path) -> None:
    if not FARES_PATH.exists():
        raise FileNotFoundError(
            f"Missing processed flight fares dataset at {FARES_PATH}. "
            "Run `uv run python day22/fetch_flights.py` first."
        )

    bundle = json.loads(FARES_PATH.read_text(encoding="utf-8"))
    land_rings = load_land_rings(raw_dir)
    graticules = build_graticule_lines()

    # Order hubs for the 2x3 grid: LON, MEX, DEL on top; NBO, EZE + Summary on bottom
    order = ["LON", "MEX", "DEL", "NBO", "EZE"]
    hub_by_code = {h["code"]: h for h in bundle["hubs"]}
    hubs_clean = [(hub_by_code[c], clean_hub_destinations(hub_by_code[c])) for c in order]

    norm_eff = Normalize(vmin=100.0, vmax=2000.0, clip=True)

    fig = plt.figure(figsize=(19.5, 13.8), dpi=220, facecolor=BG_COLOR)
    gs = fig.add_gridspec(
        2,
        3,
        left=0.03,
        right=0.97,
        top=0.835,
        bottom=0.068,
        wspace=0.08,
        hspace=0.19,
    )

    # Main title & editorial subtitle
    fig.text(
        0.035,
        0.955,
        "El mundo según lo que cuesta volar",
        fontsize=24,
        fontweight="bold",
        color=TEXT_DARK,
        ha="left",
        va="top",
    )
    fig.text(
        0.035,
        0.912,
        "Proyección Acimutal Equicosto · Cinco centros alrededor del mundo en una misma escala de tarifas aéreas (USD, vuelo redondo).",
        fontsize=11.8,
        color="#3D474D",
        ha="left",
        va="top",
    )
    fig.text(
        0.035,
        0.888,
        "Cada disco conserva el rumbo geográfico real desde el origen, pero acerca lo barato y aleja lo caro: el tamaño del planeta cambia según desde dónde despegues.",
        fontsize=10.0,
        color=TEXT_MUTED,
        ha="left",
        va="top",
    )

    positions = [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1)]
    for (r, c), (hub, dests) in zip(positions, hubs_clean):
        ax = fig.add_subplot(gs[r, c])
        draw_hub_panel(ax, hub, dests, land_rings, graticules, norm_eff)

    ax_info = fig.add_subplot(gs[1, 2])
    draw_summary_panel(ax_info, hubs_clean, norm_eff)

    # Footer / provenance & honest caveats (wrapped cleanly into 2 lines so it never collides)
    retrieved = bundle.get("retrieved_utc", "")[:10]
    total_routes = sum(len(dests) for _, dests in hubs_clean)
    fig.text(
        0.035,
        0.016,
        (
            f"Datos: tarifas redondas en clase económica vía Kayak Explore (captura {retrieved}, {total_routes:,} rutas ciudad-origen válidas < $3,200 USD) "
            "y geometría terrestre Natural Earth 1:110m (dominio público, excl. Antártida < 60°S).\n"
            "Nota metodológica: las tarifas reflejan ventanas dinámicas en USD (sin visados ni ingreso local); "
            "continentes, retícula y ciudades comparten una misma proyección esférica ajustada al hub más barato de cada región (≥650 km)."
        ),
        fontsize=7.2,
        color=TEXT_MUTED,
        ha="left",
        va="bottom",
        linespacing=1.35,
    )
    fig.text(
        0.965,
        0.019,
        "#30DayMapChallenge · Día 22: Proyecciones",
        fontsize=8.2,
        fontweight="bold",
        color=TEXT_MUTED,
        ha="right",
        va="bottom",
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "day22-projections.png"
    fig.savefig(out_path, dpi=220, facecolor=BG_COLOR)
    plt.close(fig)
    print(f"Rendered {out_path}")

    # Also render one standalone high-resolution poster per city
    for hub, dests in hubs_clean:
        render_single_hub(hub, dests, land_rings, graticules, norm_eff, retrieved, output_dir)


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
