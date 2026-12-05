"""Day 13 (Interactions): Minimalist pastel flow maps of global waste imports (UN Comtrade 2023)."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
import runpy

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

FLAT_CRS = "EPSG:4326"
BG_COLOR = "#FAF9F6"
LAND_COLOR = "#DEDBD4"
BORDER_COLOR = "#C8C4BC"
TEXT_COLOR = "#1E293B"
MUTED_TEXT = "#64748B"

ISO_OVERRIDES = {
    "S19": "TWN",  # UN Comtrade "Other Asia, nes" -> Taiwan
    "ANT": "CUW",
}

CATEGORIES = [
    {
        "code": "3825",
        "slug": "chemical-waste",
        "title": "Chemical, Clinical & Hazardous Wastes (HS 3825)",
        "subtitle": "2023 bilateral import corridors (tonnes) · Top 15 importers",
        "accent": "#E5989B",
        "particle": "#D66873",
        "dest_color": "#C95D63",
        "cmap_colors": [LAND_COLOR, "#FDE2E4", "#FAD2E1", "#F4ACB7", "#E5989B"],
    },
    {
        "code": "8549",
        "slug": "ewaste",
        "title": "Electrical & Electronic Waste / E-Waste (HS 8549)",
        "subtitle": "2023 bilateral import corridors (tonnes) · Top 15 importers",
        "accent": "#8ECAE6",
        "particle": "#4A90B8",
        "dest_color": "#3A7CA5",
        "cmap_colors": [LAND_COLOR, "#E0F2FE", "#BAE6FD", "#93C5FD", "#7DBCE6"],
    },
    {
        "code": "2620",
        "slug": "metal-residues",
        "title": "Metal-Bearing Slag, Ash & Residues (HS 2620)",
        "subtitle": "2023 bilateral import corridors (tonnes) · Top 15 importers",
        "accent": "#F4A261",
        "particle": "#D97736",
        "dest_color": "#C86428",
        "cmap_colors": [LAND_COLOR, "#FEF3C7", "#FDE68A", "#FCD34D", "#F4B886"],
    },
    {
        "code": "3915",
        "slug": "plastic-waste",
        "title": "Plastic Waste, Parings & Scrap (HS 3915)",
        "subtitle": "2023 bilateral import corridors (tonnes) · Top 15 importers",
        "accent": "#81B29A",
        "particle": "#4D8B6F",
        "dest_color": "#3D7A5F",
        "cmap_colors": [LAND_COLOR, "#ECFDF5", "#D1FAE5", "#A7F3D0", "#81B29A"],
    },
]

COMBINED_STYLE = {
    "3825": {"label": "Chemical & Hazardous (HS 3825)", "trail": "#D95F6E", "particle": "#C43C4E", "curve": 0.13},
    "8549": {"label": "E-Waste (HS 8549)", "trail": "#3D8EC4", "particle": "#2171A6", "curve": 0.17},
    "2620": {"label": "Metal Slag & Ash (HS 2620)", "trail": "#E07A38", "particle": "#C75E1B", "curve": 0.21},
    "3915": {"label": "Plastic Waste (HS 3915)", "trail": "#499F78", "particle": "#2C825B", "curve": 0.25},
}


def load_country_geometries(raw_dir: Path) -> tuple[gpd.GeoDataFrame, dict[str, tuple[float, float]]]:
    zip_path = raw_dir / "ne_110m_admin_0_countries.zip"
    gdf = gpd.read_file(f"zip://{zip_path}")
    gdf = gdf[gdf["ISO_A3_EH"] != "ATA"].copy()
    gdf = gdf.to_crs(FLAT_CRS)

    pts: dict[str, tuple[float, float]] = {}
    for _, row in gdf.iterrows():
        iso = str(row["ISO_A3_EH"]).strip()
        if not iso or iso == "-99":
            continue
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        if geom.geom_type == "MultiPolygon":
            geom = max(geom.geoms, key=lambda g: g.area)
        pt = geom.representative_point()
        pts[iso] = (pt.x, pt.y)
    return gdf, pts


def load_area_maps(raw_dir: Path) -> tuple[dict[str, tuple[str, str]], dict[str, tuple[str, str]]]:
    rep_data = json.loads((raw_dir / "comtrade_reporters.json").read_text(encoding="utf-8"))["results"]
    par_data = json.loads((raw_dir / "comtrade_partners.json").read_text(encoding="utf-8"))["results"]

    reporters: dict[str, tuple[str, str]] = {}
    for r in rep_data:
        code = str(r.get("reporterCode", "")).strip()
        iso = (r.get("reporterCodeIsoAlpha3") or "").strip()
        iso = ISO_OVERRIDES.get(iso, iso)
        name = (r.get("text") or iso).strip()
        if code and iso:
            reporters[code] = (iso, name)

    partners: dict[str, tuple[str, str]] = {}
    for p in par_data:
        code = str(p.get("PartnerCode", "")).strip()
        iso = (p.get("PartnerCodeIsoAlpha3") or "").strip()
        iso = ISO_OVERRIDES.get(iso, iso)
        name = (p.get("text") or iso).strip()
        if code and iso and not iso.startswith("_"):
            partners[code] = (iso, name)

    return reporters, partners


def parse_csv_rows(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))


def short_name(name: str, spanish: bool = False) -> str:
    replacements = {
        "United Arab Emirates": "UAE",
        "Rep. of Korea": "South Korea",
        "United Kingdom": "UK",
        "Türkiye": "Turkey",
        "Viet Nam": "Vietnam",
        "Russian Federation": "Russia",
        "Other Asia, nes": "Taiwan",
        "United States of America": "USA",
    }
    base = replacements.get(name, name)
    if not spanish:
        return base
    es_map = {
        "Netherlands": "Países Bajos",
        "South Korea": "Corea del Sur",
        "Canada": "Canadá",
        "Turkey": "Turquía",
        "Belgium": "Bélgica",
        "UK": "Reino Unido",
        "USA": "EE. UU.",
        "Germany": "Alemania",
        "Japan": "Japón",
        "UAE": "Emiratos Árabes",
        "Taiwan": "Taiwán",
    }
    return es_map.get(base, base)


def build_category_data(
    raw_dir: Path,
    code: str,
    reporters: dict[str, tuple[str, str]],
    partners: dict[str, tuple[str, str]],
    country_pts: dict[str, tuple[float, float]],
) -> tuple[dict[str, float], list[tuple[str, str, float]], list[dict]]:
    world_rows = parse_csv_rows(raw_dir / f"comtrade_{code}_world.csv")
    importer_tonnes: dict[str, float] = {}
    importer_names: dict[str, str] = {}
    for r in world_rows:
        rc = (r.get("reporterCode") or "").strip()
        if rc not in reporters:
            continue
        iso, name = reporters[rc]
        if iso not in country_pts:
            continue
        wgt = float(r.get("netWgt") or 0) / 1000.0
        if wgt > 0:
            importer_tonnes[iso] = importer_tonnes.get(iso, 0.0) + wgt
            importer_names[iso] = short_name(name)

    top_importers = sorted(
        [(iso, importer_names[iso], t) for iso, t in importer_tonnes.items()],
        key=lambda x: x[2],
        reverse=True,
    )

    bilat_rows = parse_csv_rows(raw_dir / f"comtrade_{code}_bilateral.csv")
    pair_tonnes: dict[tuple[str, str], float] = {}
    for r in bilat_rows:
        rc = (r.get("reporterCode") or "").strip()
        pc = (r.get("partnerCode") or "").strip()
        if rc not in reporters or pc not in partners:
            continue
        d_iso, _ = reporters[rc]
        o_iso, _ = partners[pc]
        if d_iso == o_iso or d_iso not in country_pts or o_iso not in country_pts:
            continue
        wgt = float(r.get("netWgt") or 0) / 1000.0
        if wgt > 0:
            pair_tonnes[(o_iso, d_iso)] = pair_tonnes.get((o_iso, d_iso), 0.0) + wgt

    flows: list[dict] = []
    for (o_iso, d_iso), tonnes in sorted(pair_tonnes.items(), key=lambda x: x[1], reverse=True)[:35]:
        p0 = country_pts[o_iso]
        p1 = country_pts[d_iso]
        xs, ys = bezier_arc(p0, p1, n_pts=90)
        flows.append(
            {
                "origin": o_iso,
                "dest": d_iso,
                "tonnes": tonnes,
                "xs": xs,
                "ys": ys,
            }
        )
    return importer_tonnes, top_importers, flows


def bezier_arc(
    p0: tuple[float, float], p1: tuple[float, float], n_pts: int = 90, curve: float = 0.18
) -> tuple[np.ndarray, np.ndarray]:
    x0, y0 = p0
    x1, y1 = p1
    dx = x1 - x0
    dy = y1 - y0
    dist = np.hypot(dx, dy)
    if dist < 1e-6:
        return np.full(n_pts, x0), np.full(n_pts, y0)
    mx = 0.5 * (x0 + x1)
    my = 0.5 * (y0 + y1)
    nx, ny = -dy / dist, dx / dist
    if ny < 0:
        nx, ny = -nx, -ny
    offset = min(curve * dist, 20.0)
    cx = mx + nx * offset
    cy = my + ny * offset
    t = np.linspace(0.0, 1.0, n_pts)
    xs = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t**2 * x1
    ys = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t**2 * y1
    return xs, ys


def format_tonnes(t: float) -> str:
    if t >= 1_000_000:
        return f"{t / 1_000_000:.2f}M t"
    if t >= 1_000:
        return f"{t / 1_000:.0f}k t"
    return f"{t:.0f} t"


def render_category(
    cfg: dict,
    countries_gdf: gpd.GeoDataFrame,
    country_pts: dict[str, tuple[float, float]],
    reporters: dict[str, tuple[str, str]],
    partners: dict[str, tuple[str, str]],
    raw_dir: Path,
    output_dir: Path,
) -> None:
    code = cfg["code"]
    importer_tonnes, top_importers, flows = build_category_data(
        raw_dir, code, reporters, partners, country_pts
    )
    if not flows:
        raise RuntimeError(f"No bilateral flows found for HS {code}")

    gdf = countries_gdf.copy()
    gdf["imp_tonnes"] = gdf["ISO_A3_EH"].map(importer_tonnes).fillna(0.0)
    gdf["imp_log"] = np.log1p(gdf["imp_tonnes"])

    fig = plt.figure(figsize=(14, 7.6), dpi=130, facecolor=BG_COLOR)
    ax = fig.add_axes([0.02, 0.06, 0.96, 0.81], facecolor=BG_COLOR)
    ax.set_xlim(-170, 180)
    ax.set_ylim(-56, 78)
    ax.set_aspect("equal")
    ax.set_axis_off()

    cmap = mcolors.LinearSegmentedColormap.from_list(f"cmap_{code}", cfg["cmap_colors"])
    vmax = max(gdf["imp_log"].max(), 1.0)
    gdf.plot(
        ax=ax,
        column="imp_log",
        cmap=cmap,
        vmin=0,
        vmax=vmax,
        linewidth=0.35,
        edgecolor=BORDER_COLOR,
        zorder=1,
    )

    max_flow = max(f["tonnes"] for f in flows)
    min_flow = min(f["tonnes"] for f in flows)

    # Minimalist pastel flow trails
    for f in reversed(flows):
        norm = (np.log1p(f["tonnes"]) - np.log1p(min_flow)) / max(
            np.log1p(max_flow) - np.log1p(min_flow), 1e-6
        )
        lw = 0.65 + 2.0 * norm
        alpha = 0.25 + 0.35 * norm
        ax.plot(f["xs"], f["ys"], color=cfg["accent"], linewidth=lw, alpha=alpha, zorder=2)

    # Minimalist destination rings + labels for top 5 importers
    label_offsets = {
        "KOR": (-9.0, 4.5),
        "JPN": (8.5, -4.0),
        "NLD": (-5.5, 4.8),
        "BEL": (-7.5, -4.5),
        "DNK": (-3.0, 5.5),
        "LVA": (8.5, 2.0),
        "DEU": (7.5, 3.8),
        "ARE": (-6.0, 4.5),
        "OMN": (6.0, -4.5),
        "IND": (0.0, -5.0),
        "TUR": (0.0, -4.5),
        "CAN": (0.0, 5.0),
        "USA": (0.0, 4.5),
        "VNM": (6.5, 2.5),
    }
    top_dests = top_importers[:5]
    for rank, (iso, label, tonnes) in enumerate(top_dests):
        x, y = country_pts[iso]
        dx_off, dy_off = label_offsets.get(iso, (0.0, 4.2 if rank % 2 == 0 else -4.5))
        ax.text(
            x + dx_off,
            y + dy_off,
            label,
            color=TEXT_COLOR,
            fontsize=8.0,
            fontweight="semibold",
            ha="center",
            va="center",
            zorder=6,
            path_effects=[pe.withStroke(linewidth=2.5, foreground=BG_COLOR)],
        )

    # Titles & attribution
    fig.text(
        0.03,
        0.935,
        cfg["title"],
        color=TEXT_COLOR,
        fontsize=15.0,
        fontweight="bold",
        ha="left",
    )
    fig.text(
        0.03,
        0.90,
        cfg["subtitle"],
        color=MUTED_TEXT,
        fontsize=9.5,
        ha="left",
    )
    fig.text(
        0.97,
        0.025,
        "Day 13 · Interactions | UN Comtrade (2023, flowCode=M) & Natural Earth · Reported legal trade only",
        color=MUTED_TEXT,
        fontsize=7.5,
        ha="right",
    )

    # Frameless minimalist Top 5 Importers inset (bottom-left Pacific ocean area)
    inset = fig.add_axes([0.10, 0.11, 0.17, 0.19], facecolor=BG_COLOR)
    for spine in inset.spines.values():
        spine.set_visible(False)
    top5 = top_importers[:5][::-1]
    y_pos = np.arange(len(top5))
    vals = [t for _, _, t in top5]
    labels = [name for _, name, _ in top5]
    inset.barh(y_pos, vals, color=cfg["accent"], alpha=0.85, height=0.56)
    inset.set_yticks(y_pos)
    inset.set_yticklabels(labels, color=TEXT_COLOR, fontsize=7.8)
    inset.tick_params(axis="y", length=0, pad=5)
    inset.set_xticks([])
    inset.set_xlim(0, max(vals) * 1.38)
    inset.set_title("Top Importers (2023)", color=TEXT_COLOR, fontsize=8.3, fontweight="bold", loc="left", pad=4)
    for yp, val in zip(y_pos, vals):
        inset.text(
            val + max(vals) * 0.03,
            yp,
            format_tonnes(val),
            color=MUTED_TEXT,
            fontsize=7.2,
            va="center",
        )

    # Static PNG with directional arrowheads on every flow
    png_path = output_dir / f"day13-hs{code}-{cfg['slug']}.png"
    for f in flows:
        xs, ys = f["xs"], f["ys"]
        ax.annotate(
            "",
            xy=(xs[-1], ys[-1]),
            xytext=(xs[-4], ys[-4]),
            arrowprops=dict(arrowstyle="-|>", color=cfg["particle"], lw=0.85, mutation_scale=8.0),
            zorder=4,
        )
    fig.savefig(png_path, dpi=180, facecolor=BG_COLOR)

    fig.canvas.draw()
    bg_buf = fig.canvas.copy_from_bbox(ax.bbox)

    n_frames = 44
    n_pts = len(flows[0]["xs"])
    particles = ax.scatter([], [], s=[], c=[], alpha=0.92, edgecolors="none", zorder=7, animated=True)
    tails = ax.scatter([], [], s=[], c=[], alpha=0.40, edgecolors="none", zorder=6, animated=True)

    rng = np.random.default_rng(int(code))
    flow_meta = []
    for f in flows:
        norm = (np.log1p(f["tonnes"]) - np.log1p(min_flow)) / max(
            np.log1p(max_flow) - np.log1p(min_flow), 1e-6
        )
        n_dots = 3 if norm > 0.65 else (2 if norm > 0.3 else 1)
        phase = float(rng.uniform(0, 1))
        size = 14.0 + 30.0 * norm
        flow_meta.append((f["xs"], f["ys"], n_dots, phase, size))

    frames: list[Image.Image] = []
    head_rgba = mcolors.to_rgba(cfg["particle"], 0.92)
    tail_rgba = mcolors.to_rgba(cfg["accent"], 0.42)

    for frame_idx in range(n_frames):
        t_global = frame_idx / n_frames
        hx, hy, hs = [], [], []
        tx, ty, ts = [], [], []

        for xs, ys, n_dots, phase, size in flow_meta:
            for d in range(n_dots):
                prog = (t_global + phase + d / n_dots) % 1.0
                idx = min(int(prog * (n_pts - 1)), n_pts - 1)
                hx.append(xs[idx])
                hy.append(ys[idx])
                hs.append(size)
                for lag, scale in ((3, 0.65), (6, 0.35)):
                    l_idx = max(idx - lag, 0)
                    tx.append(xs[l_idx])
                    ty.append(ys[l_idx])
                    ts.append(size * scale)

        fig.canvas.restore_region(bg_buf)
        particles.set_offsets(np.column_stack([hx, hy]))
        particles.set_sizes(hs)
        particles.set_facecolors([head_rgba] * len(hx))

        tails.set_offsets(np.column_stack([tx, ty]))
        tails.set_sizes(ts)
        tails.set_facecolors([tail_rgba] * len(tx))

        ax.draw_artist(tails)
        ax.draw_artist(particles)
        fig.canvas.blit(ax.bbox)

        rgba = np.asarray(fig.canvas.buffer_rgba())
        frames.append(Image.fromarray(rgba).convert("RGB"))

    gif_path = output_dir / f"day13-hs{code}-{cfg['slug']}.gif"
    frames[0].save(
        gif_path,
        save_all=True,
        append_images=frames[1:],
        duration=75,
        loop=0,
        optimize=True,
    )
    plt.close(fig)
    print(f"RENDERED {gif_path.name} and {png_path.name}")


def render_combined(
    countries_gdf: gpd.GeoDataFrame,
    country_pts: dict[str, tuple[float, float]],
    reporters: dict[str, tuple[str, str]],
    partners: dict[str, tuple[str, str]],
    raw_dir: Path,
    output_dir: Path,
) -> None:
    """Render all 4 waste types merged onto a single flat minimalist animated map."""
    flow_color = "#C94C4C"
    particle_color = "#9E2A2B"

    total_by_iso: dict[str, float] = {}
    exporter_by_iso: dict[str, float] = {}
    name_by_iso: dict[str, str] = {}
    imp_by_cat_iso: dict[str, dict[str, float]] = {}
    exp_by_cat_iso: dict[str, dict[str, float]] = {}
    pair_totals: dict[tuple[str, str], float] = {}

    for cfg in CATEGORIES:
        code = cfg["code"]
        imp_tonnes, top_list, _ = build_category_data(
            raw_dir, code, reporters, partners, country_pts
        )
        imp_by_cat_iso[code] = imp_tonnes
        exp_by_cat_iso[code] = {}
        for iso, name, t in top_list:
            total_by_iso[iso] = total_by_iso.get(iso, 0.0) + t
            name_by_iso[iso] = short_name(name, spanish=True)

        bilat_rows = parse_csv_rows(raw_dir / f"comtrade_{code}_bilateral.csv")
        for r in bilat_rows:
            rc = (r.get("reporterCode") or "").strip()
            pc = (r.get("partnerCode") or "").strip()
            if rc not in reporters or pc not in partners:
                continue
            d_iso, _ = reporters[rc]
            o_iso, o_name = partners[pc]
            if d_iso == o_iso or d_iso not in country_pts or o_iso not in country_pts:
                continue
            wgt = float(r.get("netWgt") or 0) / 1000.0
            if wgt > 0:
                exporter_by_iso[o_iso] = exporter_by_iso.get(o_iso, 0.0) + wgt
                exp_by_cat_iso[code][o_iso] = exp_by_cat_iso[code].get(o_iso, 0.0) + wgt
                name_by_iso.setdefault(o_iso, short_name(o_name, spanish=True))
                pair_totals[(o_iso, d_iso)] = pair_totals.get((o_iso, d_iso), 0.0) + wgt

    all_flows: list[dict] = []
    for (o_iso, d_iso), tonnes in sorted(pair_totals.items(), key=lambda x: x[1], reverse=True)[:45]:
        xs, ys = bezier_arc(country_pts[o_iso], country_pts[d_iso], n_pts=90, curve=0.18)
        all_flows.append({"origin": o_iso, "dest": d_iso, "tonnes": tonnes, "xs": xs, "ys": ys})

    gdf = countries_gdf.copy()
    gdf["imp_tonnes"] = gdf["ISO_A3_EH"].map(total_by_iso).fillna(0.0)

    fig = plt.figure(figsize=(14, 7.6), dpi=130, facecolor=BG_COLOR)
    ax = fig.add_axes([0.02, 0.06, 0.96, 0.81], facecolor=BG_COLOR)
    ax.set_xlim(-170, 180)
    ax.set_ylim(-56, 78)
    ax.set_aspect("equal")
    ax.set_axis_off()

    # Base land for zero / < 1,000 t countries
    gdf.plot(ax=ax, color=LAND_COLOR, linewidth=0.35, edgecolor=BORDER_COLOR, zorder=1)

    cmap = mcolors.LinearSegmentedColormap.from_list(
        "cmap_combined", ["#FCEAEA", "#F6C2C2", "#E68A8A", "#C94C4C"]
    )
    active = gdf[gdf["imp_tonnes"] >= 1e3]
    vmax_imp = max(float(active["imp_tonnes"].max()), 1e4)
    norm_log = mcolors.LogNorm(vmin=1e3, vmax=vmax_imp)
    active.plot(
        ax=ax,
        column="imp_tonnes",
        cmap=cmap,
        norm=norm_log,
        linewidth=0.35,
        edgecolor=BORDER_COLOR,
        zorder=1.5,
    )

    # Minimalist log-scale colorbar (bottom-center, clear of legend and attribution)
    cax = fig.add_axes([0.425, 0.030, 0.125, 0.011])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm_log)
    cb = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cb.ax.minorticks_off()
    cb.set_ticks([1e3, 1e4, 1e5, 1e6])
    cb.set_ticklabels(["1k", "10k", "100k", "1M t"])
    cb.ax.tick_params(labelsize=6.8, colors=MUTED_TEXT, length=0, pad=2)
    fig.text(0.418, 0.035, "Importaciones (log):", color=MUTED_TEXT, fontsize=7.0, ha="right", va="center")

    max_flow = max(f["tonnes"] for f in all_flows)
    min_flow = min(f["tonnes"] for f in all_flows)

    for f in reversed(all_flows):
        norm = (np.log1p(f["tonnes"]) - np.log1p(min_flow)) / max(
            np.log1p(max_flow) - np.log1p(min_flow), 1e-6
        )
        lw = 0.75 + 2.2 * norm
        alpha = 0.28 + 0.40 * norm
        ax.plot(f["xs"], f["ys"], color=flow_color, linewidth=lw, alpha=alpha, zorder=2)

    top_combined = sorted(
        [(iso, name_by_iso[iso], t) for iso, t in total_by_iso.items()],
        key=lambda x: x[2],
        reverse=True,
    )
    top_exporters = sorted(
        [(iso, name_by_iso[iso], t) for iso, t in exporter_by_iso.items()],
        key=lambda x: x[2],
        reverse=True,
    )

    label_offsets = {
        "KOR": (-9.0, 4.5),
        "NLD": (-6.0, 4.8),
        "BEL": (-7.5, -4.5),
        "TUR": (0.0, -4.5),
        "CAN": (0.0, 5.0),
        "USA": (0.0, 4.5),
        "ARE": (-6.0, 4.5),
        "IND": (0.0, -5.0),
    }
    for rank, (iso, label, tonnes) in enumerate(top_combined[:6]):
        x, y = country_pts[iso]
        dx_off, dy_off = label_offsets.get(iso, (0.0, 4.2 if rank % 2 == 0 else -4.5))
        ax.text(
            x + dx_off,
            y + dy_off,
            label,
            color=TEXT_COLOR,
            fontsize=8.0,
            fontweight="bold",
            ha="center",
            va="center",
            zorder=6,
            path_effects=[pe.withStroke(linewidth=2.6, foreground=BG_COLOR)],
        )

    fig.text(
        0.03,
        0.935,
        "Flujos globales de desechos peligrosos y reciclables (2023)",
        color=TEXT_COLOR,
        fontsize=15.0,
        fontweight="bold",
        ha="left",
    )
    fig.text(
        0.03,
        0.90,
        "Corredores bilaterales de importación (toneladas) · Códigos HS 3825, 8549, 2620 y 3915",
        color=MUTED_TEXT,
        fontsize=9.5,
        ha="left",
    )

    fig.text(
        0.97,
        0.025,
        "Día 13 · Interacciones | UN Comtrade (2023, flowCode=M) y Natural Earth · Solo comercio legal reportado",
        color=MUTED_TEXT,
        fontsize=7.3,
        ha="right",
    )

    # Stacked column of two frameless insets in the empty Pacific Ocean: Top Importers & Top Exporters
    for inset_rect, title, data_list, cat_map in (
        ([0.085, 0.28, 0.155, 0.16], "Principales importadores (2023)", top_combined[:5][::-1], imp_by_cat_iso),
        ([0.085, 0.085, 0.155, 0.16], "Principales exportadores (2023)", top_exporters[:5][::-1], exp_by_cat_iso),
    ):
        inset = fig.add_axes(inset_rect, facecolor=BG_COLOR)
        for spine in inset.spines.values():
            spine.set_visible(False)
        y_pos = np.arange(len(data_list))
        lefts = np.zeros(len(data_list))
        for code in ("3825", "8549", "2620", "3915"):
            vals = np.array([cat_map[code].get(iso, 0.0) for iso, _, _ in data_list])
            inset.barh(y_pos, vals, left=lefts, color=COMBINED_STYLE[code]["trail"], alpha=0.9, height=0.56)
            lefts += vals
        inset.set_yticks(y_pos)
        inset.set_yticklabels([name for _, name, _ in data_list], color=TEXT_COLOR, fontsize=7.6)
        inset.tick_params(axis="y", length=0, pad=5)
        inset.set_xticks([])
        inset.set_xlim(0, max(lefts) * 1.42)
        inset.set_title(title, color=TEXT_COLOR, fontsize=8.2, fontweight="bold", loc="left", pad=4)
        for yp, val in zip(y_pos, lefts):
            inset.text(val + max(lefts) * 0.03, yp, format_tonnes(float(val)), color=MUTED_TEXT, fontsize=7.0, va="center")

    # Compact 4-category legend for the stacked bars (bottom-left empty margin below Top Exporters)
    bar_legend_items = [
        ("3825", "Químicos", 0.062),
        ("8549", "Electrónicos", 0.072),
        ("2620", "Metales", 0.056),
        ("3915", "Plásticos", 0.060),
    ]
    x_bl = 0.055
    for code, short_lbl, step in bar_legend_items:
        fig.text(x_bl, 0.035, "■", color=COMBINED_STYLE[code]["trail"], fontsize=8.5, va="center")
        fig.text(x_bl + 0.011, 0.035, short_lbl, color=MUTED_TEXT, fontsize=7.2, va="center")
        x_bl += step

    # Always draw arrowheads at every destination (kept in both PNG and GIF)
    png_path = output_dir / "day13-all-waste-flows.png"
    for f in all_flows:
        xs, ys = f["xs"], f["ys"]
        ax.annotate(
            "",
            xy=(xs[-1], ys[-1]),
            xytext=(xs[-4], ys[-4]),
            arrowprops=dict(arrowstyle="-|>", color=particle_color, lw=0.95, mutation_scale=8.5),
            zorder=4,
        )
    fig.savefig(png_path, dpi=180, facecolor=BG_COLOR)

    fig.canvas.draw()
    bg_buf = fig.canvas.copy_from_bbox(ax.bbox)

    n_frames = 44
    n_pts = len(all_flows[0]["xs"])
    particles = ax.scatter([], [], s=[], c=[], alpha=0.95, edgecolors="none", zorder=7, animated=True)
    tails = ax.scatter([], [], s=[], c=[], alpha=0.42, edgecolors="none", zorder=6, animated=True)

    rng = np.random.default_rng(13)
    flow_meta = []
    for f in all_flows:
        norm = (np.log1p(f["tonnes"]) - np.log1p(min_flow)) / max(
            np.log1p(max_flow) - np.log1p(min_flow), 1e-6
        )
        n_dots = 3 if norm > 0.65 else (2 if norm > 0.3 else 1)
        phase = float(rng.uniform(0, 1))
        size = 15.0 + 30.0 * norm
        flow_meta.append((f["xs"], f["ys"], n_dots, phase, size))

    frames: list[Image.Image] = []
    head_rgba = mcolors.to_rgba(particle_color, 0.94)
    tail_rgba = mcolors.to_rgba(flow_color, 0.45)

    for frame_idx in range(n_frames):
        t_global = frame_idx / n_frames
        hx, hy, hs = [], [], []
        tx, ty, ts = [], [], []

        for xs, ys, n_dots, phase, size in flow_meta:
            for d in range(n_dots):
                prog = (t_global + phase + d / n_dots) % 1.0
                idx = min(int(prog * (n_pts - 1)), n_pts - 1)
                hx.append(xs[idx])
                hy.append(ys[idx])
                hs.append(size)
                for lag, scale in ((3, 0.65), (6, 0.35)):
                    l_idx = max(idx - lag, 0)
                    tx.append(xs[l_idx])
                    ty.append(ys[l_idx])
                    ts.append(size * scale)

        fig.canvas.restore_region(bg_buf)
        particles.set_offsets(np.column_stack([hx, hy]))
        particles.set_sizes(hs)
        particles.set_facecolors([head_rgba] * len(hx))

        tails.set_offsets(np.column_stack([tx, ty]))
        tails.set_sizes(ts)
        tails.set_facecolors([tail_rgba] * len(tx))

        ax.draw_artist(tails)
        ax.draw_artist(particles)
        fig.canvas.blit(ax.bbox)

        rgba = np.asarray(fig.canvas.buffer_rgba())
        frames.append(Image.fromarray(rgba).convert("RGB"))

    gif_path = output_dir / "day13-all-waste-flows.gif"
    frames[0].save(
        gif_path,
        save_all=True,
        append_images=frames[1:],
        duration=75,
        loop=0,
        optimize=True,
    )
    plt.close(fig)
    print(f"RENDERED {gif_path.name} and {png_path.name}")


def render(raw_dir: Path, output_dir: Path) -> None:
    """Render 4 animated waste-flow GIFs, 4 summary PNGs, and 1 combined map into output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    countries_gdf, country_pts = load_country_geometries(raw_dir)
    reporters, partners = load_area_maps(raw_dir)
    for cfg in CATEGORIES:
        render_category(cfg, countries_gdf, country_pts, reporters, partners, raw_dir, output_dir)
    render_combined(countries_gdf, country_pts, reporters, partners, raw_dir, output_dir)


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
