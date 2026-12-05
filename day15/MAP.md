# Day 15 — Inside out

**Official challenge date:** November 15, 2026 (`2026-11-15`).  
**Official theme:** Inside out — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Wellington’s water becomes the figure.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Wellington harbour edge, bbox −41.34,174.75,−41.27,174.84. Use NZTM2000 / EPSG:2193 for detailed local linework; a generalized Natural Earth coastline is only optional wider context, not a precise harbour boundary.

## Intended appearance and output

Reverse the usual hierarchy: deep teal water as the dominant solid figure, pale land as negative space, sparse water-place labels. Use thin outlines at shore edges and a legend explicitly saying water is foreground and land is background. Keep a subtle north arrow so the inversion is visual, not an accidental rotation. Aim for `output/day15-wellington-inside-out.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Wellington local coast and water

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = -41.34,174.75,-41.27,174.84. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["natural"="coastline"](-41.34,174.75,-41.27,174.84);way["natural"="water"](-41.34,174.75,-41.27,174.84);relation["natural"="water"]["type"="multipolygon"](-41.34,174.75,-41.27,174.84););out geom;
```

### `coastline` — Natural Earth Coastline linework, 1:10 million

- Source page: <https://www.naturalearthdata.com/downloads/>
- Explicit acquisition URL: <https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_coastline.zip>.
- Raw file: `data/raw/ne_10m_coastline.zip` (zip; optional; does not block raw-input readiness).
- Attribution: Made with Natural Earth; public-domain data.
- Acquisition/limits: Acquire the official ZIP and retain its companion metadata and shapefile components together when extracting. Record the data version. Generalized cartography is not survey geometry; small local features may be omitted or displaced.


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert the local coast ways and water multipolygons; inspect open coastline endpoints and multipart relations.
2. Construct and validate land/water masks within the crop, explicitly documenting how shorelines close at frame edges; do not fill an open line as a polygon blindly.
3. Use any Natural Earth coast only for a wider-context inset and disclose that it is too generalized for local harbour detail.
4. Render water as figure, land as negative space and a minimal water-focused label/legend system.

### Interpretation and limitations

Bbox queries may cut coast ways or omit distant relation members. Shorelines represent a mapped coastline rather than the tide on the day; no navigation or inundation inference is intended.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day15/prepare_data.py --help
uv run python day15/prepare_data.py
uv run python day15/prepare_data.py --download
uv run python day15/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day15/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Land/water topology and frame-edge closure are inspected.
- [ ] Water is foreground by design, with OSM source and local/generalized scale limits explained.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
