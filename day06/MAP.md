# Day 06 — Vintage

**Official challenge date:** November 6, 2026 (`2026-11-06`).  
**Official theme:** Vintage — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Present-day Kyoto streets in a vintage style.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Central Kyoto, bbox 34.99,135.755,35.02,135.78, including a compact street grid near the Kamo River. Use a local metric projection and north-up framing.

## Intended appearance and output

Warm paper, sepia street strokes with a clear hierarchy, sparse red-brown place labels, a restrained neatline and modest compass/scale. A faux engraved title can establish the mood without faking age. Legend distinguishes main streets, minor streets and paths. Title explicitly says “Present-day OSM, vintage graphic style”; never date it as an old survey. Aim for `output/day06-kyoto-vintage.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `osm` — Central Kyoto streets

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; required).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = 34.99,135.755,35.02,135.78. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["highway"](34.99,135.755,35.02,135.78););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Convert OSM highway ways into connected line geometry and retain highway/name/access tags.
2. Clip and project locally; group major streets, residential/service streets and paths without claiming every way is publicly accessible.
3. Design a sepia line hierarchy, paper-like flat background and restrained labels; avoid downloading an unlicensed antique texture.
4. Render a scale bar, category legend and explicit contemporary-data note.

### Interpretation and limitations

Current OSM geometry cannot reconstruct historical Kyoto. Street names/access may be incomplete or outdated; this is not navigation guidance.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day06/prepare_data.py --help
uv run python day06/prepare_data.py
uv run python day06/prepare_data.py --download
uv run python day06/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day06/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Contemporary source date is prominent; vintage refers only to visual treatment.
- [ ] Street hierarchy and label transliteration policy are documented, with no fabricated historical features.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
