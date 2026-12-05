# Day 28 — Senses: Feeling

**Official challenge date:** November 28, 2026 (`2026-11-28`).  
**Official theme:** Senses: Feeling — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** A personal Melbourne walk, annotated honestly.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Carlton, Melbourne, bbox −37.81,144.955,−37.79,144.98. The maker chooses and actually experiences a public walk; do not invent feelings or a completed route.

## Intended appearance and output

Soft neutral route plate with handwritten-style feeling labels and a small personally defined qualitative palette. Marker size may show self-reported intensity 1–5, explicitly ordinal and subjective; do not make a scientific emotional heatmap. Legend defines the maker’s own categories and scale. Exact times and sensitive locations may be coarsened. Aim for `output/day28-melbourne-feeling.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `feelings` — Maker’s real subjective walk annotations

- Source page: <https://www.melbourne.vic.gov.au/>
- **Manual input; `url: null`.** No automatic tile/observation acquisition.
- Raw file: `data/raw/feeling_observations.csv` (csv; required).
- Attribution: Maker-authored subjective observations; any shared contribution requires consent.
- Acquisition/limits: Record your actual impressions on a real public walk. Define personal feeling categories and an ordinal 1–5 intensity scale. No fabricated rows or inferred emotions of strangers. Coarsen sensitive places/times, obtain consent for any identifiable contribution and record privacy choices. The source page is official place context only: the observations themselves must be supplied by people, not downloaded from that website.
- Required CSV headers: `label`, `latitude`, `longitude`, `feeling`, `intensity`, `observed_on`, `notes`. Use UTF-8, decimal WGS84 coordinates and a real ISO date/time where applicable; a header-only file is not completed human work.

### `osm` — Optional Carlton walking baseline

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; optional; does not block raw-input readiness).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = -37.81,144.955,-37.79,144.98. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["highway"~"^(footway|path|pedestrian|residential)$"](-37.81,144.955,-37.79,144.98););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Define personal categories/privacy boundaries, take a real public walk and create genuine dated feeling rows with intensity 1–5.
2. Review the CSV for sensitive locations or routines and coarsen or omit them before sharing; retain the subjective context rather than diagnosing anyone.
3. If used, convert the optional OSM baseline and project in MGA zone 55 or a verified local metric CRS; verify any shown route separately.
4. Render personal annotations, ordinal intensity key and an explicit “one person, one walk” note.

### Interpretation and limitations

These are not psychological measurements or a neighborhood safety index. Feelings vary by person, date and context; do not extrapolate from one walk to residents, strangers or future conditions.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day28/prepare_data.py --help
uv run python day28/prepare_data.py
uv run python day28/prepare_data.py --download
uv run python day28/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day28/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Annotations come from actual user observations, not generated example emotions.
- [ ] Consent, sensitive-place handling and subjective/ordinal limitations are clear.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
