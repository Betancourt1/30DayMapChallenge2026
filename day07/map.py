"""Raw-input checks and an unimplemented Day 07 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: World silhouettes against one background.

    1. Before making the attempt, decide what the timer covers: the entire start-to-finish creation
       of the map, including acquisition/preparation, coding or tool work, layout and export.
    2. Start a real timer before the first creation action; acquire or load the raw land input and
       record whether it was cached.
    3. During the timed attempt only, extract/project land, apply the two-color design and add a
       source/title footer.
    4. Stop after the final export; record actual start, finish, elapsed time and any unfinished
       aspects. If over ten minutes, disclose that rather than relabeling it as compliant.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 07 (10 minute map): World silhouettes against one background is a starter, not a '
        'rendered map. Implement the transformations in render() and follow MAP.md; complete the '
        'documented human/special-day requirements as well.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
