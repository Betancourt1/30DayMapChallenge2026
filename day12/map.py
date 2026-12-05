"""Day 12 — Power: Global 'Out of Sight' density across four spatial granularities."""

from __future__ import annotations

import math
from pathlib import Path
import re
import runpy

import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.validation import make_valid

plt.rcParams["font.family"] = "monospace"
plt.rcParams["font.monospace"] = ["Menlo", "DejaVu Sans Mono", "Courier New", "monospace"]

TARGET_CRS = "EPSG:8857"  # Equal Earth (meters, equal-area)
POINT_RE = re.compile(r"POINT\s*\(\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*\)")

CATEGORY_FILES = [
    ("Militar", "global_military.csv"),
    ("Prisiones", "global_prisons.csv"),
    ("Diplomático", "global_diplomatic.csv"),
    ("Residencial cerrado", "global_gated.csv"),
]


def _load_countries(zip_path: Path) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(f"zip://{zip_path}")
    # Exclude Antarctica so the 6 inhabited continents fill the Equal Earth frame
    if "ADMIN" in gdf.columns:
        gdf = gdf[gdf["ADMIN"] != "Antarctica"].copy()
    elif "ISO_A3" in gdf.columns:
        gdf = gdf[gdf["ISO_A3"] != "ATA"].copy()
    gdf = gdf.to_crs(TARGET_CRS)
    gdf["geometry"] = gdf["geometry"].apply(make_valid)
    gdf["unit_area_m2"] = gdf.geometry.area
    return gdf


def _load_global_points(raw_dir: Path) -> tuple[gpd.GeoDataFrame, list[str]]:
    frames = []
    cat_notes = []
    for label, filename in CATEGORY_FILES:
        df = pd.read_csv(raw_dir / filename, usecols=["x", "area", "centroid"])
        df["area"] = pd.to_numeric(df["area"], errors="coerce")
        df = df[df["area"] > 0].copy()
        coords = df["centroid"].astype(str).str.extract(POINT_RE)
        df["lon"] = pd.to_numeric(coords[0], errors="coerce")
        df["lat"] = pd.to_numeric(coords[1], errors="coerce")
        df = df.dropna(subset=["lon", "lat", "area"]).copy()
        df["category"] = label
        cat_km2 = df.drop_duplicates(subset=["x"])["area"].sum() / 1e6
        cat_notes.append(f"{label}: {cat_km2:,.0f} km² ({len(df):,})")
        frames.append(df[["x", "area", "lon", "lat", "category"]])

    combined = pd.concat(frames, ignore_index=True)
    # Deduplicate by OSM URI so multi-tagged features are never double-counted
    combined = combined.drop_duplicates(subset=["x"]).copy()
    geom = [Point(xy) for xy in zip(combined["lon"], combined["lat"], strict=True)]
    gdf = gpd.GeoDataFrame(combined, geometry=geom, crs="EPSG:4326").to_crs(TARGET_CRS)
    return gdf, cat_notes


def _build_land_hex_grid(land_union, spacing_m: float) -> gpd.GeoDataFrame:
    """Create pointy-top regular hexagons in EPSG:8857 clipped to global land."""
    minx, miny, maxx, maxy = land_union.bounds
    radius = spacing_m / math.sqrt(3.0)
    dx = spacing_m
    dy = 1.5 * radius
    angles = [math.pi / 6 + k * math.pi / 3 for k in range(6)]

    # Fast spatial pre-filter using prepared/box bounds
    land_gdf = gpd.GeoDataFrame({"geometry": [land_union]}, crs=TARGET_CRS)
    raw_hexes = []
    row = 0
    y = miny - radius
    while y <= maxy + radius:
        x_offset = 0.5 * dx if (row % 2 == 1) else 0.0
        x = minx - radius + x_offset
        while x <= maxx + radius:
            verts = [(x + radius * math.cos(a), y + radius * math.sin(a)) for a in angles]
            raw_hexes.append(Polygon(verts))
            x += dx
        y += dy
        row += 1

    hex_gdf = gpd.GeoDataFrame({"geometry": raw_hexes}, crs=TARGET_CRS)
    clipped = gpd.overlay(hex_gdf, land_gdf, how="intersection", keep_geom_type=False)
    clipped = clipped[clipped.geometry.area > 1e6].copy()
    clipped["unit_area_m2"] = clipped.geometry.area
    return clipped.reset_index(drop=True)


