"""Raw-input checks and an unimplemented Day 28 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: A personal Melbourne walk, annotated honestly.

    1. Define personal categories/privacy boundaries, take a real public walk and create genuine
       dated feeling rows with intensity 1–5.
    2. Review the CSV for sensitive locations or routines and coarsen or omit them before sharing;
       retain the subjective context rather than diagnosing anyone.
    3. If used, convert the optional OSM baseline and project in MGA zone 55 or a verified local
       metric CRS; verify any shown route separately.
    4. Render personal annotations, ordinal intensity key and an explicit “one person, one walk”
       note.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 28 (Senses: Feeling): A personal Melbourne walk, annotated honestly is a starter, not a '
        'rendered map. Implement the transformations in render() and follow MAP.md; complete the '
        'documented human/special-day requirements as well.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
