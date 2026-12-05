"""Raw-input checks and an unimplemented Day 27 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Madagascar coastline in a genuinely new tool.

    1. Write a learning note naming the chosen tool, why it is genuinely new to you and what you
       intend to learn; Folium is only a suggestion if unfamiliar.
    2. Acquire/extract the coastline and select Madagascar plus consciously included nearby islands;
       convert/project or transform to the new tool’s supported coordinates.
    3. Manually arrange the chosen tool/environment when needed, without implying it is part of the
       current standard-library starter dependencies.
    4. Implement and export the coastline map in that tool, noting what you learned; inspect any
       external CDN/tile requirements and do not add an unapproved tile service.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 27 (New tool): Madagascar coastline in a genuinely new tool is a starter, not a rendered '
        'map. Implement the transformations in render() and follow MAP.md; complete the documented '
        'human/special-day requirements as well.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
