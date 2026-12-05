"""Raw-input checks and an unimplemented Day 19 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Singapore food places as scent proxies.

    1. Convert venue elements and representative points while preserving
       marketplace/food_court/restaurant/cafe categories.
    2. Deduplicate obvious node/area representations and project to the chosen neighborhood grid.
    3. Assign categorical symbols only; do not infer odor intensity, opening status, cooking type or
       wind direction from these tags.
    4. Render sparse verified labels and an explicit proxy-only legend with retrieval date/coverage
       caveat.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 19 (Senses: Smell): Singapore food places as scent proxies is a starter, not a rendered '
        'map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
