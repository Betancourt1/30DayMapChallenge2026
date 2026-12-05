"""Raw-input checks and an unimplemented Day 16 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: A Cape Town walk co-designed with another person.

    1. Invite a real person, agree public/consent boundaries and write a collaboration note
       describing each person’s contribution.
    2. Collect genuine dated observation rows and jointly choose what to show; review locations for
       privacy before publishing.
    3. If used, convert the optional OSM walking baseline and project in a local metric CRS (UTM
       zone 34S); manually verify the agreed trace rather than drawing straight lines as a claimed
       walk.
    4. Implement the route/stop layout and have the collaborator review wording, symbol choices and
       credit before export.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 16 (Collaborative map): A Cape Town walk co-designed with another person is a starter, '
        'not a rendered map. Implement the transformations in render() and follow MAP.md; complete '
        'the documented human/special-day requirements as well.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
