# Day 09 — Urban-rural

**Official challenge date:** November 9, 2026 (`2026-11-09`).  
**Official theme:** Urban-rural — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Nairobi’s categorical urban–rural edge.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Nairobi and its eastern/southern fringe, target crop 1.45–1.10°S and 36.65–37.10°E. The acquisition is a manually chosen GHSL raster tile/subset, not a guessed direct link.

## Intended appearance and output

A square raster-led plate: warm reds for urban classes, ochre for peri-urban classes, pale greens for rural classes and blue water. Keep original categorical cell boundaries rather than making a smooth heatmap. Legend lists the acquired release’s exact class names/codes and separates no-data. Label Nairobi as orientation, not as a hard administrative edge. Aim for `output/day09-nairobi-edge.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `settlement` — GHSL GHS-SMOD settlement classes, epoch 2020

- Source page: <https://human-settlement.emergency.copernicus.eu/datasets.php>
- **Manual input; `url: null`.** No automatic tile/observation acquisition.
- Raw file: `data/raw/nairobi_smod_2020.tif` (geotiff; required).
- Attribution: European Commission, Joint Research Centre, GHSL; record the exact GHS-SMOD product/release citation, DOI and licence when acquired.
- Acquisition/limits: Manually select the categorical GHS-SMOD settlement-model raster for epoch 2020 covering Nairobi and its peri-urban edge. Supply a georeferenced tile/subset named nairobi_smod_2020.tif. Record release, tile IDs, original URLs, CRS, resolution, no-data code, class dictionary and exact recommended citation/DOI/licence from that release. Do not substitute population counts or interpolate categories.


### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Select GHS-SMOD epoch 2020 and record the exact release citation, DOI, licence and class dictionary before manually saving the required GeoTIFF.
2. Inspect CRS, no-data and category values; crop to Nairobi’s edge in the native grid, preserving categorical values.
3. If reprojection is needed use nearest-neighbor resampling only, with a declared output cell size; do not bilinearly mix settlement codes.
4. Render the class palette and legend with epoch/release/resolution and a no-data key.

### Interpretation and limitations

For the selected product, verify codes against release metadata: commonly 10 water, 11 very-low-density rural, 12 low-density rural, 13 rural cluster, 21 suburban/peri-urban, 22 semi-dense urban cluster, 23 dense urban cluster, 30 urban centre. Do not assume these codes without checking the acquired release. Modelled settlement categories are not zoning, legal boundaries or present-day conditions.

## Special rules and human work

- No additional official special-day constraint; follow the theme and the provenance/coverage requirements above.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day09/prepare_data.py --help
uv run python day09/prepare_data.py
# Manual-only inputs: select/create the files described above; there is no automatic download.
uv run python day09/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day09/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] Epoch 2020, exact product release/citation and native/working resolution are recorded.
- [ ] The legend uses categorical settlement classes, not an invented continuous urbanity/population scale.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
