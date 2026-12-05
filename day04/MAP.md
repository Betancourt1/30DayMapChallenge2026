# Day 04 — Clusters

**Official challenge date:** November 4, 2026 (`2026-11-04`).  
**Official theme:** Clusters — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Istanbul cafés in projected-distance clusters.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Beyoğlu around Galata and İstiklal, bbox 41.025,28.965,41.055,28.995. Work in a metre-based local CRS (UTM zone 35N is suitable for this small window).

## Intended appearance and output

A pale local frame with tiny grey café marks and a restrained qualitative cluster palette. Cluster halos are optional, thin and clearly derived from point membership; noise/unassigned cafés stay grey. Legend states the algorithm, 150 m search radius and minimum 4 mapped cafés. Label Galata/İstiklal only from verified locations and summarize cluster counts. Aim for `output/day04-istanbul-cafes.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Beyoğlu mapped cafés

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 41.025,28.965,41.055,28.995. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(nwr["amenity"="cafe"](41.025,28.965,41.055,28.995););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert café nodes, ways and relations to valid features; choose representative points for polygons and deduplicate by OSM identity without double-counting obvious node/polygon duplicates.
2. Project to metres and implement a DBSCAN-style clustering pass with epsilon 150 m and min_samples 4; record how self-membership is counted.
3. Inspect edge effects and repeat at a second radius to assess sensitivity; do not interpret clusters as demand or popularity.
4. Render clusters, noise points, parameter legend, count and coverage/crop warning.

### Interpretation and limitations

This is clustering of mapped features, not observation of footfall. The bbox truncates neighborhoods and clusters at its boundary.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day04/prepare_data.py --help
uv run python day04/prepare_data.py
uv run python day04/prepare_data.py --download
uv run python day04/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day04/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Cluster parameters and projection are explicit; unassigned points remain visible.
- [ ] No claims about customer activity, café quality or full café coverage.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
