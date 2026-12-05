"""Master pipeline runner for Day 10: El Silencio de los Tokens.

Orchestrates:
1. Probing target languages via Google Gemini API (with incremental JSONL cache).
2. Joining probe results with geographic polygons and computing audit statistics.
3. Rendering high-resolution cartographic sheet (PNG and SVG).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys


def run_command(cmd: list[str]) -> None:
    print(f"\n>>> Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        print(f"Command failed with exit code {result.returncode}", file=sys.stderr)
        sys.exit(result.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description="Day 10 - El Silencio de los Tokens pipeline.")
    parser.add_argument(
        "--layer",
        choices=["traditional", "contemporary"],
        default="traditional",
        help="Polygon layer to use (default: traditional)",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.8-flash",
        help="Gemini model identifier (default: gemini-3.8-flash)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Concurrent probe threads (default: 4)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of languages to probe (useful for testing)",
    )
    parser.add_argument(
        "--skip-probe",
        action="store_true",
        help="Skip probing step and use existing gemini_probes.jsonl cache",
    )
    args = parser.parse_args()

    day_dir = Path(__file__).resolve().parent

    # Auto-load .env
    env_file = day_dir.parent / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("\"'")
                if k not in os.environ:
                    os.environ[k] = v

    # 1. Probe step
    if not args.skip_probe:
        if not os.getenv("GEMINI_API_KEY"):
            print("ERROR: GEMINI_API_KEY is not set in environment.", file=sys.stderr)
            print("Export your API key before running: export GEMINI_API_KEY='...'", file=sys.stderr)
            return 1

        probe_cmd = [
            sys.executable,
            str(day_dir / "scripts" / "probe_swadesh10.py"),
            "--layer", args.layer,
            "--model", args.model,
            "--workers", str(args.workers),
        ]
        run_command(probe_cmd)
    else:
        print("Skipping probe step (--skip-probe enabled). Using existing cache.")

    # 2. Process and audit scores
    process_cmd = [
        sys.executable,
        str(day_dir / "scripts" / "process_scores.py"),
        "--layer", args.layer,
    ]
    run_command(process_cmd)

    # 3. Render cartography sheet
    render_cmd = [
        sys.executable,
        str(day_dir / "scripts" / "render_map.py"),
    ]
    run_command(render_cmd)

    print("\n Pipeline completed successfully!")
    print(f"Map PNG: {day_dir / 'output' / 'el_silencio_de_los_tokens.png'}")
    print(f"Map SVG: {day_dir / 'output' / 'el_silencio_de_los_tokens.svg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
