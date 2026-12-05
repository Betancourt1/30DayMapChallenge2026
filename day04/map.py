"""Raw-input checks and an unimplemented Day 04 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Istanbul cafés in projected-distance clusters.

    1. Convert café nodes, ways and relations to valid features; choose representative points for
       polygons and deduplicate by OSM identity without double-counting obvious node/polygon
       duplicates.
    2. Project to metres and implement a DBSCAN-style clustering pass with epsilon 150 m and
       min_samples 4; record how self-membership is counted.
    3. Inspect edge effects and repeat at a second radius to assess sensitivity; do not interpret
       clusters as demand or popularity.
    4. Render clusters, noise points, parameter legend, count and coverage/crop warning.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 04 (Clusters): Istanbul cafés in projected-distance clusters is a starter, not a '
        'rendered map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
