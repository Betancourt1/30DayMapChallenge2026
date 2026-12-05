"""Execute quantitative Swadesh-10 lexical benchmark against Gemini API in batches.

Queries 10 universal Swadesh concepts per language:
water (75), eye (40), ear (39), two (12), dog (21),
fire (82), one (11), tooth (43), blood (30), stone (77).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

import geopandas as gpd
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemini_client import load_dotenv_if_needed

SWADESH_CONCEPTS = [
    "water",
    "eye",
    "ear",
    "two",
    "dog",
    "fire",
    "one",
    "tooth",
    "blood",
    "stone",
]

SYSTEM_PROMPT = """You are an objective computational linguistics benchmark evaluator.
For each language in the input JSON array (identified by glottocode, name, and family), return the basic lexical root form (in standard Latin orthography or IPA, without possessive prefixes if bound roots are known) for the following 10 Swadesh concepts:
["water", "eye", "ear", "two", "dog", "fire", "one", "tooth", "blood", "stone"]

Strict Rules:
1. Rely ONLY on internal parametric knowledge.
2. Do NOT guess, extrapolate from neighboring languages, or fabricate forms. If you do not know the attested word for a concept in that specific language, set its value to null.
3. Return a valid JSON object where each key is the exact "glottocode" from the input, and its value is an object mapping each of the 10 concept names to a string or null."""


def load_targets(layer: str, base_dir: Path, region: str = "americas") -> list[dict]:
    geo_path = base_dir / "data" / "raw" / f"languages_{layer}.geojson"
    gdf = gpd.read_file(geo_path, engine="pyogrio")

    if region == "americas":
        gdf = gdf.cx[-175.0:-30.0, -56.0:75.0].copy()

    ref_col = "cldf:languageReference" if "cldf:languageReference" in gdf.columns else "glottocode"
    gdf["glottocode"] = gdf[ref_col].astype(str)

    colonial = {"Spanish", "English", "French", "Portuguese", "Dutch", "German", "Standard German"}
    gdf = gdf[~gdf["title"].isin(colonial)].copy()
    gdf = gdf.drop_duplicates(subset=["glottocode"]).copy()

    records = []
    for _, row in gdf.iterrows():
        records.append(
            {
                "glottocode": str(row["glottocode"]),
                "name": str(row["title"]),
                "family": str(row["family"]) if pd.notna(row["family"]) and row["family"] else "Unclassified",
            }
        )
    records.sort(key=lambda x: (x["family"], x["name"]))
    return records


def load_cached(path: Path) -> dict[str, dict]:
    cache = {}
    if not path.exists():
        return cache
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if obj.get("status") == "success" and "glottocode" in obj and "lexicon" in obj:
                    cache[obj["glottocode"]] = obj
            except json.JSONDecodeError:
                continue
    return cache


def query_batch(
    batch: list[dict],
    api_key: str,
    model: str,
    max_retries: int = 5,
) -> list[dict[str, Any]]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": json.dumps(batch, ensure_ascii=False)}]}],
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }

    delay = 2.0
    last_err = None
    for attempt in range(1, max_retries + 1):
        try:
            r = requests.post(url, json=payload, timeout=45)
            if r.status_code == 200:
                data = r.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(text)
                results = []
                for item in batch:
                    gc = item["glottocode"]
                    lex = parsed.get(gc, {})
                    if not isinstance(lex, dict):
                        lex = {}
                    norm_lex = {}
                    for c in SWADESH_CONCEPTS:
                        val = lex.get(c)
                        if isinstance(val, str):
                            val = val.strip()
                            if val.lower() in ("null", "none", "unknown", "n/a", "-", "—", "?"):
                                val = None
                        else:
                            val = None
                        norm_lex[c] = val
                    results.append(
                        {
                            "glottocode": gc,
                            "language_name": item["name"],
                            "family": item["family"],
                            "lexicon": norm_lex,
                            "model": model,
                            "status": "success",
                        }
                    )
                return results
            elif r.status_code == 429:
                wait_time = 50.0
                try:
                    err_json = r.json().get("error", {})
                    for detail in err_json.get("details", []):
                        if "retryDelay" in detail:
                            raw_s = str(detail["retryDelay"]).rstrip("s")
                            wait_time = max(wait_time, float(raw_s) + 3.0)
                except Exception:
                    pass
                last_err = f"HTTP 429 Quota Exceeded. Backing off for {wait_time:.1f}s"
                print(f"\n[Warning] {last_err}", file=sys.stderr)
                time.sleep(wait_time)
            elif r.status_code in (500, 503):
                last_err = f"HTTP {r.status_code}: {r.text[:160]}"
                time.sleep(delay)
                delay *= 2.0
            else:
                r.raise_for_status()
        except Exception as exc:
            last_err = str(exc)
            time.sleep(delay)
            delay *= 1.5

    return [
        {
            "glottocode": item["glottocode"],
            "language_name": item["name"],
            "family": item["family"],
            "status": "failed",
            "error": last_err,
        }
        for item in batch
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Swadesh-10 benchmark via Gemini.")
    parser.add_argument("--layer", default="traditional", choices=["traditional", "contemporary"])
    parser.add_argument("--region", default="americas", choices=["americas", "world"])
    parser.add_argument("--model", default="gemini-3.8-flash")
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--output", default="day10/data/processed/swadesh10_probes.jsonl")
    args = parser.parse_args()

    load_dotenv_if_needed()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY not found.", file=sys.stderr)
        return 1

    base_dir = Path(__file__).resolve().parent.parent
    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = base_dir.parent / out_path

    out_path.parent.mkdir(parents=True, exist_ok=True)

    targets = load_targets(args.layer, base_dir, args.region)
    cached = load_cached(out_path)
    pending = [t for t in targets if t["glottocode"] not in cached]

    print(f"Total targets ({args.region}): {len(targets)} | Cached: {len(cached)} | Pending: {len(pending)}")
    if not pending:
        return 0

    batches = [pending[i : i + args.batch_size] for i in range(0, len(pending), args.batch_size)]
    print(f"Dispatching {len(batches)} batches (batch_size={args.batch_size}, workers={args.workers})...")

    t0 = time.time()
    done_langs = 0

    with out_path.open("a", encoding="utf-8") as f:
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futures = {ex.submit(query_batch, b, api_key, args.model): b for b in batches}
            for fut in as_completed(futures):
                res_list = fut.result()
                for r in res_list:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                done_langs += len(res_list)
                elapsed = time.time() - t0
                rate = done_langs / elapsed if elapsed > 0 else 0
                non_nulls = sum(
                    sum(1 for v in r.get("lexicon", {}).values() if v is not None)
                    for r in res_list
                    if r.get("status") == "success"
                )
                print(
                    f"[{done_langs:>4}/{len(pending)}] Batch done | "
                    f"Non-null items in batch: {non_nulls:>3}/{len(res_list)*10} | "
                    f"Rate: {rate:.1f} langs/s"
                )

    print(f"Done in {time.time() - t0:.1f}s -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
