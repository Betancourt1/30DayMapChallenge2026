# Day 18 — NULL

**Official challenge date:** November 18, 2026 (`2026-11-18`).  
**Official theme:** NULL — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Buenos Aires buildings: missing levels are not zero.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Palermo, Buenos Aires, bbox −34.595,−58.433,−34.582,−58.416. Use a local metric projection suitable for Buenos Aires, e.g. UTM zone 21S for this bounded study.

## Intended appearance and output

Building polygons on cream with teal for valid recorded `building:levels`, pale grey hatching for absent/empty values and a separate rust outline for malformed values. Legend explicitly says “tag missing ≠ zero levels”; a literal numeric zero, if present, remains separately flagged for review. Show counts and proportions for each status, not a height gradient. Aim for `output/day18-buenos-aires-null.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Palermo building footprints and tags

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = -34.595,-58.433,-34.582,-58.416. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["building"](-34.595,-58.433,-34.582,-58.416);relation["building"](-34.595,-58.433,-34.582,-58.416););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert building ways/relations, assembling footprints and avoiding duplicate member ways already represented by multipolygons.
2. Classify building:levels as absent/empty, valid positive numeric, literal zero or malformed/ambiguous; retain original strings for audit.
3. Project/clip footprints and compute status counts on a declared unit (unique mapped building feature, not dwellings).
4. Render a categorical metadata-availability map with hatching, status legend and counts; never impute missing levels.

### Interpretation and limitations

This maps OSM tagging completeness in the returned features, not building absence or an official urban inventory. Query/crop edges and building-part modelling can affect counts; malformed source geometry needs explicit review.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day18/prepare_data.py --help
uv run python day18/prepare_data.py
uv run python day18/prepare_data.py --download
uv run python day18/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day18/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Missing, zero and malformed values stay distinct and the counting unit is explicit.
- [ ] No missing tag is interpreted as a missing building, zero height or poor real-world building quality.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
