"""List this day's sources or explicitly cache supported raw inputs; see MAP.md."""

from pathlib import Path
import runpy


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["prepare_main"](day_dir)


if __name__ == "__main__":
    raise SystemExit(main())
