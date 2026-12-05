"""Day 24 — Network: Motifs urbanos de México (3-node and 4-node graphlets).

Renders a 6-city comparative poster of full-city street networks built with
OSMnx + city2graph (EPSG:6372) and analyzed via exact 3-node and 4-node
connected induced subgraph (graphlet) enumeration.

Usage:
    uv run python day24/map.py
"""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = [
    "Helvetica Neue",
    "Avenir Next",
    "Arial",
    "DejaVu Sans",
]
from matplotlib.collections import LineCollection
from matplotlib.gridspec import GridSpec
from matplotlib.lines import Line2D
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np


DAY_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = DAY_DIR / "data" / "processed"
MOTIFS_DIR = PROCESSED_DIR / "motifs"
OUTPUT_DIR = DAY_DIR / "output"
PANELS_DIR = OUTPUT_DIR / "panels"
OUT_PNG = OUTPUT_DIR / "day24-mexico-urban-motifs.png"

# Editorial palette — warm ivory paper + high-contrast structural hues
BG_PAPER = "#FAF8F4"
PANEL_BG = "#F3F0E9"
PANEL_BORDER = "#D9D4C8"
INK_DARK = "#171717"
INK_MID = "#4A4843"
INK_LIGHT = "#7A766E"

COL_ACYCLIC = "#C8C3B8"   # P4 / K13 only (no short cycles)
COL_C4 = "#0D7385"        # Bipartite 4-cycles (C4 grid blocks)
COL_TRI = "#D64933"       # Odd-cycle / triangular motifs (K3, paw, diamond)
COL_BOTH = "#7A3B6E"      # Edges participating in both C4 and triangular motifs
COL_K4 = "#E6A817"        # Unique K4 highlight (Mérida)

# City order: most gridded (highest C4/paw) -> most organic/triangular (lowest C4/paw)
CITY_ORDER = ["merida", "cancun", "puebla", "oaxaca", "zacatecas", "guanajuato"]

# Per-city visual crop quantiles (captures continuous urban footprint cleanly while
# full municipal LCC stats are reported in every panel header)
CITY_CROP_QUANTILE = {
    "merida": (0.04, 0.96),
    "cancun": (0.03, 0.97),
    "puebla": (0.04, 0.96),
    "oaxaca": (0.02, 0.98),
    "zacatecas": (0.10, 0.90),
    "guanajuato": (0.13, 0.87),
}


def _display_name(meta: dict) -> str:
    return "Oaxaca" if meta["slug"] == "oaxaca" else meta["name"]


def _edges_to_segments(gdf: gpd.GeoDataFrame) -> list[np.ndarray]:
    segs: list[np.ndarray] = []
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            continue
        if geom.geom_type == "LineString":
            segs.append(np.asarray(geom.coords))
        elif geom.geom_type == "MultiLineString":
            for part in geom.geoms:
                segs.append(np.asarray(part.coords))
    return segs


def _compute_square_extent(
    nodes: gpd.GeoDataFrame, q_lo: float, q_hi: float, pad_frac: float = 0.06
) -> tuple[float, float, float, float]:
    xs = nodes.geometry.x.to_numpy()
    ys = nodes.geometry.y.to_numpy()
    x0, x1 = float(np.quantile(xs, q_lo)), float(np.quantile(xs, q_hi))
    y0, y1 = float(np.quantile(ys, q_lo)), float(np.quantile(ys, q_hi))
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    span = max(x1 - x0, y1 - y0) * (1.0 + 2.0 * pad_frac)
    half = 0.5 * span
    return cx - half, cx + half, cy - half, cy + half


def _nice_scale_km(span_m: float) -> float:
    target_km = (span_m / 1000.0) * 0.22
    for cand in (0.5, 1.0, 2.0, 3.0, 5.0, 10.0):
        if cand >= target_km * 0.75:
            return cand
    return 5.0


