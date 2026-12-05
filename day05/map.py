"""Raw-input checks and an unimplemented Day 05 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Implement the workflow for: Seeing from Mount Fuji.

    1. Manually acquire sufficient GLO-30 tiles, verify their georeferencing, licence and vertical
       datum, and create fuji_dsm.tif without filling no-data as zero.
    2. Reproject/resample to a local metre grid (UTM zone 54N); record interpolation, cell size and
       any mosaic seams.
    3. Implement a viewshed from the verified summit cell: observer 1.7 m above the DSM, target
       height 0 m above DSM, radius 20 km; initially neglect curvature/refraction and state that
       assumption.
    4. Compute hillshade/contours independently of visibility and mask no-data; render the overlay,
       observer and model legend.

    Read source files from raw_dir; place real deliverables in output_dir only
    after implementing the work. This starter processes no geometry or rasters
    and performs no rendering.
    """
    raise NotImplementedError(
        'Day 05 (Senses: Sight): Seeing from Mount Fuji is a starter, not a rendered map. Implement '
        'the transformations in render() and follow MAP.md.'
    )


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
