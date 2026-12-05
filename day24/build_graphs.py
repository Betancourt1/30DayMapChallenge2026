"""Download and store whole-city street graphs for 6 Mexican cities using OSMnx + city2graph.

Each city's topological street graph is stored under:
    day24/data/raw/graphs/<slug>/
        - nodes.parquet
        - edges.parquet
        - boundary.parquet
        - metadata.json

Usage:
    uv run python day24/build_graphs.py
    uv run python day24/build_graphs.py --cities guanajuato oaxaca
    uv run python day24/build_graphs.py --refresh
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import city2graph as c2g
import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox


CRS_MEXICO = "EPSG:6372"  # Mexico ITRF2008 / Lambert Conformal Conic (metres)

CITIES: list[dict[str, str]] = [
    {
        "slug": "guanajuato",
        "name": "Guanajuato",
        "query": "Municipio de Guanajuato, Guanajuato, Mexico",
        "note": "Traza minera orgánica en cañada y laderas",
    },
    {
        "slug": "zacatecas",
        "name": "Zacatecas",
        "query": "Municipio de Zacatecas, Zacatecas, Mexico",
        "note": "Ciudad minera colonial en cañada",
    },
    {
        "slug": "oaxaca",
        "name": "Oaxaca de Juárez",
        "query": "Oaxaca de Juárez, Oaxaca, Mexico",
        "note": "Centro reticular colonial rodeado de valles y cerros",
    },
    {
        "slug": "cancun",
        "name": "Cancún",
        "query": "Cancún, Quintana Roo, Mexico",
        "note": "Urbanismo modernista de supermanzanas y retornos",
    },
    {
        "slug": "merida",
        "name": "Mérida",
        "query": "Mérida, Yucatán, Mexico",
        "note": "Retícula colonial extensa en llanura kárstica",
    },
    {
        "slug": "puebla",
        "name": "Puebla",
        "query": "Municipio de Puebla, Puebla, Mexico",
        "note": "Traza reticular colonial emblemática y expansión urbana",
    },
]


def _normalize_highway(val: object) -> str:
    if isinstance(val, list):
        return str(val[0]) if val else "unknown"
    return str(val) if val is not None else "unknown"


def build_city_graph(city: dict[str, str], out_root: Path, refresh: bool = False) -> dict:
    slug = city["slug"]
    city_dir = out_root / slug
    meta_path = city_dir / "metadata.json"
    nodes_path = city_dir / "nodes.parquet"
    edges_path = city_dir / "edges.parquet"
    boundary_path = city_dir / "boundary.parquet"

    if not refresh and meta_path.exists() and nodes_path.exists() and edges_path.exists():
        print(f"[{slug}] Using cached graph at {city_dir}")
        return json.loads(meta_path.read_text(encoding="utf-8"))

    t0 = time.perf_counter()
    print(f"[{slug}] Geocoding '{city['query']}'...", flush=True)
    boundary_wgs84 = ox.geocode_to_gdf(city["query"])
    display_name = str(boundary_wgs84["display_name"].iloc[0])
    polygon = boundary_wgs84.geometry.iloc[0]

    print(f"[{slug}] Downloading OSM drive network...", flush=True)
    ox.settings.requests_timeout = 180
    ox.settings.use_cache = True
    ox.settings.cache_folder = str(out_root / "_osmnx_cache")

    G_raw = ox.graph_from_polygon(
        polygon,
        network_type="drive",
        simplify=True,
        retain_all=True,
        truncate_by_edge=True,
    )
    G_undir = ox.convert.to_undirected(G_raw)
    raw_nodes = G_undir.number_of_nodes()
    raw_edges = G_undir.number_of_edges()

    edges_raw_gdf = ox.convert.graph_to_gdfs(G_undir, nodes=False, edges=True)
    edges_raw_gdf = edges_raw_gdf.reset_index(drop=True)
    keep_cols = [c for c in ["highway", "name", "length", "geometry"] if c in edges_raw_gdf.columns]
    edges_raw_gdf = edges_raw_gdf[keep_cols].copy()
    if "highway" in edges_raw_gdf.columns:
        edges_raw_gdf["highway"] = edges_raw_gdf["highway"].map(_normalize_highway)
    if "name" in edges_raw_gdf.columns:
        edges_raw_gdf["name"] = edges_raw_gdf["name"].map(
            lambda x: x[0] if isinstance(x, list) and x else (str(x) if x is not None else "")
        )

    # Project to Mexico metric CRS (EPSG:6372) before building the city2graph network
    edges_proj = edges_raw_gdf.to_crs(CRS_MEXICO)
    boundary_proj = boundary_wgs84.to_crs(CRS_MEXICO)

    print(f"[{slug}] Building topological graph with city2graph...", flush=True)
    nodes_gdf, edges_gdf = c2g.segments_to_graph(
        edges_proj,
        multigraph=True,
        directed=False,
    )

    # Collapse to a clean simple undirected graph: drop self-loops & parallel edges (keep shortest)
    edges_work = edges_gdf.copy()
    edges_work["_u_raw"] = edges_work.index.get_level_values(0)
    edges_work["_v_raw"] = edges_work.index.get_level_values(1)
    edges_work = edges_work[edges_work["_u_raw"] != edges_work["_v_raw"]].copy()
    edges_work["_u"] = np.minimum(edges_work["_u_raw"], edges_work["_v_raw"])
    edges_work["_v"] = np.maximum(edges_work["_u_raw"], edges_work["_v_raw"])
    edges_work["length_m"] = edges_work.geometry.length
    edges_work = (
        edges_work.sort_values("length_m")
        .drop_duplicates(subset=["_u", "_v"], keep="first")
        .drop(columns=["_u_raw", "_v_raw"])
    )

    # Build clean simple NetworkX graph and keep largest connected component (main urban fabric)
    G_simple = nx.Graph()
    G_simple.add_nodes_from(nodes_gdf.index)
    G_simple.add_edges_from(zip(edges_work["_u"], edges_work["_v"]))

    lcc_nodes = max(nx.connected_components(G_simple), key=len)
    G_lcc = G_simple.subgraph(lcc_nodes).copy()

    nodes_lcc = nodes_gdf.loc[nodes_gdf.index.isin(lcc_nodes)].copy()
    nodes_lcc["degree"] = [G_lcc.degree[n] for n in nodes_lcc.index]

    mask_edges = edges_work["_u"].isin(lcc_nodes) & edges_work["_v"].isin(lcc_nodes)
    edges_lcc = (
        edges_work.loc[mask_edges]
        .set_index(["_u", "_v"])
    )
    edges_lcc.index.names = ["from_node_id", "to_node_id"]

    city_dir.mkdir(parents=True, exist_ok=True)
    nodes_lcc.to_parquet(nodes_path)
    edges_lcc.to_parquet(edges_path)
    boundary_proj[["display_name", "geometry"]].to_parquet(boundary_path)

    degrees = np.array([d for _, d in G_lcc.degree()], dtype=int)
    elapsed = round(time.perf_counter() - t0, 2)

    meta = {
        "slug": slug,
        "name": city["name"],
        "query": city["query"],
        "display_name": display_name,
        "note": city["note"],
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "crs": CRS_MEXICO,
        "network_type": "drive",
        "simplified": True,
        "attribution": "© OpenStreetMap contributors (ODbL)",
        "boundary_area_km2": round(float(boundary_proj.geometry.area.iloc[0] / 1e6), 2),
        "raw_nodes": int(raw_nodes),
        "raw_edges": int(raw_edges),
        "lcc_nodes": int(len(nodes_lcc)),
        "lcc_edges": int(len(edges_lcc)),
        "mean_degree": round(float(degrees.mean()), 4),
        "max_degree": int(degrees.max()),
        "frac_deg1": round(float((degrees == 1).mean()), 4),
        "frac_deg3": round(float((degrees == 3).mean()), 4),
        "frac_deg4": round(float((degrees == 4).mean()), 4),
        "total_length_km": round(float(edges_lcc["length_m"].sum() / 1000.0), 2),
        "elapsed_sec": elapsed,
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[{slug}] Saved! LCC: {meta['lcc_nodes']:,} nodes, {meta['lcc_edges']:,} edges, "
        f"mean_deg={meta['mean_degree']:.2f}, len={meta['total_length_km']:.1f} km ({elapsed}s)",
        flush=True,
    )
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cities",
        nargs="*",
        default=None,
        help="Subset of city slugs to process (default: all 6).",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-download and rebuild even if cached files exist.",
    )
    args = parser.parse_args()

    day_dir = Path(__file__).resolve().parent
    out_root = day_dir / "data" / "raw" / "graphs"
    out_root.mkdir(parents=True, exist_ok=True)

    selected = CITIES
    if args.cities:
        wanted = set(args.cities)
        selected = [c for c in CITIES if c["slug"] in wanted]
        if not selected:
            raise SystemExit(f"No matching cities for {args.cities}. Options: {[c['slug'] for c in CITIES]}")

    summaries = []
    for city in selected:
        summaries.append(build_city_graph(city, out_root, refresh=args.refresh))

    summary_path = out_root / "summary.json"
    summary_path.write_text(json.dumps(summaries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nAll {len(summaries)} city graphs stored under {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
