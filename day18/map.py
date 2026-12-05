"""Day 18 — NULL: Flat minimalist city-level Tor maps (Visible vs. .onion NULL & Exit Voids)."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
import runpy

import geopandas as gpd
import matplotlib as mpl
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

BG = "#050607"
TEXT_HI = "#F0F2F5"
TEXT_MID = "#9AA1AC"
TEXT_LO = "#5B626E"

GREEN_CORE = "#16E878"
GREEN_BRIGHT = "#98FFC8"
RED_ACCENT = "#FF2A3E"
RED_SOFT = "#FF6E7C"


def _configure_matplotlib() -> None:
    mpl.rcParams.update(
        {
            "font.family": "monospace",
            "font.monospace": ["Menlo", "PT Mono", "DejaVu Sans Mono"],
            "figure.facecolor": BG,
            "axes.facecolor": BG,
            "savefig.facecolor": BG,
            "savefig.edgecolor": BG,
            "text.color": TEXT_HI,
            "axes.edgecolor": "none",
            "hatch.linewidth": 0.45,
        }
    )


def _load_data(raw_dir: Path):
    world = gpd.read_file(f"zip://{raw_dir / 'ne_110m_admin_0_countries.zip'}")
    world = world[world["ISO_A3"] != "ATA"].copy()
    world["ISO2"] = world["ISO_A2_EH"].fillna("").replace("-99", "").str.upper()

    relays_by_cc: dict[str, int] = defaultdict(int)
    exits_by_cc: dict[str, int] = defaultdict(int)
    city_relays: dict[tuple[float, float], dict] = {}
    city_exits: dict[tuple[float, float], dict] = {}

    published = ""
    total_relays = 0
    total_exits = 0
    total_bw = 0

    with (raw_dir / "onionoo_relays.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cc = (row["country"] or "").upper()
            is_exit = int(row["is_exit"])
            bw = int(row["observed_bandwidth"] or 0)
            if not published and row.get("relays_published"):
                published = row["relays_published"]

            total_relays += 1
            total_exits += is_exit
            total_bw += bw
            if cc:
                relays_by_cc[cc] += 1
                exits_by_cc[cc] += is_exit

            if row.get("lat") and row.get("lon"):
                lat = round(float(row["lat"]), 4)
                lon = round(float(row["lon"]), 4)
                key = (lon, lat)
                city_name = (row.get("city") or "").split(" (")[0].strip()

                entry = city_relays.get(key)
                if entry is None:
                    city_relays[key] = {
                        "lon": lon,
                        "lat": lat,
                        "city": city_name,
                        "cc": cc,
                        "count": 1,
                        "bw": bw,
                    }
                else:
                    entry["count"] += 1
                    entry["bw"] += bw

                if is_exit:
                    e_entry = city_exits.get(key)
                    if e_entry is None:
                        city_exits[key] = {
                            "lon": lon,
                            "lat": lat,
                            "city": city_name,
                            "cc": cc,
                            "count": 1,
                        }
                    else:
                        e_entry["count"] += 1

    world["relays"] = world["ISO2"].map(lambda c: relays_by_cc.get(c, 0))
    world["exits"] = world["ISO2"].map(lambda c: exits_by_cc.get(c, 0))

    stats = {
        "published": published,
        "total_relays": total_relays,
        "total_exits": total_exits,
        "total_bw_gbps": total_bw * 8.0 / 1e9,
        "relays_by_cc": dict(relays_by_cc),
        "exits_by_cc": dict(exits_by_cc),
        "city_relays": list(city_relays.values()),
        "city_exits": list(city_exits.values()),
        "n_cities_relays": len(city_relays),
        "n_cities_exits": len(city_exits),
    }
    return world, stats


def _setup_flat_axes(fig: plt.Figure):
    ax = fig.add_axes([0.02, 0.075, 0.96, 0.77])
    ax.set_axis_off()
    ax.set_xlim(-172, 180)
    ax.set_ylim(-56, 78)
    ax.set_aspect("equal")
    return ax


def _render_map_a(world: gpd.GeoDataFrame, stats: dict, out_path: Path) -> None:
    """Flat city-level Tor relay constellation vs. .onion NULL."""
    fig = plt.figure(figsize=(16, 9.2), dpi=300)
    ax = _setup_flat_axes(fig)

    # Pure flat landmasses: subtle tonal distinction between 0-relay countries and active ones
    zero_land = world[world["relays"] == 0]
    active_land = world[world["relays"] > 0]

    zero_land.plot(ax=ax, facecolor="#08090C", edgecolor="#1E2229", linewidth=0.42, zorder=1)
    active_land.plot(ax=ax, facecolor="#111419", edgecolor="#2E343E", linewidth=0.48, zorder=2)

    # City-level coordinates (1,541 localities — small crisp dots, no giant country bubbles)
    cities = sorted(stats["city_relays"], key=lambda d: d["count"])
    lons = np.array([c["lon"] for c in cities])
    lats = np.array([c["lat"] for c in cities])
    counts = np.array([c["count"] for c in cities], dtype=float)

    # Logarithmic/sublinear micro-point sizing so single-node towns stay visible
    # and datacenter hubs glow brighter without covering neighboring cities
    log_c = np.log10(counts + 1.0)
    dot_sizes = 1.8 + (log_c ** 2.05) * 4.6
    halo_sizes = dot_sizes * 5.2
    alphas = np.clip(0.32 + log_c * 0.24, 0.35, 0.96)

    # Soft glow layer for multi-relay cities
    multi = counts >= 5
    ax.scatter(
        lons[multi],
        lats[multi],
        s=halo_sizes[multi],
        facecolor=GREEN_CORE,
        edgecolor="none",
        alpha=0.12,
        zorder=3,
    )
    # Crisp city dots
    ax.scatter(
        lons,
        lats,
        s=dot_sizes,
        facecolor=GREEN_CORE,
        edgecolor="none",
        alpha=alphas,
        zorder=4,
    )
    # Hot bright core on major datacenter cities (100+ relays)
    hot = counts >= 100
    ax.scatter(
        lons[hot],
        lats[hot],
        s=np.clip(dot_sizes[hot] * 0.28, 2.5, 10.0),
        facecolor=GREEN_BRIGHT,
        edgecolor="none",
        alpha=0.95,
        zorder=5,
    )

    # Minimal callouts for Top 3 real cities
    top_cities = sorted(stats["city_relays"], key=lambda d: -d["count"])
    by_name = {(c["city"], c["cc"]): c for c in top_cities[:15]}
    city_callouts = [
        (("Amsterdam", "NL"), "AMSTERDAM  888", (-22, 16), "right"),
        (("Dallas", "US"), "DALLAS  600", (-22, -16), "right"),
        (("Berlin", "DE"), "BERLIN  402", (20, 17), "left"),
    ]
    for key, label, (dx, dy), ha in city_callouts:
        c = by_name.get(key)
        if c:
            ax.annotate(
                label,
                xy=(c["lon"], c["lat"]),
                xytext=(c["lon"] + dx, c["lat"] + dy),
                ha=ha,
                va="center",
                fontsize=7.6,
                color=TEXT_HI,
                arrowprops={
                    "arrowstyle": "-",
                    "color": "#5C6470",
                    "lw": 0.65,
                    "shrinkA": 3,
                    "shrinkB": 4,
                },
                zorder=8,
            )

    # Red crosshair at (0, 0) Null Island
    cross = 3.2
    ax.plot([-cross, cross], [0, 0], color=RED_ACCENT, lw=1.05, zorder=7)
    ax.plot([0, 0], [-cross, cross], color=RED_ACCENT, lw=1.05, zorder=7)
    ax.scatter([0], [0], s=22, facecolor="none", edgecolor=RED_ACCENT, lw=0.95, zorder=7)
    ax.text(
        -4.2,
        -4.2,
        "0°N 0°E // NULL",
        fontsize=6.8,
        color=RED_ACCENT,
        ha="right",
        va="top",
        zorder=8,
    )

    # Minimal .ONION NULL card (bottom-left over South Pacific)
    box_x, box_y, box_w, box_h = 0.036, 0.115, 0.222, 0.132
    fig.patches.append(
        mpatches.FancyBboxPatch(
            (box_x, box_y),
            box_w,
            box_h,
            boxstyle="square,pad=0.0",
            transform=fig.transFigure,
            facecolor="#090A0D",
            edgecolor="#252A32",
            linewidth=0.8,
            zorder=11,
        )
    )
    fig.patches.append(
        mpatches.Rectangle(
            (box_x, box_y),
            0.0035,
            box_h,
            transform=fig.transFigure,
            facecolor=RED_ACCENT,
            edgecolor="none",
            zorder=12,
        )
    )
    fig.text(
        box_x + 0.013,
        box_y + box_h - 0.024,
        ".ONION HIDDEN SERVICES",
        fontsize=8.2,
        fontweight="bold",
        color=RED_ACCENT,
        zorder=13,
    )
    fig.text(
        box_x + 0.013,
        box_y + box_h - 0.048,
        "IP    : NULL\nLAT   : NULL\nLON   : NULL\nGEOIP : UNMAPPABLE BY DESIGN",
        fontsize=7.3,
        color=TEXT_HI,
        linespacing=1.55,
        va="top",
        zorder=13,
    )

    # Minimal city-density legend (bottom-right, clear of landmasses)
    leg_ax = fig.add_axes([0.755, 0.088, 0.21, 0.095])
    leg_ax.set_axis_off()
    leg_ax.set_xlim(0, 10)
    leg_ax.set_ylim(0, 3.2)
    leg_ax.text(0.0, 2.55, "RELAYS POR LOCALIDAD (GEOIP)", fontsize=7.0, color=TEXT_MID)
    for x_pos, val, lbl in [(0.9, 1, "1"), (3.4, 25, "25"), (6.1, 150, "150"), (8.8, 800, "800+")]:
        lc = np.log10(val + 1.0)
        sz = 1.8 + (lc ** 2.05) * 4.6
        if val >= 5:
            leg_ax.scatter([x_pos], [1.4], s=sz * 4.5, facecolor=GREEN_CORE, edgecolor="none", alpha=0.14)
        leg_ax.scatter([x_pos], [1.4], s=sz, facecolor=GREEN_CORE, edgecolor="none", alpha=0.92)
        if val >= 100:
            leg_ax.scatter([x_pos], [1.4], s=max(sz * 0.28, 2.5), facecolor=GREEN_BRIGHT, edgecolor="none")
        leg_ax.text(x_pos, 0.35, lbl, fontsize=6.9, color=TEXT_HI, ha="center")

    # Header
    fig.text(0.036, 0.942, "DAY 18 // NULL", fontsize=8.5, color=GREEN_CORE, fontweight="bold")
    fig.text(0.036, 0.900, "TOR: INFRAESTRUCTURA VISIBLE VS. .ONION", fontsize=17.5, color=TEXT_HI, fontweight="bold")
    fig.text(
        0.036,
        0.866,
        f"{stats['total_relays']:,} RELAYS ACTIVOS EN {stats['n_cities_relays']:,} LOCALIDADES  ·  "
        f"{stats['total_bw_gbps']:,.0f} GBPS  ·  SERVICIOS .ONION = NULL",
        fontsize=8.6,
        color=TEXT_MID,
    )

    # Footer
    fig.text(
        0.036,
        0.032,
        f"FUENTE: TOR PROJECT ONIONOO ({stats['published']} UTC) · GEOIP: DB-IP CITY LITE (2026-11) · NATURAL EARTH 1:110M",
        fontsize=6.9,
        color=TEXT_LO,
    )
    fig.text(0.964, 0.032, "30DAYMAPCHALLENGE 2026", fontsize=6.9, color=TEXT_LO, ha="right")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def _render_map_b(world: gpd.GeoDataFrame, stats: dict, out_path: Path) -> None:
    """Flat country choropleth of Exit Node voids + city-level exit pinpoints."""
    fig = plt.figure(figsize=(16, 9.2), dpi=300)
    ax = _setup_flat_axes(fig)

    # Full-country choropleth (monochrome stepped scale + dark hatched void)
    bins = [
        (world[world["exits"] == 0], "#060709", "#252A32", 0.42, "////"),
        (world[(world["exits"] >= 1) & (world["exits"] <= 9)], "#2C313A", "#464D58", 0.48, None),
        (world[(world["exits"] >= 10) & (world["exits"] <= 49)], "#666E7A", "#868F9C", 0.50, None),
        (world[(world["exits"] >= 50) & (world["exits"] <= 249)], "#C8CDD5", "#E4E8EE", 0.52, None),
        (world[world["exits"] >= 250], "#4A1118", "#B82536", 0.58, None),
    ]

    for subset, fc, ec, lw, hatch in bins:
        if len(subset) == 0:
            continue
        if hatch:
            subset.plot(ax=ax, facecolor=fc, edgecolor="#14171D", linewidth=0.0, hatch=hatch, zorder=1)
            subset.plot(ax=ax, facecolor="none", edgecolor=ec, linewidth=lw, zorder=2)
        else:
            subset.plot(ax=ax, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3)

    # City-level exit-node overlay (exact cities where exit nodes live, saturated red)
    exit_cities = sorted(stats["city_exits"], key=lambda d: d["count"])
    elons = np.array([c["lon"] for c in exit_cities])
    elats = np.array([c["lat"] for c in exit_cities])
    ecounts = np.array([c["count"] for c in exit_cities], dtype=float)

    log_e = np.log10(ecounts + 1.0)
    esizes = 2.2 + (log_e ** 2.05) * 5.0

    # Glow on exit hubs
    ehub = ecounts >= 10
    ax.scatter(
        elons[ehub],
        elats[ehub],
        s=esizes[ehub] * 4.8,
        facecolor=RED_ACCENT,
        edgecolor="none",
        alpha=0.16,
        zorder=4,
    )
    ax.scatter(
        elons,
        elats,
        s=esizes,
        facecolor=RED_ACCENT,
        edgecolor="none",
        alpha=0.92,
        zorder=5,
    )
    # Bright white-red core on top exit cities (100+)
    epole = ecounts >= 100
    ax.scatter(
        elons[epole],
        elats[epole],
        s=np.clip(esizes[epole] * 0.25, 2.5, 9.0),
        facecolor="#FFD6DA",
        edgecolor="none",
        alpha=0.95,
        zorder=6,
    )

    # Callouts for Top 3 real exit cities
    top_exits = sorted(stats["city_exits"], key=lambda d: -d["count"])
    ex_by_name = {(c["city"], c["cc"]): c for c in top_exits[:15]}
    callouts = [
        (("Dallas", "US"), "DALLAS  600", (-23, -15), "right"),
        (("Amsterdam", "NL"), "AMSTERDAM  506", (-22, 16), "right"),
        (("Berlin", "DE"), "BERLIN  261", (20, 17), "left"),
    ]
    for key, label, (dx, dy), ha in callouts:
        c = ex_by_name.get(key)
        if c:
            ax.annotate(
                label,
                xy=(c["lon"], c["lat"]),
                xytext=(c["lon"] + dx, c["lat"] + dy),
                ha=ha,
                va="center",
                fontsize=7.6,
                fontweight="bold",
                color=RED_SOFT,
                arrowprops={
                    "arrowstyle": "-",
                    "color": RED_ACCENT,
                    "lw": 0.75,
                    "shrinkA": 3,
                    "shrinkB": 4,
                },
                zorder=8,
            )

    # Telemetry counts
    total_mapped = len(world)
    n_zero = int((world["exits"] == 0).sum())
    n_pos = total_mapped - n_zero
    pct_void = 100.0 * n_zero / total_mapped
    top3_sum = sum(stats["exits_by_cc"].get(c, 0) for c in ("US", "NL", "DE"))
    top3_pct = 100.0 * top3_sum / stats["total_exits"]

    # Minimal telemetry box (bottom-left over South Pacific)
    box_x, box_y, box_w, box_h = 0.036, 0.115, 0.228, 0.132
    fig.patches.append(
        mpatches.FancyBboxPatch(
            (box_x, box_y),
            box_w,
            box_h,
            boxstyle="square,pad=0.0",
            transform=fig.transFigure,
            facecolor="#090A0D",
            edgecolor="#252A32",
            linewidth=0.8,
            zorder=11,
        )
    )
    fig.patches.append(
        mpatches.Rectangle(
            (box_x, box_y),
            0.0035,
            box_h,
            transform=fig.transFigure,
            facecolor=RED_ACCENT,
            edgecolor="none",
            zorder=12,
        )
    )
    fig.text(
        box_x + 0.013,
        box_y + box_h - 0.024,
        "EXIT NODE TELEMETRY",
        fontsize=8.2,
        fontweight="bold",
        color=TEXT_HI,
        zorder=13,
    )
    fig.text(
        box_x + 0.013,
        box_y + box_h - 0.048,
        f"EXIT NODES  : {stats['total_exits']:,} ({stats['n_cities_exits']} CIUDADES)\n"
        f"PAÍSES > 0  : {n_pos} / {total_mapped}\n"
        f"VACÍO (0)   : {n_zero} ({pct_void:.1f}%)\n"
        f"US·NL·DE    : {top3_pct:.1f}% DEL TOTAL",
        fontsize=7.1,
        color=TEXT_MID,
        linespacing=1.55,
        va="top",
        zorder=13,
    )

    # Minimal stepped horizontal legend (bottom-right)
    leg_ax = fig.add_axes([0.665, 0.085, 0.30, 0.095])
    leg_ax.set_axis_off()
    leg_ax.set_xlim(0, 10)
    leg_ax.set_ylim(0, 3.0)
    leg_ax.text(0.0, 2.35, "EXIT NODES POR PAÍS  ·  PUNTOS = CIUDAD", fontsize=6.9, color=TEXT_MID)

    swatches = [
        ("0 (VACÍO)", "#060709", "#343A44", "////"),
        ("1–9", "#2C313A", "#4C535F", None),
        ("10–49", "#666E7A", "#8B94A1", None),
        ("50–249", "#C8CDD5", "#E4E8EE", None),
        ("250+", "#4A1118", RED_ACCENT, None),
    ]
    sw_w = 1.75
    gap = 0.25
    for i, (lbl, fc, ec, hatch) in enumerate(swatches):
        x0 = i * (sw_w + gap)
        rect = mpatches.Rectangle(
            (x0, 1.1),
            sw_w,
            0.65,
            facecolor=fc,
            edgecolor=ec,
            linewidth=0.75,
            hatch=hatch,
        )
        leg_ax.add_patch(rect)
        leg_ax.text(
            x0 + sw_w / 2,
            0.45,
            lbl,
            fontsize=6.8,
            color=RED_SOFT if lbl == "250+" else TEXT_HI,
            ha="center",
            fontweight="bold" if lbl == "250+" else "normal",
        )

    # Header
    fig.text(0.036, 0.942, "DAY 18 // NULL", fontsize=8.5, color=RED_ACCENT, fontweight="bold")
    fig.text(0.036, 0.900, "TOR: HUECOS DE EXIT NODES", fontsize=17.5, color=TEXT_HI, fontweight="bold")
    fig.text(
        0.036,
        0.866,
        f"{n_zero} DE {total_mapped} PAÍSES SIN SALIDAS  ·  {stats['total_exits']:,} EXIT NODES EN {stats['n_cities_exits']} LOCALIDADES",
        fontsize=8.6,
        color=TEXT_MID,
    )

    # Footer
    fig.text(
        0.036,
        0.032,
        f"FUENTE: TOR PROJECT ONIONOO ({stats['published']} UTC) · GEOIP: DB-IP CITY LITE (2026-11) · NATURAL EARTH 1:110M",
        fontsize=6.9,
        color=TEXT_LO,
    )
    fig.text(0.964, 0.032, "30DAYMAPCHALLENGE 2026", fontsize=6.9, color=TEXT_LO, ha="right")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def render(raw_dir: Path, output_dir: Path) -> None:
    _configure_matplotlib()
    world, stats = _load_data(raw_dir)

    out_a = output_dir / "day18-tor-visible-vs-null.png"
    out_b = output_dir / "day18-tor-exit-voids.png"

    _render_map_a(world, stats, out_a)
    _render_map_b(world, stats, out_b)
    print(f"Rendered: {out_a}")
    print(f"Rendered: {out_b}")


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
