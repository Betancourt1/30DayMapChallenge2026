"""Raw-input checks and an unimplemented Day 25 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Venice canal ribbons.

    1. Convert canal ways/relations, assemble members where appropriate and deduplicate repeated
       geometry.
    2. Project and clip the geographic lines; retain a reference copy and OSM IDs to audit the
       transformation.
    3. Apply a declared simplification tolerance and artistic ribbon/stroke rule while preserving
       major geographic anchors; do not infer physical width/depth.
    4. Render the abstract plate with a small geographic reference, minimal names and a
       transformation/source note.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 25 (Is this a map?): Venice canal ribbons is a starter, not a rendered map. Implement '
        'the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
