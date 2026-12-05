"""Raw-input checks and an unimplemented Day 06 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Present-day Kyoto streets in a vintage style.

    1. Convert OSM highway ways into connected line geometry and retain highway/name/access tags.
    2. Clip and project locally; group major streets, residential/service streets and paths without
       claiming every way is publicly accessible.
    3. Design a sepia line hierarchy, paper-like flat background and restrained labels; avoid
       downloading an unlicensed antique texture.
    4. Render a scale bar, category legend and explicit contemporary-data note.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 06 (Vintage): Present-day Kyoto streets in a vintage style is a starter, not a rendered '
        'map. Implement the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
