"""Raw-input checks and an unimplemented Day 17 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Earthquakes after dark: luminous symbols, not night lights.

    1. Read the moving USGS snapshot, validate/deduplicate point events and derive actual UTC event-
       time range.
    2. Keep magnitude types and unknown values; choose the stated core-area scale and a separate
       missing-value symbol.
    3. Extract/project land and events with seam handling; implement glow as a styling layer without
       altering event counts or positions.
    4. Render a dark poster with readable legend/labels and explicit snapshot dates, not an inferred
       nighttime classification.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 17 (Light & dark): Earthquakes after dark: luminous symbols, not night lights is a '
        'starter, not a rendered map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
