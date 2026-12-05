"""Day 23 — Build Mexico Petrichor Climatology Dataset (2021–2025).

Computes a 5-year (2021-01-01 to 2025-12-31) gridded proxy of petrichor events
over Mexico from NOAA PSL CPC Global Unified Daily Precipitation and Daily Max
Temperature (0.5 deg), plus city-level extracts from Natural Earth 10m.

Petrichor event definition (grounded in Bear & Thomas 1964; Joung & Buie 2015):
  - Preceded by >= 4 consecutive dry days (precip < 1.0 mm/day)
  - Light-to-moderate rain on day t (1.0 <= precip <= 20.0 mm/day)
  - Warm / unfrozen surface (tmax >= 12.0 deg C)
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from scipy.ndimage import distance_transform_edt

DAY_DIR = Path(__file__).resolve().parent
RAW_DIR = DAY_DIR / "data" / "raw"
PROCESSED_DIR = DAY_DIR / "data" / "processed"

YEARS = [2021, 2022, 2023, 2024, 2025]

# Mexico bounding box with generous buffer (in standard -180..180 degrees)
LON_MIN, LON_MAX = -119.0, -85.0
LAT_MIN, LAT_MAX = 13.0, 34.0

# Petrichor event thresholds
DRY_THRESH_MM = 1.0
MIN_DRY_STREAK = 4
RAIN_MIN_MM = 1.0
RAIN_MAX_MM = 20.0
MIN_TMAX_C = 12.0


def _read_cpc_window(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Read all daily bands for the Mexico window from a NOAA CPC 0..360 NetCDF."""
    with rasterio.open(path) as ds:
        # Convert [-180, 180] longitude bounds to [0, 360]
        win = from_bounds(
            LON_MIN + 360.0,
            LAT_MIN,
            LON_MAX + 360.0,
            LAT_MAX,
            transform=ds.transform,
        )
        win = win.round_offsets().round_lengths()
        data = ds.read(window=win).astype(np.float32)
        transform = ds.window_transform(win)
        nodata = ds.nodata

        # Mask nodata / extreme fill values
        invalid = ~np.isfinite(data) | (data < -900.0) | (data > 1e6)
        if nodata is not None and np.isfinite(nodata):
            invalid |= np.isclose(data, nodata)
        data[invalid] = np.nan

        n_rows, n_cols = data.shape[1], data.shape[2]
        # Pixel centers
        lons_360 = transform.c + (np.arange(n_cols) + 0.5) * transform.a
        lons = lons_360 - 360.0
        lats = transform.f + (np.arange(n_rows) + 0.5) * transform.e
        return data, lats, lons


def _fill_nearest_2d(arr: np.ndarray) -> np.ndarray:
    """Fill NaNs in a 2D array from nearest valid pixel (for coastal sampling)."""
    mask = ~np.isfinite(arr)
    if not np.any(mask) or np.all(mask):
        return arr.copy()
    _, indices = distance_transform_edt(mask, return_indices=True)
    return arr[tuple(indices)]


def _bilinear_sample(
    grid: np.ndarray, lats: np.ndarray, lons: np.ndarray, lat: float, lon: float
) -> float:
    """Bilinear sample on a regular lat/lon grid (lats descending, lons ascending)."""
    # Ensure lats ascending for interpolation
    if lats[0] > lats[-1]:
        lats_asc = lats[::-1]
        grid_asc = grid[::-1, :]
    else:
        lats_asc = lats
        grid_asc = grid

    j = np.searchsorted(lons, lon) - 1
    i = np.searchsorted(lats_asc, lat) - 1
    j = int(np.clip(j, 0, len(lons) - 2))
    i = int(np.clip(i, 0, len(lats_asc) - 2))

    x0, x1 = lons[j], lons[j + 1]
    y0, y1 = lats_asc[i], lats_asc[i + 1]
    tx = np.clip((lon - x0) / (x1 - x0), 0.0, 1.0)
    ty = np.clip((lat - y0) / (y1 - y0), 0.0, 1.0)

    v00 = grid_asc[i, j]
    v01 = grid_asc[i, j + 1]
    v10 = grid_asc[i + 1, j]
    v11 = grid_asc[i + 1, j + 1]
    vals = np.array([v00, v01, v10, v11], dtype=float)
    weights = np.array(
        [(1 - ty) * (1 - tx), (1 - ty) * tx, ty * (1 - tx), ty * tx], dtype=float
    )
    valid = np.isfinite(vals)
    if not np.any(valid):
        return float("nan")
    return float(np.sum(vals[valid] * weights[valid]) / np.sum(weights[valid]))


