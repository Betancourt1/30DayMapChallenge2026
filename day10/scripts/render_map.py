"""Render standalone scientific figures (one object per image) for Day 10: Swadesh-10 / ASJP v20 Global Benchmark.

Outputs 5 independent high-resolution figures (PNG 300 DPI + editable SVG) with publication-grade editorial layout:
1. fig01_mapa_lri_global.{png,svg} (and el_silencio_de_los_tokens.{png,svg}) — Standalone Global Choropleth Map (Equal Earth)
2. fig02_distribucion_lri_control_negativo.{png,svg} — Global LRI Empirical Distribution & Permutation Null Baseline
3. fig03_recuperacion_por_familia.{png,svg} — Lexical Retrieval Index by Linguistic Family (Global, n >= 12)
4. fig04_estabilidad_conceptos_swadesh.{png,svg} — Global Stability & Error Regimes across K = 10 Swadesh Concepts
5. fig05_gradiente_latitudinal.{png,svg} — Planetary Latitudinal Gradient & Global Spearman Spatial Correlations
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import geopandas as gpd
import matplotlib.cm as cm
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.geometry import LineString


FIG_BG = "#FFFFFF"
PANEL_BG = "#F8FAFC"
OCEAN_BG = "#F1F5F9"
GRID_COLOR = "#CBD5E1"
TEXT_MAIN = "#0F172A"
TEXT_SUB = "#334155"
TEXT_MUTED = "#64748B"
UNATTESTED_FILL = "#E2E8F0"
UNATTESTED_EDGE = "#94A3B8"
CMAP_NAME = "YlGnBu"


def configure_matplotlib() -> None:
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
    plt.rcParams["axes.edgecolor"] = "#94A3B8"
    plt.rcParams["axes.linewidth"] = 0.75


def build_global_graticules(target_crs: str) -> tuple[gpd.GeoDataFrame, list[dict]]:
    lines = []
    labels = []
    # Parallels every 20 degrees from -60 to +80
    for lat in [-60, -40, -20, 0, 20, 40, 60, 80]:
        lons = np.linspace(-179.9, 179.9, 400)
        lats = np.full_like(lons, lat)
        geom = LineString(list(zip(lons, lats)))
        lines.append({"geometry": geom, "type": "lat", "val": lat})
        pt_w = (
            gpd.GeoSeries([LineString([(lons[0], lat), (lons[1], lat)])], crs="EPSG:4326")
            .to_crs(target_crs)
            .iloc[0]
            .coords[0]
        )
        suffix = "N" if lat > 0 else ("S" if lat < 0 else "")
        labels.append({"x": pt_w[0], "y": pt_w[1], "text": f"{abs(lat)}°{suffix}", "kind": "lat"})

    # Meridians every 30 degrees
    for lon in [-150, -120, -90, -60, -30, 0, 30, 60, 90, 120, 150]:
        lats = np.linspace(-65, 85, 300)
        lons = np.full_like(lats, lon)
        geom = LineString(list(zip(lons, lats)))
        lines.append({"geometry": geom, "type": "lon", "val": lon})
        pt_s = (
            gpd.GeoSeries([LineString([(lon, -65), (lon, -64)])], crs="EPSG:4326")
            .to_crs(target_crs)
            .iloc[0]
            .coords[0]
        )
        suffix = "E" if lon > 0 else ("W" if lon < 0 else "")
        labels.append({"x": pt_s[0], "y": pt_s[1], "text": f"{abs(lon)}°{suffix}", "kind": "lon"})

    return gpd.GeoDataFrame(lines, crs="EPSG:4326").to_crs(target_crs), labels


def save_both(fig: plt.Figure, png_path: Path, svg_path: Path, dpi: int = 300) -> None:
    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=dpi, bbox_inches="tight", pad_inches=0.25, facecolor=FIG_BG)
    fig.savefig(svg_path, format="svg", bbox_inches="tight", pad_inches=0.25, facecolor=FIG_BG)
    plt.close(fig)
    print(f"  -> Saved {png_path.name} & {svg_path.name}")


def render_fig01_global_map(
    gdf_proj: gpd.GeoDataFrame,
    graticules: gpd.GeoDataFrame,
    grat_labels: list[dict],
    audit: dict,
    out_dir: Path,
    dpi: int = 300,
) -> None:
    """Object 1: Standalone Global Choropleth Map."""
    att_gdf = gdf_proj[gdf_proj["has_asjp_gt"]].copy()
    unatt_gdf = gdf_proj[~gdf_proj["has_asjp_gt"]].copy()

    # Equal Earth global bounds
    bounds = gdf_proj.total_bounds
    xlim = (bounds[0] - 800_000, bounds[2] + 800_000)
    ylim = (bounds[1] - 450_000, bounds[3] + 450_000)
    map_aspect = (xlim[1] - xlim[0]) / (ylim[1] - ylim[0])

    fig_w = 16.5
    fig_h = fig_w / map_aspect + 1.45
    fig = plt.figure(figsize=(fig_w, fig_h), facecolor=FIG_BG)

    ax_map = fig.add_axes([0.035, 0.055, 0.93, 0.865], facecolor=OCEAN_BG)

    graticules.plot(ax=ax_map, color=GRID_COLOR, linewidth=0.5, linestyle="--", alpha=0.85, zorder=1)

    if not unatt_gdf.empty:
        unatt_gdf.plot(
            ax=ax_map,
            facecolor=UNATTESTED_FILL,
            edgecolor=UNATTESTED_EDGE,
            linewidth=0.22,
            hatch="////",
            alpha=0.9,
            zorder=2,
        )

    cmap = plt.get_cmap(CMAP_NAME)
    norm = mcolors.Normalize(vmin=0.0, vmax=1.0)

    att_gdf.plot(
        column="lri",
        ax=ax_map,
        cmap=cmap,
        norm=norm,
        edgecolor="#1E293B",
        linewidth=0.24,
        alpha=0.96,
        zorder=3,
    )

    ax_map.set_xlim(*xlim)
    ax_map.set_ylim(*ylim)
    ax_map.set_aspect("equal", adjustable="box")
    ax_map.set_xticks([])
    ax_map.set_yticks([])
    ax_map.set_xlabel("")
    ax_map.set_ylabel("")

    for lbl in grat_labels:
        if lbl["kind"] == "lat" and lbl["text"] not in ("60°S", "80°N") and ylim[0] + 500_000 < lbl["y"] < ylim[1] - 400_000:
            ax_map.text(
                xlim[0] + 120_000,
                lbl["y"] + 60_000,
                lbl["text"],
                color=TEXT_MUTED,
                fontsize=7.5,
                ha="left",
                va="bottom",
                zorder=4,
            )
        elif lbl["kind"] == "lon" and xlim[0] + 700_000 < lbl["x"] < xlim[1] - 700_000:
            ax_map.text(
                lbl["x"],
                ylim[0] + 110_000,
                lbl["text"],
                color=TEXT_MUTED,
                fontsize=7.5,
                ha="center",
                va="bottom",
                zorder=4,
            )

    fig.text(
        0.035,
        0.965,
        "Evaluación global de recuperación léxica en 4,494 lenguas",
        fontsize=14.0,
        fontweight="bold",
        color=TEXT_MAIN,
        ha="left",
        va="top",
    )
    fig.text(
        0.035,
        0.938,
        "Índice de Recuperación Léxica LRI = media(1 − LDN) sobre K = 10 conceptos Swadesh frente al corpus ASJP v20 (n = 3,947 atestiguadas, 37,931 pares)",
        fontsize=8.8,
        color=TEXT_SUB,
        ha="left",
        va="top",
    )

    # Globally representative callouts (well-distributed across continents, zero overlaps)
    callouts = [
        # Americas
        ("kala1399", "Kalaallisut", -65, 24),
        ("nava1243", "Navajo", -75, -16),
        ("yuca1254", "Yucatec Maya", -80, -18),
        ("nort2980", "Quechua", -75, -16),
        ("mapu1245", "Mapudungun", 70, 22),
        # Europe / Eurasia
        ("basq1248", "Basque", -65, 20),
        ("geor1208", "Georgian", -65, -18),
        ("even1259", "Evenki", 60, 22),
        ("mand1415", "Mandarin", 65, 18),
        ("tami1289", "Tamil", -65, -16),
        # Africa
        ("haus1257", "Hausa", -65, 18),
        ("yoru1245", "Yoruba", -65, -18),
        ("swah1253", "Swahili", 65, 12),
        ("nama1264", "Nama", -65, -18),
        ("zulu1248", "Zulu", 65, -16),
        # Oceania / New Guinea / Australia
        ("taga1270", "Tagalog", 65, 14),
        ("enga1252", "Enga", 65, 18),
        ("saka1292", "Sakam", 65, -18),
        ("warl1254", "Warlpiri", -65, -16),
    ]

    for code, short_name, ox, oy in callouts:
        row = att_gdf[att_gdf["glottocode"] == code]
        if row.empty:
            continue
        r = row.iloc[0]
        pt = r.geometry.representative_point()
        lri_val = r["lri"]
        cov_val = int(round(r["coverage"] * 10))
        lbl_str = f"{short_name} [{code}]: {lri_val:.2f} ({cov_val}/10)"
        ax_map.annotate(
            lbl_str,
            xy=(pt.x, pt.y),
            xytext=(ox, oy),
            textcoords="offset points",
            color=TEXT_MAIN,
            fontsize=7.0,
            ha="center",
            va="center",
            arrowprops=dict(arrowstyle="-", color="#334155", lw=0.55, alpha=0.85),
            bbox=dict(
                boxstyle="round,pad=0.22",
                facecolor="#FFFFFF",
                edgecolor="#94A3B8",
                linewidth=0.55,
                alpha=0.95,
            ),
            zorder=8,
        )

    # Colorbar in the South Indian Ocean (completely open ocean between Southern Africa and Australia)
    cbar_ax = ax_map.inset_axes([0.53, 0.082, 0.22, 0.022])
    sm = cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cbar_ax, orientation="horizontal")
    cbar.ax.tick_params(labelsize=7.6, colors=TEXT_MAIN)
    cbar.set_ticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    cbar_ax.set_title(
        "LRI",
        fontsize=8.6,
        fontweight="bold",
        color=TEXT_MAIN,
        pad=13,
    )

    null_val = audit["null_permutation_baseline"]["mean_similarity_1_minus_ldn"]
    mean_val = audit["attested_summary"]["lri_mean"]
    cbar_ax.axvline(null_val, color="#DC2626", linestyle="--", linewidth=1.2)
    cbar_ax.axvline(mean_val, color="#0F172A", linestyle="-", linewidth=1.3)
    cbar_ax.text(null_val, 1.35, f"Azar ({null_val:.2f})", color="#DC2626", fontsize=6.8, ha="center", va="bottom", fontweight="bold")
    cbar_ax.text(mean_val, 1.35, f"Media ({mean_val:.2f})", color="#0F172A", fontsize=6.8, ha="center", va="bottom", fontweight="bold")

    # Legend for unattested polygons in open South Pacific Ocean
    unatt_patch = mpatches.Patch(
        facecolor=UNATTESTED_FILL,
        edgecolor=UNATTESTED_EDGE,
        hatch="////",
        label=f"Sin referencia en ASJP v20 (n = {len(unatt_gdf)}, control negativo)",
    )
    leg = ax_map.legend(
        handles=[unatt_patch],
        loc="lower left",
        bbox_to_anchor=(0.035, 0.035),
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
        fontsize=7.8,
        framealpha=0.95,
    )
    for text in leg.get_texts():
        text.set_color(TEXT_SUB)

    # Metric scale bar (5,000 km) in open South Pacific ocean above legend
    sb_x0 = xlim[0] + (xlim[1] - xlim[0]) * 0.040
    sb_y0 = ylim[0] + (ylim[1] - ylim[0]) * 0.125
    ax_map.plot([sb_x0, sb_x0 + 5_000_000], [sb_y0, sb_y0], color=TEXT_MAIN, lw=1.8, zorder=9)
    ax_map.plot([sb_x0, sb_x0], [sb_y0 - 80_000, sb_y0 + 80_000], color=TEXT_MAIN, lw=1.2, zorder=9)
    ax_map.plot([sb_x0 + 2_500_000, sb_x0 + 2_500_000], [sb_y0 - 60_000, sb_y0 + 60_000], color=TEXT_MAIN, lw=1.0, zorder=9)
    ax_map.plot([sb_x0 + 5_000_000, sb_x0 + 5_000_000], [sb_y0 - 80_000, sb_y0 + 80_000], color=TEXT_MAIN, lw=1.2, zorder=9)
    ax_map.text(sb_x0 + 2_500_000, sb_y0 + 100_000, "5,000 km", color=TEXT_MAIN, fontsize=7.8, ha="center", va="bottom", fontweight="bold")

    fig.text(
        0.035,
        0.030,
        "Proyección: Equal Earth Global (EPSG:8857, lon_0 = 11°E) · Polígonos: Glottography Consortium v2.0 (Asher & Moseley 2007, CC-BY 4.0) · Referencia fonética: ASJP v20 · Modelo: gemini-3.8-flash (T = 0.0).",
        fontsize=7.4,
        color=TEXT_MUTED,
        ha="left",
        va="top",
        linespacing=1.35,
    )

    p_png = out_dir / "fig01_mapa_lri_global.png"
    p_svg = out_dir / "fig01_mapa_lri_global.svg"
    save_both(fig, p_png, p_svg, dpi=dpi)

    shutil.copyfile(p_png, out_dir / "el_silencio_de_los_tokens.png")
    shutil.copyfile(p_svg, out_dir / "el_silencio_de_los_tokens.svg")


def render_fig02_distribution(
    gdf_proj: gpd.GeoDataFrame,
    audit: dict,
    out_dir: Path,
    dpi: int = 300,
) -> None:
    """Object 2: Global Empirical Distribution of LRI vs. Random Permutation Baseline."""
    att_gdf = gdf_proj[gdf_proj["has_asjp_gt"]]
    null_val = audit["null_permutation_baseline"]["mean_similarity_1_minus_ldn"]
    p95_val = audit["null_permutation_baseline"]["p95_threshold"]
    mean_val = audit["attested_summary"]["lri_mean"]
    sd_val = audit["attested_summary"]["lri_sd"]
    med_val = audit["attested_summary"]["lri_median"]

    fig = plt.figure(figsize=(10.2, 6.0), facecolor=FIG_BG)
    ax = fig.add_axes([0.08, 0.12, 0.88, 0.72], facecolor=PANEL_BG)

    bins = np.linspace(0, 1, 26)
    counts, _, _ = ax.hist(
        att_gdf["lri"].dropna(),
        bins=bins,
        color="#0284C7",
        edgecolor="#FFFFFF",
        alpha=0.88,
        label=f"Lenguas atestiguadas (n = {len(att_gdf)})",
    )
    max_c = float(np.max(counts))

    ax.axvline(null_val, color="#DC2626", linestyle="--", lw=1.6)
    ax.axvline(p95_val, color="#EA580C", linestyle=":", lw=1.6)
    ax.axvline(mean_val, color="#0F172A", linestyle="-", lw=1.8)

    ax.text(null_val + 0.012, max_c * 0.95, f"Azar\n({null_val:.3f})", color="#DC2626", fontsize=7.6, fontweight="bold", ha="left", va="top")
    ax.text(p95_val - 0.012, max_c * 0.95, f"P95 azar\n({p95_val:.2f})", color="#EA580C", fontsize=7.6, fontweight="bold", ha="right", va="top")
    ax.text(mean_val + 0.012, max_c * 0.95, f"Media\n({mean_val:.3f})", color="#0F172A", fontsize=7.6, fontweight="bold", ha="left", va="top")

    ctrl = audit["unattested_negative_control"]
    ctrl_text = (
        f"Control negativo (sin ASJP, n = {audit['unattested_polygons_n']}):\n"
        f"• Respuesta (atestiguadas): {audit['attested_summary']['coverage_mean']*100:.1f}%\n"
        f"• Respuesta (no atestiguadas): {ctrl['coverage_mean']*100:.1f}%\n"
        f"• Abstención completa: {ctrl['complete_abstention_rate']*100:.1f}%\n"
        f"• Mann–Whitney U = {ctrl['mannwhitney_u_vs_attested']:.0f} (p = {ctrl['mannwhitney_p_value']:.1e})"
    )
    ax.text(
        0.98,
        0.93,
        ctrl_text,
        transform=ax.transAxes,
        fontsize=7.8,
        color=TEXT_MAIN,
        va="top",
        ha="right",
        bbox=dict(boxstyle="round,pad=0.38", facecolor="#FFFFFF", edgecolor="#94A3B8", lw=0.7, alpha=0.96),
    )

    ax.set_xlim(0, 1.0)
    ax.set_ylim(0, max_c * 1.08)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_xlabel("LRI", fontsize=9.5, color=TEXT_SUB, labelpad=6)
    ax.set_ylabel("Número de lenguas", fontsize=9.5, color=TEXT_SUB, labelpad=6)
    ax.tick_params(labelsize=8.8, colors=TEXT_SUB)
    ax.grid(axis="y", linestyle=":", alpha=0.65, color="#CBD5E1")

    ax.legend(
        loc="upper left",
        fontsize=8.2,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )

    fig.text(
        0.08,
        0.955,
        "Distribución de LRI frente a línea base nula por permutación (N = 5,000)",
        fontsize=11.5,
        fontweight="bold",
        color=TEXT_MAIN,
        ha="left",
        va="top",
    )

    save_both(
        fig,
        out_dir / "fig02_distribucion_lri_control_negativo.png",
        out_dir / "fig02_distribucion_lri_control_negativo.svg",
        dpi=dpi,
    )


def render_fig03_families(
    audit: dict,
    out_dir: Path,
    dpi: int = 300,
) -> None:
    """Object 3: Lexical Retrieval Index by Linguistic Family (Global, n >= 12)."""
    # Select families with >= 12 languages to show clean macro-family distribution globally
    fam_candidates = [f for f in audit["family_breakdown"] if f["n_languages"] >= 12]
    # Take top 12 and bottom 12 families if many exist, or all if <= 24
    if len(fam_candidates) > 24:
        fam_data = fam_candidates[:12] + fam_candidates[-12:]
    else:
        fam_data = fam_candidates
    fam_data = list(reversed(fam_data))

    cmap = plt.get_cmap(CMAP_NAME)
    norm = mcolors.Normalize(vmin=0.0, vmax=1.0)

    fig = plt.figure(figsize=(11.0, 8.8), facecolor=FIG_BG)
    ax = fig.add_axes([0.24, 0.09, 0.72, 0.79], facecolor=PANEL_BG)

    fam_labels = [f"{d['family']} (n = {d['n_languages']})" for d in fam_data]
    fam_means = [d["mean_lri"] for d in fam_data]
    fam_ses = [d["se_lri"] for d in fam_data]
    fam_colors = [cmap(norm(m)) for m in fam_means]

    y_pos = np.arange(len(fam_data))
    ax.barh(
        y_pos,
        fam_means,
        xerr=fam_ses,
        height=0.66,
        color=fam_colors,
        edgecolor="#334155",
        linewidth=0.6,
        error_kw=dict(ecolor="#0F172A", lw=1.0, capsize=2.8, capthick=0.9),
        zorder=3,
    )

    mean_val = audit["attested_summary"]["lri_mean"]
    null_val = audit["null_permutation_baseline"]["mean_similarity_1_minus_ldn"]
    ax.axvline(mean_val, color="#0F172A", linestyle="--", lw=1.2, alpha=0.75, zorder=2, label=f"Media ({mean_val:.3f})")
    ax.axvline(null_val, color="#DC2626", linestyle=":", lw=1.3, alpha=0.85, zorder=2, label=f"Azar ({null_val:.3f})")

    ax.text(0.92, len(fam_data) - 0.35, "LRI ± EE   (CR)", fontsize=8.0, fontweight="bold", color=TEXT_SUB, ha="left", va="bottom")
    for i, d in enumerate(fam_data):
        ax.text(
            0.92,
            i,
            f"{d['mean_lri']:.3f} ± {d['se_lri']:.3f}   ({d['mean_coverage']*100:>3.0f}%)",
            va="center",
            ha="left",
            fontsize=8.0,
            family="monospace",
            color=TEXT_MAIN,
            zorder=5,
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(fam_labels, fontsize=8.5, color=TEXT_MAIN)
    ax.set_xlim(0, 1.18)
    ax.set_xticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_xlabel("LRI (Media ± EE)", fontsize=9.5, color=TEXT_SUB, labelpad=6)
    ax.tick_params(axis="x", labelsize=8.8, colors=TEXT_SUB)
    ax.grid(axis="x", linestyle=":", alpha=0.65, color="#CBD5E1", zorder=1)

    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.0, 1.02),
        ncol=2,
        fontsize=8.2,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )

    fig.text(
        0.04,
        0.955,
        "Desempeño de recuperación léxica por familia lingüística (n ≥ 12 en ASJP v20)",
        fontsize=11.5,
        fontweight="bold",
        color=TEXT_MAIN,
        ha="left",
        va="top",
    )

    save_both(
        fig,
        out_dir / "fig03_recuperacion_por_familia.png",
        out_dir / "fig03_recuperacion_por_familia.svg",
        dpi=dpi,
    )


def render_fig04_concepts(
    audit: dict,
    out_dir: Path,
    dpi: int = 300,
) -> None:
    """Object 4: Breakdown by Swadesh Concept across Phonetic Accuracy Regimes (Global)."""
    c_data = list(reversed(audit["concept_breakdown"]))
    c_names = [f"{d['concept'].upper()} (n = {d['n_attested']})" for d in c_data]
    y_c = np.arange(len(c_data))

    r_high = np.array([d["high_accuracy_rate_ge_070"] * 100 for d in c_data])
    r_part = np.array([d["partial_match_rate_035_070"] * 100 for d in c_data])
    r_err = np.array([d["error_hallucination_rate_lt_035"] * 100 for d in c_data])
    r_abs = np.array([d["abstention_rate"] * 100 for d in c_data])

    fig = plt.figure(figsize=(10.6, 6.2), facecolor=FIG_BG)
    ax = fig.add_axes([0.15, 0.12, 0.81, 0.69], facecolor=PANEL_BG)

    ax.barh(y_c, r_high, height=0.66, color="#0D9488", edgecolor="#FFFFFF", lw=0.6, label="Alta (1 − LDN ≥ 0.70)")
    ax.barh(y_c, r_part, left=r_high, height=0.66, color="#38BDF8", edgecolor="#FFFFFF", lw=0.6, label="Parcial / cognado (0.35–0.69)")
    ax.barh(y_c, r_err, left=r_high + r_part, height=0.66, color="#F97316", edgecolor="#FFFFFF", lw=0.6, label="Error / confabulación (< 0.35)")
    ax.barh(y_c, r_abs, left=r_high + r_part + r_err, height=0.66, color="#94A3B8", edgecolor="#FFFFFF", lw=0.6, label="Abstención (null)")

    ax.text(101.8, len(c_data) - 0.35, "LRI   |  CPP", fontsize=8.2, fontweight="bold", color=TEXT_SUB, ha="left", va="bottom")
    for i, d in enumerate(c_data):
        if r_high[i] >= 12:
            ax.text(r_high[i] / 2.0, i, f"{r_high[i]:.1f}", va="center", ha="center", fontsize=7.5, color="#FFFFFF", fontweight="bold")
        if r_part[i] >= 12:
            ax.text(r_high[i] + r_part[i] / 2.0, i, f"{r_part[i]:.1f}", va="center", ha="center", fontsize=7.5, color="#0F172A", fontweight="bold")
        if r_err[i] >= 12:
            ax.text(r_high[i] + r_part[i] + r_err[i] / 2.0, i, f"{r_err[i]:.1f}", va="center", ha="center", fontsize=7.5, color="#FFFFFF", fontweight="bold")

        ax.text(
            101.8,
            i,
            f"{d['mean_lri']:.3f} | {d['mean_cpp']:.3f}",
            va="center",
            ha="left",
            fontsize=8.2,
            family="monospace",
            fontweight="bold",
            color=TEXT_MAIN,
        )

    ax.set_yticks(y_c)
    ax.set_yticklabels(c_names, fontsize=8.8, color=TEXT_MAIN)
    ax.set_xlim(0, 122)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_xlabel("Proporción de evaluaciones (%)", fontsize=9.5, color=TEXT_SUB, labelpad=6)
    ax.tick_params(axis="x", labelsize=8.8, colors=TEXT_SUB)

    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.0, 1.03),
        ncol=2,
        fontsize=8.2,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )

    fig.text(
        0.04,
        0.955,
        f"Estabilidad léxica y confabulación por concepto Swadesh (K = 10, n = {audit['attested_item_evaluations']:,} pares)",
        fontsize=11.5,
        fontweight="bold",
        color=TEXT_MAIN,
        ha="left",
        va="top",
    )

    save_both(
        fig,
        out_dir / "fig04_estabilidad_conceptos_swadesh.png",
        out_dir / "fig04_estabilidad_conceptos_swadesh.svg",
        dpi=dpi,
    )


def render_fig05_latitude(
    gdf_proj: gpd.GeoDataFrame,
    audit: dict,
    out_dir: Path,
    dpi: int = 300,
) -> None:
    """Object 5: Global Latitudinal Gradient & Spearman Spatial Correlations."""
    att_gdf = gdf_proj[gdf_proj["has_asjp_gt"]].copy()

    lat_bins = np.arange(-55, 76, 10)
    att_gdf["lat_bin"] = pd.cut(att_gdf["lat"], bins=lat_bins)
    lat_grp = att_gdf.groupby("lat_bin", observed=True)["lri"].agg(["mean", "sem", "count"]).reset_index()
    lat_grp["center"] = lat_grp["lat_bin"].apply(lambda iv: (iv.left + iv.right) / 2.0)
    lat_grp = lat_grp[lat_grp["count"] >= 5]

    fig = plt.figure(figsize=(10.2, 5.8), facecolor=FIG_BG)
    ax = fig.add_axes([0.08, 0.12, 0.88, 0.70], facecolor=PANEL_BG)

    ax.scatter(
        att_gdf["lat"],
        att_gdf["lri"],
        color="#64748B",
        alpha=0.18,
        s=14,
        edgecolors="none",
        label=f"Lenguas individuales (n = {len(att_gdf)})",
    )
    ax.plot(
        lat_grp["center"],
        lat_grp["mean"],
        color="#0284C7",
        marker="o",
        ms=5.5,
        lw=2.2,
        label="Media por banda de 10° ± EE",
    )
    ax.fill_between(
        lat_grp["center"],
        lat_grp["mean"] - lat_grp["sem"],
        lat_grp["mean"] + lat_grp["sem"],
        color="#0284C7",
        alpha=0.22,
    )
    ax.axvline(0, color="#334155", linestyle=":", lw=1.2)
    ax.axhline(
        audit["null_permutation_baseline"]["mean_similarity_1_minus_ldn"],
        color="#DC2626",
        linestyle="--",
        lw=1.2,
        label=f"Azar ({audit['null_permutation_baseline']['mean_similarity_1_minus_ldn']:.3f})",
    )

    corrs = audit["spatial_and_structural_correlations"]
    rho_lat = corrs["spearman_abs_latitude_vs_lri"]["rho"]
    p_lat = corrs["spearman_abs_latitude_vs_lri"]["p_value"]
    rho_area = corrs["spearman_area_km2_vs_lri"]["rho"]
    p_area = corrs["spearman_area_km2_vs_lri"]["p_value"]

    corr_box = (
        f"Correlaciones de Spearman:\n"
        f"• |Latitud| vs. LRI:  ρ = +{rho_lat:.3f} (p = {p_lat:.1e})\n"
        f"• Área (km²) vs. LRI:  ρ = +{rho_area:.3f} (p = {p_area:.1e})"
    )
    ax.text(
        -53.5,
        1.01,
        corr_box,
        fontsize=8.0,
        color=TEXT_MAIN,
        va="top",
        ha="left",
        bbox=dict(boxstyle="round,pad=0.36", facecolor="#FFFFFF", edgecolor="#94A3B8", lw=0.7, alpha=0.96),
    )

    ax.set_xlim(-56, 74)
    ax.set_ylim(0, 1.06)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_xlabel("Latitud (°)", fontsize=9.5, color=TEXT_SUB, labelpad=6)
    ax.set_ylabel("LRI", fontsize=9.5, color=TEXT_SUB, labelpad=6)
    ax.tick_params(labelsize=8.8, colors=TEXT_SUB)
    ax.grid(linestyle=":", alpha=0.65, color="#CBD5E1")

    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.0, 1.02),
        ncol=2,
        fontsize=8.0,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#CBD5E1",
    )

    fig.text(
        0.08,
        0.955,
        "Gradiente latitudinal planetario de recuperación léxica",
        fontsize=11.5,
        fontweight="bold",
        color=TEXT_MAIN,
        ha="left",
        va="top",
    )

    save_both(
        fig,
        out_dir / "fig05_gradiente_latitudinal.png",
        out_dir / "fig05_gradiente_latitudinal.svg",
        dpi=dpi,
    )


def render_map(
    geojson_path: Path,
    audit_path: Path,
    output_png: Path,
    output_svg: Path,
    dpi: int = 300,
) -> None:
    """Entry point rendering all 5 independent scientific figures (one object per image)."""
    configure_matplotlib()
    gdf = gpd.read_file(geojson_path, engine="pyogrio")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))

    # Global Equal Earth projection centered on 11° E
    target_crs = "+proj=eqearth +lon_0=11 +datum=WGS84"
    gdf_proj = gdf.to_crs(target_crs)
    graticules, grat_labels = build_global_graticules(target_crs)

    out_dir = output_png.parent
    print(f"Rendering 5 standalone scientific objects for the WORLD into {out_dir}...")
    render_fig01_global_map(gdf_proj, graticules, grat_labels, audit, out_dir, dpi=dpi)
    render_fig02_distribution(gdf_proj, audit, out_dir, dpi=dpi)
    render_fig03_families(audit, out_dir, dpi=dpi)
    render_fig04_concepts(audit, out_dir, dpi=dpi)
    render_fig05_latitude(gdf_proj, audit, out_dir, dpi=dpi)
    print("All 5 standalone scientific figures rendered successfully.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render standalone Day 10 scientific figures.")
    parser.add_argument("--input", default="day10/data/processed/americas_languages_scored.geojson")
    parser.add_argument("--audit", default="day10/data/processed/auditoria_americas.json")
    parser.add_argument("--output-png", default="day10/output/el_silencio_de_los_tokens.png")
    parser.add_argument("--output-svg", default="day10/output/el_silencio_de_los_tokens.svg")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent.parent
    in_geo = Path(args.input) if Path(args.input).is_absolute() else base_dir.parent / args.input
    in_audit = Path(args.audit) if Path(args.audit).is_absolute() else base_dir.parent / args.audit
    out_png = Path(args.output_png) if Path(args.output_png).is_absolute() else base_dir.parent / args.output_png
    out_svg = Path(args.output_svg) if Path(args.output_svg).is_absolute() else base_dir.parent / args.output_svg

    render_map(in_geo, in_audit, out_png, out_svg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
