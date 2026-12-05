# Day 29 — Raster

**Official challenge date:** November 29, 2026 (`2026-11-29`).  
**Official theme:** Raster — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** An Andean surface-model tile near Cusco.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Cusco and neighboring Andean relief: target crop 13.65–13.35°S, 72.10–71.75°W. Select the GLO-30 tile(s) manually and retain the exact tile/release identifiers.

## Intended appearance and output

A raster-first terrain plate: restrained green-to-ochre elevation tint with a light grey hillshade, leaving no-data transparent/hatched rather than black cliffs. Legend shows metres in the acquired vertical datum and a separate no-data class. Label Cusco only with a verified coordinate/reference; avoid invented trail or archaeological-site labels. Aim for `output/day29-cusco-raster.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `dsm` — Copernicus DEM GLO-30 surface model — Cusco, Peru

- Source page: <https://registry.opendata.aws/copernicus-dem/>
- **Manual input; `url: null`.** No automatic tile/observation acquisition.
- Raw file: `data/raw/cusco_dsm.tif` (geotiff; required).
- Attribution: Copernicus DEM; © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018; provided under the Copernicus DEM licence. Preserve the exact tile copyright/licence notice.
- Acquisition/limits: Manually select the GLO-30 GeoTIFF tile(s) covering 13.65–13.35°S, 72.10–71.75°W on the registry page. Record exact tile IDs, release, vertical datum, native resolution, original object URLs and licence. Supply a georeferenced subset or mosaic named cusco_dsm.tif; retain originals outside the kit if needed. No guessed tile URLs or automatic large raster downloads. This is a DSM (surface, including vegetation/buildings), not guaranteed bare earth.


### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Manually select/acquire GLO-30 tiles and save the required georeferenced subset/mosaic; inspect native cell size, datum, no-data, release and source licence.
2. Reproject to a local metre grid (UTM zone 18S) with a declared working resolution and interpolation; preserve no-data and document any seam handling.
3. Compute slope/aspect and hillshade using a stated illumination model: azimuth 315°, altitude 45°, vertical exaggeration 1 after ensuring x/y/z are all metres.
4. Combine hillshade with an elevation tint, mask invalid pixels and export with datum/resolution/illumination legend.

### Interpretation and limitations

Copernicus GLO-30 is a DSM: vegetation/buildings and acquisition/processing artifacts affect terrain appearance. Relief shading depends on artificial illumination and is not a photograph, slope-hazard model or certainty about archaeological features. No observer/viewshed is assumed here; the model assumption is a synthetic light source at the stated azimuth/altitude.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day29/prepare_data.py --help
uv run python day29/prepare_data.py
# Manual-only inputs: select/create the files described above; there is no automatic download.
uv run python day29/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day29/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Hillshade illumination, units, projection, resolution and no-data policy are recorded.
- [ ] The raster is called a surface model, not guaranteed bare earth; no invented fine relief.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
