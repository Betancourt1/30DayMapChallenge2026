"""Elevation sampling engine using Terrarium RGB elevation tiles."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import io
import math
from pathlib import Path
from typing import Sequence
import urllib.request
import urllib.error

import numpy as np
from PIL import Image

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache_tiles"
TERRARIUM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
EARTH_RADIUS_KM = 6371.0088


def deg2tile(lat_deg: float, lon_deg: float, zoom: int) -> tuple[float, float]:
    """Convert WGS84 lat/lon to continuous tile coordinates at given zoom."""
    lat_rad = math.radians(lat_deg)
    # Clamp latitude to avoid infinity at poles
    lat_rad = max(min(lat_rad, math.radians(85.05112878)), math.radians(-85.05112878))
    n = 2.0 ** zoom
    xtile = (lon_deg + 180.0) / 360.0 * n
    ytile = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return xtile, ytile


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points on Earth in kilometers."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (math.sin(delta_phi / 2.0) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def choose_optimal_zoom(total_distance_km: float, requested_zoom: int | None = None) -> int:
    """Select an appropriate Terrarium zoom level so global queries stay fast and accurate."""
    if requested_zoom is not None:
        return max(5, min(14, int(requested_zoom)))
    if total_distance_km <= 3.0:
        return 13
    if total_distance_km <= 15.0:
        return 12
    if total_distance_km <= 80.0:
        return 11
    if total_distance_km <= 250.0:
        return 9
    if total_distance_km <= 800.0:
        return 8
    return 7


class ElevationSampler:
    def __init__(self, cache_dir: Path | None = None, zoom: int = 11):
        self.cache_dir = cache_dir or CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.zoom = zoom
        self.memory_cache: dict[tuple[int, int, int], np.ndarray] = {}

    def get_tile(self, z: int, x: int, y: int) -> np.ndarray:
        n_tiles = 1 << z
        x = x % n_tiles
        y = max(0, min(n_tiles - 1, y))
        key = (z, x, y)
        if key in self.memory_cache:
            return self.memory_cache[key]

        tile_file = self.cache_dir / f"{z}_{x}_{y}.png"
        if tile_file.exists():
            try:
                img = Image.open(tile_file).convert("RGB")
                arr = np.array(img, dtype=np.float32)
                self.memory_cache[key] = arr
                return arr
            except Exception:
                pass

        # Fetch from AWS Terrarium public bucket
        url = TERRARIUM_URL.format(z=z, x=x, y=y)
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Topographic-Soundscape/1.0 (30DayMapChallenge)"}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                content = response.read()
                tile_file.write_bytes(content)
                img = Image.open(io.BytesIO(content)).convert("RGB")
                arr = np.array(img, dtype=np.float32)
                self.memory_cache[key] = arr
                return arr
        except Exception:
            # Fallback flat ground if unreachable
            placeholder = np.full((256, 256, 3), 128.0, dtype=np.float32)
            return placeholder

    def prefetch_tiles_for_points(self, lats: Sequence[float], lons: Sequence[float], zoom: int) -> None:
        """Prefetch required tiles concurrently so arbitrary world regions load quickly."""
        needed: set[tuple[int, int, int]] = set()
        for lat, lon in zip(lats, lons):
            xf, yf = deg2tile(lat, lon, zoom)
            xt, yt = int(xf), int(yf)
            key = (zoom, xt, yt)
            if key not in self.memory_cache:
                needed.add(key)

        if len(needed) > 1:
            with ThreadPoolExecutor(max_workers=min(8, len(needed))) as pool:
                list(pool.map(lambda k: self.get_tile(k[0], k[1], k[2]), needed))
        elif len(needed) == 1:
            k = next(iter(needed))
            self.get_tile(k[0], k[1], k[2])

    def sample_elevation(self, lat: float, lon: float, zoom: int | None = None) -> float:
        """Sample elevation at single coordinate using bilinear interpolation."""
        z = zoom if zoom is not None else self.zoom
        xf, yf = deg2tile(lat, lon, z)
        xt, yt = int(xf), int(yf)
        arr = self.get_tile(z, xt, yt)

        # Pixel fractional coordinates within tile (256x256)
        u = (xf - xt) * 256.0 - 0.5
        v = (yf - yt) * 256.0 - 0.5

        u0 = max(0, min(255, int(math.floor(u))))
        u1 = max(0, min(255, u0 + 1))
        v0 = max(0, min(255, int(math.floor(v))))
        v1 = max(0, min(255, v0 + 1))

        du = max(0.0, min(1.0, u - u0))
        dv = max(0.0, min(1.0, v - v0))

        # Decode formula: (R * 256 + G + B / 256) - 32768
        p00 = arr[v0, u0]
        p10 = arr[v0, u1]
        p01 = arr[v1, u0]
        p11 = arr[v1, u1]

        def decode(rgb: np.ndarray) -> float:
            return float((rgb[0] * 256.0 + rgb[1] + rgb[2] / 256.0) - 32768.0)

        e00 = decode(p00)
        e10 = decode(p10)
        e01 = decode(p01)
        e11 = decode(p11)

        # Bilinear interpolation
        top = (1.0 - du) * e00 + du * e10
        bottom = (1.0 - du) * e01 + du * e11
        return float((1.0 - dv) * top + dv * bottom)

    def sample_path(
        self,
        coordinates: Sequence[Sequence[float]],
        num_samples: int = 300,
        zoom: int | None = None,
    ) -> dict[str, list[float] | float]:
        """
        Sample continuous elevation along a polyline of [lon, lat] coordinates.
        Returns distances (km), elevations (m), lats, lons, slopes (deg), roughness, and elevation gain.
        """
        if len(coordinates) < 2:
            raise ValueError("Trajectory needs at least 2 coordinate points.")

        # Compute leg distances
        legs: list[float] = []
        for i in range(len(coordinates) - 1):
            lon1, lat1 = coordinates[i][:2]
            lon2, lat2 = coordinates[i + 1][:2]
            legs.append(haversine_km(lat1, lon1, lat2, lon2))

        total_distance = sum(legs)
        if total_distance <= 0:
            total_distance = 0.001
            legs = [total_distance]

        cum_legs = [0.0]
        for l in legs:
            cum_legs.append(cum_legs[-1] + l)

        target_distances = np.linspace(0.0, total_distance, num_samples)
        sampled_lats: list[float] = []
        sampled_lons: list[float] = []

        # Piecewise linear interpolation along legs
        curr_leg = 0
        for d in target_distances:
            while curr_leg < len(legs) - 1 and d > cum_legs[curr_leg + 1]:
                curr_leg += 1
            leg_len = legs[curr_leg]
            if leg_len > 0:
                frac = max(0.0, min(1.0, (d - cum_legs[curr_leg]) / leg_len))
            else:
                frac = 0.0

            lon1, lat1 = coordinates[curr_leg][:2]
            lon2, lat2 = coordinates[curr_leg + 1][:2]
            sampled_lats.append(lat1 + frac * (lat2 - lat1))
            sampled_lons.append(lon1 + frac * (lon2 - lon1))

        active_zoom = choose_optimal_zoom(total_distance, zoom)
        self.prefetch_tiles_for_points(sampled_lats, sampled_lons, active_zoom)

        # Sample elevations
        elevations = [self.sample_elevation(lat, lon, zoom=active_zoom) for lat, lon in zip(sampled_lats, sampled_lons)]

        # Cumulative positive & negative elevation gain (smoothed slightly to avoid DEM quantization noise)
        elev_arr = np.array(elevations, dtype=np.float64)
        if len(elev_arr) >= 5:
            kernel = np.array([0.15, 0.2, 0.3, 0.2, 0.15])
            smooth_elev = np.convolve(elev_arr, kernel, mode="valid")
            diffs = np.diff(smooth_elev)
        else:
            diffs = np.diff(elev_arr)
        elevation_gain_m = float(np.sum(diffs[diffs > 0]))
        elevation_loss_m = float(np.sum( np.abs(diffs[diffs < 0])))

        # Slopes in degrees: slope = arctan(dz / dx)
        slopes: list[float] = []
        dist_m_step = (total_distance * 1000.0) / max(1, num_samples - 1)
        for i in range(len(elevations)):
            if i == 0:
                dz = elevations[1] - elevations[0]
            elif i == len(elevations) - 1:
                dz = elevations[-1] - elevations[-2]
            else:
                dz = (elevations[i + 1] - elevations[i - 1]) / 2.0
            angle_deg = math.degrees(math.atan2(abs(dz), max(1.0, dist_m_step)))
            slopes.append(float(round(angle_deg, 2)))

        # Roughness (local std dev over sliding window of 5 points)
        roughness: list[float] = []
        for i in range(len(elevations)):
            i_min = max(0, i - 2)
            i_max = min(len(elevations), i + 3)
            window = elev_arr[i_min:i_max]
            std = float(np.std(window)) if len(window) > 1 else 0.0
            roughness.append(round(std, 2))

        return {
            "distances_km": [round(float(d), 3) for d in target_distances],
            "elevations_m": [round(float(e), 2) for e in elevations],
            "lats": [round(float(lat), 6) for lat in sampled_lats],
            "lons": [round(float(lon), 6) for lon in sampled_lons],
            "slopes_deg": slopes,
            "roughness": roughness,
            "total_distance_km": round(float(total_distance), 3),
            "elevation_gain_m": round(elevation_gain_m, 1),
            "elevation_loss_m": round(elevation_loss_m, 1),
            "sampled_zoom": active_zoom,
        }

