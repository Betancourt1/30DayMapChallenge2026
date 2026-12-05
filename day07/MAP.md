# Day 07 — 10 minute map

**Official challenge date:** November 7, 2026 (`2026-11-07`).  
**Official theme:** 10 minute map — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** World silhouettes against one background.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Whole world, using a simple Equal Earth frame centred on Greenwich. Keep the entire silhouette visible and the layout deliberately spare.

## Intended appearance and output

One ink-colored land fill against a single pale background, no texture and no thematic overlay. A compact title and source/timer footer are enough; legend reads “land / ocean background” if needed. Record actual elapsed time visibly. Aim for `output/day07-ten-minute-world.png` made during the timed attempt, not a pre-rendered asset.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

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

1. Before making the attempt, decide what the timer covers: the entire start-to-finish creation of the map, including acquisition/preparation, coding or tool work, layout and export.
2. Start a real timer before the first creation action; acquire or load the raw land input and record whether it was cached.
3. During the timed attempt only, extract/project land, apply the two-color design and add a source/title footer.
4. Stop after the final export; record actual start, finish, elapsed time and any unfinished aspects. If over ten minutes, disclose that rather than relabeling it as compliant.

### Interpretation and limitations

This starter does not start a timer or create a map. Reading the brief is preparation for the challenge, not evidence of compliance; do not exclude creation work from your recorded attempt to meet the limit.

## Special rules and human work

- The official limit is ten minutes for start-to-finish map creation, not merely rendering. Record actual elapsed time; no pre-rendering.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day07/prepare_data.py --help
uv run python day07/prepare_data.py
uv run python day07/prepare_data.py --download
uv run python day07/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day07/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] A real start/finish/elapsed-time record exists and elapsed creation time is at most 10 minutes for a compliant attempt.
- [ ] No pre-rendered map or pre-completed geometry/layout is passed off as the timed work.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