def _draw_scale_bar(
    ax: plt.Axes,
    xmin: float,
    xmax: float,
    ymin: float,
    ymax: float,
    corner: str = "bl",
) -> None:
    span = xmax - xmin
    bar_km = _nice_scale_km(span)
    bar_m = bar_km * 1000.0
    if corner == "br":
        x_start = xmax - span * 0.045 - bar_m
    else:
        x_start = xmin + span * 0.045
    y_pos = ymin + span * 0.048
    halo = [pe.withStroke(linewidth=3.0, foreground=PANEL_BG)]
    ax.plot(
        [x_start, x_start + bar_m],
        [y_pos, y_pos],
        color=INK_DARK,
        lw=1.8,
        solid_capstyle="butt",
        zorder=12,
    )
    tick_h = span * 0.011
    ax.plot([x_start, x_start], [y_pos - tick_h, y_pos + tick_h], color=INK_DARK, lw=1.2, zorder=12)
    ax.plot(
        [x_start + bar_m, x_start + bar_m],
        [y_pos - tick_h, y_pos + tick_h],
        color=INK_DARK,
        lw=1.2,
        zorder=12,
    )
    label = f"{int(bar_km)} km" if bar_km >= 1 else f"{int(bar_km * 1000)} m"
    ax.text(
        x_start + 0.5 * bar_m,
        y_pos + span * 0.018,
        label,
        ha="center",
        va="bottom",
        fontsize=7.6,
        fontweight="medium",
        color=INK_DARK,
        path_effects=halo,
        zorder=12,
    )


def _draw_mini_graphlet(
    ax: plt.Axes,
    cx: float,
    cy: float,
    r: float,
    coords: list[tuple[float, float]],
    edges: list[tuple[int, int]],
    color: str,
    title: str,
    subtitle: str,
) -> None:
    pts = [(cx + x * r, cy + y * r) for x, y in coords]
    for i, j in edges:
        ax.plot(
            [pts[i][0], pts[j][0]],
            [pts[i][1], pts[j][1]],
            color=color,
            lw=2.0,
            solid_capstyle="round",
            zorder=3,
        )
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax.scatter(xs, ys, s=34, facecolor=BG_PAPER, edgecolor=color, linewidth=1.8, zorder=4)
    ax.text(
        cx,
        cy - r * 1.48,
        title,
        ha="center",
        va="top",
        fontsize=8.8,
        fontweight="bold",
        color=INK_DARK,
    )
    ax.text(
        cx,
        cy - r * 2.05,
        subtitle,
        ha="center",
        va="top",
        fontsize=7.1,
        color=INK_MID,
    )


def _draw_graphlet_catalog(ax: plt.Axes, summary: list[dict]) -> None:
    ax.set_facecolor(PANEL_BG)
    for spine in ax.spines.values():
        spine.set_edgecolor(PANEL_BORDER)
        spine.set_linewidth(0.9)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.22, 4.4)

    ax.text(
        0.35,
        4.05,
        "Catálogo de los 8 graphlets inducidos (3 y 4 nodos)",
        fontsize=10.5,
        fontweight="bold",
        color=INK_DARK,
        va="top",
    )
    ax.text(
        0.35,
        3.62,
        "Total exacto en las 6 ciudades · 399,272 de 3 nodos y 980,013 de 4 nodos",
        fontsize=8.0,
        color=INK_MID,
        va="top",
    )

    totals = {
        g: sum(r["counts"][g] for r in summary)
        for g in ("P3", "K3", "P4", "K13", "C4", "paw", "diamond", "K4")
    }

    # Row 1: 3-node (2) + acyclic 4-node (2)
    # Row 2: cyclic 4-node (4)
    specs = [
        # (cx, cy, coords, edges, color, title, subtitle)
        (
            1.3,
            2.55,
            [(-0.9, -0.35), (0.0, 0.55), (0.9, -0.35)],
            [(0, 1), (1, 2)],
            INK_MID,
            "P3 (3 nodos)",
            f"{totals['P3']:,}",
        ),
        (
            3.75,
            2.55,
            [(-0.8, -0.5), (0.8, -0.5), (0.0, 0.72)],
            [(0, 1), (1, 2), (2, 0)],
            COL_TRI,
            "K3 · triángulo",
            f"{totals['K3']:,}",
        ),
        (
            6.25,
            2.55,
            [(-1.05, -0.3), (-0.35, 0.4), (0.35, -0.3), (1.05, 0.4)],
            [(0, 1), (1, 2), (2, 3)],
            INK_MID,
            "P4 · camino",
            f"{totals['P4']:,}",
        ),
        (
            8.7,
            2.55,
            [(0.0, 0.0), (0.0, 0.85), (-0.8, -0.55), (0.8, -0.55)],
            [(0, 1), (0, 2), (0, 3)],
            INK_MID,
            "K1,3 · estrella",
            f"{totals['K13']:,}",
        ),
        (
            1.3,
            0.95,
            [(-0.65, -0.65), (0.65, -0.65), (0.65, 0.65), (-0.65, 0.65)],
            [(0, 1), (1, 2), (2, 3), (3, 0)],
            COL_C4,
            "C4 · cuadra",
            f"{totals['C4']:,}",
        ),
        (
            3.75,
            0.95,
            [(-0.85, -0.55), (0.15, -0.55), (-0.35, 0.55), (1.0, 0.3)],
            [(0, 1), (1, 2), (2, 0), (1, 3)],
            COL_TRI,
            "paw (K3 + e)",
            f"{totals['paw']:,}",
        ),
        (
            6.25,
            0.95,
            [(0.0, 0.75), (-0.75, 0.0), (0.0, -0.75), (0.75, 0.0)],
            [(0, 1), (1, 2), (2, 3), (3, 0), (1, 3)],
            COL_TRI,
            "diamond (K4 − e)",
            f"{totals['diamond']:,}",
        ),
        (
            8.7,
            0.95,
            [(-0.65, -0.65), (0.65, -0.65), (0.65, 0.65), (-0.65, 0.65)],
            [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3)],
            COL_K4,
            "K4 · clique",
            f"{totals['K4']:,} (solo Mérida)",
        ),
    ]
    for cx, cy, coords, edges, color, title, sub in specs:
        _draw_mini_graphlet(ax, cx, cy, 0.42, coords, edges, color, title, sub)


