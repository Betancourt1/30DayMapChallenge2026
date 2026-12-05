# Day 19 — Senses: Smell

**Official challenge date:** November 19, 2026 (`2026-11-19`).  
**Official theme:** Senses: Smell — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Singapore food places as scent proxies.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Chinatown/Tanjong Pagar vicinity, Singapore, bbox 1.275,103.839,1.289,103.85. Keep a neighborhood focus in SVY21 (EPSG:3414) or another verified local metric CRS.

## Intended appearance and output

Warm light base, burnt-orange market/food-court symbols and muted brown café/restaurant points. Avoid directional plumes or measured-concentration contours. Legend says “illustrative scent associations from mapped venue categories”; labels use actual mapped names, not invented aromas. Aim for `output/day19-singapore-smell.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Singapore food-related venue proxies

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 1.275,103.839,1.289,103.85. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(nwr["amenity"~"^(marketplace|food_court|restaurant|cafe)$"](1.275,103.839,1.289,103.85););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert venue elements and representative points while preserving marketplace/food_court/restaurant/cafe categories.
2. Deduplicate obvious node/area representations and project to the chosen neighborhood grid.
3. Assign categorical symbols only; do not infer odor intensity, opening status, cooking type or wind direction from these tags.
4. Render sparse verified labels and an explicit proxy-only legend with retrieval date/coverage caveat.

### Interpretation and limitations

Actual smell varies with food preparation, ventilation, wind and time. A mapped food venue is not a measured source or a claim about unpleasantness; do not stereotype cuisines or neighborhoods.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day19/prepare_data.py --help
uv run python day19/prepare_data.py
uv run python day19/prepare_data.py --download
uv run python day19/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day19/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] No odor measurements, diffusion model or invented smell observations are implied.
- [ ] Venue categories and missing names remain faithful to the OSM snapshot.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