def _aggregate_to_units(pts: gpd.GeoDataFrame, units: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    out = units.copy()
    out["unit_id"] = np.arange(len(out))
    joined = gpd.sjoin(pts[["area", "geometry"]], out[["unit_id", "geometry"]], how="inner", predicate="within")
    sums = joined.groupby("unit_id")["area"].sum()
    counts = joined.groupby("unit_id")["area"].count()
    out["hidden_area_m2"] = out["unit_id"].map(sums).fillna(0.0)
    out["feature_count"] = out["unit_id"].map(counts).fillna(0).astype(int)
    out["hidden_km2"] = out["hidden_area_m2"] / 1e6
    out["pct_hidden"] = np.where(
        out["unit_area_m2"] > 0,
        np.minimum((out["hidden_area_m2"] / out["unit_area_m2"]) * 100.0, 100.0),
        0.0,
    )
    return out


def _make_colormap() -> mcolors.LinearSegmentedColormap:
    return mcolors.LinearSegmentedColormap.from_list(
        "world_invisibility",
        [
            "#141923",  # 0% - dark slate land
            "#2a1d48",  # low - deep indigo
            "#782758",  # medium-low - plum/crimson
            "#cf4e38",  # medium - ember red-orange
            "#f5a638",  # high - bright amber
            "#fff4b8",  # peak - white-gold
        ],
        N=256,
    )


def _style_panel(
    ax: plt.Axes,
    gdf: gpd.GeoDataFrame,
    countries: gpd.GeoDataFrame,
    cmap: mcolors.Colormap,
    norm: mcolors.Normalize,
    title: str,
    subtitle: str,
    edge_lw: float = 0.15,
) -> None:
    ax.set_facecolor("#090c11")
    countries.plot(ax=ax, facecolor="#141923", edgecolor="#232b3b", linewidth=0.25, zorder=1)
    gdf.plot(
        ax=ax,
        column="pct_hidden",
        cmap=cmap,
        norm=norm,
        edgecolor="#090c11" if edge_lw > 0 else "none",
        linewidth=edge_lw,
        zorder=2,
    )
    countries.boundary.plot(ax=ax, color="#8d99ae", alpha=0.25, linewidth=0.22, zorder=3)

    max_pct = gdf["pct_hidden"].max()
    nonzero = int((gdf["pct_hidden"] > 0.01).sum())
    ax.set_title(
        f"{title}\n{subtitle} · máx {max_pct:.1f}% · {nonzero}/{len(gdf)} uds >0.01%",
        color="#eef2f7",
        fontsize=8.8,
        fontweight="bold",
        loc="left",
        pad=7,
    )
    ax.set_axis_off()


def _render_single_plate(
    gdf: gpd.GeoDataFrame,
    countries: gpd.GeoDataFrame,
    cmap: mcolors.Colormap,
    norm: mcolors.Normalize,
    title: str,
    subtitle: str,
    footer: str,
    out_path: Path,
    edge_lw: float = 0.15,
) -> None:
    fig, ax = plt.subplots(figsize=(14, 7.8), dpi=220, facecolor="#090c11")
    _style_panel(ax, gdf, countries, cmap, norm, title, subtitle, edge_lw=edge_lw)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.024, pad=0.015, shrink=0.68)
    cbar.set_label("% de superficie fuera de la vista pública", color="#cfd8e6", fontsize=8.8)
    cbar.ax.yaxis.set_tick_params(color="#9aa7bd", labelcolor="#cfd8e6", labelsize=8)
    cbar.outline.set_edgecolor("#2a3345")

    fig.text(0.03, 0.02, footer, color="#8d99ae", fontsize=6.8, ha="left", va="bottom")
    fig.subplots_adjust(left=0.02, right=0.92, top=0.9, bottom=0.11)
    fig.savefig(out_path, dpi=220, facecolor="#090c11")
    plt.close(fig)


