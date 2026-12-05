# Day 05 — Senses: Sight

**Official challenge date:** November 5, 2026 (`2026-11-05`).  
**Official theme:** Senses: Sight — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Seeing from Mount Fuji.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Mount Fuji and its surrounding terrain: target crop 35.15–35.55°N, 138.48–138.98°E. Nominal observer at 35.3606°N, 138.7274°E; verify that this lands on the intended summit cell in the acquired DSM.

## Intended appearance and output

Muted green-grey terrain with light contours and a translucent sage overlay only where the calculated line-of-sight model says visible. A rust observer dot anchors the image. Legend distinguishes visible, blocked and no-data/outside model range. Label observer position, 1.7 m height above DSM, 20 km maximum test distance and native/working pixel size. Aim for `output/day05-fuji-viewshed.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `dsm` — Copernicus DEM GLO-30 surface model — Mount Fuji

- Source page: <https://registry.opendata.aws/copernicus-dem/>
- **Manual input; `url: null`.** No automatic tile/observation acquisition.
- Raw file: `data/raw/fuji_dsm.tif` (geotiff; required).
- Attribution: Copernicus DEM; © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018; provided under the Copernicus DEM licence. Preserve the exact tile copyright/licence notice.
- Acquisition/limits: Manually select the GLO-30 GeoTIFF tile(s) covering 35.15–35.55°N, 138.48–138.98°E plus enough buffer for a 20 km sight radius on the registry page. Record exact tile IDs, release, vertical datum, native resolution, original object URLs and licence. Supply a georeferenced subset or mosaic named fuji_dsm.tif; retain originals outside the kit if needed. No guessed tile URLs or automatic large raster downloads. This is a DSM (surface, including vegetation/buildings), not guaranteed bare earth.


### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Manually acquire sufficient GLO-30 tiles, verify their georeferencing, licence and vertical datum, and create fuji_dsm.tif without filling no-data as zero.
2. Reproject/resample to a local metre grid (UTM zone 54N); record interpolation, cell size and any mosaic seams.
3. Implement a viewshed from the verified summit cell: observer 1.7 m above the DSM, target height 0 m above DSM, radius 20 km; initially neglect curvature/refraction and state that assumption.
4. Compute hillshade/contours independently of visibility and mask no-data; render the overlay, observer and model legend.

### Interpretation and limitations

GLO-30 is roughly one-arc-second surface data, not a survey of bare-earth relief. Trees/buildings, observer placement, resolution, haze and unmodeled curvature/refraction affect sight. Visibility is not a safety, trail or tourism guarantee.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day05/prepare_data.py --help
uv run python day05/prepare_data.py
# Manual-only inputs: select/create the files described above; there is no automatic download.
uv run python day05/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day05/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Visibility is calculated rather than painted; model/observer/target assumptions and resolution are printed.
- [ ] DSM surface-versus-bare-earth and atmospheric/curvature limitations accompany the map.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
