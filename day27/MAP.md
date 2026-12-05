# Day 27 — New tool

**Official challenge date:** November 27, 2026 (`2026-11-27`).  
**Official theme:** New tool — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Madagascar coastline in a genuinely new tool.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Madagascar and nearby offshore islands, bbox 26–11°S and 42–51°E. Keep the island fully framed; source coastline is linework, not automatically a land polygon.

## Intended appearance and output

Clean ocean-blue frame with a contrasting ivory/teal coastline and a few verified orientation labels. If Folium is genuinely unfamiliar, aim for a self-contained vector-focused `output/day27-madagascar.html` with no automatic basemap tiles (`tiles=None`) and a clear coastline/source key. Otherwise choose another new tool and declare its output format before implementation. No tool is installed by this starter.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `coastline` — Natural Earth Coastline linework, 1:10 million

- Source page: <https://www.naturalearthdata.com/downloads/>
- Explicit acquisition URL: <https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_coastline.zip>.
- Raw file: `data/raw/ne_10m_coastline.zip` (zip; required).
- Attribution: Made with Natural Earth; public-domain data.
- Acquisition/limits: Acquire the official ZIP and retain its companion metadata and shapefile components together when extracting. Record the data version. Generalized cartography is not survey geometry; small local features may be omitted or displaced.


### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Write a learning note naming the chosen tool, why it is genuinely new to you and what you intend to learn; Folium is only a suggestion if unfamiliar.
2. Acquire/extract the coastline and select Madagascar plus consciously included nearby islands; convert/project or transform to the new tool’s supported coordinates.
3. Manually arrange the chosen tool/environment when needed, without implying it is part of the current standard-library starter dependencies.
4. Implement and export the coastline map in that tool, noting what you learned; inspect any external CDN/tile requirements and do not add an unapproved tile service.

### Interpretation and limitations

Natural Earth 1:10m omits fine coastal detail and may omit small offshore islands. Folium is not installed automatically and its HTML may still reference JS/CSS CDNs unless you explicitly package assets; “no basemap tiles” is not a promise of offline HTML.

## Special rules and human work

- Use a tool genuinely new to the maker. Suggest Folium only if unfamiliar; otherwise manually select another genuinely new tool. Input readiness does not verify learning.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day27/prepare_data.py --help
uv run python day27/prepare_data.py
uv run python day27/prepare_data.py --download
uv run python day27/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day27/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] The maker’s learning note establishes genuine newness, not merely a new version of a familiar tool.
- [ ] Chosen-tool output, attribution and any external-resource requirements are recorded; no installation is claimed.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
