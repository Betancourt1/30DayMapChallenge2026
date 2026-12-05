"""Day 26 — Water: Build auditable dataset of water conflicts & aquifer deficit in Mexico.

Combines:
1. OCSA (Observatorio de Conflictos Socioambientales, Universidad Iberoamericana)
   geolocated projects classified under 'Extractivismo hídrico' (extractivism_type=5),
   enriched with each project's documented impacts and community demands
   (/api/project/{id}/) to classify every case by its *type of water conflict*
   (not merely infrastructure type).
2. CONAGUA (Gerencia de Aguas Subterráneas, DOF Nov 2023) official 653 aquifers
   with Disponibilidad Media Anual (DMA_POSITI / DMA_NEGATI).

Outputs under day26/data/processed/:
- water_conflicts.geojson : 138 geolocated features with conflict typology + aquifer attributes
- summary.json            : exact counts, deficit shares, top states, and raw SHA-256 hashes
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import geopandas as gpd
from shapely.geometry import mapping, shape

DAY_DIR = Path(__file__).resolve().parent
RAW_DIR = DAY_DIR / "data" / "raw"
PROCESSED_DIR = DAY_DIR / "data" / "processed"

CONFLICT_TYPES: dict[str, str] = {
    "sobreexplotacion": "Sobreexplotación y acaparamiento",
    "desplazamiento_rio": "Desplazamiento y alteración de ríos",
    "trasvase_despojo": "Despojo por trasvase",
    "contaminacion": "Contaminación y aguas residuales",
}

# Water-specific contamination patterns (explicitly excluding air/noise-only mentions)
RE_WATER_CONTAM = re.compile(
    r"contamin[a-z\u00e1\u00e9\u00ed\u00f3\u00fa]*(?:\s+\w+){0,4}\s+(?:agua|r[ií]o|acu[ií]fero|pozo|manantial|humedal|presa|lago|canal|mar|cuerpo|mantos)"
    r"|aguas\s+(?:negras|residuales)|derrame|sulfato\s+de\s+cobre|[aá]cido\s+sulf[uú]rico|ars[eé]nico"
    r"|metal(?:es)?\s+pesad|envenen|salmuera|lixiviad|descarga(?:s)?\s+(?:de\s+agua|industrial|residual)"
    r"|tratamiento\s+de\s+aguas\s+(?:negras|residuales)|laguna(?:s)?\s+de\s+oxidaci[oó]n|drenaje|alcantarillado",
    re.I,
)
RE_CONTAM_SIMPLE = re.compile(r"contamin|aguas\s+negras|residuales|t[oó]xic|ars[eé]nic|derrame|envenen", re.I)
RE_DISPL_RIVER = re.compile(
    r"desplaz|inunda|desaloj|reubic|despojo\s+de\s+tierra|tierras?\s+comunal|ejido|patrimonio\s+biocultural"
    r"|desviaci[oó]n\s+del\s+r[ií]o|entubamiento|m[aá]rgenes?\s+del\s+r[ií]o|caudal|pesca|r[ií]o\s+vivo",
    re.I,
)
RE_TRASVASE = re.compile(
    r"trasvase|acueducto|acuaf[eé]rico|llevar(?:se)?\s+el\s+agua|otra\s+cuenca|enviar\s+agua",
    re.I,
)
RE_OVEREXPLOIT = re.compile(
    r"sobreexplot|sobrextracc|agotamiento|desabast|escasez|falta\s+de\s+agua|sequ[ií]a|acapar"
    r"|acu[ií]fero|manto(?:s)?\s+fre[aá]tic|pozo|manantial|extracc|tandeo|tarifa|privatiz|suministro|abasto",
    re.I,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classify_conflict(proj_detail: dict, mtype_id: int, proj_name: str) -> tuple[str, str]:
    """Classify a project by its primary water conflict type using OCSA impacts + demands.

    Returns (conflict_key, basis) where basis is 'ocsa_impacts_demands' or 'ocsa_project_type_fallback'.
    """
    water_imp_texts: list[str] = []
    other_imp_texts: list[str] = []
    imp_ids: set[int] = set()
    int_texts: list[str] = []

    for mention in proj_detail.get("mentions") or []:
        for imp in mention.get("impacts") or []:
            it = imp.get("impact_type")
            desc = (imp.get("description") or "").strip()
            if it is not None:
                imp_ids.add(int(it))
            if desc:
                if it == 1:  # Agua
                    water_imp_texts.append(desc)
                else:
                    other_imp_texts.append(desc)
        for part in mention.get("participants") or []:
            for intr in part.get("interests") or []:
                txt = (intr.get("text") or "").strip()
                if txt:
                    int_texts.append(txt)

    water_blob = " | ".join(water_imp_texts)
    all_blob = " | ".join(water_imp_texts + other_imp_texts + int_texts)

    c_cont_water = len(RE_CONTAM_SIMPLE.findall(water_blob))
    c_cont_all = len(RE_WATER_CONTAM.findall(all_blob))
    c_trasv = len(RE_TRASVASE.findall(all_blob + " | " + proj_name))
    c_displ = len(RE_DISPL_RIVER.findall(all_blob))
    c_over = len(RE_OVEREXPLOIT.findall(all_blob))
    has_displ_impact = 33 in imp_ids  # Desplazamiento o migración

    # 1. Wastewater, drainage & brine/chemical contamination conflicts
    if mtype_id in (254, 127, 18):
        basis = "ocsa_impacts_demands" if (c_cont_water >= 1 or c_cont_all >= 1) else "ocsa_project_type_fallback"
        return "contaminacion", basis
    if mtype_id not in (1, 245) and (
        c_cont_water >= 2 or (c_cont_water >= 1 and c_cont_water >= c_over and not has_displ_impact) or c_cont_all >= 3
    ):
        return "contaminacion", "ocsa_impacts_demands"

    # 2. Inter-basin transfer / aqueduct dispossession
    if mtype_id == 1 or (c_trasv >= 2 and mtype_id in (249, 250)):
        basis = "ocsa_impacts_demands" if c_trasv >= 1 else "ocsa_project_type_fallback"
        return "trasvase_despojo", basis

    # 3. Displacement, flooding & river alteration (hydroelectric dams, river channelization, dam displacement)
    if has_displ_impact or mtype_id in (245, 247) or (mtype_id == 250 and c_displ >= 2):
        basis = "ocsa_impacts_demands" if (has_displ_impact or c_displ >= 1) else "ocsa_project_type_fallback"
        return "desplazamiento_rio", basis

    # 4. Overexploitation, aquifer depletion & hoarding (industrial bottling/breweries, golf, wells, local dams)
    basis = "ocsa_impacts_demands" if c_over >= 1 else "ocsa_project_type_fallback"
    return "sobreexplotacion", basis


def build() -> dict:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    cats_path = RAW_DIR / "ocsa_catalogs.json"
    locs_path = RAW_DIR / "ocsa_project_location.geojson"
    detail_path = RAW_DIR / "ocsa_water_projects_detail.json"
    aq_path = RAW_DIR / "c_acuiferos_09112023.zip"

    for p in (cats_path, locs_path, detail_path, aq_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing required raw file: {p}")

    cats = json.loads(cats_path.read_text(encoding="utf-8"))
    mtypes = {m["id"]: m for m in cats["megaproject_type"]}
    states = {s["id"]: s["name"] for s in cats["state"]}
    hidrico_ids = {
        m["id"]
        for m in cats["megaproject_type"]
        if 5 in (m.get("extractivism_types") or [])
    }

    raw_gj = json.loads(locs_path.read_text(encoding="utf-8"))
    details = json.loads(detail_path.read_text(encoding="utf-8"))

    # Load CONAGUA aquifers
    aq = gpd.read_file(f"zip://{aq_path}").to_crs("EPSG:4326")
    aq["in_deficit"] = aq["DMA_NEGATI"] < 0
    aq["dma_net"] = aq["DMA_POSITI"] + aq["DMA_NEGATI"]

    records = []
    rep_points = []
    orig_geoms = []
    for feat in raw_gj.get("features", []):
        props = feat["properties"]
        proj = props["project"]
        mt_id = proj.get("megaproject_type")
        if mt_id not in hidrico_ids:
            continue

        geom = shape(feat["geometry"])
        rep_pt = geom if geom.geom_type == "Point" else geom.representative_point()
        proj_detail = details.get(str(proj["id"]), {})
        c_key, c_basis = classify_conflict(proj_detail, mt_id, proj["name"])

        records.append(
            {
                "loc_id": props["id"],
                "project_id": proj["id"],
                "name": proj["name"],
                "state_id": props.get("state"),
                "state_name": states.get(props.get("state"), ""),
                "megaproject_type_id": mt_id,
                "megaproject_type_name": mtypes[mt_id]["name"],
                "conflict_type_key": c_key,
                "conflict_type_label": CONFLICT_TYPES[c_key],
                "classification_basis": c_basis,
                "geom_type": geom.geom_type,
                "rep_lon": round(float(rep_pt.x), 6),
                "rep_lat": round(float(rep_pt.y), 6),
            }
        )
        rep_points.append(rep_pt)
        orig_geoms.append(geom)

    pts_gdf = gpd.GeoDataFrame(records, geometry=rep_points, crs="EPSG:4326")
    joined = gpd.sjoin(
        pts_gdf,
        aq[
            [
                "CLV_ACUI",
                "NOM_ACUI",
                "NOM_REGION",
                "RECARGA_TO",
                "VEAS",
                "DMA_POSITI",
                "DMA_NEGATI",
                "dma_net",
                "in_deficit",
                "geometry",
            ]
        ],
        how="left",
        predicate="within",
    )
    joined = joined.drop_duplicates(subset=["loc_id"]).reset_index(drop=True)

    features_out = []
    for idx, row in joined.iterrows():
        props_out = {
            "loc_id": int(row["loc_id"]),
            "project_id": int(row["project_id"]),
            "name": row["name"],
            "state_name": row["state_name"],
            "megaproject_type_id": int(row["megaproject_type_id"]),
            "megaproject_type_name": row["megaproject_type_name"],
            "conflict_type_key": row["conflict_type_key"],
            "conflict_type_label": row["conflict_type_label"],
            "classification_basis": row["classification_basis"],
            "geom_type": row["geom_type"],
            "rep_lon": float(row["rep_lon"]),
            "rep_lat": float(row["rep_lat"]),
            "aquifer_id": str(row["CLV_ACUI"]) if row["CLV_ACUI"] is not None else None,
            "aquifer_name": str(row["NOM_ACUI"]) if row["NOM_ACUI"] is not None else None,
            "aquifer_in_deficit": bool(row["in_deficit"]) if row["in_deficit"] is not None else None,
            "aquifer_dma_net_hm3": round(float(row["dma_net"]), 3) if row["dma_net"] is not None else None,
        }
        features_out.append(
            {
                "type": "Feature",
                "geometry": mapping(orig_geoms[idx]),
                "properties": props_out,
            }
        )

    out_geojson = PROCESSED_DIR / "water_conflicts.geojson"
    out_geojson.write_text(
        json.dumps({"type": "FeatureCollection", "features": features_out}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    by_conflict_type = []
    for key in ["sobreexplotacion", "desplazamiento_rio", "trasvase_despojo", "contaminacion"]:
        sub = joined[joined["conflict_type_key"] == key]
        n = int(len(sub))
        n_def = int(sub["in_deficit"].fillna(False).sum())
        by_conflict_type.append(
            {
                "key": key,
                "label": CONFLICT_TYPES[key],
                "count": n,
                "in_deficit": n_def,
                "deficit_pct": round(100.0 * n_def / n, 1) if n else 0.0,
            }
        )

    total_n = int(len(joined))
    total_def = int(joined["in_deficit"].fillna(False).sum())
    summary = {
        "total_locations": total_n,
        "unique_projects": int(joined["project_id"].nunique()),
        "conflicts_in_deficit_aquifers": total_def,
        "conflicts_in_deficit_pct": round(100.0 * total_def / total_n, 1) if total_n else 0.0,
        "aquifers_total": int(len(aq)),
        "aquifers_in_deficit": int(aq["in_deficit"].sum()),
        "aquifers_in_deficit_pct": round(100.0 * float(aq["in_deficit"].mean()), 1),
        "aquifers_deficit_area_pct": round(
            100.0 * float(aq.loc[aq["in_deficit"], "AREA_KM2"].sum() / aq["AREA_KM2"].sum()),
            1,
        ),
        "by_conflict_type": by_conflict_type,
        "classification_basis_counts": {
            str(k): int(v) for k, v in joined["classification_basis"].value_counts().items()
        },
        "top_states": [
            {"state": str(k), "count": int(v)}
            for k, v in joined["state_name"].value_counts().head(10).items()
        ],
        "raw_sha256": {
            "ocsa_catalogs.json": _sha256(cats_path),
            "ocsa_project_location.geojson": _sha256(locs_path),
            "ocsa_water_projects_detail.json": _sha256(detail_path),
            "c_acuiferos_09112023.zip": _sha256(aq_path),
        },
    }

    out_summary = PROCESSED_DIR / "summary.json"
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    stats = build()
    print(json.dumps(stats, ensure_ascii=False, indent=2))
