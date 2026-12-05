# 30 Day Map Challenge

**[Índice de mapas recuperados y proyectos por día](INDICE-MAPAS.md)**

A personal collection for the [November 2026 challenge](https://30daymapchallenge.com/2026/).
Project scope lives in [goal-and-requirements.md](goal-and-requirements.md).

## Python environment

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run from
the repository root:

```sh
uv sync --locked
uv run --locked python --version
```

This creates `.venv` with the Python version pinned in `.python-version`.
uv can download that Python version if it is not already installed. To activate
the environment in a shell instead, run `source .venv/bin/activate`.

## Repository status and daily kits

`day01/` through `day30/` correspond to November 1–30. Each day starts from a
standard kit (`MAP.md`, `day.json`, `prepare_data.py`, `map.py`).

- **Completed / recovered projects (18 days):** Days `01`, `02`, `03`, `05`, `09`, `10`, `11`, `12`, `13`, `17`, `18`, `19`, `20`, `22`, `23`, `24`, `25`, and `26` include finished maps, interactive web apps, scripts, and/or processed outputs. See **[INDICE-MAPAS.md](INDICE-MAPAS.md)** for direct links to every deliverable.
- **Starter kits remaining (12 days):** Days `04`, `06`, `07`, `08`, `14`, `15`, `16`, `21`, `27`, `28`, `29`, and `30` remain initial concept briefs and starter hooks (`NotImplementedError` until implemented).

Day 01 includes a built SIC/RNBP library dataset and the selected point-only renderer;
see [day01/DATASET.md](day01/DATASET.md) and [day01/MAP.md](day01/MAP.md).
The selected code and [PNG image](day01/bibliotecas.png) are retained, not
intermediate HTML. Run `day01/map.py` explicitly to
create its standalone HTML/SVG map.

## Starter workflow

For example, for day 1:

```sh
# Read day01/MAP.md before choosing or acquiring data.
uv run --locked python day01/prepare_data.py --help
uv run --locked python day01/prepare_data.py

# Explicitly download one source, or omit --source to acquire supported sources
# for this day. Manual inputs are reported but never fabricated.
uv run --locked python day01/prepare_data.py --download --source libraries

# Day 01's separate offline dataset builder (does not render a map).
uv run --locked python day01/build_dataset.py

# Check local raw inputs without making data requests or rendering a map.
uv run --locked python day01/map.py --check
```

Source listing and script `--help` do not download or create data files. Select
source IDs from `day.json` or the listing. Add `--refresh` to a download command
only when intentionally replacing a cached snapshot. There is no bulk download
across all 30 days, retry loop, or automatic fallback service.

For unfinished days, acquire and inspect inputs, then implement
`render(raw_dir, output_dir)` in `map.py` using `MAP.md`. Until implemented,
the starter hook raises `NotImplementedError`; no placeholder image is emitted.
Day 01 is implemented: it reads the hash-verified processed dataset, does not
need a basemap or original raw cache to draw, and generates HTML only when run:

```sh
uv run --locked python day01/map.py
```

Add mapping dependencies when actually needed with `uv add package-name`, and
commit both `pyproject.toml` and `uv.lock`. Notebook work also requires an
appropriate notebook runtime; none is installed by these starters.

Entry points resolve data paths relative to their own files. From another working
directory, invoke an absolute script path with the repository's `.venv/bin/python`.

### Status and exit codes

- Preparation returns **0** for listing, valid downloads/cache reuse, or clearly
  reported manual-only work; **1** for configuration/acquisition failures.
  Manual-only success does **not** mean inputs are ready.
- `map.py --check` returns **1** for missing/invalid required raw inputs and **0**
  for passing structural checks. Invalid optional inputs are warnings, not blockers.
- Unfinished `map.py` hooks return **2**; missing required inputs fail first with **1**.
  Day 01 returns **0** after rendering or **1** for invalid/missing processed data.
  Invalid CLI arguments return **2**.
- Readiness checks are never proof of scientific correctness, a completed map,
  real observations, or compliance with human/analogue requirements. Empty data
  produces warnings and still requires review.

## Data and provenance

Raw inputs live in `dayNN/data/raw/`. This directory is **ignored by Git** for
large downloaded caches and potentially private observations. Back up important
originals separately; record public source versions/URLs in the day's notes.
Finished maps belong under that day's `output/`, which is not ignored.

For supported explicit downloads, the helper records a sidecar named
`<filename>.provenance.json` containing the original URL, Overpass query if any,
UTC retrieval time, byte size, and SHA-256. It verifies the hash and source before
reusing the cache. Failed downloads do not count as usable data. A failed refresh
preserves the previous cache on ordinary validation/publication failures; heed any
explicit recovery message if filesystem rollback also fails.

Downloads have a **45-second socket timeout** and **64 MiB per-file limit**. ZIP
integrity checks also cap expanded contents at **256 MiB**; files are not extracted
automatically. These are starter safeguards, not a large-dataset ingestion system.
Public endpoints may rate-limit or fail; retry deliberately later rather than
switching services silently.

A source with `url: null` needs manual acquisition or genuine human input. Follow
its `MAP.md` instructions, select a manageable georeferenced raster subset if
needed, and keep honest origin/creation-time, licence/consent, transformation, and
hash/size notes. There is **no manual-file registration command**. Manual files
are structurally checked; the helper neither creates their provenance nor
certifies the truth of observations or their provenance notes.

Input checks are deliberately limited:

- GeoJSON: FeatureCollection/feature-record structure; not full geometry validity.
- Overpass: raw `elements` structure and API-error detection. This is **not
  GeoJSON**; conversion, relation assembly, clipping, topology and feature coverage
  remain map work. Preserve © OpenStreetMap contributors (ODbL) and its licence URL.
- CSV: required headers and consistent row structure; UTF-8 by default, or an
  explicit supported source encoding. Checks do not establish observation truth
  or numeric/coordinate semantics; day-specific builders perform further checks.
- ZIP: bounded archive structure and CRC integrity; not GIS-layer suitability.
- GeoTIFF: TIFF/BigTIFF header only; not CRS, georeferencing, bands, nodata or
  scientific raster validity. Use a real raster tool before analysis.

## Special challenge days

- **Day 7:** Record the actual ten-minute map-making attempt, not just render time.
- **Day 10:** Keep the prompting-only workflow and prompt exchanges; manual code
  edits are not silently treated as compliant.
- **Day 16:** Work with and credit a real human collaborator, with consent.
- **Day 27:** Use a genuinely unfamiliar tool. Folium is only a suggestion if new
  to you, not an automatically installed or mandatory choice.
- **Day 30:** Draw on real paper and photograph/scan the artifact. Python may
  prepare references or document the scan; it cannot digitally substitute for the
  final drawing. An optional-input readiness pass does not complete this day.

## Verification and maintenance

```sh
uv run --locked python -m unittest discover -s tests -v
```

Tests cover all configurations and entry points, offline checks, mocked downloads,
cache/provenance failures, manual inputs, unimplemented hooks and the selected
Day 01 renderer. They do not
claim to validate scientific processing or finished maps. The shared workflow's
boundary and design rationale live in [scripts/SPEC.md](scripts/SPEC.md).
