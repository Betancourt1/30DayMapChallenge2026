"""Quantitative evaluation of LLM Swadesh-10 lexical predictions against ASJP v20 Ground Truth.

Computes Normalized Levenshtein Phonetic Similarity (1 - LDN) on phonetic skeletons,
Lexical Retrieval Index (LRI), Conditional Phonetic Precision (CPP), Response Coverage (CR),
random permutation null baseline, non-parametric tests, and spatial/family correlations.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import unicodedata

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats


CONCEPT_MAP = {
    "water": 75,
    "eye": 40,
    "ear": 39,
    "two": 12,
    "dog": 21,
    "fire": 82,
    "one": 11,
    "tooth": 43,
    "blood": 30,
    "stone": 77,
}


def to_phonetic_skeleton(word: str | None) -> str:
    """Project IPA, standard orthography, or ASJPcode into a unified phonetic skeleton."""
    if not word:
        return ""
    w = str(word).lower().strip()
    w = re.sub(r"\(.*?\)", "", w).strip()
    w = re.split(r"[/,;]", w)[0].strip()

    replacements = {
        "7": "", "ʔ": "", "'": "", "’": "", "ʼ": "", ":": "", "ː": "",
        "ʰ": "", "ʷ": "", "~": "", "*": "", '"': "", "-": "",
        "aa": "a", "ee": "e", "ii": "i", "oo": "o", "uu": "u",
        "ɨ": "i", "ə": "e", "3": "e", "ɛ": "e", "ɔ": "o", "ɑ": "a", "ɐ": "a", "ʊ": "u", "ɪ": "i",
        "c": "k", "q": "k", "x": "k", "χ": "k", "ɣ": "k", "g": "k",
        "č": "c", "tʃ": "c", "ch": "c", "š": "s", "ʃ": "s", "sh": "s",
        "ts": "c", "tz": "c", "tl": "t", "ł": "l", "ɬ": "l",
        "ñ": "n", "ɲ": "n", "ŋ": "n", "5": "n", "4": "n",
        "v": "b", "p": "b", "f": "b", "d": "t", "z": "s", "8": "t", "θ": "t", "ð": "t",
        "y": "i", "j": "i", "w": "u",
    }
    for k, v in replacements.items():
        w = w.replace(k, v)
    w = "".join(ch for ch in unicodedata.normalize("NFD", w) if unicodedata.category(ch) != "Mn")
    w = re.sub(r"[^a-z]", "", w)
    return re.sub(r"(.)\1+", r"\1", w)


def levenshtein(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein(s2, s1)
    if not s2:
        return len(s1)
    prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr = [i + 1]
        for j, c2 in enumerate(s2):
            curr.append(min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (c1 != c2)))
        prev = curr
    return prev[-1]


def evaluate_prediction(pred: str | None, gt_forms: list[str]) -> tuple[float | None, str, str, str]:
    """Return (1 - LDN similarity, best_gt_raw, pred_skeleton, best_gt_skeleton)."""
    if pred is None:
        return None, (gt_forms[0] if gt_forms else ""), "", ""
    ps = to_phonetic_skeleton(pred)
    if not ps or not gt_forms:
        return None, (gt_forms[0] if gt_forms else ""), ps, ""

    best_sim = -1.0
    best_gt_raw = gt_forms[0]
    best_gt_skel = ""

    for g in gt_forms:
        for part in str(g).split(","):
            gs = to_phonetic_skeleton(part)
            if not gs:
                continue
            d = levenshtein(ps, gs)
            sim = 1.0 - (d / max(len(ps), len(gs)))
            if sim > best_sim:
                best_sim = sim
                best_gt_raw = part.strip()
                best_gt_skel = gs

    if best_sim < 0.0:
        return None, best_gt_raw, ps, ""
    return round(best_sim, 4), best_gt_raw, ps, best_gt_skel


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute Swadesh-10 ASJP benchmark metrics.")
    parser.add_argument("--layer", default="traditional", choices=["traditional", "contemporary"])
    parser.add_argument("--region", default="americas", choices=["americas", "world"])
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent.parent
    probes_path = base_dir / "data" / "processed" / "swadesh10_probes.jsonl"
    geo_path = base_dir / "data" / "raw" / f"languages_{args.layer}.geojson"
    asjp_langs_path = base_dir / "data" / "raw" / "asjp_languages.csv"
    asjp_forms_path = base_dir / "data" / "raw" / "asjp_forms.csv"

    # 1. Load ASJP Ground Truth
    asjp_langs = pd.read_csv(asjp_langs_path)
    asjp_forms = pd.read_csv(asjp_forms_path)
    sub_asjp = asjp_forms[asjp_forms["Parameter_ID"].isin(CONCEPT_MAP.values())].merge(
        asjp_langs[["ID", "Glottocode"]], left_on="Language_ID", right_on="ID"
    )

    gt_dict: dict[str, dict[int, list[str]]] = {}
    for (gc, pid), grp in sub_asjp.groupby(["Glottocode", "Parameter_ID"]):
        gt_dict.setdefault(str(gc), {})[int(pid)] = grp["Form"].dropna().astype(str).tolist()

    # 2. Compute empirical random permutation baseline (N = 5,000 unrelated pairs)
    rng = np.random.default_rng(42)
    sample_forms = [
        to_phonetic_skeleton(f)
        for f in sub_asjp["Form"].dropna().sample(min(3000, len(sub_asjp)), random_state=42)
    ]
    sample_forms = [f for f in sample_forms if f]
    null_sims = []
    for _ in range(5000):
        a, b = rng.choice(sample_forms, 2, replace=False)
        null_sims.append(1.0 - levenshtein(a, b) / max(len(a), len(b)))
    null_mean = float(np.mean(null_sims))
    null_p95 = float(np.percentile(null_sims, 95))

    # 3. Load LLM probes
    probes_map = {}
    with probes_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if obj.get("status") == "success":
                probes_map[obj["glottocode"]] = obj

    # 4. Load spatial polygons
    gdf = gpd.read_file(geo_path, engine="pyogrio")
    if args.region == "americas":
        gdf = gdf.cx[-175.0:-30.0, -56.0:75.0].copy()

    ref_col = "cldf:languageReference" if "cldf:languageReference" in gdf.columns else "glottocode"
    gdf["glottocode"] = gdf[ref_col].astype(str)
    colonial = {"Spanish", "English", "French", "Portuguese", "Dutch", "German", "Standard German"}
    gdf = gdf[~gdf["title"].isin(colonial)].copy()
    gdf = gdf.drop_duplicates(subset=["glottocode"]).copy()

    # Compute area in Equal Earth km^2 and centroid coordinates
    gdf_eq = gdf.to_crs("+proj=eqearth +lon_0=-85 +datum=WGS84")
    gdf["area_km2"] = (gdf_eq.geometry.area / 1e6).round(1)
    rep_pts = gdf.geometry.representative_point()
    gdf["lat"] = rep_pts.y.round(4)
    gdf["lon"] = rep_pts.x.round(4)

    # 5. Evaluate every polygon and every concept
    poly_records = []
    item_records = []

    for _, row in gdf.iterrows():
        gc = row["glottocode"]
        probe = probes_map.get(gc, {})
        lex = probe.get("lexicon", {})
        gt_lang = gt_dict.get(gc, {})
        has_gt = len(gt_lang) > 0
        n_attested = len(gt_lang)

        n_responded = sum(1 for c in CONCEPT_MAP if lex.get(c) is not None)
        coverage = round(n_responded / 10.0, 4)

        sims_all = []
        sims_cond = []
        concept_scores = {}

        for c, pid in CONCEPT_MAP.items():
            pred = lex.get(c)
            if pid in gt_lang:
                sim, best_gt, ps, gs = evaluate_prediction(pred, gt_lang[pid])
                if sim is not None:
                    sims_all.append(sim)
                    sims_cond.append(sim)
                    concept_scores[f"sim_{c}"] = sim
                else:
                    sims_all.append(0.0)
                    concept_scores[f"sim_{c}"] = 0.0
                item_records.append(
                    {
                        "glottocode": gc,
                        "language_name": row["title"],
                        "family": row["family"] if pd.notna(row["family"]) else "Isolate/Unclassified",
                        "concept": c,
                        "parameter_id": pid,
                        "attested_in_asjp": True,
                        "llm_prediction": pred,
                        "asjp_ground_truth": best_gt,
                        "pred_skeleton": ps,
                        "gt_skeleton": gs,
                        "similarity": sim if sim is not None else 0.0,
                        "responded": pred is not None,
                    }
                )
            else:
                concept_scores[f"sim_{c}"] = np.nan
                item_records.append(
                    {
                        "glottocode": gc,
                        "language_name": row["title"],
                        "family": row["family"] if pd.notna(row["family"]) else "Isolate/Unclassified",
                        "concept": c,
                        "parameter_id": pid,
                        "attested_in_asjp": False,
                        "llm_prediction": pred,
                        "asjp_ground_truth": None,
                        "pred_skeleton": to_phonetic_skeleton(pred),
                        "gt_skeleton": None,
                        "similarity": np.nan,
                        "responded": pred is not None,
                    }
                )

        lri = round(float(np.mean(sims_all)), 4) if sims_all else np.nan
        cpp = round(float(np.mean(sims_cond)), 4) if sims_cond else np.nan
        n_hits_50 = int(sum(1 for s in sims_cond if s >= 0.50))
        n_hits_75 = int(sum(1 for s in sims_cond if s >= 0.75))
        n_hallucinations = int(sum(1 for s in sims_cond if s <= null_p95))

        poly_records.append(
            {
                "glottocode": gc,
                "has_asjp_gt": has_gt,
                "n_attested": n_attested,
                "coverage": coverage,
                "lri": lri,
                "cpp": cpp,
                "n_hits_50": n_hits_50,
                "n_hits_75": n_hits_75,
                "n_hallucinations": n_hallucinations,
                "water_pred": lex.get("water"),
                "water_gt": (gt_lang[75][0] if 75 in gt_lang and gt_lang[75] else None),
                **concept_scores,
            }
        )

    poly_df = pd.DataFrame(poly_records)
    merged = gdf.merge(poly_df, on="glottocode", how="left")
    merged["family_clean"] = merged["family"].fillna("Isolate / Unclassified").replace("", "Isolate / Unclassified")

    # Add family size (number of polygons in family)
    fam_counts = merged["family_clean"].value_counts().to_dict()
    merged["family_size"] = merged["family_clean"].map(fam_counts)

    # 6. Compute Statistical Audit
    att_df = merged[merged["has_asjp_gt"]].copy()
    unatt_df = merged[~merged["has_asjp_gt"]].copy()
    items_df = pd.DataFrame(item_records)
    att_items = items_df[items_df["attested_in_asjp"]].copy()

    # Non-parametric test comparing coverage on attested vs unattested
    u_stat, u_pval = stats.mannwhitneyu(att_df["coverage"], unatt_df["coverage"], alternative="two-sided")

    # Spearman correlations on attested languages
    rho_area, p_area = stats.spearmanr(att_df["area_km2"], att_df["lri"], nan_policy="omit")
    rho_lat, p_lat = stats.spearmanr(att_df["lat"].abs(), att_df["lri"], nan_policy="omit")
    rho_fam, p_fam = stats.spearmanr(att_df["family_size"], att_df["lri"], nan_policy="omit")

    # Concept breakdown
    concept_stats = []
    for c in CONCEPT_MAP:
        c_sub = att_items[att_items["concept"] == c]
        n_tot = len(c_sub)
        n_resp = int(c_sub["responded"].sum())
        mean_lri = float(c_sub["similarity"].mean())
        cond_sub = c_sub[c_sub["responded"]]
        mean_cpp = float(cond_sub["similarity"].mean()) if len(cond_sub) else 0.0
        exact_rate = float((c_sub["similarity"] >= 0.70).mean())
        partial_rate = float(((c_sub["similarity"] >= 0.35) & (c_sub["similarity"] < 0.70)).mean())
        halluc_rate = float((c_sub["responded"] & (c_sub["similarity"] < 0.35)).mean())
        abstain_rate = float((~c_sub["responded"]).mean())
        concept_stats.append(
            {
                "concept": c,
                "n_attested": n_tot,
                "response_rate": round(n_resp / n_tot, 4),
                "mean_lri": round(mean_lri, 4),
                "mean_cpp": round(mean_cpp, 4),
                "high_accuracy_rate_ge_070": round(exact_rate, 4),
                "partial_match_rate_035_070": round(partial_rate, 4),
                "error_hallucination_rate_lt_035": round(halluc_rate, 4),
                "abstention_rate": round(abstain_rate, 4),
            }
        )

    # Family breakdown (for families with >= 6 attested languages)
    family_stats = []
    for fam, grp in att_df.groupby("family_clean"):
        if len(grp) >= 6:
            family_stats.append(
                {
                    "family": fam,
                    "n_languages": int(len(grp)),
                    "mean_lri": round(float(grp["lri"].mean()), 4),
                    "se_lri": round(float(grp["lri"].sem()), 4),
                    "median_lri": round(float(grp["lri"].median()), 4),
                    "mean_cpp": round(float(grp["cpp"].mean()), 4),
                    "mean_coverage": round(float(grp["coverage"].mean()), 4),
                }
            )
    family_stats.sort(key=lambda x: x["mean_lri"], reverse=True)

    audit = {
        "benchmark": "Swadesh-10 / ASJP v20 Phonetic Lexical Retrieval",
        "model": "gemini-3.8-flash",
        "temperature": 0.0,
        "region": args.region,
        "layer": args.layer,
        "total_polygons": int(len(merged)),
        "attested_polygons_n": int(len(att_df)),
        "unattested_polygons_n": int(len(unatt_df)),
        "total_item_evaluations": int(len(items_df)),
        "attested_item_evaluations": int(len(att_items)),
        "null_permutation_baseline": {
            "n_permutations": 5000,
            "mean_similarity_1_minus_ldn": round(null_mean, 4),
            "p95_threshold": round(null_p95, 4),
        },
        "attested_summary": {
            "lri_mean": round(float(att_df["lri"].mean()), 4),
            "lri_sd": round(float(att_df["lri"].std()), 4),
            "lri_median": round(float(att_df["lri"].median()), 4),
            "lri_iqr": [
                round(float(att_df["lri"].quantile(0.25)), 4),
                round(float(att_df["lri"].quantile(0.75)), 4),
            ],
            "cpp_mean": round(float(att_df["cpp"].mean()), 4),
            "cpp_sd": round(float(att_df["cpp"].std()), 4),
            "coverage_mean": round(float(att_df["coverage"].mean()), 4),
            "coverage_sd": round(float(att_df["coverage"].std()), 4),
        },
        "unattested_negative_control": {
            "coverage_mean": round(float(unatt_df["coverage"].mean()), 4),
            "complete_abstention_rate": round(float((unatt_df["coverage"] == 0).mean()), 4),
            "mannwhitney_u_vs_attested": float(u_stat),
            "mannwhitney_p_value": float(u_pval),
        },
        "spatial_and_structural_correlations": {
            "spearman_area_km2_vs_lri": {"rho": round(float(rho_area), 4), "p_value": float(p_area)},
            "spearman_abs_latitude_vs_lri": {"rho": round(float(rho_lat), 4), "p_value": float(p_lat)},
            "spearman_family_size_vs_lri": {"rho": round(float(rho_fam), 4), "p_value": float(p_fam)},
        },
        "concept_breakdown": sorted(concept_stats, key=lambda x: x["mean_lri"], reverse=True),
        "family_breakdown": family_stats,
    }

    # Export files
    out_geo = base_dir / "data" / "processed" / "americas_languages_scored.geojson"
    out_audit = base_dir / "data" / "processed" / "auditoria_americas.json"
    out_items = base_dir / "data" / "processed" / "swadesh10_item_evaluation.csv"

    merged.to_file(out_geo, driver="GeoJSON")
    out_audit.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    items_df.to_csv(out_items, index=False)

    print(f"Processed {len(merged)} polygons ({len(att_df)} ASJP-attested, {len(unatt_df)} unattested).")
    print(f"LRI Mean ± SD: {audit['attested_summary']['lri_mean']:.3f} ± {audit['attested_summary']['lri_sd']:.3f}")
    print(f"CPP Mean ± SD: {audit['attested_summary']['cpp_mean']:.3f} ± {audit['attested_summary']['cpp_sd']:.3f}")
    print(f"Spearman |Lat| vs LRI: rho = {rho_lat:.3f} (p = {p_lat:.2e})")
    print(f"Spearman Area vs LRI:  rho = {rho_area:.3f} (p = {p_area:.2e})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
