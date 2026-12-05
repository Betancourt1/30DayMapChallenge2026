# Day 17 — Light & dark

**Official challenge date:** November 17, 2026 (`2026-11-17`).  
**Official theme:** Light & dark — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Earthquakes after dark: luminous symbols, not night lights.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Global frame with a Pacific-centred seam, using a world projection that keeps the Ring of Fire legible. The dark styling is metaphorical, not a claim that events occurred at night.

## Intended appearance and output

Near-black ocean and dim slate land, with warm-white cores and subdued amber outer glow for earthquake points. Use a declared magnitude-derived core-area index max(magnitude, 0)² and explain that glow is purely decorative. Label only selected large events. Legend includes size examples, missing magnitude and a note “visual light/dark treatment — not satellite night lights.” Aim for `output/day17-earthquakes-dark.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `earthquakes` — USGS past-month earthquake feed

- Source page: <https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php>
- Explicit acquisition URL: <https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_month.geojson>.
- Raw file: `data/raw/earthquakes.geojson` (geojson; required).
- Attribution: USGS Earthquake Hazards Program; preserve snapshot retrieval date.
- Acquisition/limits: Cache the moving past-month snapshot. Record UTC retrieval time and actual minimum/maximum event times; this is not a fixed November 2026 dataset. Retain event identifiers and magnitude type; a later refresh changes the sample.

### `land` — Natural Earth World land, 1:110 million

- Source page: <https://www.naturalearthdata.com/downloads/>
- Explicit acquisition URL: <https://naturalearth.s3.amazonaws.com/110m_physical/ne_110m_land.zip>.
- Raw file: `data/raw/ne_110m_land.zip` (zip; required).
- Attribution: Made with Natural Earth; public-domain data.
- Acquisition/limits: Acquire the official ZIP and retain its companion metadata and shapefile components together when extracting. Record the data version. Generalized cartography is not survey geometry; small local features may be omitted or displaced.


### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Read the moving USGS snapshot, validate/deduplicate point events and derive actual UTC event-time range.
2. Keep magnitude types and unknown values; choose the stated core-area scale and a separate missing-value symbol.
3. Extract/project land and events with seam handling; implement glow as a styling layer without altering event counts or positions.
4. Render a dark poster with readable legend/labels and explicit snapshot dates, not an inferred nighttime classification.

### Interpretation and limitations

The rolling feed is not a fixed November 2026 sample and can revise events. Different magnitude types and detection thresholds limit comparisons; decorative glow carries no additional measurement.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day17/prepare_data.py --help
uv run python day17/prepare_data.py
uv run python day17/prepare_data.py --download
uv run python day17/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day17/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Actual retrieval and event-time bounds are shown, not “November earthquakes” without evidence.
- [ ] No night-lights, nighttime occurrence or seismic-energy claims arise from the luminous treatment.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
