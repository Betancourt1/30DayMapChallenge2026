"""Raw-input checks and an unimplemented Day 21 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Kathmandu’s mapped drinking-water features.

    1. Convert the returned features, preserving OSM type/id, tags and explicit drinking_water
       values if present.
    2. Deduplicate overlapping query matches by type/id and inspect tap versus drinking-water
       classifications without inferring potability.
    3. Project and place symbols/verified names; retain unknown names/status as unknown.
    4. Render tag-based categories, attribution and a note that any future OSM edits require
       independent verification and responsible editing practice.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 21 (OpenStreetMap): Kathmandu’s mapped drinking-water features is a starter, not a '
        'rendered map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
