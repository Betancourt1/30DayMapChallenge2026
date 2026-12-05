"""Day 20 — Hexagons: Restricciones en rentas de CDMX (Mercado Libre).

High-contrast light-theme monospace cartography with surrounding ZMVM geography,
urban settlement texture (WSF), and large legible legends/indicators:
  1. day20-01-indice-restricciones.png   — % convivencia restrictions hex map + indicators
  2. day20-02-pequenos-multiplos.png     — 2x2 small multiples by category
  3. day20-03-homeoffice-y-atipicas.png  — Home office (0 prohib. / 163 prom.) + atypical restrictions
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import geopandas as gpd
import matplotlib as mpl
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.patches import RegularPolygon
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from shapely.geometry import LineString

LAEA_CDMX = "+proj=laea +lat_0=19.38 +lon_0=-99.15 +datum=WGS84 +units=m +no_defs"

# Crisp light theme: cool neutral grays for base geography so warm/saturated hexes pop
BG = "#FFFFFF"
EDOMEX_FILL = "#F3F4F6"
EDOMEX_EDGE = "#D1D5DB"
CDMX_FILL = "#E5E7EB"
CDMX_EDGE = "#9CA3AF"
CDMX_OUTLINE = "#1F242D"
WSF_HEX = "#BFC5CE"
ROAD_COLOR = "#9CA3AF"
FRAME_EDGE = "#6B7280"
HEX_EDGE = "#FFFFFF"
RULE_COLOR = "#D1D5DB"
BAR_BG = "#E5E7EB"

TEXT_HI = "#111318"
TEXT_MID = "#232833"
TEXT_LO = "#434A59"

# High-contrast sober editorial accents
RUST = "#A32A1E"
OCHRE = "#9A5416"
STEEL = "#1E4F7A"
SAGE = "#1B634B"
ROSE = "#842646"
SLATE_INK = "#1E242E"
VIOLET = "#543375"

# Focused urban area of interest (framed map sheet, surrounded by EdoMex)
XMIN, XMAX = -22500, 19500
YMIN, YMAX = -20500, 21500

ALCALDIA_LABELS = {
    "Azcapotzalco": (-4800, 12500),
    "G. A. Madero": (3600, 13800),
    "M. Hidalgo": (-6200, 5800),
    "Cuauhtémoc": (-200, 6200),
    "V. Carranza": (5600, 5500),
    "B. Juárez": (-1500, 500),
    "Iztacalco": (5500, 1000),
    "Cuajimalpa": (-15200, -1800),
    "Á. Obregón": (-9200, -3500),
    "Coyoacán": (0, -5800),
    "Iztapalapa": (9800, -4500),
    "M. Contreras": (-10800, -10800),
    "Tlalpan": (-4200, -14800),
    "Xochimilco": (5200, -14200),
    "Tláhuac": (13200, -12500),
}

EDOMEX_LABELS = {
    "NAUCALPAN": (-14800, 10800),
    "TLALNEPANTLA": (-4200, 18200),
    "ECATEPEC": (10800, 18600),
    "NEZAHUALCÓYOTL": (13500, 5400),
    "HUIXQUILUCAN": (-18800, 2400),
}


def _configure_mpl() -> None:
    mpl.rcParams.update(
        {
            "font.family": "monospace",
            "font.monospace": ["Menlo", "PT Mono", "DejaVu Sans Mono"],
            "figure.facecolor": BG,
            "axes.facecolor": BG,
            "savefig.facecolor": BG,
            "savefig.edgecolor": BG,
            "text.color": TEXT_HI,
            "axes.edgecolor": FRAME_EDGE,
        }
    )


def _load_wsf_layer(day_dir: Path) -> np.ndarray | None:
    wsf_path = day_dir.parent / "day03" / "data" / "raw" / "wsf_cdmx.tif"
    if not wsf_path.exists():
        return None
    width, height = 700, 700
    dst = np.zeros((height, width), dtype=np.uint8)
    dst_transform = from_bounds(XMIN, YMIN, XMAX, YMAX, width, height)
    with rasterio.open(wsf_path) as src:
        reproject(
            source=rasterio.band(src, 1),
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs=LAEA_CDMX,
            resampling=Resampling.average,
        )
    return dst


def _load_highways(day_dir: Path) -> list[np.ndarray]:
    osm_path = day_dir / "data" / "raw" / "cdmx_highways_osm.json"
    if not osm_path.exists():
        return []
    try:
        data = json.loads(osm_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    lines = []
    for el in data.get("elements", []):
        geom = el.get("geometry")
        if geom and len(geom) >= 2:
            lines.append(LineString([(pt["lon"], pt["lat"]) for pt in geom]))
    if not lines:
        return []
    gdf = gpd.GeoDataFrame(geometry=lines, crs="EPSG:4326").to_crs(LAEA_CDMX)
    return [np.asarray(ls.coords) for ls in gdf.geometry if not ls.is_empty]


def _load_layers(day_dir: Path):
    raw_dir = day_dir / "data" / "raw"
    proc_dir = day_dir / "data" / "processed"

    zmvm = gpd.read_file(raw_dir / "zmvm_municipios.geojson").to_crs(LAEA_CDMX)
    is_cdmx = zmvm["cvegeo"].astype(str).str.startswith("09")
    cdmx = zmvm[is_cdmx].copy()
    edomex = zmvm[~is_cdmx].copy()

    pts = gpd.read_file(proc_dir / "cdmx_restricciones.geojson").to_crs(LAEA_CDMX)
    summary = json.loads((proc_dir / "summary.json").read_text(encoding="utf-8"))
    wsf = _load_wsf_layer(day_dir)
    roads = _load_highways(day_dir)
    return {"cdmx": cdmx, "edomex": edomex, "pts": pts, "summary": summary, "wsf": wsf, "roads": roads}


def _assign_pointy_hex(
    xs: np.ndarray, ys: np.ndarray, across_flats: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    size = across_flats / math.sqrt(3.0)
    qf = (math.sqrt(3.0) / 3.0 * xs - 1.0 / 3.0 * ys) / size
    rf = (2.0 / 3.0 * ys) / size
    sf = -qf - rf

    rq = np.round(qf)
    rr = np.round(rf)
    rs = np.round(sf)

    dq = np.abs(rq - qf)
    dr = np.abs(rr - rf)
    ds = np.abs(rs - sf)

    mask_q = (dq > dr) & (dq > ds)
    mask_r = (~mask_q) & (dr > ds)

    rq = np.where(mask_q, -rr - rs, rq)
    rr = np.where(mask_r, -rq - rs, rr)

    cx = size * math.sqrt(3.0) * (rq + rr / 2.0)
    cy = size * 1.5 * rr
    return rq.astype(int), rr.astype(int), cx, cy


def _aggregate_hexes(pts: gpd.GeoDataFrame, across_flats: float) -> dict[tuple[int, int], dict]:
    xs = pts.geometry.x.to_numpy()
    ys = pts.geometry.y.to_numpy()
    qs, rs, cxs, cys = _assign_pointy_hex(xs, ys, across_flats)

    cells: dict[tuple[int, int], dict] = {}
    cols = [
        "no_mascotas",
        "mascota_restringida",
        "any_convivencia",
        "any_financiera",
        "poliza_juridica",
        "aval_bien_raiz",
        "comprobante_ingresos",
        "any_atipica",
        "promociona_home_office",
        "no_home_office",
        "no_oficina_comercial",
    ]
    arrays = {c: pts[c].to_numpy(dtype=int) for c in cols}

    for i in range(len(pts)):
        key = (int(qs[i]), int(rs[i]))
        cell = cells.get(key)
        if cell is None:
            cell = {"cx": float(cxs[i]), "cy": float(cys[i]), "n": 0}
            for c in cols:
                cell[c] = 0
            cells[key] = cell
        cell["n"] += 1
        for c in cols:
            cell[c] += int(arrays[c][i])
    return cells


def _draw_basemap(
    ax: plt.Axes,
    layers: dict,
    show_labels: bool = True,
    label_size: float = 7.6,
    show_edomex_labels: bool = True,
) -> None:
    ax.set_facecolor(EDOMEX_FILL)

    # 1. Surrounding Estado de México municipalities
    layers["edomex"].plot(ax=ax, facecolor=EDOMEX_FILL, edgecolor=EDOMEX_EDGE, linewidth=0.75, zorder=1)

    # 2. CDMX alcaldías fill
    layers["cdmx"].plot(ax=ax, facecolor=CDMX_FILL, edgecolor="none", zorder=2)

    # 3. Urban settlement footprint across the Valley of Mexico
    wsf = layers.get("wsf")
    if wsf is not None:
        urban_alpha = np.where(wsf > 30, 0.38, 0.0)
        rgba = np.zeros((*wsf.shape, 4), dtype=float)
        rgb = mcolors.to_rgb(WSF_HEX)
        rgba[..., 0] = rgb[0]
        rgba[..., 1] = rgb[1]
        rgba[..., 2] = rgb[2]
        rgba[..., 3] = urban_alpha
        ax.imshow(rgba, extent=(XMIN, XMAX, YMIN, YMAX), origin="upper", zorder=2.3, interpolation="bilinear")

    # 4. Major highways (if available)
    roads = layers.get("roads") or []
    if roads:
        lc = LineCollection(roads, colors=ROAD_COLOR, linewidths=0.6, alpha=0.65, zorder=2.6)
        ax.add_collection(lc)

    # 5. Internal CDMX alcaldía lines + crisp CDMX outer boundary
    layers["cdmx"].boundary.plot(ax=ax, color=CDMX_EDGE, linewidth=0.8, zorder=3)
    outer_cdmx = gpd.GeoSeries([layers["cdmx"].geometry.buffer(20).union_all().boundary], crs=LAEA_CDMX)
    outer_cdmx.plot(ax=ax, color=CDMX_OUTLINE, linewidth=1.45, zorder=6)

    # 6. Labels
    if show_labels:
        halo = [pe.withStroke(linewidth=2.8, foreground=BG, alpha=0.95)]
        for name, (lx, ly) in ALCALDIA_LABELS.items():
            ax.text(
                lx,
                ly,
                name.upper(),
                color="#181C24",
                fontsize=label_size,
                fontweight="bold",
                ha="center",
                va="center",
                zorder=8,
                path_effects=halo,
            )

    if show_edomex_labels:
        halo_e = [pe.withStroke(linewidth=2.2, foreground=EDOMEX_FILL, alpha=0.92)]
        for name, (lx, ly) in EDOMEX_LABELS.items():
            ax.text(
                lx,
                ly,
                name,
                color="#4B5260",
                fontsize=max(label_size - 1.0, 5.6),
                ha="center",
                va="center",
                zorder=3.2,
                path_effects=halo_e,
            )

    ax.set_xlim(XMIN, XMAX)
    ax.set_ylim(YMIN, YMAX)
    ax.set_aspect("equal")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_edgecolor(FRAME_EDGE)
        spine.set_linewidth(1.0)


def _draw_hex_layer(
    ax: plt.Axes,
    cells: dict[tuple[int, int], dict],
    across_flats: float,
    value_fn,
    cmap,
    norm,
    min_n_solid: int = 3,
    show_zero_cells: bool = True,
    zero_color: str = "#D5D9E0",
    zorder: int = 4,
) -> None:
    radius = (across_flats / math.sqrt(3.0)) * 0.965

    solid_patches, solid_colors = [], []
    muted_patches, muted_colors = [], []
    zero_patches = []

    for cell in cells.values():
        val = value_fn(cell)
        if val is None:
            if show_zero_cells:
                zero_patches.append(
                    RegularPolygon((cell["cx"], cell["cy"]), numVertices=6, radius=radius, orientation=0)
                )
            continue

        poly = RegularPolygon((cell["cx"], cell["cy"]), numVertices=6, radius=radius, orientation=0)
        rgba = cmap(norm(val))
        if cell["n"] >= min_n_solid:
            solid_patches.append(poly)
            solid_colors.append((rgba[0], rgba[1], rgba[2], 0.80))
        else:
            muted_patches.append(poly)
            muted_colors.append((rgba[0], rgba[1], rgba[2], 0.44))

    if zero_patches:
        pc0 = PatchCollection(
            zero_patches,
            facecolor=zero_color,
            edgecolor=HEX_EDGE,
            linewidth=0.65,
            alpha=0.68,
            zorder=zorder - 1,
        )
        ax.add_collection(pc0)

    if muted_patches:
        pcm = PatchCollection(
            muted_patches, facecolors=muted_colors, edgecolor=HEX_EDGE, linewidth=0.7, zorder=zorder
        )
        ax.add_collection(pcm)

    if solid_patches:
        pcs = PatchCollection(
            solid_patches, facecolors=solid_colors, edgecolor=HEX_EDGE, linewidth=0.9, zorder=zorder + 1
        )
        ax.add_collection(pcs)


def _add_scalebar(ax: plt.Axes, length_m: float = 5000.0, label: str = "5 km · hex 1.2 km") -> None:
    x0 = XMAX - length_m - 2200
    y0 = YMIN + 1500
    ax.add_patch(
        mpatches.Rectangle(
            (x0 - 1500, y0 - 800),
            length_m + 3000,
            2900,
            facecolor=BG,
            edgecolor=FRAME_EDGE,
            linewidth=0.8,
            alpha=0.96,
            zorder=11,
        )
    )
    ax.plot([x0, x0 + length_m], [y0, y0], color=TEXT_HI, linewidth=1.6, zorder=12)
    ax.plot([x0, x0], [y0 - 360, y0 + 360], color=TEXT_HI, linewidth=1.2, zorder=12)
    ax.plot([x0 + length_m, x0 + length_m], [y0 - 360, y0 + 360], color=TEXT_HI, linewidth=1.2, zorder=12)
    ax.text(
        x0 + length_m / 2,
        y0 + 620,
        label,
        color=TEXT_HI,
        fontsize=8.6,
        fontweight="bold",
        ha="center",
        va="bottom",
        zorder=12,
    )


# ---------------------------------------------------------------------------
# VARIANTE 1: Índice de Restricciones + Indicadores
# ---------------------------------------------------------------------------
def render_variant_1(layers: dict, out_path: Path) -> None:
    pts = layers["pts"]
    across_flats = 1200.0
    cells = _aggregate_hexes(pts, across_flats)

    # Distinct warm terracotta ramp clearly separated from cool gray basemap
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "crisp_terracotta",
        ["#F4D3C6", "#E09278", "#C04832", "#7E1D19", "#3F0B0D"],
    )
    norm = mcolors.Normalize(vmin=0, vmax=70)

    fig = plt.figure(figsize=(15.4, 10.8), dpi=220)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.95, 0.80], wspace=0.04, left=0.03, right=0.97, top=0.885, bottom=0.065)

    ax = fig.add_subplot(gs[0, 0])
    _draw_basemap(ax, layers, show_labels=True, label_size=7.4, show_edomex_labels=True)
    _draw_hex_layer(
        ax,
        cells,
        across_flats=across_flats,
        value_fn=lambda c: 100.0 * c["any_convivencia"] / c["n"],
        cmap=cmap,
        norm=norm,
        min_n_solid=3,
    )
    _add_scalebar(ax, 5000.0, "5 km · hex 1.2 km")

    # Generous, highly legible inset colorbar
    box = ax.inset_axes([0.02, 0.02, 0.44, 0.105], zorder=12)
    box.set_facecolor(BG)
    box.patch.set_alpha(0.96)
    box.set_xticks([])
    box.set_yticks([])
    for s in box.spines.values():
        s.set_edgecolor(FRAME_EDGE)
        s.set_linewidth(0.8)
    cax = box.inset_axes([0.05, 0.40, 0.90, 0.27])
    sm = mpl.cm.ScalarMappable(cmap=cmap, norm=norm)
    cb = fig.colorbar(sm, cax=cax, orientation="horizontal", extend="max")
    cb.outline.set_edgecolor(FRAME_EDGE)
    cb.outline.set_linewidth(0.7)
    cb.set_ticks([0, 15, 30, 50, 70])
    cb.set_ticklabels(["0%", "15%", "30%", "50%", "70%+"])
    cb.ax.tick_params(colors=TEXT_HI, labelsize=8.8, length=3, width=0.8)
    box.text(0.05, 0.82, "% con restricción (n≥3; n<3 atenuado)", color=TEXT_HI, fontsize=8.4, fontweight="bold", va="center")

    fig.text(0.03, 0.950, "DAY 20 / HEXAGONS · CDMX", color=TEXT_LO, fontsize=10.0, fontweight="bold")
    fig.text(0.03, 0.908, "RESTRICCIONES EN RENTAS · CDMX", color=TEXT_HI, fontsize=19.0, fontweight="bold")

    ax_side = fig.add_subplot(gs[0, 1])
    ax_side.set_xlim(0, 1)
    ax_side.set_ylim(0, 1)
    ax_side.axis("off")

    ax_side.text(0.03, 0.965, "INDICADORES (N = 5,332)", color=TEXT_HI, fontsize=9.8, fontweight="bold")
    kpis = [
        ("29.0%", "CONVIVENCIA (1,546)", RUST),
        ("27.8%", "NO MASCOTAS (1,480)", OCHRE),
        ("19.5%", "BARRERA LEGAL (1,038)", STEEL),
        (" 1.8%", "ATÍPICAS (97)", ROSE),
    ]
    y_k = 0.895
    for val, lbl, col in kpis:
        ax_side.text(0.03, y_k, val, color=col, fontsize=15.0, fontweight="bold", va="center")
        ax_side.text(0.35, y_k, lbl, color=TEXT_MID, fontsize=9.2, fontweight="bold", va="center")
        y_k -= 0.056

    ax_side.plot([0.03, 0.98], [0.672, 0.672], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.632, "% CONVIVENCIA POR ALCALDÍA (n≥30)", color=TEXT_HI, fontsize=9.4, fontweight="bold")

    alc_stats = []
    for alc, grp in pts.groupby("alcaldia"):
        if len(grp) >= 30 and alc:
            rate = 100.0 * grp["any_convivencia"].mean()
            short = (
                alc.replace("Cuajimalpa De Morelos", "Cuajimalpa")
                .replace("La Magdalena Contreras", "M. Contreras")
                .replace("Gustavo A. Madero", "G. A. Madero")
                .replace("Venustiano Carranza", "V. Carranza")
                .replace("Alvaro Obregón", "Á. Obregón")
            )
            alc_stats.append((short, rate, len(grp)))
    alc_stats.sort(key=lambda x: -x[1])

    y_top = 0.578
    step = 0.043
    for i, (alc_name, rate, n_alc) in enumerate(alc_stats[:13]):
        y = y_top - i * step
        bar_w = (rate / 58.0) * 0.38
        bar_col = cmap(norm(rate))
        ax_side.text(
            0.03,
            y,
            alc_name,
            color=TEXT_HI,
            fontsize=9.2,
            fontweight="bold" if i < 4 else "normal",
            va="center",
        )
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), 0.38, 0.020, facecolor=BAR_BG, edgecolor="none"))
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), bar_w, 0.020, facecolor=bar_col, edgecolor="none"))
        ax_side.text(0.83, y, f"{rate:4.1f}%", color=TEXT_HI, fontsize=9.2, fontweight="bold", va="center")

    fig.text(
        0.03,
        0.020,
        "MERCADO LIBRE MX (2026-11-20) · INEGI · WSF · LAEA CDMX · HEX 1.2 KM (1.25 KM²)",
        color=TEXT_LO,
        fontsize=8.6,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


# ---------------------------------------------------------------------------
# VARIANTE 2 (A–D): Cuatro mapas individuales desglosados por tipo EN EL MAPA
# ---------------------------------------------------------------------------
def _short_alcaldia(name: str) -> str:
    return (
        name.replace("Cuajimalpa De Morelos", "Cuajimalpa")
        .replace("La Magdalena Contreras", "M. Contreras")
        .replace("Gustavo A. Madero", "G. A. Madero")
        .replace("Venustiano Carranza", "V. Carranza")
        .replace("Alvaro Obregón", "Á. Obregón")
    )


def _draw_categorical_hex_layer(
    ax: plt.Axes,
    cells: dict[tuple[int, int], dict],
    across_flats: float,
    cat_fn,
    color_map: dict[str, str],
    zero_color: str = "#D5D9E0",
    zorder: int = 4,
) -> None:
    radius = (across_flats / math.sqrt(3.0)) * 0.965
    patches_by_cat: dict[str, list] = {k: [] for k in color_map}
    zero_patches = []

    for cell in cells.values():
        cat = cat_fn(cell)
        poly = RegularPolygon((cell["cx"], cell["cy"]), numVertices=6, radius=radius, orientation=0)
        if cat is None or cat not in color_map:
            zero_patches.append(poly)
        else:
            patches_by_cat[cat].append(poly)

    if zero_patches:
        ax.add_collection(
            PatchCollection(zero_patches, facecolor=zero_color, edgecolor=HEX_EDGE, linewidth=0.65, alpha=0.64, zorder=zorder - 1)
        )
    for cat, plist in patches_by_cat.items():
        if plist:
            ax.add_collection(
                PatchCollection(plist, facecolor=color_map[cat], edgecolor=HEX_EDGE, linewidth=0.9, alpha=0.80, zorder=zorder + 1)
            )


def render_variant_2_split(layers: dict, output_dir: Path) -> None:
    pts = layers["pts"]
    across_flats = 1200.0
    cells = _aggregate_hexes(pts, across_flats)

    # -----------------------------------------------------------------------
    # 2A. MASCOTAS: % prohibición total + subtipos condicionales en el mapa
    # -----------------------------------------------------------------------
    cmap_rust = mcolors.LinearSegmentedColormap.from_list("l_rust", ["#F4D3C6", "#DF8F74", "#BC442E", "#5A1210"])
    norm_rust = mcolors.Normalize(0, 65)

    fig = plt.figure(figsize=(15.4, 10.8), dpi=220)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.95, 0.80], wspace=0.04, left=0.03, right=0.97, top=0.885, bottom=0.065)
    ax = fig.add_subplot(gs[0, 0])
    _draw_basemap(ax, layers, show_labels=True, label_size=7.4, show_edomex_labels=True)
    _draw_hex_layer(
        ax, cells, across_flats, lambda c: 100.0 * c["no_mascotas"] / c["n"], cmap_rust, norm_rust, min_n_solid=3
    )

    pet_overlays = [
        ("pet_max_1_2", "MÁXIMO 1–2 MASCOTAS", int(pts["pet_max_1_2"].sum()), "#1E4F7A", "s", 44),
        ("pet_pequena_peso", "SOLO RAZA PEQUEÑA / PESO", int(pts["pet_pequena_peso"].sum()), "#1B634B", "^", 54),
        ("pet_razas_prohibidas", "RAZAS PROHIBIDAS / EXÓTICOS", int(pts["pet_razas_prohibidas"].sum()), "#111318", "D", 54),
        ("pet_autorizacion", "PREVIA AUTORIZACIÓN", int(pts["pet_autorizacion"].sum()), "#6B3A8A", "P", 58),
    ]
    for col, _, _, color, marker, sz in pet_overlays:
        sub = pts[pts[col] == 1]
        if len(sub):
            ax.scatter(sub.geometry.x, sub.geometry.y, s=sz, facecolor=color, edgecolor=BG, linewidth=0.9, marker=marker, zorder=9)

    _add_scalebar(ax, 5000.0, "5 km · hex 1.2 km")
    box = ax.inset_axes([0.02, 0.02, 0.45, 0.105], zorder=12)
    box.set_facecolor(BG)
    box.patch.set_alpha(0.96)
    box.set_xticks([]); box.set_yticks([])
    for s in box.spines.values():
        s.set_edgecolor(FRAME_EDGE); s.set_linewidth(0.85)
    cax = box.inset_axes([0.05, 0.38, 0.90, 0.28])
    cb = fig.colorbar(mpl.cm.ScalarMappable(cmap=cmap_rust, norm=norm_rust), cax=cax, orientation="horizontal", extend="max")
    cb.outline.set_edgecolor(FRAME_EDGE); cb.outline.set_linewidth(0.7)
    cb.set_ticks([0, 20, 40, 65]); cb.set_ticklabels(["0%", "20%", "40%", "65%+"])
    cb.ax.tick_params(colors=TEXT_HI, labelsize=8.8, length=3)
    box.text(0.05, 0.82, "% prohibición total de mascotas (n≥3)", color=TEXT_HI, fontsize=8.3, fontweight="bold", va="center")

    fig.text(0.03, 0.950, "DAY 20 / HEXAGONS · CDMX · N = 5,332", color=TEXT_LO, fontsize=10.0, fontweight="bold")
    fig.text(0.03, 0.908, "RESTRICCIONES DE MASCOTAS POR TIPO", color=TEXT_HI, fontsize=18.5, fontweight="bold")

    ax_side = fig.add_subplot(gs[0, 1])
    ax_side.set_xlim(0, 1); ax_side.set_ylim(0, 1); ax_side.axis("off")
    ax_side.text(0.03, 0.965, "PROHIBICIÓN TOTAL (HEXÁGONOS)", color=TEXT_HI, fontsize=9.6, fontweight="bold")
    ax_side.text(0.03, 0.900, "1,480", color=RUST, fontsize=16.0, fontweight="bold", va="center")
    ax_side.text(0.32, 0.900, "NO MASCOTAS (27.8%)", color=TEXT_MID, fontsize=9.2, fontweight="bold", va="center")

    ax_side.plot([0.03, 0.98], [0.835, 0.835], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.795, "RESTRICCIONES CONDICIONALES (PUNTOS)", color=TEXT_HI, fontsize=9.2, fontweight="bold")
    y_l = 0.730
    for _, lbl, cnt, color, marker, _ in pet_overlays:
        ax_side.scatter([0.06], [y_l], s=68, facecolor=color, edgecolor=BG, linewidth=0.85, marker=marker)
        ax_side.text(0.13, y_l, lbl, color=TEXT_MID, fontsize=8.8, va="center")
        ax_side.text(0.98, y_l, f"{cnt:2d}", color=TEXT_HI, fontsize=9.4, fontweight="bold", va="center", ha="right")
        y_l -= 0.056

    ax_side.plot([0.03, 0.98], [0.495, 0.495], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.455, "% NO MASCOTAS POR ALCALDÍA (TOP 8)", color=TEXT_HI, fontsize=9.2, fontweight="bold")
    pet_alcs = sorted(
        [(_short_alcaldia(a), 100.0 * g["no_mascotas"].mean()) for a, g in pts.groupby("alcaldia") if len(g) >= 30 and a],
        key=lambda x: -x[1],
    )[:8]
    for i, (aname, rate) in enumerate(pet_alcs):
        y = 0.400 - i * 0.045
        ax_side.text(0.03, y, aname, color=TEXT_HI, fontsize=9.0, fontweight="bold" if i < 3 else "normal", va="center")
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), 0.36, 0.020, facecolor=BAR_BG, edgecolor="none"))
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), (rate / 55.0) * 0.36, 0.020, facecolor=cmap_rust(norm_rust(rate)), edgecolor="none"))
        ax_side.text(0.81, y, f"{rate:4.1f}%", color=TEXT_HI, fontsize=9.0, fontweight="bold", va="center")

    fig.text(0.03, 0.020, "MERCADO LIBRE MX (2026-11-20) · INEGI · WSF · LAEA CDMX · HEX 1.2 KM · n<3 ATENUADO", color=TEXT_LO, fontsize=8.6)
    fig.savefig(output_dir / "day20-02a-no-mascotas.png", dpi=220)
    plt.close(fig)

    # -----------------------------------------------------------------------
    # 2B. BARRERAS LEGALES / FINANCIERAS: hexágonos por REQUISITO DOMINANTE
    # -----------------------------------------------------------------------
    fin_colors = {
        "poliza": "#2A6096",     # Solo póliza jurídica
        "combo": "#472C70",      # Múltiples requisitos (2–3)
        "ingresos": "#237873",   # Solo comprobante ingresos
        "aval": "#B85527",       # Solo aval con bien raíz
    }
    # Compute per-hex counts of each exact requirement combination
    xs = pts.geometry.x.to_numpy()
    ys = pts.geometry.y.to_numpy()
    qs, rs, cxs, cys = _assign_pointy_hex(xs, ys, across_flats)
    fin_cells: dict[tuple[int, int], dict] = {}
    p_arr = pts["poliza_juridica"].to_numpy(dtype=int)
    a_arr = pts["aval_bien_raiz"].to_numpy(dtype=int)
    i_arr = pts["comprobante_ingresos"].to_numpy(dtype=int)

    for idx in range(len(pts)):
        key = (int(qs[idx]), int(rs[idx]))
        c = fin_cells.get(key)
        if c is None:
            c = {"cx": float(cxs[idx]), "cy": float(cys[idx]), "poliza": 0, "aval": 0, "ingresos": 0, "combo": 0, "n": 0}
            fin_cells[key] = c
        c["n"] += 1
        s = p_arr[idx] + a_arr[idx] + i_arr[idx]
        if s >= 2:
            c["combo"] += 1
        elif p_arr[idx] == 1:
            c["poliza"] += 1
        elif i_arr[idx] == 1:
            c["ingresos"] += 1
        elif a_arr[idx] == 1:
            c["aval"] += 1

    def dom_fin(c: dict) -> str | None:
        counts_c = [(c[k], k) for k in ("combo", "poliza", "ingresos", "aval")]
        best_v, best_k = max(counts_c, key=lambda x: x[0])
        return best_k if best_v > 0 else None

    fig = plt.figure(figsize=(15.4, 10.8), dpi=220)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.95, 0.80], wspace=0.04, left=0.03, right=0.97, top=0.885, bottom=0.065)
    ax = fig.add_subplot(gs[0, 0])
    _draw_basemap(ax, layers, show_labels=True, label_size=7.4, show_edomex_labels=True)
    _draw_categorical_hex_layer(ax, fin_cells, across_flats, dom_fin, fin_colors, zero_color="#D5D9E0")
    _add_scalebar(ax, 5000.0, "5 km · hex 1.2 km")

    fig.text(0.03, 0.950, "DAY 20 / HEXAGONS · CDMX · N = 5,332", color=TEXT_LO, fontsize=10.0, fontweight="bold")
    fig.text(0.03, 0.908, "BARRERAS LEGALES: REQUISITO DOMINANTE", color=TEXT_HI, fontsize=18.5, fontweight="bold")

    ax_side = fig.add_subplot(gs[0, 1])
    ax_side.set_xlim(0, 1); ax_side.set_ylim(0, 1); ax_side.axis("off")
    ax_side.text(0.03, 0.965, "TIPO DE BARRERA (HEX DOMINANTE)", color=TEXT_HI, fontsize=9.6, fontweight="bold")
    fin_legend = [
        ("poliza", "SOLO PÓLIZA JURÍDICA", int(((p_arr == 1) & (a_arr == 0) & (i_arr == 0)).sum())),
        ("combo", "COMBINADOS (2–3 REQUISITOS)", int(((p_arr + a_arr + i_arr) >= 2).sum())),
        ("ingresos", "SOLO COMPROBANTE INGRESOS", int(((p_arr == 0) & (a_arr == 0) & (i_arr == 1)).sum())),
        ("aval", "SOLO AVAL CON BIEN RAÍZ", int(((p_arr == 0) & (a_arr == 1) & (i_arr == 0)).sum())),
    ]
    y_f = 0.895
    for k, lbl, cnt in fin_legend:
        ax_side.scatter([0.065], [y_f], s=135, facecolor=fin_colors[k], edgecolor=BG, linewidth=0.8, marker="h")
        ax_side.text(0.13, y_f, lbl, color=TEXT_MID, fontsize=8.8, fontweight="bold", va="center")
        ax_side.text(0.98, y_f, f"{cnt:3d}", color=TEXT_HI, fontsize=9.6, fontweight="bold", va="center", ha="right")
        y_f -= 0.064

    ax_side.scatter([0.065], [y_f], s=135, facecolor="#D5D9E0", edgecolor=FRAME_EDGE, linewidth=0.7, marker="h")
    ax_side.text(0.13, y_f, "SIN BARRERA EXPLÍCITA EN TEXTO", color=TEXT_LO, fontsize=8.4, va="center")

    ax_side.plot([0.03, 0.98], [0.570, 0.570], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.530, "% CON BARRERA LEGAL POR ALCALDÍA", color=TEXT_HI, fontsize=9.2, fontweight="bold")
    fin_alcs = sorted(
        [(_short_alcaldia(a), 100.0 * g["any_financiera"].mean()) for a, g in pts.groupby("alcaldia") if len(g) >= 30 and a],
        key=lambda x: -x[1],
    )[:9]
    for i, (aname, rate) in enumerate(fin_alcs):
        y = 0.472 - i * 0.045
        ax_side.text(0.03, y, aname, color=TEXT_HI, fontsize=9.0, fontweight="bold" if i < 3 else "normal", va="center")
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), 0.36, 0.020, facecolor=BAR_BG, edgecolor="none"))
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), (rate / 50.0) * 0.36, 0.020, facecolor=STEEL, edgecolor="none"))
        ax_side.text(0.81, y, f"{rate:4.1f}%", color=TEXT_HI, fontsize=9.0, fontweight="bold", va="center")

    fig.text(0.03, 0.020, "MERCADO LIBRE MX (2026-11-20) · INEGI · WSF · LAEA CDMX · HEX 1.2 KM · COLOR = TIPO DOMINANTE", color=TEXT_LO, fontsize=8.6)
    fig.savefig(output_dir / "day20-02b-barreras-legales.png", dpi=220)
    plt.close(fig)

    # -----------------------------------------------------------------------
    # 2C. OTRAS PROHIBICIONES: cada tipo con su color y símbolo EN EL MAPA
    # -----------------------------------------------------------------------
    fig = plt.figure(figsize=(15.4, 10.8), dpi=220)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.95, 0.80], wspace=0.04, left=0.03, right=0.97, top=0.885, bottom=0.065)
    ax = fig.add_subplot(gs[0, 0])
    _draw_basemap(ax, layers, show_labels=True, label_size=7.4, show_edomex_labels=True)
    # Subtle hex coverage background
    _draw_hex_layer(
        ax,
        cells,
        across_flats,
        lambda c: 1 if c["any_atipica"] > 0 else None,
        mcolors.ListedColormap(["#EBD7DF"]),
        mcolors.Normalize(0, 1),
        min_n_solid=1,
        show_zero_cells=True,
        zero_color="#DCE0E6",
    )

    atip_overlays = [
        ("no_fumar", "NO FUMAR / LIBRE DE HUMO", 31, "#1E242E", "o", 40),
        ("limite_personas", "LÍMITE PERSONAS / SIN PAREJA", 27, "#1E5A8A", "s", 42),
        ("no_ninos", "NO NIÑOS / SOLO ADULTOS", 17, "#C26D1F", "^", 58),
        ("no_oficina_comercial", "NO OFICINA / SOLO HAB.", 9, "#A32A1E", "D", 54),
        ("no_roomies", "NO ROOMIES / ESTUDIANTES", 7, "#9B2C5C", "P", 62),
        ("no_airbnb", "NO AIRBNB / SUBARRENDAR", 7, "#1B6E57", "v", 54),
        ("solo_genero", "SOLO MUJERES / HOMBRES", 3, "#5E358A", "*", 110),
        ("no_visitas_fiestas", "NO VISITAS / NO FIESTAS", 2, "#7C5225", "X", 64),
        ("no_discapacidad", "NO DISCAPACIDAD", 1, "#D91E48", "h", 72),
    ]
    for col, _, _, color, marker, sz in atip_overlays:
        sub = pts[pts[col] == 1]
        if len(sub):
            ax.scatter(sub.geometry.x, sub.geometry.y, s=sz, facecolor=color, edgecolor=BG, linewidth=0.9, marker=marker, zorder=9)

    _add_scalebar(ax, 5000.0, "5 km · hex 1.2 km")

    fig.text(0.03, 0.950, "DAY 20 / HEXAGONS · CDMX · N = 5,332", color=TEXT_LO, fontsize=10.0, fontweight="bold")
    fig.text(0.03, 0.908, "PROHIBICIONES ATÍPICAS POR TIPO (N = 97)", color=TEXT_HI, fontsize=18.5, fontweight="bold")

    ax_side = fig.add_subplot(gs[0, 1])
    ax_side.set_xlim(0, 1); ax_side.set_ylim(0, 1); ax_side.axis("off")
    ax_side.text(0.03, 0.965, "DESGLOSE EN EL MAPA", color=TEXT_HI, fontsize=9.8, fontweight="bold")
    y_a = 0.900
    for _, lbl, cnt, color, marker, _ in atip_overlays:
        ax_side.scatter([0.06], [y_a], s=72, facecolor=color, edgecolor=BG, linewidth=0.85, marker=marker)
        ax_side.text(0.13, y_a, lbl, color=TEXT_MID, fontsize=8.8, fontweight="bold" if cnt >= 17 else "normal", va="center")
        ax_side.text(0.98, y_a, f"{cnt:2d}", color=TEXT_HI, fontsize=9.6, fontweight="bold", va="center", ha="right")
        y_a -= 0.056

    ax_side.plot([0.03, 0.98], [0.385, 0.385], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.345, "CONTEO POR ALCALDÍA (TOP 6)", color=TEXT_HI, fontsize=9.2, fontweight="bold")
    atip_alcs = sorted(
        [(_short_alcaldia(a), int(g["any_atipica"].sum())) for a, g in pts.groupby("alcaldia") if g["any_atipica"].sum() > 0 and a],
        key=lambda x: -x[1],
    )[:6]
    max_atip = max(c for _, c in atip_alcs) if atip_alcs else 1
    for i, (aname, cnt) in enumerate(atip_alcs):
        y = 0.290 - i * 0.045
        ax_side.text(0.03, y, aname, color=TEXT_HI, fontsize=9.0, fontweight="bold" if i < 2 else "normal", va="center")
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), 0.36, 0.020, facecolor=BAR_BG, edgecolor="none"))
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), (cnt / max_atip) * 0.36, 0.020, facecolor=ROSE, edgecolor="none"))
        ax_side.text(0.81, y, f"{cnt:2d}", color=TEXT_HI, fontsize=9.0, fontweight="bold", va="center")

    fig.text(0.03, 0.020, "MERCADO LIBRE MX (2026-11-20) · INEGI · WSF · LAEA CDMX · HEX ROSA = PRESENCIA ATÍPICA", color=TEXT_LO, fontsize=8.6)
    fig.savefig(output_dir / "day20-02c-otras-prohibiciones.png", dpi=220)
    plt.close(fig)

    # -----------------------------------------------------------------------
    # 2D. HOME OFFICE Y USO LABORAL: promoción (hex) + tipos de restricción
    # -----------------------------------------------------------------------
    cmap_sage = mcolors.LinearSegmentedColormap.from_list("l_sage", ["#CCE9DE", "#74B89D", "#2C7B5E", "#104330"])
    norm_sage = mcolors.Normalize(1, 10)

    fig = plt.figure(figsize=(15.4, 10.8), dpi=220)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.95, 0.80], wspace=0.04, left=0.03, right=0.97, top=0.885, bottom=0.065)
    ax = fig.add_subplot(gs[0, 0])
    _draw_basemap(ax, layers, show_labels=True, label_size=7.4, show_edomex_labels=True)
    _draw_hex_layer(
        ax,
        cells,
        across_flats,
        lambda c: c["promociona_home_office"] if c["promociona_home_office"] > 0 else None,
        cmap_sage,
        norm_sage,
        min_n_solid=1,
        show_zero_cells=True,
        zero_color="#DCE0E6",
    )

    no_off = pts[pts["no_oficina_comercial"] == 1]
    if len(no_off):
        ax.scatter(no_off.geometry.x, no_off.geometry.y, s=74, facecolor=RUST, edgecolor=BG, linewidth=1.0, marker="D", zorder=9)

    _add_scalebar(ax, 5000.0, "5 km · hex 1.2 km")
    box = ax.inset_axes([0.02, 0.02, 0.45, 0.105], zorder=12)
    box.set_facecolor(BG); box.patch.set_alpha(0.96); box.set_xticks([]); box.set_yticks([])
    for s in box.spines.values():
        s.set_edgecolor(FRAME_EDGE); s.set_linewidth(0.85)
    cax = box.inset_axes([0.05, 0.38, 0.90, 0.28])
    cb = fig.colorbar(mpl.cm.ScalarMappable(cmap=cmap_sage, norm=norm_sage), cax=cax, orientation="horizontal", extend="max")
    cb.outline.set_edgecolor(FRAME_EDGE); cb.outline.set_linewidth(0.7)
    cb.set_ticks([1, 3, 6, 10]); cb.set_ticklabels(["1", "3", "6", "10+"])
    cb.ax.tick_params(colors=TEXT_HI, labelsize=8.8, length=3)
    box.text(0.05, 0.82, "Promocionan home office / hex", color=TEXT_HI, fontsize=8.4, fontweight="bold", va="center")

    fig.text(0.03, 0.950, "DAY 20 / HEXAGONS · CDMX · N = 5,332", color=TEXT_LO, fontsize=10.0, fontweight="bold")
    fig.text(0.03, 0.908, "HOME OFFICE Y RESTRICCIÓN DE OFICINAS", color=TEXT_HI, fontsize=18.5, fontweight="bold")

    ax_side = fig.add_subplot(gs[0, 1])
    ax_side.set_xlim(0, 1); ax_side.set_ylim(0, 1); ax_side.axis("off")
    ax_side.text(0.03, 0.965, "USO LABORAL EN EL MAPA", color=TEXT_HI, fontsize=9.8, fontweight="bold")
    ax_side.scatter([0.065], [0.895], s=135, facecolor="#2C7B5E", edgecolor=BG, linewidth=0.8, marker="h")
    ax_side.text(0.13, 0.895, "PROMOCIONAN HOME OFFICE", color=TEXT_MID, fontsize=8.8, fontweight="bold", va="center")
    ax_side.text(0.98, 0.895, "163", color=SAGE, fontsize=10.0, fontweight="bold", va="center", ha="right")

    ax_side.scatter([0.065], [0.830], s=72, facecolor=RUST, edgecolor=BG, linewidth=0.9, marker="D")
    ax_side.text(0.13, 0.830, "NO OFICINA / SOLO HABITACIONAL", color=TEXT_MID, fontsize=8.8, fontweight="bold", va="center")
    ax_side.text(0.98, 0.830, "9", color=RUST, fontsize=10.0, fontweight="bold", va="center", ha="right")

    ax_side.text(0.13, 0.768, "PROHÍBEN HOME OFFICE", color=TEXT_LO, fontsize=8.6, va="center")
    ax_side.text(0.98, 0.768, "0", color=TEXT_LO, fontsize=9.6, fontweight="bold", va="center", ha="right")

    ax_side.plot([0.03, 0.98], [0.715, 0.715], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.675, "PROMOCIONAN HOME OFFICE (TOP 8)", color=TEXT_HI, fontsize=9.2, fontweight="bold")
    ho_alcs = sorted(
        [(_short_alcaldia(a), int(g["promociona_home_office"].sum())) for a, g in pts.groupby("alcaldia") if g["promociona_home_office"].sum() > 0 and a],
        key=lambda x: -x[1],
    )[:8]
    max_ho = max(c for _, c in ho_alcs) if ho_alcs else 1
    for i, (aname, cnt) in enumerate(ho_alcs):
        y = 0.618 - i * 0.046
        ax_side.text(0.03, y, aname, color=TEXT_HI, fontsize=9.0, fontweight="bold" if i < 3 else "normal", va="center")
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), 0.36, 0.020, facecolor=BAR_BG, edgecolor="none"))
        ax_side.add_patch(mpatches.Rectangle((0.43, y - 0.010), (cnt / max_ho) * 0.36, 0.020, facecolor=SAGE, edgecolor="none"))
        ax_side.text(0.81, y, f"{cnt:2d}", color=TEXT_HI, fontsize=9.0, fontweight="bold", va="center")

    fig.text(0.03, 0.020, "MERCADO LIBRE MX (2026-11-20) · INEGI · WSF · LAEA CDMX · HEX 1.2 KM (1.25 KM²)", color=TEXT_LO, fontsize=8.6)
    fig.savefig(output_dir / "day20-02d-home-office.png", dpi=220)
    plt.close(fig)


# ---------------------------------------------------------------------------
# VARIANTE 3: Home Office + Prohibiciones Atípicas
# ---------------------------------------------------------------------------
def render_variant_3(layers: dict, out_path: Path) -> None:
    pts = layers["pts"]
    across_flats = 1200.0
    cells = _aggregate_hexes(pts, across_flats)

    cmap_ho = mcolors.LinearSegmentedColormap.from_list("ho_crisp", ["#CCE9DE", "#74B89D", "#2C7B5E", "#104330"])
    norm_ho = mcolors.Normalize(1, 10)

    fig = plt.figure(figsize=(15.4, 10.8), dpi=220)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.95, 0.80], wspace=0.04, left=0.03, right=0.97, top=0.885, bottom=0.065)

    ax = fig.add_subplot(gs[0, 0])
    _draw_basemap(ax, layers, show_labels=True, label_size=7.4, show_edomex_labels=True)
    _draw_hex_layer(
        ax,
        cells,
        across_flats=across_flats,
        value_fn=lambda c: c["promociona_home_office"] if c["promociona_home_office"] > 0 else None,
        cmap=cmap_ho,
        norm=norm_ho,
        min_n_solid=1,
        show_zero_cells=True,
        zero_color="#D5D9E0",
    )

    overlays = [
        ("no_oficina_comercial", "NO OFICINA / SOLO HAB.", 9, RUST, "D", 48),
        ("no_ninos", "NO NIÑOS / SOLO ADULTOS", 17, OCHRE, "^", 52),
        ("no_fumar", "NO FUMAR / SIN HUMO", 31, SLATE_INK, "o", 32),
        ("limite_personas", "LÍMITE DE PERSONAS", 27, STEEL, "s", 34),
        ("no_roomies", "NO ROOMIES / ESTUD.", 7, ROSE, "P", 54),
        ("solo_genero", "SOLO MUJERES / HOMBRES", 3, VIOLET, "*", 96),
    ]
    for col, _, _, color, marker, sz in overlays:
        sub = pts[pts[col] == 1]
        if len(sub):
            ax.scatter(
                sub.geometry.x,
                sub.geometry.y,
                s=sz,
                facecolor=color,
                edgecolor=BG,
                linewidth=0.85,
                marker=marker,
                zorder=9,
            )

    _add_scalebar(ax, 5000.0, "5 km · hex 1.2 km")

    box = ax.inset_axes([0.02, 0.02, 0.42, 0.105], zorder=12)
    box.set_facecolor(BG)
    box.patch.set_alpha(0.96)
    box.set_xticks([])
    box.set_yticks([])
    for s in box.spines.values():
        s.set_edgecolor(FRAME_EDGE)
        s.set_linewidth(0.8)
    cax = box.inset_axes([0.05, 0.40, 0.90, 0.27])
    sm = mpl.cm.ScalarMappable(cmap=cmap_ho, norm=norm_ho)
    cb = fig.colorbar(sm, cax=cax, orientation="horizontal", extend="max")
    cb.outline.set_edgecolor(FRAME_EDGE)
    cb.outline.set_linewidth(0.7)
    cb.set_ticks([1, 3, 6, 10])
    cb.set_ticklabels(["1", "3", "6", "10+"])
    cb.ax.tick_params(colors=TEXT_HI, labelsize=8.8, length=3, width=0.8)
    box.text(0.05, 0.82, "Promocionan home office / hex", color=TEXT_HI, fontsize=8.4, fontweight="bold", va="center")

    fig.text(0.03, 0.950, "DAY 20 / HEXAGONS · CDMX · N = 5,332", color=TEXT_LO, fontsize=10.0, fontweight="bold")
    fig.text(0.03, 0.908, "HOME OFFICE Y PROHIBICIONES ATÍPICAS", color=TEXT_HI, fontsize=19.0, fontweight="bold")

    ax_side = fig.add_subplot(gs[0, 1])
    ax_side.set_xlim(0, 1)
    ax_side.set_ylim(0, 1)
    ax_side.axis("off")

    ax_side.text(0.03, 0.965, "HOME OFFICE (N = 5,332)", color=TEXT_HI, fontsize=9.8, fontweight="bold")
    ho_rows = [
        ("0", "PROHÍBEN HOME OFFICE", SAGE),
        ("163", "PROMOCIONAN HOME OFFICE", SAGE),
        ("9", "PROHÍBEN OFICINA / NEGOCIO", RUST),
    ]
    y_h = 0.892
    for val, lbl, col in ho_rows:
        ax_side.text(0.03, y_h, val, color=col, fontsize=15.5, fontweight="bold", va="center")
        ax_side.text(0.25, y_h, lbl, color=TEXT_MID, fontsize=9.0, fontweight="bold", va="center")
        y_h -= 0.060

    ax_side.plot([0.03, 0.98], [0.695, 0.695], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.655, "PROHIBICIONES ATÍPICAS (N = 97)", color=TEXT_HI, fontsize=9.6, fontweight="bold")

    y_leg = 0.592
    for _, lbl, cnt, color, marker, _ in overlays:
        ax_side.scatter([0.06], [y_leg], s=64, facecolor=color, edgecolor=BG, linewidth=0.8, marker=marker)
        ax_side.text(0.13, y_leg, lbl, color=TEXT_MID, fontsize=9.0, va="center")
        ax_side.text(0.98, y_leg, f"{cnt:2d}", color=TEXT_HI, fontsize=9.6, fontweight="bold", va="center", ha="right")
        y_leg -= 0.056

    ax_side.plot([0.03, 0.98], [0.245, 0.245], color=RULE_COLOR, linewidth=1.0)
    ax_side.text(0.03, 0.205, "OTRAS DETECTADAS", color=TEXT_HI, fontsize=9.4, fontweight="bold")
    extras = [
        ("NO AIRBNB / SUBARRENDAR", 7),
        ("NO VISITAS / FIESTAS", 2),
        ("NO DISCAPACIDAD", 1),
    ]
    y_e = 0.150
    for lbl, cnt in extras:
        ax_side.text(0.03, y_e, lbl, color=TEXT_MID, fontsize=9.0, va="center")
        ax_side.text(0.98, y_e, f"{cnt:2d}", color=TEXT_HI, fontsize=9.4, fontweight="bold", va="center", ha="right")
        y_e -= 0.048

    fig.text(
        0.03,
        0.020,
        "MERCADO LIBRE MX (2026-11-20) · INEGI · WSF · LAEA CDMX · HEX 1.2 KM (1.25 KM²)",
        color=TEXT_LO,
        fontsize=8.6,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def render(raw_dir: Path, output_dir: Path) -> None:
    """Render all Day 20 CDMX rental-restrictions hexagon maps."""
    _configure_mpl()
    day_dir = raw_dir.parent.parent
    layers = _load_layers(day_dir)

    render_variant_1(layers, output_dir / "day20-01-indice-restricciones.png")
    render_variant_2_split(layers, output_dir)
    render_variant_3(layers, output_dir / "day20-03-homeoffice-y-atipicas.png")
    # Remove old combined 2x2 file if present
    old_grid = output_dir / "day20-02-pequenos-multiplos.png"
    if old_grid.exists():
        old_grid.unlink()
    print("Rendered 6 maps in", output_dir)


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    raw_dir = day_dir / "data" / "raw"
    output_dir = day_dir / "output"
    render(raw_dir, output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
