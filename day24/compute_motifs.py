"""Compute exact 3-node and 4-node connected induced subgraph (graphlet) censuses
for the 6 Mexican city street networks stored under day24/data/raw/graphs/.

3-node connected induced subgraphs (2):
    - P3: open triad / wedge (2 edges)
    - K3: triangle (3 edges)

4-node connected induced subgraphs (6):
    - P4: 4-path (3 edges, max deg 2)
    - K13: 3-star / claw (3 edges, max deg 3)
    - C4: 4-cycle / block (4 edges, max deg 2)
    - paw: tailed triangle (4 edges, max deg 3)
    - diamond: K4 - e (5 edges)
    - K4: 4-clique (6 edges)

Uses Wernicke's ESU algorithm (each connected induced subgraph visited uniquely via
its minimum vertex ID) and verifies exact combinatorial identities:
    sum_v C(d_v, 2) == |P3| + 3|K3|
    sum_v C(d_v, 3) == |K13| + |paw| + 2|diamond| + 4|K4|

Outputs:
    - day24/data/processed/motifs_summary.json
    - day24/data/processed/motifs/<slug>_nodes.parquet
    - day24/data/processed/motifs/<slug>_edges.parquet
"""

from __future__ import annotations

import json
from pathlib import Path
import time

import geopandas as gpd
import numpy as np


GRAPHLETS_3 = ("P3", "K3")
GRAPHLETS_4 = ("P4", "K13", "C4", "paw", "diamond", "K4")
ALL_GRAPHLETS = GRAPHLETS_3 + GRAPHLETS_4

# Indices for fast array accumulation
IDX_P3, IDX_K3 = 0, 1
IDX_P4, IDX_K13, IDX_C4, IDX_PAW, IDX_DIAMOND, IDX_K4 = 2, 3, 4, 5, 6, 7


