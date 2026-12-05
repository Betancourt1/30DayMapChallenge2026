"""Raw-input checks and an unimplemented Day 30 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: A Lisbon walk, drawn by hand.

    1. Choose a real walk/landmarks. If using the optional OSM reference, convert walking
       ways/viewpoints, assemble any relations, clip the Alfama bbox and project to UTM zone 29N for
       a reference-only sketch; preserve steps/access tags and do not digitally create the final
       drawing.
    2. Close the laptop and draw the final map with pen/pencil on actual paper; add personal
       landmarks, a route, legend and any reference credit by hand.
    3. Photograph or scan the actual artifact with legible detail and preserve the original; record
       paper size, materials, date and any reference source.
    4. Keep documentary framing/cropping honest; do not replace the drawing with a digital renderer
       or pass a generated paper texture off as an analogue artifact.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 30 (Pen & paper): A Lisbon walk, drawn by hand is a starter, not a rendered map. '
        'Implement the transformations in render() and follow MAP.md; the final map must be drawn on '
        'paper and photographed/scanned, not digitally substituted.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
