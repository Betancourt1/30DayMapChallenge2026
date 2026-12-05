# Day 21 — OpenStreetMap

**Official challenge date:** November 21, 2026 (`2026-11-21`).  
**Official theme:** OpenStreetMap — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Kathmandu’s mapped drinking-water features.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Central Kathmandu, bbox 27.695,85.30,27.715,85.33. Use a local metric frame (UTM zone 45N) and identify the selected neighborhood crop explicitly.

## Intended appearance and output

White/cream field with clear blue drinking-water points and a different hollow symbol for mapped taps. A modest overview grid and sparse names keep the focus on OSM feature identities. Legend records the exact tags queried and “mapped availability is not safe-water certification.” Include readable OSM credit and a source/retrieval-date footer. Aim for `output/day21-kathmandu-osm.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Kathmandu drinking-water and tap features

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 27.695,85.30,27.715,85.33. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(nwr["amenity"="drinking_water"](27.695,85.30,27.715,85.33);nwr["man_made"="water_tap"](27.695,85.30,27.715,85.33););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert the returned features, preserving OSM type/id, tags and explicit drinking_water values if present.
2. Deduplicate overlapping query matches by type/id and inspect tap versus drinking-water classifications without inferring potability.
3. Project and place symbols/verified names; retain unknown names/status as unknown.
4. Render tag-based categories, attribution and a note that any future OSM edits require independent verification and responsible editing practice.

### Interpretation and limitations

A water tap is not automatically drinking water. Do not overwrite explicit non-potable/unknown tags. This starter neither edits OSM nor substitutes for field verification; absence in the query is not evidence of absence.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day21/prepare_data.py --help
uv run python day21/prepare_data.py
uv run python day21/prepare_data.py --download
uv run python day21/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day21/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Visible © OpenStreetMap contributors credit and copyright link accompany the export.
- [ ] No claim of completeness, safe water, working taps or official access is made.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
