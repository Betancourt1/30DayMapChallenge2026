"""Day 26 — Water: Conflictos por el agua en México.

Renders a full-bleed editorial map (3456x2304 px, EPSG:6372) crossing the 138
geolocated 'Extractivismo hídrico' conflict locations documented by OCSA
(Universidad Iberoamericana) — classified by real conflict/harm type from
documented impacts and community demands — against CONAGUA's 653 official
aquifers (DOF Nov 2023).
"""

from __future__ import annotations

import argparse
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
from matplotlib.patches import Patch, Rectangle
import numpy as np
from shapely.geometry import Point

DAY_DIR = Path(__file__).resolve().parent
RAW_DIR = DAY_DIR / "data" / "raw"
PROCESSED_DIR = DAY_DIR / "data" / "processed"
OUTPUT_DIR = DAY_DIR / "output"

MEX_CRS = "EPSG:6372"  # Mexico ITRF2008 / Lambert Conformal Conic

# Color palette — restrained editorial ground + 4 distinct conflict-type colors
BG_COLOR = "#FFFFFF"
NEIGHBOR_FILL = "#FAFAFA"
NEIGHBOR_EDGE = "#D4D4D8"

AQ_POS_FILL = "#F1F0EA"        # Positive availability (DMA >= 0)
AQ_MOD_DEF_FILL = "#EBD3C5"    # Moderate deficit (-50 < DMA < 0 hm3/yr)
AQ_SEV_DEF_FILL = "#DA9F88"    # Severe deficit (DMA <= -50 hm3/yr)
AQ_EDGE = "#FFFFFF"

STATE_EDGE = "#64748B"
COAST_EDGE = "#18181B"
TEXT_DARK = "#111827"
TEXT_MUTED = "#4B5563"

CONFLICT_STYLE: dict[str, dict] = {
    "sobreexplotacion": {
        "label": "Sobreexplotación y acaparamiento",
        "sub": "extracción industrial, pozos, golf y presas locales",
        "color": "#C83E3B",
        "marker": "o",
        "size": 52,
        "zorder": 6,
    },
    "desplazamiento_rio": {
        "label": "Desplazamiento y alteración de ríos",
        "sub": "hidroeléctricas, inundación y desvío de cauces",
        "color": "#0F766E",
        "marker": "D",
        "size": 48,
        "zorder": 7,
    },
    "trasvase_despojo": {
        "label": "Despojo por trasvase",
        "sub": "acueductos que llevan agua a otra cuenca o ciudad",
        "color": "#1D4ED8",
        "marker": "^",
        "size": 58,
        "zorder": 9,
    },
    "contaminacion": {
        "label": "Contaminación y aguas residuales",
        "sub": "descargas tóxicas, aguas negras, drenaje y salmuera",
        "color": "#7C3AED",
        "marker": "s",
        "size": 48,
        "zorder": 8,
    },
}

CONFLICT_ORDER = [
    "sobreexplotacion",
    "desplazamiento_rio",
    "trasvase_despojo",
    "contaminacion",
]

# Curated verified iconic cases from OCSA (project_id, label, dx_km, dy_km, ha, va)
CALLOUTS = [
    (582, "Constellation Brands · Mexicali\n(sobreexplotación industrial)", 110, 145, "left", "bottom"),
    (1267, "Acueducto Independencia · Sonora\n(despojo por trasvase)", -295, -195, "right", "top"),
    (1123, "Heineken · Meoqui, Chihuahua\n(sobreexplotación de acuífero)", 205, 140, "left", "bottom"),
    (758, "Monterrey VI y Cerro Prieto\n(Nuevo León · 20 conflictos)", 185, 95, "left", "bottom"),
    (1540, "El Zapotillo · Jalisco\n(despojo por trasvase)", -95, -245, "right", "top"),
    (548, "Río Tula / Atotonilco · Hidalgo\n(contaminación y aguas residuales)", 250, 140, "left", "bottom"),
    (525, "Presa La Parota · Guerrero\n(desplazamiento y ríos)", -130, -155, "right", "top"),
    (425, "Paso de la Reina · Oaxaca\n(alteración de ríos)", -10, -160, "center", "top"),
    (405, "Coca-Cola · San Cristóbal, Chiapas\n(acaparamiento de manantiales)", 125, -125, "left", "top"),
]


