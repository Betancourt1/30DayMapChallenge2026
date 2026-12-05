# Day 30 — Pen & paper

**Official challenge date:** November 30, 2026 (`2026-11-30`).  
**Official theme:** Pen & paper — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** A Lisbon walk, drawn by hand.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Alfama, Lisbon, reference bbox 38.708,-9.138,38.719,-9.125. Choose an actual public walk and personally meaningful landmarks; the final composition may be selectively distorted if you explain it.

## Intended appearance and output

A physical paper map with pencil/ink streets, a rust-colored walked route and green personal landmarks. Hand-letter a title, north cue, approximate-scale note, landmark key and source credit where a reference was used. Leave visible hand-made marks rather than digitally simulating them. Final deliverable is the actual drawing plus a photograph/scan, suggested `output/day30-lisbon-paper.jpg` or `.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Optional Alfama walking reference

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; optional; does not block raw-input readiness).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 38.708,-9.138,38.719,-9.125. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["highway"~"^(footway|path|pedestrian|residential|steps)$"](38.708,-9.138,38.719,-9.125);nwr["tourism"="viewpoint"](38.708,-9.138,38.719,-9.125););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Choose a real walk/landmarks. If using the optional OSM reference, convert walking ways/viewpoints, assemble any relations, clip the Alfama bbox and project to UTM zone 29N for a reference-only sketch; preserve steps/access tags and do not digitally create the final drawing.
2. Close the laptop and draw the final map with pen/pencil on actual paper; add personal landmarks, a route, legend and any reference credit by hand.
3. Photograph or scan the actual artifact with legible detail and preserve the original; record paper size, materials, date and any reference source.
4. Keep documentary framing/cropping honest; do not replace the drawing with a digital renderer or pass a generated paper texture off as an analogue artifact.

### Interpretation and limitations

No source is required for a fully personal drawing. Passing raw-input readiness with no optional data does not complete the day. If OSM informs the final drawing, include © OpenStreetMap contributors and https://www.openstreetmap.org/copyright on the drawing or its accompanying caption. Avoid private routines or identifiable people without consent.

## Special rules and human work

- The final map must be analogue pen-and-paper work. Python may prepare an optional reference but cannot digitally satisfy this prompt; preserve and photograph/scan the real artifact.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day30/prepare_data.py --help
uv run python day30/prepare_data.py
uv run python day30/prepare_data.py --download
uv run python day30/map.py --check
# Only after implementing the hook: prepare references or document a photographed/scanned
# paper artifact; never digitally substitute for the final drawing.
uv run python day30/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] An actual manually drawn paper artifact exists and is photographed/scanned.
- [ ] Materials/date, personal landmark choices and reference credit are recorded; no digital substitute is claimed.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
