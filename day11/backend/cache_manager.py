"""Pre-cache elevation tiles for iconic geographic presets."""

from pathlib import Path
from day11.backend.elevation_sampler import ElevationSampler, deg2tile
from day11.backend.presets import PRESETS

def cache_preset_tiles(zoom: int = 11) -> int:
    sampler = ElevationSampler(zoom=zoom)
    total_cached = 0
    print(f"Pre-caching Terrarium elevation tiles at zoom {zoom} for {len(PRESETS)} presets...")

    for preset in PRESETS:
        coords = preset["coordinates"]
        tiles_needed = set()
        for lon, lat in coords:
            xf, yf = deg2tile(lat, lon, zoom)
            xt, yt = int(xf), int(yf)
            # Add adjacent tiles to ensure smooth coverage around margins
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    tiles_needed.add((xt + dx, yt + dy))

        print(f"  -> Preset '{preset['name']}': caching {len(tiles_needed)} tiles...")
        for xt, yt in tiles_needed:
            sampler.get_tile(zoom, xt, yt)
            total_cached += 1

    print(f"Completed! Cached tiles stored in {sampler.cache_dir}")
    return total_cached

if __name__ == "__main__":
    cache_preset_tiles()