def _draw_enrichment_panel(ax: plt.Axes, summary_by_slug: dict[str, dict]) -> None:
    ax.set_facecolor(PANEL_BG)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_edgecolor(PANEL_BORDER)
        ax.spines[spine].set_linewidth(0.9)

    cities = [summary_by_slug[s] for s in CITY_ORDER]
    city_labels = [c["name"].replace("Oaxaca de Juárez", "Oaxaca") for c in cities]
    y_pos = np.arange(len(cities))[::-1]

    metrics = [
        ("C4", "log2_rel_4node", COL_C4, "o", "C4 (cuadra bipartita)"),
        ("K3", "log2_rel_3node", "#E88B28", "s", "K3 (triángulo)"),
        ("paw", "log2_rel_4node", COL_TRI, "D", "paw (K3 + arista)"),
        ("diamond", "log2_rel_4node", "#8E1F2F", "^", "diamond (K4 − e)"),
    ]

    ax.axvline(0.0, color=INK_LIGHT, lw=1.0, ls="--", zorder=1)
    for y in y_pos:
        ax.axhline(y, color=PANEL_BORDER, lw=0.6, alpha=0.8, zorder=0)

    offsets = [-0.21, -0.07, 0.07, 0.21]
    for (g, key, col, marker, label), dy in zip(metrics, offsets):
        vals = [c[key][g] for c in cities]
        for y, v in zip(y_pos, vals):
            ax.plot([0, v], [y + dy, y + dy], color=col, lw=1.6, alpha=0.55, zorder=2)
        ax.scatter(
            vals,
            y_pos + dy,
            color=col,
            marker=marker,
            s=42,
            edgecolor=PANEL_BG,
            linewidth=0.6,
            label=label,
            zorder=4,
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(city_labels, fontsize=9.0, fontweight="bold", color=INK_DARK)
    ax.set_xlim(-1.75, 1.15)
    ax.set_xticks([-1.5, -1.0, -0.5, 0.0, 0.5, 1.0])
    ax.set_xticklabels(["−1.5", "−1.0", "−0.5", "0", "+0.5", "+1.0"], fontsize=8.0, color=INK_MID)
    ax.set_xlabel(
        "Enriquecimiento relativo: log₂(proporción ciudad / promedio 6 ciudades)",
        fontsize=8.2,
        color=INK_MID,
        labelpad=5,
    )
    ax.set_title(
        "Inversión topológica: llanura reticular vs. cañada minera",
        fontsize=10.5,
        fontweight="bold",
        color=INK_DARK,
        loc="left",
        pad=10,
    )
    ax.text(
        -1.68,
        5.56,
        "subrepresentado",
        fontsize=7.6,
        style="italic",
        color=INK_LIGHT,
        ha="left",
        va="bottom",
    )
    ax.text(
        1.08,
        5.56,
        "sobrerrepresentado",
        fontsize=7.6,
        style="italic",
        color=INK_LIGHT,
        ha="right",
        va="bottom",
    )
    ax.set_ylim(-0.6, 5.75)
    ax.legend(
        loc="lower left",
        frameon=True,
        facecolor=BG_PAPER,
        edgecolor=PANEL_BORDER,
        fontsize=7.4,
        ncol=2,
        handletextpad=0.3,
        columnspacing=0.8,
        borderpad=0.4,
    )


def _render_city_on_axis(
    ax: plt.Axes,
    slug: str,
    meta: dict,
    rank_idx: int | None = None,
    standalone: bool = False,
) -> tuple[float, float]:
    """Draw a single city's motif-colored street network onto `ax`."""
    ax.set_facecolor(PANEL_BG)
    for spine in ax.spines.values():
        if standalone:
            spine.set_visible(False)
        else:
            spine.set_edgecolor(PANEL_BORDER)
            spine.set_linewidth(0.9)

    nodes = gpd.read_parquet(MOTIFS_DIR / f"{slug}_nodes.parquet")
    edges = gpd.read_parquet(MOTIFS_DIR / f"{slug}_edges.parquet")

    has_c4 = edges["g_C4"] > 0
    has_tri = (edges["g_K3"] > 0) | (edges["g_paw"] > 0) | (edges["g_diamond"] > 0)
    mask_both = has_c4 & has_tri
    mask_c4_only = has_c4 & (~has_tri)
    mask_tri_only = has_tri & (~has_c4)
    mask_acyclic = (~has_c4) & (~has_tri)

    dense = len(edges) > 25000
    scale_lw = 1.35 if standalone else 1.0
    lw_acyc = (0.34 if dense else 0.55) * scale_lw
    lw_c4 = (0.50 if dense else 0.78) * scale_lw
    lw_both = (0.60 if dense else 0.90) * scale_lw
    lw_tri = (0.72 if dense else 1.05) * scale_lw

    layers = [
        (mask_acyclic, COL_ACYCLIC, lw_acyc, 0.78, 1),
        (mask_c4_only, COL_C4, lw_c4, 0.88, 2),
        (mask_both, COL_BOTH, lw_both, 0.90, 3),
        (mask_tri_only, COL_TRI, lw_tri, 0.95, 4),
    ]
    for mask, color, lw, alpha, z in layers:
        segs = _edges_to_segments(edges.loc[mask])
        if segs:
            lc = LineCollection(segs, colors=color, linewidths=lw, alpha=alpha, zorder=z)
            ax.add_collection(lc)

    if slug == "merida" and (nodes["g_K4"] > 0).any():
        k4_nodes = nodes.loc[nodes["g_K4"] > 0]
        kx = float(k4_nodes.geometry.x.mean())
        ky = float(k4_nodes.geometry.y.mean())
        ax.scatter(
            [kx],
            [ky],
            s=95 if standalone else 75,
            facecolor=COL_K4,
            edgecolor=INK_DARK,
            linewidth=1.1,
            zorder=9,
        )
        ax.annotate(
            "Único K4\n(1 en 980k)",
            xy=(kx, ky),
            xytext=(38, -22) if standalone else (-68, -28),
            textcoords="offset points",
            fontsize=8.5 if standalone else 7.2,
            fontweight="bold",
            color=INK_DARK,
            bbox={"boxstyle": "round,pad=0.26", "fc": "#FFF8E1", "ec": COL_K4, "lw": 1.0},
            arrowprops={"arrowstyle": "->", "color": INK_DARK, "lw": 1.0},
            zorder=15,
        )

    q_lo, q_hi = CITY_CROP_QUANTILE[slug]
    xmin, xmax, ymin, ymax = _compute_square_extent(nodes, q_lo, q_hi)
    if standalone and slug == "merida":
        shift_y = (ymax - ymin) * 0.085
        ymin += shift_y
        ymax += shift_y
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])

    _draw_scale_bar(ax, xmin, xmax, ymin, ymax)

    ratio = meta["counts"]["C4"] / meta["counts"]["paw"]
    pct_c4 = float(has_c4.mean() * 100.0)
    pct_tri = float(has_tri.mean() * 100.0)

    if not standalone:
        name = _display_name(meta)
        title_str = f"{rank_idx + 1}. {name}" if rank_idx is not None else name
        ax.set_title(title_str, loc="left", fontsize=11.5, fontweight="bold", color=INK_DARK, pad=18)
        ax.text(
            0.0,
            1.015,
            f"{meta['lcc_nodes']:,} nodos · {meta['lcc_edges']:,} aristas · C4: {pct_c4:.0f}% · Tri: {pct_tri:.0f}%",
            transform=ax.transAxes,
            fontsize=7.6,
            color=INK_MID,
            ha="left",
            va="bottom",
        )
        badge_col = COL_C4 if ratio >= 1.5 else (INK_MID if ratio >= 1.0 else COL_TRI)
        ax.text(
            1.0,
            1.045,
            f"C4/paw = {ratio:.2f}",
            transform=ax.transAxes,
            fontsize=8.2,
            fontweight="bold",
            color="#FFFFFF",
            ha="right",
            va="bottom",
            bbox={"boxstyle": "round,pad=0.24", "fc": badge_col, "ec": "none"},
        )
    return pct_c4, pct_tri