def render(raw_dir: Path, output_dir: Path) -> None:
    """Render global 'Out of Sight' heatmaps across four spatial granularities."""
    output_dir.mkdir(parents=True, exist_ok=True)

    countries = _load_countries(raw_dir / "ne_110m_admin_0_countries.zip")
    pts, cat_notes = _load_global_points(raw_dir)
    land_union = unary_union(countries.geometry.values)

    total_land_km2 = land_union.area / 1e6
    total_hidden_km2 = pts["area"].sum() / 1e6
    total_hidden_pct = (total_hidden_km2 / total_land_km2) * 100.0

    # Compute four global granularities
    country_stats = _aggregate_to_units(pts, countries)
    hex_600km = _aggregate_to_units(pts, _build_land_hex_grid(land_union, 600_000.0))
    hex_300km = _aggregate_to_units(pts, _build_land_hex_grid(land_union, 300_000.0))
    hex_120km = _aggregate_to_units(pts, _build_land_hex_grid(land_union, 120_000.0))

    name_col = "ADMIN" if "ADMIN" in country_stats.columns else "NAME"
    top_countries = country_stats[country_stats["unit_area_m2"] > 1e9].sort_values("pct_hidden", ascending=False).head(8)
    print(f"World (excl. Antarctica): {total_land_km2:,.0f} km² | Out of sight: {total_hidden_km2:,.0f} km² ({total_hidden_pct:.3f}%) | Unique features: {len(pts):,}")
    print("Breakdown:", " | ".join(cat_notes))
    print("Top countries (>1,000 km²) by % out of sight:")
    for _, r in top_countries.iterrows():
        print(f"  {r[name_col]}: {r['pct_hidden']:.2f}% ({r['hidden_km2']:,.1f} km², {r['feature_count']:,} features)")

    cmap = _make_colormap()
    norm_shared = mcolors.PowerNorm(gamma=0.38, vmin=0.0, vmax=10.0)
    norm_country = mcolors.PowerNorm(gamma=0.45, vmin=0.0, vmax=4.0)

    footer = (
        "Datos: © Colaboradores de OpenStreetMap (ODbL, https://opendatacommons.org/licenses/odbl/) vía QLever OSM Planet · Límites: Natural Earth 1:110m (sin Antártida) · CRS: Equal Earth (EPSG:8857)\n"
        f"Suma global deduplicada: {total_hidden_km2:,.0f} km² ({total_hidden_pct:.2f}% de tierra habitada, {len(pts):,} polígonos) · "
        + " · ".join(cat_notes)
        + "\nNota: Agregación por centroide de polígonos mapeados en OSM; valores bajos pueden reflejar menor visibilidad cartográfica y no ausencia real de zonas restringidas."
    )

    # 1. 4-panel granularity comparison
    fig, axes = plt.subplots(2, 2, figsize=(16, 10.6), dpi=220, facecolor="#090c11")
    panels = [
        (axes[0, 0], country_stats, "1. Países (Natural Earth 1:110m)", f"{len(country_stats)} unidades (escala 0–10%)", 0.25),
        (axes[0, 1], hex_600km, "2. Hexágonos 600 km", f"{len(hex_600km):,} celdas · escala continental", 0.2),
        (axes[1, 0], hex_300km, "3. Hexágonos 300 km", f"{len(hex_300km):,} celdas · corredores nacionales", 0.1),
        (axes[1, 1], hex_120km, "4. Hexágonos 120 km", f"{len(hex_120km):,} celdas · huella regional", 0.0),
    ]
    for ax, gdf, ptitle, psub, elw in panels:
        _style_panel(ax, gdf, countries, cmap, norm_shared, ptitle, psub, edge_lw=elw)

    fig.suptitle(
        "EL PODER DE SER INVISIBLE — EL MUNDO FUERA DE LA VISTA",
        color="#f8fafc",
        fontsize=15.5,
        fontweight="bold",
        x=0.03,
        y=0.965,
        ha="left",
    )
    fig.text(
        0.03,
        0.935,
        "Porcentaje de superficie ocupado por zonas militares, prisiones, sedes diplomáticas y enclaves residenciales cerrados en cuatro granularidades",
        color="#a3b1c6",
        fontsize=9.2,
        ha="left",
    )

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm_shared)
    sm.set_array([])
    cax = fig.add_axes([0.03, 0.09, 0.34, 0.015])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cbar.set_label("% de superficie fuera de la vista pública (escala gamma=0.38, tope 10%+)", color="#cfd8e6", fontsize=8)
    cbar.ax.xaxis.set_tick_params(color="#9aa7bd", labelcolor="#cfd8e6", labelsize=7.8)
    cbar.outline.set_edgecolor("#2a3345")

    fig.text(0.03, 0.016, footer, color="#8d99ae", fontsize=6.9, ha="left", va="bottom")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.89, bottom=0.12, wspace=0.04, hspace=0.14)
    fig.savefig(output_dir / "day12-world-invisibility-granularities.png", dpi=220, facecolor="#090c11")
    plt.close(fig)

    # 2. Standalone 300 km hexbin plate
    _render_single_plate(
        hex_300km,
        countries,
        cmap,
        norm_shared,
        "EL PODER DE SER INVISIBLE — EL MUNDO (HEXÁGONOS DE 300 km)",
        "Porcentaje de superficie ocupado por polígonos militares, prisiones, diplomáticos y residenciales cerrados",
        footer,
        output_dir / "day12-world-invisibility-hex300km.png",
        edge_lw=0.12,
    )

    # 3. Standalone Country choropleth plate
    _render_single_plate(
        country_stats,
        countries,
        cmap,
        norm_country,
        "EL PODER DE SER INVISIBLE — PAÍSES DEL MUNDO",
        "Porcentaje de superficie nacional ocupado por polígonos militares, prisiones, diplomáticos y residenciales cerrados (0–4%+)",
        footer,
        output_dir / "day12-world-invisibility-countries.png",
        edge_lw=0.25,
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
