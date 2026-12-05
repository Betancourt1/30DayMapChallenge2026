# Day 25 — Is this a map?

**Official challenge date:** November 25, 2026 (`2026-11-25`).  
**Official theme:** Is this a map? — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Venice canal ribbons.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Central Venice, bbox 45.425,12.32,45.445,12.35. Derive the composition from real canal centre lines projected to UTM zone 33N, keeping an identifiable Grand Canal trace.

## Intended appearance and output

Ink-blue ribbons on off-white, with gentle width variation based on a documented graphic rule, not fabricated channel depth/width. Retain a tiny geographic locator inset or reference anchors so abstraction remains traceable. Sparse labels identify verified canals; a key says “ribbon width is artistic, not measured.” Aim for `output/day25-venice-ribbons.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Venice canal centre lines

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 45.425,12.32,45.445,12.35. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["waterway"="canal"](45.425,12.32,45.445,12.35);relation["waterway"="canal"](45.425,12.32,45.445,12.35););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert canal ways/relations, assemble members where appropriate and deduplicate repeated geometry.
2. Project and clip the geographic lines; retain a reference copy and OSM IDs to audit the transformation.
3. Apply a declared simplification tolerance and artistic ribbon/stroke rule while preserving major geographic anchors; do not infer physical width/depth.
4. Render the abstract plate with a small geographic reference, minimal names and a transformation/source note.

### Interpretation and limitations

Not all waterways are mapped as canal centre lines. Relation conversion and topology remain map work; abstraction must not be mistaken for measured bathymetry, vessel clearance or safe routes.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day25/prepare_data.py --help
uv run python day25/prepare_data.py
uv run python day25/prepare_data.py --download
uv run python day25/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day25/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Composition remains traceable to original canals through anchors/inset and retained feature IDs.
- [ ] Artistic width/simplification are disclosed; output is not a navigation chart.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