def check_inputs(raw_dir: Path = RAW_DIR, processed_dir: Path = PROCESSED_DIR) -> int:
    required = [
        raw_dir / "ocsa_catalogs.json",
        raw_dir / "ocsa_project_location.geojson",
        raw_dir / "ocsa_water_projects_detail.json",
        raw_dir / "c_acuiferos_09112023.zip",
        raw_dir / "ne_10m_admin_1_states_provinces.zip",
        processed_dir / "water_conflicts.geojson",
        processed_dir / "summary.json",
    ]
    missing = [p for p in required if not p.exists()]
    if missing:
        for p in missing:
            print(f"MISSING: {p}", file=sys.stderr)
        return 1
    summary = json.loads((processed_dir / "summary.json").read_text(encoding="utf-8"))
    print(
        f"OK: {summary['total_locations']} conflict locations, "
        f"{summary['aquifers_total']} aquifers ({summary['aquifers_in_deficit']} in deficit)."
    )
    return 0


def render(raw_dir: Path = RAW_DIR, output_dir: Path = OUTPUT_DIR) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    summary = json.loads((PROCESSED_DIR / "summary.json").read_text(encoding="utf-8"))
    conflicts = gpd.read_file(PROCESSED_DIR / "water_conflicts.geojson").to_crs(MEX_CRS)
    aq = gpd.read_file(f"zip://{raw_dir / 'c_acuiferos_09112023.zip'}").to_crs(MEX_CRS)
    ne_admin1 = gpd.read_file(f"zip://{raw_dir / 'ne_10m_admin_1_states_provinces.zip'}").to_crs(MEX_CRS)

    mex_states = ne_admin1[ne_admin1["admin"] == "Mexico"].copy()
    neighbors = ne_admin1[
        ne_admin1["admin"].isin(["United States of America", "Guatemala", "Belize"])
    ].copy()
    mex_outline = mex_states.dissolve()

    # Classify aquifers into 3 quiet editorial bands
    aq["band"] = np.where(
        aq["DMA_NEGATI"] <= -50.0,
        "severe",
        np.where(aq["DMA_NEGATI"] < 0.0, "moderate", "positive"),
    )

    # Full-bleed figure: 3456 x 2304 px at 240 dpi
    fig = plt.figure(figsize=(14.4, 9.6), dpi=240, facecolor=BG_COLOR)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], facecolor=BG_COLOR)

    minx, miny, maxx, maxy = mex_outline.total_bounds
    xlim = (minx - 260_000, maxx + 240_000)
    ylim = (miny - 260_000, maxy + 280_000)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")

    # 1. Neighboring land context
    neighbors.plot(
        ax=ax,
        facecolor=NEIGHBOR_FILL,
        edgecolor=NEIGHBOR_EDGE,
        linewidth=0.5,
        zorder=1,
    )

    # 2. CONAGUA 653 aquifers
    for band, fill in [
        ("positive", AQ_POS_FILL),
        ("moderate", AQ_MOD_DEF_FILL),
        ("severe", AQ_SEV_DEF_FILL),
    ]:
        sub = aq[aq["band"] == band]
        if len(sub):
            sub.plot(
                ax=ax,
                facecolor=fill,
                edgecolor=AQ_EDGE,
                linewidth=0.32,
                zorder=2,
            )

    # 3. Mexican state borders + crisp national coastline
    mex_states.boundary.plot(
        ax=ax,
        color=STATE_EDGE,
        linewidth=0.45,
        alpha=0.55,
        zorder=3,
    )
    mex_outline.boundary.plot(
        ax=ax,
        color=COAST_EDGE,
        linewidth=0.9,
        zorder=4,
    )

    # 4. Linear conflict geometries (aqueducts / transfers / river works)
    linear = conflicts[conflicts.geometry.geom_type.isin(["LineString", "MultiLineString"])]
    for _, row in linear.iterrows():
        st = CONFLICT_STYLE[row["conflict_type_key"]]
        gpd.GeoSeries([row.geometry], crs=MEX_CRS).plot(
            ax=ax,
            color="#FFFFFF",
            linewidth=3.4,
            alpha=0.9,
            zorder=5,
        )
        gpd.GeoSeries([row.geometry], crs=MEX_CRS).plot(
            ax=ax,
            color=st["color"],
            linewidth=1.8,
            alpha=0.95,
            zorder=5.5,
        )

    # 5. Representative point markers for all 138 conflicts
    rep_pts = gpd.GeoSeries(
        [Point(lon, lat) for lon, lat in zip(conflicts["rep_lon"], conflicts["rep_lat"])],
        crs="EPSG:4326",
    ).to_crs(MEX_CRS)
    conflicts["rx"] = rep_pts.x.values
    conflicts["ry"] = rep_pts.y.values

    for key in CONFLICT_ORDER:
        sub = conflicts[conflicts["conflict_type_key"] == key]
        st = CONFLICT_STYLE[key]
        ax.scatter(
            sub["rx"],
            sub["ry"],
            s=st["size"],
            c=st["color"],
            marker=st["marker"],
            edgecolors="#FFFFFF",
            linewidths=0.95,
            alpha=0.95,
            zorder=st["zorder"],
        )

    # 6. Curated iconic callouts
    halo = [pe.withStroke(linewidth=2.8, foreground="#FFFFFF", alpha=0.95)]
    for proj_id, label, dx_km, dy_km, ha, va in CALLOUTS:
        sub = conflicts[conflicts["project_id"] == proj_id]
        if sub.empty:
            continue
        r = sub.iloc[0]
        x0, y0 = float(r["rx"]), float(r["ry"])
        x1, y1 = x0 + dx_km * 1000.0, y0 + dy_km * 1000.0
        st = CONFLICT_STYLE[r["conflict_type_key"]]

        ax.scatter(
            [x0],
            [y0],
            s=st["size"] + 55,
            facecolors="none",
            edgecolors=TEXT_DARK,
            linewidths=1.0,
            zorder=11,
        )
        ax.annotate(
            label,
            xy=(x0, y0),
            xytext=(x1, y1),
            ha=ha,
            va=va,
            fontsize=7.9,
            fontweight="medium",
            color=TEXT_DARK,
            linespacing=1.22,
            path_effects=halo,
            arrowprops=dict(
                arrowstyle="-",
                color=TEXT_DARK,
                linewidth=0.7,
                shrinkA=3,
                shrinkB=5,
                connectionstyle="arc3,rad=0.06",
            ),
            zorder=12,
        )

    # 7. Title block — upper right (Gulf of Mexico / open space)
    by_ct = {item["key"]: item for item in summary["by_conflict_type"]}

    fig.text(
        0.962,
        0.942,
        "30 DAY MAP CHALLENGE  ·  DÍA 26: WATER",
        ha="right",
        va="top",
        fontsize=8.2,
        fontweight="bold",
        color=TEXT_MUTED,
        zorder=20,
    )
    fig.text(
        0.962,
        0.914,
        "Conflictos por el agua en México",
        ha="right",
        va="top",
        fontsize=25,
        fontweight="bold",
        color=TEXT_DARK,
        zorder=20,
    )
    fig.text(
        0.962,
        0.858,
        "138 conflictos de extractivismo hídrico (OCSA, IBERO) clasificados por tipo de disputa\n"
        "y cruzados con los 653 acuíferos oficiales de CONAGUA (disponibilidad 2023)",
        ha="right",
        va="top",
        fontsize=10.2,
        color=TEXT_MUTED,
        linespacing=1.35,
        zorder=20,
    )

    # 8. Bottom-left Pacific panel: Real conflict typology + clear total & deficit counts
    fig.text(
        0.034,
        0.428,
        f"TIPO DE CONFLICTO  ({summary['total_locations']} casos totales · {summary['conflicts_in_deficit_aquifers']} en acuífero en déficit)",
        fontsize=7.9,
        fontweight="bold",
        color=TEXT_DARK,
        ha="left",
        va="bottom",
        zorder=21,
    )

    bar_order = sorted(CONFLICT_ORDER, key=lambda k: -by_ct[k]["count"])
    ax_bar = fig.add_axes([0.198, 0.175, 0.172, 0.235], facecolor="none")
    ax_bar.set_zorder(20)
    y_pos = np.arange(len(bar_order))[::-1]
    max_cnt = max(by_ct[k]["count"] for k in bar_order)

    for y, key in zip(y_pos, bar_order):
        item = by_ct[key]
        st = CONFLICT_STYLE[key]
        n_tot = item["count"]
        n_def = item["in_deficit"]
        pct = item["deficit_pct"]

        ax_bar.barh(
            y,
            n_tot,
            height=0.48,
            color=st["color"],
            alpha=0.22,
            edgecolor=st["color"],
            linewidth=0.65,
        )
        ax_bar.barh(
            y,
            n_def,
            height=0.48,
            color=st["color"],
            alpha=0.95,
            edgecolor="none",
        )
        ax_bar.scatter(
            [-5.2],
            [y],
            s=st["size"] * 0.78,
            c=st["color"],
            marker=st["marker"],
            edgecolors="#FFFFFF",
            linewidths=0.6,
            clip_on=False,
            zorder=25,
        )
        ax_bar.text(
            -9.5,
            y + 0.10,
            st["label"],
            ha="right",
            va="center",
            fontsize=8.1,
            color=TEXT_DARK,
            fontweight="bold",
            clip_on=False,
        )
        ax_bar.text(
            -9.5,
            y - 0.17,
            st["sub"],
            ha="right",
            va="center",
            fontsize=6.6,
            color=TEXT_MUTED,
            clip_on=False,
        )
        ax_bar.text(
            n_tot + 2.2,
            y + 0.10,
            f"{n_tot} casos",
            ha="left",
            va="center",
            fontsize=8.2,
            fontweight="bold",
            color=TEXT_DARK,
            clip_on=False,
        )
        ax_bar.text(
            n_tot + 2.2,
            y - 0.16,
            f"{n_def} en déficit ({pct:.0f}%)",
            ha="left",
            va="center",
            fontsize=6.8,
            color=TEXT_MUTED,
            clip_on=False,
        )

    ax_bar.set_xlim(0, max_cnt + 28)
    ax_bar.set_ylim(-0.6, len(bar_order) - 0.35)
    ax_bar.axis("off")

    fig.text(
        0.034,
        0.155,
        "Barra sólida = sobre acuífero en déficit  ·  Barra tenue = con disponibilidad",
        fontsize=7.3,
        color=TEXT_MUTED,
        ha="left",
        va="top",
        zorder=21,
    )

    # 9. Aquifer legend (bottom-left below bar chart) with dynamic counts
    n_pos = int((aq["band"] == "positive").sum())
    n_mod = int((aq["band"] == "moderate").sum())
    n_sev = int((aq["band"] == "severe").sum())

    ax_leg = fig.add_axes([0.034, 0.052, 0.38, 0.068], facecolor="none")
    ax_leg.set_zorder(21)
    ax_leg.axis("off")
    ax_leg.text(
        0.0,
        0.82,
        "ACUÍFEROS DE MÉXICO (CONAGUA · Disponibilidad Media Anual 2023)",
        fontsize=7.6,
        fontweight="bold",
        color=TEXT_DARK,
        va="bottom",
    )
    aq_patches = [
        Patch(facecolor=AQ_POS_FILL, edgecolor="#A1A1AA", linewidth=0.5, label=f"Con disponibilidad ({n_pos})"),
        Patch(facecolor=AQ_MOD_DEF_FILL, edgecolor="#A1A1AA", linewidth=0.5, label=f"Déficit moderado ({n_mod})"),
        Patch(facecolor=AQ_SEV_DEF_FILL, edgecolor="#A1A1AA", linewidth=0.5, label=f"Déficit severo ≤ −50 hm³/año ({n_sev})"),
    ]
    ax_leg.legend(
        handles=aq_patches,
        loc="lower left",
        bbox_to_anchor=(-0.01, -0.05),
        ncol=3,
        frameon=False,
        fontsize=7.7,
        handlelength=1.25,
        handleheight=0.95,
        columnspacing=1.1,
        labelcolor=TEXT_DARK,
    )

    # 10. Source & attribution footer (bottom-right)
    fig.text(
        0.962,
        0.042,
        "Fuentes: Observatorio de Conflictos Socioambientales (OCSA, Universidad Iberoamericana) · "
        "CONAGUA, Disponibilidad de Acuíferos (DOF nov 2023) · Natural Earth 1:10m\n"
        "Clasificación de conflicto derivada de las afectaciones y demandas documentadas por proyecto en el OCSA "
        "(138 ubicaciones; 22 trazos lineales de acueductos/obras). Proyección EPSG:6372.",
        ha="right",
        va="bottom",
        fontsize=7.1,
        color=TEXT_MUTED,
        linespacing=1.35,
        zorder=20,
    )

    out_path = output_dir / "day26-mexico-water-conflicts.png"
    fig.savefig(out_path, dpi=240, facecolor=BG_COLOR)
    plt.close(fig)
    print(f"RENDERED: {out_path}")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Day 26 — Conflictos por el agua en México")
    parser.add_argument("--check", action="store_true", help="Verify raw and processed inputs without rendering")
    args = parser.parse_args(argv)

    status = check_inputs()
    if status != 0:
        return status
    if args.check:
        return 0

    render()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
