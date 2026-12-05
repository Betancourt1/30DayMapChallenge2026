# Day 12 — Power

**Official challenge date:** November 12, 2026 (`2026-11-12`).  
**Official theme:** Power — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Out of sight — global area density of military, prison, diplomatic, and gated-residential land across four spatial granularities.

## Place and framing

Global inhabited continents (Natural Earth 1:110m Admin 0 Countries, excluding Antarctica), projected in **Equal Earth (`EPSG:8857`)** for accurate equal-area aggregation.

## Intended appearance and output

Dark cartographic heatmap comparing **four global spatial granularities** of "out-of-sight" land (OSM `landuse=military`, `amenity=prison`, `diplomatic=*`/`amenity=embassy`, and `residential=gated`):
1. **Countries** (Natural Earth Admin 0, `% of country area out of sight`)
2. **Coarse Global Hexbin (600 km spacing)**
3. **Medium Global Hexbin (300 km spacing)**
4. **Fine Global Hexbin (120 km spacing)**

Target outputs under `output/`:
- `output/day12-world-invisibility-granularities.png` (4-panel granularity comparison)
- `output/day12-world-invisibility-hex300km.png` (standalone 300 km hexbin plate)
- `output/day12-world-invisibility-countries.png` (standalone country choropleth plate)

## Sources, acquisition and attribution

### `countries` — Natural Earth Country polygons, 1:110 million

- Source page: <https://www.naturalearthdata.com/downloads/>
- Explicit acquisition URL: <https://naturalearth.s3.amazonaws.com/110m_cultural/ne_110m_admin_0_countries.zip>
- Raw file: `data/raw/ne_110m_admin_0_countries.zip` (zip; required).
- Attribution: Made with Natural Earth; public-domain data.

### `global_military` — QLever OSM Planet global military landuse polygons

- Source page: <https://qlever.cs.uni-freiburg.de/osm-planet>
- Raw file: `data/raw/global_military.csv` (csv; required).
- Attribution: © OpenStreetMap contributors (ODbL, <https://opendatacommons.org/licenses/odbl/>); queried via QLever OSM Planet.

### `global_prisons` — QLever OSM Planet global prison polygons

- Source page: <https://qlever.cs.uni-freiburg.de/osm-planet>
- Raw file: `data/raw/global_prisons.csv` (csv; required).
- Attribution: © OpenStreetMap contributors (ODbL, <https://opendatacommons.org/licenses/odbl/>); queried via QLever OSM Planet.

### `global_diplomatic` — QLever OSM Planet global diplomatic & embassy polygons

- Source page: <https://qlever.cs.uni-freiburg.de/osm-planet>
- Raw file: `data/raw/global_diplomatic.csv` (csv; required).
- Attribution: © OpenStreetMap contributors (ODbL, <https://opendatacommons.org/licenses/odbl/>); queried via QLever OSM Planet.

### `global_gated` — QLever OSM Planet global gated residential polygons

- Source page: <https://qlever.cs.uni-freiburg.de/osm-planet>
- Raw file: `data/raw/global_gated.csv` (csv; required).
- Attribution: © OpenStreetMap contributors (ODbL, <https://opendatacommons.org/licenses/odbl/>); queried via QLever OSM Planet.

## Processing and implementation plan

1. Load Natural Earth 1:110m countries (excluding Antarctica) and project to `EPSG:8857`.
2. Load and deduplicate global OSM polygon areas ($\text{m}^2$) and centroids across military, prison, diplomatic, and gated-residential categories.
3. Aggregate out-of-sight area (`% of land area`) across Countries, 600 km hexbin, 300 km hexbin, and 120 km hexbin.
4. Render the multi-granularity comparison sheet and standalone plates with ODbL/Natural Earth attribution and explicit OSM completeness caveats.

### Interpretation and limitations

- OpenStreetMap coverage of military bases, prisons, embassies, and gated communities varies dramatically by country and region; low values in parts of the world can reflect **unmapped secrecy** (less OSM visibility) rather than fewer restricted zones.
- Centroid-based aggregation assigns each polygon's full `osm2rdf:area` to the country or hexbin containing its centroid.

## Completion checklist

- [x] Concept scaled to the world across four granularities.
- [x] Required real inputs are acquired, inspected, and accompanied by honest provenance.
- [x] Implement processing and multi-granularity rendering in `day12/map.py`.
- [x] Inspect rendered outputs at export size and compare granularities.
