# Day 14 — Borgesian map

**Official challenge date:** November 14, 2026 (`2026-11-14`).  
**Official theme:** Borgesian map — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** One San Francisco block, observed in detail.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

A deliberately tiny Mission District study window near Valencia/Lexington and 18th/19th Streets: bbox 37.7602,-122.4217,37.7617,-122.4201 (about 170 × 140 m). Verify the street/block edges on site; this is a clipped study window, not a cadastral parcel claim. Project locally (UTM zone 10N).

## Intended appearance and output

Large-scale portrait plan, target around 1:500 when printed at the stated paper size, with fine building outlines, sidewalk/public-space observations and numbered detail callouts. Grey built form, warm-white streets, green vegetation observations and rust observation points. Legend separates OSM geometry, observed detail and unknown/unvisited areas. Label the actual paper size and scale after export; never claim 1:1 or perfect completeness. Aim for `output/day14-sf-block.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Small San Francisco block baseline

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 37.7602,-122.4217,37.7617,-122.4201. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["building"](37.7602,-122.4217,37.7617,-122.4201);relation["building"](37.7602,-122.4217,37.7617,-122.4201);way["highway"](37.7602,-122.4217,37.7617,-122.4201);nwr["amenity"="bench"](37.7602,-122.4217,37.7617,-122.4201);nwr["natural"="tree"](37.7602,-122.4217,37.7617,-122.4201););out geom;
```

### `observations` — Required public-space field observations

- Source page: <https://www.sf.gov/>
- **Manual input; `url: null`.** No automatic tile/observation acquisition.
- Raw file: `data/raw/block_observations.csv` (csv; required).
- Attribution: User-authored observations; credit participants only with consent.
- Acquisition/limits: Conduct a real field visit to the public-space study window; record dated observations, positional uncertainty and inaccessible/unvisited areas. No fabricated rows, faces, private interiors or household identifiers. Obtain consent for identifiable contributions. The source page is official place context only: the observations themselves must be supplied by people, not downloaded from that website.
- Required CSV headers: `id`, `latitude`, `longitude`, `feature`, `observed_on`, `notes`. Use UTF-8, decimal WGS84 coordinates and a real ISO date/time where applicable; a header-only file is not completed human work.


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Acquire and convert the tiny OSM baseline; assemble building relations and retain missing/unmapped spaces as unknown.
2. Visit the block and create the required dated observation CSV from public, permitted viewpoints; record coverage gaps and location uncertainty.
3. Project to metres, reconcile observed details with baseline geometry without pretending either is a survey, and design numbered callouts.
4. Implement a printable layout, measure actual scale at its stated paper size, and include an observed/unobserved coverage key.

### Interpretation and limitations

OSM detail alone cannot satisfy the observation requirement. Do not enter private property, photograph people without appropriate consent, or publish sensitive doorway/resident information. A high-detail graphic is still selective and generalized.

## Special rules and human work

- The Borgesian theme invites detail, not a false claim of perfect completeness. Real field observation is required for this chosen concept.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day14/prepare_data.py --help
uv run python day14/prepare_data.py
uv run python day14/prepare_data.py --download
uv run python day14/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day14/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Actual field observations and date exist; uncertainty, privacy and coverage gaps are recorded.
- [ ] Printed scale is measured, not assumed; no 1:1, exhaustive inventory or cadastral accuracy claim.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
