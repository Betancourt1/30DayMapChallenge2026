"""Raw-input checks and an unimplemented Day 15 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Wellington’s water becomes the figure.

    1. Convert the local coast ways and water multipolygons; inspect open coastline endpoints and
       multipart relations.
    2. Construct and validate land/water masks within the crop, explicitly documenting how
       shorelines close at frame edges; do not fill an open line as a polygon blindly.
    3. Use any Natural Earth coast only for a wider-context inset and disclose that it is too
       generalized for local harbour detail.
    4. Render water as figure, land as negative space and a minimal water-focused label/legend
       system.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 15 (Inside out): Wellington’s water becomes the figure is a starter, not a rendered map. '
        'Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
