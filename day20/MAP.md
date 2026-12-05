# Day 20 — Hexagons

**Official challenge date:** November 20, 2026 (`2026-11-20`).  
**Official theme:** Hexagons — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** New York’s mapped drinking fountains.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Lower Manhattan, bbox 40.70,-74.02,40.735,-73.975. Construct a local Lambert azimuthal equal-area grid centred at 40.72°N, 74.00°W, not a longitude/latitude degree grid.

## Intended appearance and output

Cream-to-dark-teal hexagons showing counts of OSM-mapped drinking-water features, with fine white cell edges. Use regular cells 500 m across flats (about 0.217 km² before any display clipping). Legend shows integer count ranges, zero mapped features and outside-query/unknown coverage distinctly. Keep map title and cell-size statement prominent; avoid labeling individual fountains by popularity. Aim for `output/day20-nyc-hexagons.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Lower Manhattan mapped drinking water

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 40.70,-74.02,40.735,-73.975. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(nwr["amenity"="drinking_water"](40.70,-74.02,40.735,-73.975););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert and deduplicate mapped drinking-water features; choose representative points for area objects without double-counting node/area versions.
2. Define the local equal-area CRS and stable hex-grid origin; create regular 500 m across-flats cells covering the query extent.
3. Assign each point to exactly one cell with a documented edge tie-break; count unique features and identify cells truncated by the observation/query boundary.
4. Render integer-count bins and boundary/coverage markings, explicitly separating zero mapped count from unknown feature coverage.

### Interpretation and limitations

OSM is incomplete and may include non-fountain drinking-water facilities. A geometric zero only describes this snapshot/query. No potability, seasonal operation or full-city coverage is established.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day20/prepare_data.py --help
uv run python day20/prepare_data.py
uv run python day20/prepare_data.py --download
uv run python day20/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day20/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Cell size, equal-area projection, origin and aggregation rule are recorded; summed counts reconcile to retained points.
- [ ] Boundary cells are flagged, and zero mapped features is not called no fountains or no safe water.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
