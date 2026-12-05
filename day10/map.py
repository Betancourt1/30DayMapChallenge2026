"""Raw-input checks and an unimplemented Day 10 map hook; see MAP.md."""

from pathlib import Path
import runpy


def render(raw_dir: Path, output_dir: Path) -> None:
    """Render Day 10: El Silencio de los Tokens.

    Reads processed scored polygons and audit metrics, rendering high-resolution
    PNG and SVG cartography outputs into output_dir.
    """
    import sys
    day_dir = Path(__file__).resolve().parent
    scripts_dir = day_dir / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from render_map import render_map
    scored_geo = day_dir / "data" / "processed" / "americas_languages_scored.geojson"
    audit_file = day_dir / "data" / "processed" / "auditoria_americas.json"

    if not scored_geo.exists():
        raise FileNotFoundError(
            f"Processed scored GeoJSON not found at {scored_geo}. "
            f"Run 'uv run python day10/run.py' to probe and process scores first."
        )

    output_png = output_dir / "el_silencio_de_los_tokens.png"
    output_svg = output_dir / "el_silencio_de_los_tokens.svg"
    render_map(scored_geo, audit_file, output_png, output_svg)


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)


if __name__ == "__main__":
    raise SystemExit(main())
