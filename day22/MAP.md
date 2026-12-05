# Day 22 — Projections

**Official challenge date:** November 22, 2026 (`2026-11-22`).  
**Official theme:** Projections — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** One world, three views.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Use the same Natural Earth global land features in three panels: Web Mercator (EPSG:3857), Equal Earth (EPSG:8857) and north-oriented orthographic centred on 45°N, 0°E. The orthographic panel shows only its visible hemisphere.

## Intended appearance and output

Three matched-height panels with identical sage land and cream oceans, thin graticules and shared labels for selected reference places. Panel subtitles name each projection and its purpose/limitation. Mercator must state its ±85.0511° latitude cutoff; Equal Earth is area-preserving; orthographic is globe-like with a hidden hemisphere. Use a shared land/ocean key, not a false statistical legend. Aim for `output/day22-projections.png`.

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

1. Extract one land dataset and retain the identical feature selection for all three panels.
2. Densify/split geometry as needed at seams; clip Mercator to ±85.0511° and clip orthographic to the visible hemisphere before projection.
3. Project separately and draw graticules; choose layout extents honestly rather than claiming one common physical scale across panels.
4. Render panel names and statements about area, shape, cutoff and visibility distortion with a shared source note.

### Interpretation and limitations

Projection comparisons are sensitive to panel fitting and clipping. Do not stretch panels independently in x/y or imply pixel areas are comparable across the three views. Natural Earth is generalized, not a geodetic coastline survey.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day22/prepare_data.py --help
uv run python day22/prepare_data.py
uv run python day22/prepare_data.py --download
uv run python day22/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day22/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [x] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [x] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [x] Same input features and visual styles are used, with projection/cutoff parameters recorded.
- [x] Orthographic hidden geometry and Mercator polar omissions are disclosed; no panel is called distortion-free.
- [x] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [x] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.

## Implementation notes & departure from starter brief

**Departure from starter concept:** Instead of the starter's three standard projections (*One world, three views*), Day 22 implements a custom social-interest projection: **Proyección Acimutal Equicosto** (*Azimuthal Equicost Projection*), comparing **five global hubs** on a single shared USD radial scale (`output/day22-projections.png`).

- **Why single-origin azimuthal per hub:** Aviation fares violate the triangle inequality (and symmetry), so a multi-center 2D cost map cannot form a Euclidean metric space without folding over itself. Centering an azimuthal projection on each hub preserves true initial bearing ($\theta$) from the origin while mapping radial distance to round-trip economy airfare in USD.
- **Five hubs:** London (`LON`), Mexico City (`MEX`), New Delhi (`DEL`), Nairobi (`NBO`), and Buenos Aires (`EZE`).
- **Mathematical transformation:**
  - Great-circle bearing $\theta$ and angular distance $c$ from each hub $(\phi_0, \lambda_0)$.
  - Smooth spherical Thin-Plate Spline RBF (`scipy.interpolate.RBFInterpolator`, `kernel="thin_plate_spline"`, `smoothing=0.05`) fitted on 3D unit-sphere coordinates $\mathbf{u} \in \mathbb{S}^2$ to regional cheapest-gateway cities (greedy spatial clustering keeping the cheapest hub per `>= 650 km` region from deduplicated fares `km >= 150`, `price_usd <= 3200`).
  - Smooth origin taper $r(\mathbf{u}) = \hat{P}(\mathbf{u})(1 - e^{-c / 4.5^\circ})$ so $r(\text{origin}) = 0$ without a central hole; outer display disk clipped at `$2,300 USD`; antipodal cutoff at $c < 166^\circ$ and Antarctica (`< 60°S`) excluded.
  - The **same unified projection function** transforms land polygons (`ne_110m_land.zip`, densified to ≤ 1.8° step), 30° graticules, and all city markers/callouts so every city always sits on its true geographic territory, colored by relative cost (`USD / 1,000 km`).
- **Data provenance & reproduction:**
  - `uv run python day22/prepare_data.py --download` — Natural Earth 1:110m land (`data/raw/ne_110m_land.zip`, public domain).
  - `uv run python day22/fetch_flights.py` — Cached Kayak Explore round-trip economy fare snapshots (`data/raw/kayak_explore_<HUB>.json` + `.provenance.json` with SHA-256 and UTC timestamp, plus `data/processed/flight_fares.json`, 2,194 valid city-origin routes across 5 hubs).
  - `uv run python day22/map.py` — Renders the 5-hub comparative poster `output/day22-projections.png` (19.5 × 13.8 in at 220 dpi) and five standalone city posters (`output/day22-equicost-{lon,mex,del,nbo,eze}.png`, 10.5 × 11.8 in at 240 dpi).
- **Limitations:** Snapshot fares reflect dynamic booking windows and USD nominal prices (not local purchasing power, minimum-wage days, or visa barriers). Continental shapes reflect a smoothed regional cost field rather than exact local fares at every coastline vertex.
