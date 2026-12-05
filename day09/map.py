"""Raw-input checks and an unimplemented Day 09 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Nairobi’s categorical urban–rural edge.

    1. Select GHS-SMOD epoch 2020 and record the exact release citation, DOI, licence and class
       dictionary before manually saving the required GeoTIFF.
    2. Inspect CRS, no-data and category values; crop to Nairobi’s edge in the native grid,
       preserving categorical values.
    3. If reprojection is needed use nearest-neighbor resampling only, with a declared output cell
       size; do not bilinearly mix settlement codes.
    4. Render the class palette and legend with epoch/release/resolution and a no-data key.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 09 (Urban-rural): Nairobi’s categorical urban–rural edge is a starter, not a rendered '
        'map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
