# Day 08 — Utopia

**Official challenge date:** November 8, 2026 (`2026-11-08`).  
**Official theme:** Utopia — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Greener Amsterdam: an imagined street scenario.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

De Pijp, Amsterdam, bbox 52.348,4.886,52.363,4.906. Use a local metre grid (RD New / EPSG:28992 is suitable). The scenario stays inside this small neighborhood.

## Intended appearance and output

Observed OSM streets and parks form a quiet grey/sage baseline. A separate dashed bright-green proposal layer with leaf-like point symbols shows imagined pocket gardens or street-greening locations. A split legend must say “mapped baseline” versus “fictional proposed scenario — not an adopted plan.” Label only a few real baseline streets and user-authored proposal names. Aim for `output/day08-amsterdam-utopia.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — De Pijp observed mapped baseline

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 52.348,4.886,52.363,4.906. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["highway"](52.348,4.886,52.363,4.906);nwr["leisure"="park"](52.348,4.886,52.363,4.906););out geom;
```

### `scenario` — User-authored fictional greening scenario

- Source page: <https://www.amsterdam.nl/>
- **Manual input; `url: null`.** No automatic tile/observation acquisition.
- Raw file: `data/raw/proposed_greening.csv` (csv; required).
- Attribution: User-authored fictional proposals; not City of Amsterdam plans.
- Acquisition/limits: Author your own explicitly fictional proposal rows within the bbox. proposal describes the imagined intervention and label is its display name. These are not observations or real municipal plans. Record author/date and do not copy unverified plans.
- Required CSV headers: `id`, `latitude`, `longitude`, `proposal`, `label`. Use UTF-8, decimal WGS84 coordinates and a real ISO date/time where applicable; a header-only file is not completed human work.


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert the observed OSM street/park baseline, assembling park relations as needed; retain its retrieval date.
2. Write a real user-authored scenario CSV of proposed point locations and descriptions, with no suggestion that they are approved or existing works.
3. Validate coordinates, project both layers and style observed and imagined geometry separately; do not use proposals to overwrite baseline attributes.
4. Render the neighborhood scenario with a two-part legend and conspicuous fictional-scenario subtitle.

### Interpretation and limitations

The city website is contextual guidance, not evidence that any proposal is official. The design does not assess utilities, land ownership, accessibility, traffic engineering or ecological feasibility.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day08/prepare_data.py --help
uv run python day08/prepare_data.py
uv run python day08/prepare_data.py --download
uv run python day08/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day08/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Every proposal is visibly fictional and separately attributable; no invented real plans.
- [ ] Baseline date, OSM credit and uncertainty about feasibility/property/access are stated.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
