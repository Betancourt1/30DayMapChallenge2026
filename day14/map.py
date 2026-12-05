"""Raw-input checks and an unimplemented Day 14 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: One San Francisco block, observed in detail.

    1. Acquire and convert the tiny OSM baseline; assemble building relations and retain
       missing/unmapped spaces as unknown.
    2. Visit the block and create the required dated observation CSV from public, permitted
       viewpoints; record coverage gaps and location uncertainty.
    3. Project to metres, reconcile observed details with baseline geometry without pretending
       either is a survey, and design numbered callouts.
    4. Implement a printable layout, measure actual scale at its stated paper size, and include an
       observed/unobserved coverage key.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 14 (Borgesian map): One San Francisco block, observed in detail is a starter, not a '
        'rendered map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
