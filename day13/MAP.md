# Day 13 — Interactions

**Official challenge date:** November 13, 2026 (`2026-11-13`).  
**Official theme:** Interactions — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Approved concept:** Global hazardous and recyclable waste import flows across countries (UN Comtrade 2023: HS 3825, HS 8549, HS 2620, HS 3915).

## Place and framing

Global Robinson / Equal Earth world map (`EPSG:54030` / Robinson) showing international origin-to-destination waste corridors.

## Intended appearance and output

Dark editorial cartography with four separate animated flow-map GIFs (one per waste category) plus a high-resolution static summary PNG for each:

1. `output/day13-hs3825-chemical-waste.gif` (+ `.png`) — **HS 3825:** Chemical, clinical & hazardous wastes
2. `output/day13-hs8549-ewaste.gif` (+ `.png`) — **HS 8549:** Electrical & electronic waste (e-waste)
3. `output/day13-hs2620-metal-residues.gif` (+ `.png`) — **HS 2620:** Metal-bearing slag, ash & residues
4. `output/day13-hs3915-plastic-waste.gif` (+ `.png`) — **HS 3915:** Plastic waste, parings & scrap

Each map animates glowing directional particles traveling along great-circle / curved Bezier arcs from **exporting origin countries** toward the **top importing destination countries**, sized by net weight (tonnes) with a top-importers bar/table inset.

## Sources, acquisition and attribution

- **`countries`** — Natural Earth 110m Admin 0 Countries (`data/raw/ne_110m_admin_0_countries.zip`, Public Domain).
- **`comtrade_{3825,8549,2620,3915}_world`** — UN Comtrade 2023 annual import totals (`flowCode=M`, `partnerCode=0`) via the UN Comtrade public preview API (United Nations).
- **Bilateral partner breakdowns** — `data/raw/comtrade_{3825,8549,2620,3915}_bilateral.csv`, fetched by `day13/fetch_bilateral.py` for the top 15 importing countries of each category (respecting the 500-record preview cap and rate limits).

### Limitations

- UN Comtrade records *reported* legal trade flows by net weight (`netWgt`) and trade value (`primaryValue`); illicit dumping and unreported shipments are not captured.
- Some reporting countries omit `netWgt` for certain sub-flows or report in partner aggregates; bilateral flows focus on the top 15 importing countries per HS code.
- Country centroids represent national-level origin/destination anchors rather than specific ports.

## Run

```sh
uv run --locked python day13/prepare_data.py --download
uv run --locked python day13/fetch_bilateral.py
uv run --locked python day13/map.py --check
uv run --locked python day13/map.py
```

## Completion checklist

- [x] Concept and `day.json` / `MAP.md` updated for global waste import flows.
- [x] Raw world totals, Natural Earth countries, and bilateral partner CSVs downloaded with provenance.
- [x] Animated GIFs and static PNGs rendered and visually inspected for all 4 waste types.
