"""Raw-input checks and an unimplemented Day 02 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Tokyo in railway strokes.

    1. Convert rail ways and station features from Overpass elements; inspect relation members
       separately and avoid drawing duplicated route and track geometries.
    2. Clip to the Tokyo frame in a local metric CRS; preserve tunnels and bridge tags without
       implying visibility above ground.
    3. Group linework by actual railway tag, simplify only within the final pixel tolerance, and
       retain geographic alignment.
    4. Render restrained category strokes, verified station labels and a crop/attribution note.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 02 (Lines): Tokyo in railway strokes is a starter, not a rendered map. Implement the '
        'transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
