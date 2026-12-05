"""Execute probing queries against Gemini for languages in the Americas.

Supports resume/incremental caching in JSONL format, concurrent workers,
and configurable layers (traditional vs contemporary).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import sys
import time

import pandas as pd

# Ensure day10/scripts is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemini_client import GeminiClient


def load_target_languages(layer: str, base_dir: Path) -> list[dict]:
    """Load all indigenous and local Americas language polygons from the GeoJSON layer."""
    import geopandas as gpd

    geo_path = base_dir / "data" / "raw" / f"languages_{layer}.geojson"
    if not geo_path.exists():
        raise FileNotFoundError(f"Missing raw GeoJSON: {geo_path}")

    gdf = gpd.read_file(geo_path, engine="pyogrio")

    # Filter Americas bounding box: Lon [-175, -30], Lat [-56, 75]
    gdf_americas = gdf.cx[-175.0:-30.0, -56.0:75.0].copy()

    ref_col = "cldf:languageReference" if "cldf:languageReference" in gdf_americas.columns else "glottocode"
    gdf_americas["glottocode"] = gdf_americas[ref_col].astype(str)

    # Exclude post-colonial Indo-European languages
    colonial_hegemons = {"Spanish", "English", "French", "Portuguese", "Dutch", "German", "Standard German"}
    gdf_americas = gdf_americas[~gdf_americas["title"].isin(colonial_hegemons)].copy()

    # Deduplicate by Glottocode
    gdf_americas = gdf_americas.drop_duplicates(subset=["glottocode"]).copy()

    # Compute representative centroids for spatial context
    centroids = gdf_americas.geometry.representative_point()

    records = []
    for (_, row), pt in zip(gdf_americas.iterrows(), centroids):
        records.append(
            {
                "glottocode": str(row["glottocode"]),
                "name": str(row["title"]),
                "family": str(row["family"]) if pd.notna(row["family"]) and row["family"] else "Unclassified",
                "latitude": round(float(pt.y), 4),
                "longitude": round(float(pt.x), 4),
            }
        )

    # Sort deterministically
    records.sort(key=lambda x: (x["family"], x["name"]))
    return records


def load_cached_probes(output_file: Path) -> dict[str, dict]:
    """Load previously successful probes to avoid duplicate queries."""
    cache = {}
    if not output_file.exists():
        return cache

    with output_file.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
                if item.get("status") == "success" and "glottocode" in item:
                    cache[item["glottocode"]] = item
            except json.JSONDecodeError:
                continue
    return cache


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe Gemini on Americas languages.")
    parser.add_argument(
        "--layer",
        choices=["traditional", "contemporary"],
        default="traditional",
        help="Linguistic layer to probe (default: traditional)",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.8-flash",
        help="Gemini model identifier (default: gemini-3.8-flash)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=3,
        help="Concurrent probe threads (default: 3)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional limit on number of languages to probe",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="day10/data/processed/gemini_probes.jsonl",
        help="Output JSONL path",
    )
    args = parser.parse_args()

    from gemini_client import GeminiClient, load_dotenv_if_needed

    load_dotenv_if_needed()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY environment variable is not set.", file=sys.stderr)
        print("Please export GEMINI_API_KEY='your_api_key' before running.", file=sys.stderr)
        return 1

    base_dir = Path(__file__).resolve().parent.parent
    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = base_dir.parent / output_path if not output_path.parts[0] == "day10" else base_dir.parent / output_path
        # Normalize relative to day10
        if not output_path.exists():
            output_path = base_dir / "data" / "processed" / "gemini_probes.jsonl"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Loading {args.layer} language targets for the Americas...")
    targets = load_target_languages(args.layer, base_dir)
    print(f"Total Americas targets found: {len(targets)}")

    cached = load_cached_probes(output_path)
    print(f"Already cached in {output_path.name}: {len(cached)}")

    pending = [t for t in targets if t["glottocode"] not in cached]
    if args.limit:
        pending = pending[: args.limit]

    print(f"Pending to probe: {len(pending)} languages with model '{args.model}' (workers={args.workers})")
    if not pending:
        print("All target languages are already cached. Nothing to probe!")
        return 0

    client = GeminiClient(api_key=api_key, model=args.model, base_delay=1.5)

    completed = 0
    start_time = time.time()

    def probe_one(item: dict) -> dict:
        return client.probe_language(
            language_name=item["name"],
            glottocode=item["glottocode"],
            family=item["family"],
            latitude=item["latitude"],
            longitude=item["longitude"],
        )

    # Append results incrementally to disk as they finish
    with output_path.open("a", encoding="utf-8") as out_f:
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            future_to_lang = {executor.submit(probe_one, item): item for item in pending}
            for future in as_completed(future_to_lang):
                item = future_to_lang[future]
                try:
                    result = future.result()
                    out_f.write(json.dumps(result, ensure_ascii=False) + "\n")
                    out_f.flush()
                    completed += 1

                    elapsed = time.time() - start_time
                    rate = completed / elapsed if elapsed > 0 else 0
                    lvl = result.get("internal_knowledge_level", "?")
                    water = result.get("water_word") or "—"
                    status = result.get("status")

                    print(
                        f"[{completed}/{len(pending)}] {item['name']:<22} | "
                        f"Lvl: {lvl} | Water: {water:<12} | {status} ({rate:.1f} req/s)"
                    )
                except Exception as exc:
                    print(f"FAILED on {item['name']}: {exc}", file=sys.stderr)

    print(f"\nProbe completed. Results saved to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
