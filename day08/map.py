"""Raw-input checks and an unimplemented Day 08 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Greener Amsterdam: an imagined street scenario.

    1. Convert the observed OSM street/park baseline, assembling park relations as needed; retain
       its retrieval date.
    2. Write a real user-authored scenario CSV of proposed point locations and descriptions, with no
       suggestion that they are approved or existing works.
    3. Validate coordinates, project both layers and style observed and imagined geometry
       separately; do not use proposals to overwrite baseline attributes.
    4. Render the neighborhood scenario with a two-part legend and conspicuous fictional-scenario
       subtitle.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 08 (Utopia): Greener Amsterdam: an imagined street scenario is a starter, not a rendered '
        'map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