def render_standalone_panels(summary: list[dict], summary_by_slug: dict[str, dict]) -> list[Path]:
    """Export each of the 6 city maps, the enrichment chart, and the graphlet catalog separately."""
    PANELS_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    legend_handles = [
        Line2D([0], [0], color=COL_C4, lw=2.4, label="Ciclo C4 (cuadra)"),
        Line2D([0], [0], color=COL_TRI, lw=2.4, label="Triangular (K3 / paw / diamond)"),
        Line2D([0], [0], color=COL_BOTH, lw=2.4, label="Mixta (C4 + triángulo)"),
        Line2D([0], [0], color=COL_ACYCLIC, lw=2.0, label="Solo acíclica (P4 / K1,3)"),
    ]

    # Per-city corner layout chosen specifically over empty paper so chrome never covers urban fabric
    # (title_corner, badge_scale_corner, legend_corner)
    city_chrome = {
        "merida": ("tl", "bl", "br"),
        "cancun": ("tl", "bl", "br"),
        "puebla": ("tl", "bl", "br"),
        "oaxaca": ("tr", "bl", "bl"),      # Centro Histórico is bottom-right -> keep bottom-right 100% clear!
        "zacatecas": ("tl", "bl", "br"),
        "guanajuato": ("tl", "bl", "br"),
    }
    text_halo = [pe.withStroke(linewidth=3.5, foreground=PANEL_BG)]

    # 1–6: Individual city maps — true full-bleed edge-to-edge canvas, unobstructed
    for idx, slug in enumerate(CITY_ORDER):
        meta = summary_by_slug[slug]
        ratio = meta["counts"]["C4"] / meta["counts"]["paw"]
        badge_col = COL_C4 if ratio >= 1.5 else (INK_MID if ratio >= 1.0 else COL_TRI)
        title_corner, _, legend_corner = city_chrome[slug]

        fig = plt.figure(figsize=(8.5, 8.5), facecolor=PANEL_BG)
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        pct_c4, pct_tri = _render_city_on_axis(ax, slug, meta, rank_idx=idx, standalone=True)

        # Clean, borderless city title + stats in the city's emptiest top corner
        if title_corner == "tr":
            tx, tha = 0.968, "right"
        else:
            tx, tha = 0.032, "left"

        ax.text(
            tx,
            0.966,
            _display_name(meta),
            transform=ax.transAxes,
            fontsize=22.0,
            fontweight="bold",
            color=INK_DARK,
            va="top",
            ha=tha,
            path_effects=text_halo,
            zorder=13,
        )
        ax.text(
            tx,
            0.916,
            f"{meta['lcc_nodes']:,} nodos · {meta['lcc_edges']:,} aristas\n"
            f"C4: {pct_c4:.0f}% · Triangulares: {pct_tri:.0f}%",
            transform=ax.transAxes,
            fontsize=8.2,
            color=INK_MID,
            va="top",
            ha=tha,
            linespacing=1.4,
            path_effects=text_halo,
            zorder=13,
        )

        # C4/paw badge placed in a bottom corner (never covering top urban fabric)
        if legend_corner == "bl":
            # Oaxaca: stack C4/paw + compact legend cleanly in the wide-open bottom-left above scale bar
            ax.text(
                0.032,
                0.228,
                f"C4 / paw = {ratio:.2f}",
                transform=ax.transAxes,
                fontsize=9.6,
                fontweight="bold",
                color="#FFFFFF",
                ha="left",
                va="bottom",
                bbox={"boxstyle": "round,pad=0.34", "fc": badge_col, "ec": "none", "alpha": 0.95},
                zorder=13,
            )
            leg = ax.legend(
                handles=legend_handles,
                loc="lower left",
                bbox_to_anchor=(0.026, 0.105),
                ncol=1,
                frameon=True,
                facecolor=PANEL_BG,
                edgecolor="none",
                framealpha=0.82,
                fontsize=7.6,
                handlelength=1.6,
                borderpad=0.3,
            )
            leg.set_zorder(13)
            ax.text(
                0.032,
                0.014,
                "© OpenStreetMap contributors (ODbL) · OSMnx + city2graph (EPSG:6372)",
                transform=ax.transAxes,
                fontsize=6.6,
                color=INK_MID,
                ha="left",
                va="bottom",
                path_effects=text_halo,
                zorder=13,
            )
        else:
            # Other 5 cities: C4/paw badge neatly above scale bar in bottom-left, compact legend in bottom-right
            ax.text(
                0.045,
                0.105,
                f"C4 / paw = {ratio:.2f}",
                transform=ax.transAxes,
                fontsize=9.6,
                fontweight="bold",
                color="#FFFFFF",
                ha="left",
                va="bottom",
                bbox={"boxstyle": "round,pad=0.34", "fc": badge_col, "ec": "none", "alpha": 0.95},
                zorder=13,
            )
            leg = ax.legend(
                handles=legend_handles,
                loc="lower right",
                bbox_to_anchor=(0.975, 0.038),
                ncol=2,
                frameon=True,
                facecolor=PANEL_BG,
                edgecolor="none",
                framealpha=0.84,
                fontsize=7.5,
                handlelength=1.5,
                columnspacing=0.9,
                borderpad=0.32,
            )
            leg.set_zorder(13)
            ax.text(
                0.975,
                0.012,
                "© OpenStreetMap contributors (ODbL) · OSMnx + city2graph (EPSG:6372)",
                transform=ax.transAxes,
                fontsize=6.6,
                color=INK_MID,
                ha="right",
                va="bottom",
                path_effects=text_halo,
                zorder=13,
            )

        out_path = PANELS_DIR / f"{idx + 1:02d}-{slug}.png"
        fig.savefig(out_path, dpi=240, facecolor=PANEL_BG)
        plt.close(fig)
        written.append(out_path)
        print(f"Rendered {out_path}")

    # 7: Standalone enrichment chart
    fig = plt.figure(figsize=(9.5, 6.2), facecolor=BG_PAPER)
    ax_enr = fig.add_axes([0.145, 0.16, 0.81, 0.68])
    _draw_enrichment_panel(ax_enr, summary_by_slug)
    ax_enr.set_title("", loc="left")
    fig.text(
        0.045,
        0.955,
        "30 DAY MAP CHALLENGE · DÍA 24: NETWORK",
        fontsize=8.5,
        fontweight="bold",
        color=COL_C4,
        va="top",
    )
    fig.text(
        0.045,
        0.922,
        "Inversión topológica: llanura reticular vs. cañada minera",
        fontsize=15.5,
        fontweight="bold",
        color=INK_DARK,
        va="top",
    )
    fig.text(
        0.045,
        0.025,
        "Censo exacto de subgrafos inducidos de 3 y 4 nodos sobre la red vial completa de cada municipio (OSM + city2graph). © OpenStreetMap contributors (ODbL).",
        fontsize=7.2,
        color=INK_LIGHT,
        va="bottom",
    )
    out_enr = PANELS_DIR / "07-enrichment.png"
    fig.savefig(out_enr, dpi=240, facecolor=BG_PAPER)
    plt.close(fig)
    written.append(out_enr)
    print(f"Rendered {out_enr}")

    # 8: Standalone 8-graphlet catalog
    fig = plt.figure(figsize=(8.8, 5.0), facecolor=BG_PAPER)
    ax_cat = fig.add_axes([0.04, 0.08, 0.92, 0.86])
    _draw_graphlet_catalog(ax_cat, summary)
    fig.text(
        0.04,
        0.022,
        "Identidades exactas verificadas en las 6 ciudades: ΣC(d,2) = |P3| + 3|K3| y ΣC(d,3) = |K1,3| + |paw| + 2|diamond| + 4|K4|.",
        fontsize=7.3,
        color=INK_LIGHT,
        va="bottom",
    )
    out_cat = PANELS_DIR / "08-graphlets-catalog.png"
    fig.savefig(out_cat, dpi=240, facecolor=BG_PAPER)
    plt.close(fig)
    written.append(out_cat)
    print(f"Rendered {out_cat}")

    return written


