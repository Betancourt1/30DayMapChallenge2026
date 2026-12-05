# Day 02 — Lines

**Official challenge date:** November 2, 2026 (`2026-11-02`).  
**Official theme:** Lines — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Tokyo in railway strokes.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Central Tokyo: bbox south,west,north,east = 35.64,139.67,35.73,139.80 (Shinjuku–Tokyo–Shinagawa vicinity), not the entire metropolitan network. Use a local metric projection such as JGD2011 / Japan Plane Rectangular CS IX after checking CRS suitability.

## Intended appearance and output

Wide cream composition with geographic rail strokes in rust (rail), teal (subway) and ochre (light rail). Thin grey outlines can separate coincident tracks; do not invent route identities from color. Label Shinjuku, Tokyo and Shinagawa only after locating verified station features; omit labels that cannot be verified. Legend explains `railway` categories and cropped continuations. Aim for `output/day02-tokyo-rail.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Central Tokyo rail geometry

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 35.64,139.67,35.73,139.80. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["railway"~"^(rail|subway|light_rail)$"](35.64,139.67,35.73,139.80);relation["type"="route"]["route"~"^(train|subway|light_rail)$"](35.64,139.67,35.73,139.80);nwr["railway"="station"](35.64,139.67,35.73,139.80););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert rail ways and station features from Overpass elements; inspect relation members separately and avoid drawing duplicated route and track geometries.
2. Clip to the Tokyo frame in a local metric CRS; preserve tunnels and bridge tags without implying visibility above ground.
3. Group linework by actual railway tag, simplify only within the final pixel tolerance, and retain geographic alignment.
4. Render restrained category strokes, verified station labels and a crop/attribution note.

### Interpretation and limitations

Rail geometry is not an operating timetable. Route relations may extend outside the query bbox; clip after conversion and do not infer service from adjacency alone.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day02/prepare_data.py --help
uv run python day02/prepare_data.py
uv run python day02/prepare_data.py --download
uv run python day02/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day02/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] No fabricated route colors, station positions or service frequencies.
- [ ] Boundary-truncated lines and stacked tracks are explained; OSM credit is visible.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
