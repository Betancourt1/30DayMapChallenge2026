# Day 16 — Collaborative map

**Official challenge date:** November 16, 2026 (`2026-11-16`).  
**Official theme:** Collaborative map — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** A Cape Town walk co-designed with another person.

> **Starter only.** No geometry processing, scientific raster processing or rendering
> is done by this kit. `prepare_data.py` lists/caches inputs; `map.py --check` checks
> raw-input structure only. `render(raw_dir, output_dir)` deliberately raises
> `NotImplementedError`. A valid cache is not a completed map or proof of human
> requirements. No final output is included or implied.

## Place and framing

Sea Point promenade, Cape Town, bbox −33.93,18.37,−33.90,18.40. The exact walk and selected landmarks must be chosen with a human collaborator, not invented by the starter.

## Intended appearance and output

A welcoming cream route plate with a teal jointly agreed walking trace and numbered rust observation stops. Use different point outlines or initials only if participants consent to attribution; a text key can credit design/observation roles instead. Legend distinguishes observed stops, jointly agreed route and optional OSM baseline. Aim for `output/day16-cape-town-collaboration.png`.

All output paths above are **targets**, not existing exports. Choose a real
rendering approach during implementation; these entry points use only the Python
standard library and add no mapping dependencies.

## Sources, acquisition and attribution

### `observations` — Human collaborator’s real walk observations

- Source page: <https://www.capetown.gov.za/>
- **Manual input; `url: null`.** No automatic tile/observation acquisition.
- Raw file: `data/raw/collaborative_observations.csv` (csv; required).
- Attribution: User-authored observations; credit participants only with consent.
- Acquisition/limits: Walk or plan with a real human collaborator and record their actual dated observations. Use consented names or pseudonyms in observer; do not fabricate rows. Jointly choose route/story/symbols and record contributions/permission in a collaboration note. The source page is official place context only: the observations themselves must be supplied by people, not downloaded from that website.
- Required CSV headers: `observer`, `label`, `latitude`, `longitude`, `observed_on`, `notes`. Use UTF-8, decimal WGS84 coordinates and a real ISO date/time where applicable; a header-only file is not completed human work.

### `osm` — Optional Sea Point walking baseline

- Source page: <https://www.openstreetmap.org/copyright>
- Explicit acquisition URL: <https://overpass-api.de/api/interpreter>.
- Raw file: `data/raw/osm.json` (overpass; optional; does not block raw-input readiness).
- Attribution: © OpenStreetMap contributors (ODbL).
- Acquisition/limits: POST the bounded query; bbox south,west,north,east = -33.93,18.37,-33.90,18.40. Retain query and retrieval date. Raw elements are not GeoJSON: convert geometry and assemble relation topology during map implementation; absence of mapped features is not evidence of absence.

Bounded Overpass query (bbox order is south, west, north, east):

```overpass
[out:json][timeout:25];(way["highway"~"^(footway|path|pedestrian)$"](-33.93,18.37,-33.90,18.40);nwr["amenity"="bench"](-33.93,18.37,-33.90,18.40););out geom;
```


Raw Overpass `elements` are **not GeoJSON**; see the [shared data/provenance instructions](../README.md#data-and-provenance).

### Provenance and acquisition discipline

See the [shared data/provenance instructions](../README.md#data-and-provenance).
Downloads and manual data live under this day's `data/raw/`; nothing is downloaded automatically.

## Processing and implementation plan

1. Invite a real person, agree public/consent boundaries and write a collaboration note describing each person’s contribution.
2. Collect genuine dated observation rows and jointly choose what to show; review locations for privacy before publishing.
3. If used, convert the optional OSM walking baseline and project in a local metric CRS (UTM zone 34S); manually verify the agreed trace rather than drawing straight lines as a claimed walk.
4. Implement the route/stop layout and have the collaborator review wording, symbol choices and credit before export.

### Interpretation and limitations

The required CSV is a human input, not downloadable data. Store only agreed public observations, coarsen sensitive locations and permit withdrawal. OSM walking features do not establish present access or safe conditions.

## Special rules and human work

- A human friend, colleague or stranger must collaborate. AI does not count as the collaborator; input readiness cannot certify collaboration.

## Run the starter

From the repository root, using the project's Python 3.12/uv environment:

```sh
uv run python day16/prepare_data.py --help
uv run python day16/prepare_data.py
uv run python day16/prepare_data.py --download
uv run python day16/map.py --check
# Only after implementing the rendering hook and satisfying the human work:
uv run python day16/map.py
```

See the [shared starter workflow](../README.md#starter-workflow) for command behavior and troubleshooting.
Missing-required-input and unimplemented-renderer statuses are expected for an unfinished starter; `--check` is not completion.

## Completion checklist

- [ ] Required real inputs are acquired/created, inspected and accompanied by honest provenance; any empty results are reviewed.
- [ ] Implement the concrete processing and rendering work above; raw-input checks alone are not completion.
- [ ] A human collaborator supplied observations and participated in design; their contribution is credited with consent.
- [ ] No home addresses, precise private routines or fabricated observations are exposed.
- [ ] Real output meets the framing, symbol/legend, label and attribution aims; inspect it at export size.
- [ ] Record actual CRS, parameters, snapshot/version, transformations, output filename and any departures from this brief.