def compute_petrichor(
    precip: np.ndarray,
    tmax: np.ndarray,
    months: np.ndarray,
    min_dry_streak: int = MIN_DRY_STREAK,
    rain_min: float = RAIN_MIN_MM,
    rain_max: float | None = RAIN_MAX_MM,
    min_tmax: float = MIN_TMAX_C,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute total petrichor events and monthly petrichor events over T days.

    Returns:
        total_events: (H, W) float32 count over the full period (NaN where ocean)
        monthly_events: (12, H, W) float32 count per calendar month
    """
    n_days, h, w = precip.shape
    # Land mask: pixels with valid precip on >= 80% of days
    valid_frac = np.mean(np.isfinite(precip), axis=0)
    land_mask = valid_frac >= 0.8

    # Where tmax is missing on a land pixel (some coastal cells), fill spatially per day
    # or check overall tmax validity
    tmax_valid_frac = np.mean(np.isfinite(tmax), axis=0)
    has_tmax = tmax_valid_frac >= 0.5

    total_events = np.zeros((h, w), dtype=np.float32)
    monthly_events = np.zeros((12, h, w), dtype=np.float32)
    dry_streak = np.zeros((h, w), dtype=np.int16)

    for t in range(n_days):
        p = precip[t]
        tm = tmax[t]

        is_valid_p = np.isfinite(p)
        is_dry = is_valid_p & (p < DRY_THRESH_MM)
        is_rain = is_valid_p & (p >= rain_min)
        if rain_max is not None:
            is_rain &= p <= rain_max

        # Warm condition: pass if tmax >= min_tmax, or if coastal land pixel lacks tmax
        is_warm = np.where(np.isfinite(tm), tm >= min_tmax, ~has_tmax)

        event = land_mask & is_rain & is_warm & (dry_streak >= min_dry_streak)
        total_events += event
        monthly_events[months[t] - 1] += event

        # Update dry streak for next day
        dry_streak = np.where(is_dry, dry_streak + 1, 0)

    total_events = np.where(land_mask, total_events, np.nan)
    monthly_events = np.where(land_mask[None, :, :], monthly_events, np.nan)
    return total_events, monthly_events


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    precip_list = []
    tmax_list = []
    dates: list[dt.date] = []
    lats = lons = None

    for yr in YEARS:
        p_path = RAW_DIR / f"precip.{yr}.nc"
        t_path = RAW_DIR / f"tmax.{yr}.nc"
        p_arr, p_lats, p_lons = _read_cpc_window(p_path)
        t_arr, _, _ = _read_cpc_window(t_path)
        if p_arr.shape != t_arr.shape:
            raise ValueError(f"Shape mismatch in {yr}: {p_arr.shape} vs {t_arr.shape}")
        precip_list.append(p_arr)
        tmax_list.append(t_arr)
        lats, lons = p_lats, p_lons

        start = dt.date(yr, 1, 1)
        for d in range(p_arr.shape[0]):
            dates.append(start + dt.timedelta(days=d))

    precip = np.concatenate(precip_list, axis=0)
    tmax = np.concatenate(tmax_list, axis=0)
    months = np.array([d.month for d in dates], dtype=np.int8)
    n_years = float(len(YEARS))

    assert lats is not None and lons is not None
    print(f"Loaded {precip.shape[0]} days across {YEARS[0]}–{YEARS[-1]}, grid {precip.shape[1]}x{precip.shape[2]}")

    # Primary petrichor index (dry >= 4d, 1..20 mm, tmax >= 12C)
    total_ev, monthly_ev = compute_petrichor(precip, tmax, months)
    annual_petrichor = total_ev / n_years
    monthly_petrichor = monthly_ev / n_years

    # Sensitivity checks
    ev_d3, _ = compute_petrichor(precip, tmax, months, min_dry_streak=3)
    ev_d5, _ = compute_petrichor(precip, tmax, months, min_dry_streak=5)
    ev_nocap, _ = compute_petrichor(precip, tmax, months, rain_max=None)

    # Context metrics: annual rainfall (mm/yr) and rainy days (>= 1 mm/day)
    land_mask = np.isfinite(annual_petrichor)
    annual_precip_mm = np.where(
        land_mask, np.nansum(precip, axis=0) / n_years, np.nan
    ).astype(np.float32)
    annual_rain_days = np.where(
        land_mask, np.sum(np.isfinite(precip) & (precip >= 1.0), axis=0) / n_years, np.nan
    ).astype(np.float32)

    # Peak petrichor month (1..12)
    peak_month = np.where(
        land_mask,
        np.argmax(np.nan_to_num(monthly_petrichor, nan=-1.0), axis=0) + 1,
        0,
    ).astype(np.int8)

    # Load Mexico states (Natural Earth 10m) to mask national summary strictly to Mexico
    states_gdf = gpd.read_file(f"zip://{RAW_DIR / 'ne_10m_admin_1_states_provinces.zip'}")
    mex_states = states_gdf[states_gdf["adm0_a3"] == "MEX"].copy()
    mex_union = mex_states.union_all()

    # Grid points inside Mexico polygon
    lon_grid, lat_grid = np.meshgrid(lons, lats)
    pts = gpd.GeoSeries.from_xy(lon_grid.ravel(), lat_grid.ravel(), crs="EPSG:4326")
    in_mex = pts.within(mex_union).to_numpy().reshape(lon_grid.shape) & land_mask

    mex_vals = annual_petrichor[in_mex]
    mex_monthly_mean = [
        round(float(np.nanmean(monthly_petrichor[m][in_mex])), 2) for m in range(12)
    ]

    # Sensitivity correlations within Mexico
    corr_d3 = float(np.corrcoef(annual_petrichor[in_mex], (ev_d3 / n_years)[in_mex])[0, 1])
    corr_d5 = float(np.corrcoef(annual_petrichor[in_mex], (ev_d5 / n_years)[in_mex])[0, 1])
    corr_nocap = float(np.corrcoef(annual_petrichor[in_mex], (ev_nocap / n_years)[in_mex])[0, 1])
    corr_rain = float(np.corrcoef(annual_petrichor[in_mex], annual_precip_mm[in_mex])[0, 1])

    print(
        f"Mexico grid cells: {int(in_mex.sum())} | "
        f"Petrichor days/yr: min={mex_vals.min():.1f}, median={np.median(mex_vals):.1f}, "
        f"max={mex_vals.max():.1f}"
    )
    print(
        f"Correlations (Mexico): vs d>=3: {corr_d3:.3f}, vs d>=5: {corr_d5:.3f}, "
        f"vs no-upper-cap: {corr_nocap:.3f}, vs total annual rain: {corr_rain:.3f}"
    )
    print(f"Mexico monthly mean petrichor days (Jan-Dec): {mex_monthly_mean}")

    # Sample Mexican cities from Natural Earth 10m populated places
    places_gdf = gpd.read_file(f"zip://{RAW_DIR / 'ne_10m_populated_places.zip'}")
    mex_places = places_gdf[places_gdf["ADM0_A3"] == "MEX"].copy()

    # Fill coastal NaNs slightly for clean bilinear sampling at coastal cities
    pet_filled = _fill_nearest_2d(annual_petrichor)
    rain_filled = _fill_nearest_2d(annual_precip_mm)
    rdays_filled = _fill_nearest_2d(annual_rain_days)
    monthly_filled = np.stack([_fill_nearest_2d(monthly_petrichor[m]) for m in range(12)])

    cities = []
    for _, row in mex_places.iterrows():
        lat = float(row.geometry.y)
        lon = float(row.geometry.x)
        pop = int(row.get("POP_MAX") or 0)
        name = str(row.get("NAME") or "")
        adm1 = str(row.get("ADM1NAME") or "")
        val_pet = _bilinear_sample(pet_filled, lats, lons, lat, lon)
        val_rain = _bilinear_sample(rain_filled, lats, lons, lat, lon)
        val_rdays = _bilinear_sample(rdays_filled, lats, lons, lat, lon)
        m_vals = [
            round(_bilinear_sample(monthly_filled[m], lats, lons, lat, lon), 2)
            for m in range(12)
        ]
        pk_m = int(np.argmax(m_vals)) + 1
        cities.append(
            {
                "name": name,
                "state": adm1,
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "pop_max": pop,
                "petrichor_days_yr": round(val_pet, 2),
                "annual_precip_mm": round(val_rain, 1),
                "annual_rain_days": round(val_rdays, 1),
                "peak_month": pk_m,
                "monthly_petrichor": m_vals,
            }
        )

    cities.sort(key=lambda c: c["petrichor_days_yr"], reverse=True)

    # Filter major cities (pop >= 250k) for ranking display
    major_cities = [c for c in cities if c["pop_max"] >= 250_000]
    print("\nTop 15 major Mexican cities (pop >= 250k) by petrichor days/year:")
    for c in major_cities[:15]:
        print(
            f"  {c['name']:22s} ({c['state']:18s}) "
            f"pet={c['petrichor_days_yr']:5.1f} d/yr | "
            f"rain={c['annual_precip_mm']:6.0f} mm | "
            f"rdays={c['annual_rain_days']:4.0f} | peak_m={c['peak_month']:2d} | pop={c['pop_max']:,}"
        )

    print("\nBottom 8 major Mexican cities (pop >= 250k):")
    for c in major_cities[-8:]:
        print(
            f"  {c['name']:22s} ({c['state']:18s}) "
            f"pet={c['petrichor_days_yr']:5.1f} d/yr | "
            f"rain={c['annual_precip_mm']:6.0f} mm | "
            f"rdays={c['annual_rain_days']:4.0f} | peak_m={c['peak_month']:2d} | pop={c['pop_max']:,}"
        )

    # Save grid NPZ
    np.savez_compressed(
        PROCESSED_DIR / "mexico_petrichor_grid.npz",
        lats=lats,
        lons=lons,
        annual_petrichor=annual_petrichor,
        monthly_petrichor=monthly_petrichor,
        annual_precip_mm=annual_precip_mm,
        annual_rain_days=annual_rain_days,
        peak_month=peak_month,
        in_mexico=in_mex,
    )

    summary = {
        "years": YEARS,
        "n_days": len(dates),
        "thresholds": {
            "dry_thresh_mm": DRY_THRESH_MM,
            "min_dry_streak_days": MIN_DRY_STREAK,
            "rain_min_mm": RAIN_MIN_MM,
            "rain_max_mm": RAIN_MAX_MM,
            "min_tmax_c": MIN_TMAX_C,
        },
        "mexico_stats": {
            "grid_cells": int(in_mex.sum()),
            "min_days_yr": round(float(mex_vals.min()), 2),
            "median_days_yr": round(float(np.median(mex_vals)), 2),
            "mean_days_yr": round(float(np.mean(mex_vals)), 2),
            "p90_days_yr": round(float(np.percentile(mex_vals, 90)), 2),
            "max_days_yr": round(float(mex_vals.max()), 2),
            "monthly_mean_days": mex_monthly_mean,
        },
        "sensitivity_correlations_mexico": {
            "vs_dry_3d": round(corr_d3, 4),
            "vs_dry_5d": round(corr_d5, 4),
            "vs_no_upper_rain_cap": round(corr_nocap, 4),
            "vs_total_annual_precip": round(corr_rain, 4),
        },
        "cities_all": cities,
        "cities_major": major_cities,
    }
    with open(PROCESSED_DIR / "mexico_petrichor_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"\nSaved processed dataset to {PROCESSED_DIR}")


if __name__ == "__main__":
    main()
