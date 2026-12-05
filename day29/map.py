"""Raw-input checks and an unimplemented Day 29 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: An Andean surface-model tile near Cusco.

    1. Manually select/acquire GLO-30 tiles and save the required georeferenced subset/mosaic;
       inspect native cell size, datum, no-data, release and source licence.
    2. Reproject to a local metre grid (UTM zone 18S) with a declared working resolution and
       interpolation; preserve no-data and document any seam handling.
    3. Compute slope/aspect and hillshade using a stated illumination model: azimuth 315°, altitude
       45°, vertical exaggeration 1 after ensuring x/y/z are all metres.
    4. Combine hillshade with an elevation tint, mask invalid pixels and export with
       datum/resolution/illumination legend.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 29 (Raster): An Andean surface-model tile near Cusco is a starter, not a rendered map. '
        'Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