def render() -> Path:
    summary = json.loads((PROCESSED_DIR / "motifs_summary.json").read_text(encoding="utf-8"))
    summary_by_slug = {r["slug"]: r for r in summary}

    fig = plt.figure(figsize=(15.0, 14.5), facecolor=BG_PAPER)
    gs = GridSpec(
        3,
        3,
        figure=fig,
        height_ratios=[1.0, 1.0, 0.74],
        left=0.035,
        right=0.965,
        top=0.848,
        bottom=0.072,
        wspace=0.06,
        hspace=0.175,
    )

    # --- Header ---
    fig.text(
        0.035,
        0.965,
        "30 DAY MAP CHALLENGE · DÍA 24: NETWORK",
        fontsize=8.8,
        fontweight="bold",
        color=COL_C4,
        va="top",
    )
    fig.text(
        0.035,
        0.944,
        "Motifs urbanos de México: la huella topológica de 6 ciudades",
        fontsize=20.5,
        fontweight="bold",
        color=INK_DARK,
        va="top",
    )
    fig.text(
        0.035,
        0.908,
        "Censo exacto de subgrafos inducidos de 3 y 4 nodos (graphlets) sobre la red vial completa de cada municipio (OSM + city2graph).\n"
        "Las retículas coloniales de llanura son cuasi-bipartitas (dominadas por C4); las ciudades mineras de cañada triplican los ciclos impares (K3, paw, diamond).",
        fontsize=9.2,
        color=INK_MID,
        va="top",
        linespacing=1.35,
    )

    # Top-right inline map legend
    legend_handles = [
        Line2D([0], [0], color=COL_C4, lw=2.4, label="Arista en ciclo C4 (cuadra)"),
        Line2D([0], [0], color=COL_TRI, lw=2.4, label="Arista triangular (K3 / paw / diamond)"),
        Line2D([0], [0], color=COL_BOTH, lw=2.4, label="Mixta (C4 + triángulo)"),
        Line2D([0], [0], color=COL_ACYCLIC, lw=2.0, label="Solo acíclica (P4 / K1,3)"),
    ]
    fig.legend(
        handles=legend_handles,
        loc="upper right",
        bbox_to_anchor=(0.965, 0.966),
        ncol=2,
        frameon=True,
        facecolor=PANEL_BG,
        edgecolor=PANEL_BORDER,
        fontsize=8.2,
        handlelength=1.8,
        columnspacing=1.1,
        borderpad=0.55,
    )

    # --- 6 City Map Panels ---
    for idx, slug in enumerate(CITY_ORDER):
        row = idx // 3
        col = idx % 3
        ax = fig.add_subplot(gs[row, col])
        _render_city_on_axis(ax, slug, summary_by_slug[slug], rank_idx=idx, standalone=False)

    # --- Bottom Analytical Strip ---
    gs_bot = gs[2, :].subgridspec(1, 2, width_ratios=[1.05, 1.15], wspace=0.14)
    ax_cat = fig.add_subplot(gs_bot[0, 0])
    ax_enr = fig.add_subplot(gs_bot[0, 1])

    _draw_graphlet_catalog(ax_cat, summary)
    _draw_enrichment_panel(ax_enr, summary_by_slug)

    # --- Footer ---
    fig.text(
        0.035,
        0.029,
        "Metodología: Red vial drivable de OSM simplificada a intersecciones topológicas con city2graph (segments_to_graph, componente conexa mayor por municipio, CRS EPSG:6372).\n"
        "Censo exacto de subgrafos inducidos vía ESU verificado con ΣC(d,2) y ΣC(d,3). Recorte visual centrado en la mancha urbana densa. Fuentes: © OpenStreetMap contributors (ODbL) · Milo et al. (2002), Artzy-Randrup et al. (2004), Barthelemy & Boeing (2024).",
        fontsize=7.3,
        color=INK_LIGHT,
        va="bottom",
        linespacing=1.4,
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=220, facecolor=BG_PAPER)
    plt.close(fig)
    print(f"Rendered {OUT_PNG}")

    render_standalone_panels(summary, summary_by_slug)
    return OUT_PNG


def main() -> int:
    render()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