def enumerate_graphlets_3_and_4(
    n_nodes: int,
    adj: list[set[int]],
    edge_to_idx: dict[tuple[int, int], int],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact ESU enumeration of all connected induced 3-node and 4-node subgraphs.

    Returns:
        global_counts: shape (8,) int64
        node_counts: shape (n_nodes, 8) int64
        edge_counts: shape (n_edges, 8) int64
    """
    n_edges = len(edge_to_idx)
    global_counts = np.zeros(8, dtype=np.int64)
    node_counts = np.zeros((n_nodes, 8), dtype=np.int64)
    edge_counts = np.zeros((n_edges, 8), dtype=np.int64)

    # Pre-sort neighbor lists for deterministic, fast iteration
    adj_sorted = [sorted(nbrs) for nbrs in adj]

    def _inc_edge(a: int, b: int, g_idx: int) -> None:
        e_id = edge_to_idx[(a, b) if a < b else (b, a)]
        edge_counts[e_id, g_idx] += 1

    # --- 1. Exact 3-node connected induced subgraphs (P3 and K3) ---
    for u in range(n_nodes):
        nbrs_u = adj_sorted[u]
        deg_u = len(nbrs_u)
        if deg_u < 2:
            continue
        for i in range(deg_u):
            v = nbrs_u[i]
            adj_v = adj[v]
            for j in range(i + 1, deg_u):
                w = nbrs_u[j]
                if w in adj_v:
                    # Triangle {u, v, w}: count once when u is min(u, v, w)
                    if u < v and u < w:
                        global_counts[IDX_K3] += 1
                        node_counts[u, IDX_K3] += 1
                        node_counts[v, IDX_K3] += 1
                        node_counts[w, IDX_K3] += 1
                        _inc_edge(u, v, IDX_K3)
                        _inc_edge(u, w, IDX_K3)
                        _inc_edge(v, w, IDX_K3)
                else:
                    # Induced P3 centered at u: uniquely identified by center u and {v, w}
                    global_counts[IDX_P3] += 1
                    node_counts[u, IDX_P3] += 1
                    node_counts[v, IDX_P3] += 1
                    node_counts[w, IDX_P3] += 1
                    _inc_edge(u, v, IDX_P3)
                    _inc_edge(u, w, IDX_P3)

    # --- 2. Exact 4-node connected induced subgraphs via ESU ---
    # Each connected 4-set {v0, v1, v2, v3} is visited uniquely via v0 = min vertex.
    for v0 in range(n_nodes):
        adj_v0 = adj[v0]
        ext1 = [u for u in adj_sorted[v0] if u > v0]
        len_ext1 = len(ext1)
        for i1 in range(len_ext1):
            v1 = ext1[i1]
            adj_v1 = adj[v1]
            # Candidates for v2: remaining ext1 after i1, plus neighbors of v1 > v0 not in adj_v0
            ext2 = ext1[i1 + 1 :]
            for w in adj_sorted[v1]:
                if w > v0 and w not in adj_v0:
                    ext2.append(w)

            len_ext2 = len(ext2)
            for i2 in range(len_ext2):
                v2 = ext2[i2]
                adj_v2 = adj[v2]
                # Candidates for v3: remaining ext2 after i2, plus neighbors of v2 > v0
                # not already in {v1} U adj_v0 U adj_v1
                ext3 = ext2[i2 + 1 :]
                for w in adj_sorted[v2]:
                    if w > v0 and w != v1 and w not in adj_v0 and w not in adj_v1:
                        ext3.append(w)

                # Precompute induced edges among {v0, v1, v2}
                e01 = 1  # v1 is always a neighbor of v0
                e02 = 1 if v2 in adj_v0 else 0
                e12 = 1 if v2 in adj_v1 else 0
                base_edges = e01 + e02 + e12

                for v3 in ext3:
                    e03 = 1 if v3 in adj_v0 else 0
                    e13 = 1 if v3 in adj_v1 else 0
                    e23 = 1 if v3 in adj_v2 else 0
                    m = base_edges + e03 + e13 + e23

                    if m == 3:
                        # Either P4 (max deg 2) or K13 (max deg 3)
                        d0 = e01 + e02 + e03
                        d1 = e01 + e12 + e13
                        d2 = e02 + e12 + e23
                        d3 = e03 + e13 + e23
                        g_idx = IDX_K13 if (d0 == 3 or d1 == 3 or d2 == 3 or d3 == 3) else IDX_P4
                    elif m == 4:
                        # Either C4 (all deg 2) or paw (max deg 3)
                        d0 = e01 + e02 + e03
                        d1 = e01 + e12 + e13
                        d2 = e02 + e12 + e23
                        d3 = e03 + e13 + e23
                        g_idx = IDX_C4 if (d0 == 2 and d1 == 2 and d2 == 2 and d3 == 2) else IDX_PAW
                    elif m == 5:
                        g_idx = IDX_DIAMOND
                    else:
                        g_idx = IDX_K4

                    global_counts[g_idx] += 1
                    node_counts[v0, g_idx] += 1
                    node_counts[v1, g_idx] += 1
                    node_counts[v2, g_idx] += 1
                    node_counts[v3, g_idx] += 1

                    # Increment edge participation for induced edges in this 4-node graphlet
                    _inc_edge(v0, v1, g_idx)
                    if e02:
                        _inc_edge(v0, v2, g_idx)
                    if e12:
                        _inc_edge(v1, v2, g_idx)
                    if e03:
                        _inc_edge(v0, v3, g_idx)
                    if e13:
                        _inc_edge(v1, v3, g_idx)
                    if e23:
                        _inc_edge(v2, v3, g_idx)

    return global_counts, node_counts, edge_counts


def process_city(city_dir: Path, out_motifs_dir: Path) -> dict:
    t0 = time.perf_counter()
    meta = json.loads((city_dir / "metadata.json").read_text(encoding="utf-8"))
    slug = meta["slug"]

    nodes_gdf = gpd.read_parquet(city_dir / "nodes.parquet")
    edges_gdf = gpd.read_parquet(city_dir / "edges.parquet")

    node_ids = list(nodes_gdf.index)
    id_to_pos = {nid: i for i, nid in enumerate(node_ids)}
    n_nodes = len(node_ids)

    adj: list[set[int]] = [set() for _ in range(n_nodes)]
    edge_to_idx: dict[tuple[int, int], int] = {}

    u_col = edges_gdf.index.get_level_values(0)
    v_col = edges_gdf.index.get_level_values(1)
    for e_idx, (u_raw, v_raw) in enumerate(zip(u_col, v_col)):
        u = id_to_pos[u_raw]
        v = id_to_pos[v_raw]
        a, b = (u, v) if u < v else (v, u)
        adj[a].add(b)
        adj[b].add(a)
        edge_to_idx[(a, b)] = e_idx

    global_counts, node_counts, edge_counts = enumerate_graphlets_3_and_4(
        n_nodes, adj, edge_to_idx
    )

    # Verify exact combinatorial identities
    degs = np.array([len(s) for s in adj], dtype=np.int64)
    sum_c2 = int(np.sum(degs * (degs - 1) // 2))
    sum_c3 = int(np.sum(degs * (degs - 1) * (degs - 2) // 6))

    lhs_3 = int(global_counts[IDX_P3] + 3 * global_counts[IDX_K3])
    lhs_4 = int(
        global_counts[IDX_K13]
        + global_counts[IDX_PAW]
        + 2 * global_counts[IDX_DIAMOND]
        + 4 * global_counts[IDX_K4]
    )
    assert sum_c2 == lhs_3, f"[{slug}] 3-node identity failed: {sum_c2} != {lhs_3}"
    assert sum_c3 == lhs_4, f"[{slug}] 4-node identity failed: {sum_c3} != {lhs_4}"

    # Attach counts to nodes & edges GeoDataFrames and save
    nodes_out = nodes_gdf.copy()
    edges_out = edges_gdf.copy()
    for idx, name in enumerate(ALL_GRAPHLETS):
        nodes_out[f"g_{name}"] = node_counts[:, idx]
        edges_out[f"g_{name}"] = edge_counts[:, idx]

    out_motifs_dir.mkdir(parents=True, exist_ok=True)
    nodes_out.to_parquet(out_motifs_dir / f"{slug}_nodes.parquet")
    edges_out.to_parquet(out_motifs_dir / f"{slug}_edges.parquet")

    total_3 = int(global_counts[:2].sum())
    total_4 = int(global_counts[2:].sum())

    counts_dict = {name: int(global_counts[i]) for i, name in enumerate(ALL_GRAPHLETS)}
    share_3 = {name: round(float(global_counts[i] / total_3), 6) for i, name in enumerate(GRAPHLETS_3)}
    share_4 = {
        name: round(float(global_counts[i + 2] / total_4), 6)
        for i, name in enumerate(GRAPHLETS_4)
    }

    elapsed = round(time.perf_counter() - t0, 2)
    print(
        f"[{slug:10s}] 3-node={total_3:7,d} (K3={share_3['K3']*100:4.1f}%) | "
        f"4-node={total_4:7,d} (P4={share_4['P4']*100:4.1f}%, K13={share_4['K13']*100:4.1f}%, "
        f"C4={share_4['C4']*100:4.1f}%, paw={share_4['paw']*100:4.1f}%, "
        f"diam={share_4['diamond']*100:4.2f}%, K4={share_4['K4']*100:4.3f}%) [{elapsed}s]",
        flush=True,
    )

    return {
        "slug": slug,
        "name": meta["name"],
        "lcc_nodes": meta["lcc_nodes"],
        "lcc_edges": meta["lcc_edges"],
        "mean_degree": meta["mean_degree"],
        "total_3node": total_3,
        "total_4node": total_4,
        "counts": counts_dict,
        "share_3node": share_3,
        "share_4node": share_4,
        "identities_verified": True,
        "elapsed_sec": elapsed,
    }


def main() -> int:
    day_dir = Path(__file__).resolve().parent
    raw_root = day_dir / "data" / "raw" / "graphs"
    out_dir = day_dir / "data" / "processed"
    out_motifs_dir = out_dir / "motifs"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_raw = json.loads((raw_root / "summary.json").read_text(encoding="utf-8"))
    results = []
    for entry in summary_raw:
        city_dir = raw_root / entry["slug"]
        results.append(process_city(city_dir, out_motifs_dir))

    # Compute relative enrichment (log2 ratio vs 6-city mean share) for each graphlet
    mean_3 = {g: float(np.mean([r["share_3node"][g] for r in results])) for g in GRAPHLETS_3}
    mean_4 = {g: float(np.mean([r["share_4node"][g] for r in results])) for g in GRAPHLETS_4}
    for r in results:
        r["log2_rel_3node"] = {
            g: round(float(np.log2((r["share_3node"][g] + 1e-12) / (mean_3[g] + 1e-12))), 4)
            for g in GRAPHLETS_3
        }
        r["log2_rel_4node"] = {
            g: round(float(np.log2((r["share_4node"][g] + 1e-12) / (mean_4[g] + 1e-12))), 4)
            for g in GRAPHLETS_4
        }

    summary_path = out_dir / "motifs_summary.json"
    summary_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSaved motif summary to {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
