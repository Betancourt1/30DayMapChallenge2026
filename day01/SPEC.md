---
id: day01-library-dataset
type: module-design
status: draft
title: Day 01 Library Dataset
parent: 30-day-map-challenge
depends-on: [daily-map-starter-workflow]
---

## Responsibility

Day 01 prepares the SIC/RNBP directory for “Una biblioteca, un punto”. It owns
normalization, identity checks, coordinate triage and the auditable mapping
subset. The selected point-only map is implemented in `map.py`; the discarded
alternatives are not retained. The registry is not a census of all Mexican
libraries or proof of current operation; modification dates do not
establish opening or verification dates.

## Boundary and dependencies

Acquisition and hash-verified caching use `daily-map-starter-workflow` with the
explicit legacy CSV encoding in `day.json`. The day-specific builder is offline,
uses only the standard library and never changes the original bytes. Local CSVs
have unknown acquisition history and are not authenticated as SIC downloads.

The day brief owns cartographic intent; the dataset does not encode library
size, circulation or demand. No individual-record lookup, geocoding, coordinate
correction, administrative-boundary validation or final map rendering occurs
in dataset preparation.

The user selected design 05: uniform dark points without land, boundaries,
graticules or insets. The updated style uses a very light neutral gray surface
and local monospaced typography throughout: stronger contrast without changing
the dots or introducing network-dependent fonts. Its renderer depends only on
the standard library and the hash-verified processed dataset; original raw data
is not needed to draw. `--check` retains the separate offline raw-input/provenance contract.

A single rendering implementation is retained, not generated HTML or a
multivariant proposal system. The user-requested PNG is retained as
`day01/bibliotecas.png`; intermediate HTML is temporary. Normal invocation
explicitly creates a standalone HTML/SVG map under
`output/`. Validation precedes publication and atomic replacement preserves a
previous export on ordinary validation/write failures. A valid mapping subset
must be nonempty, match its manifest count, contain unique string IDs and finite
Point coordinates entirely within the frame; nothing is silently clipped.

Copy is limited to a factual title, legend and nonduplicated source/date/count
metadata. The user explicitly removed the final warning line, not attribution
or dates. CRS, licence and operational limitations remain in the documentation;
removing visible copy does not settle them. Narrative copy remains excluded.
The spherical Lambert projection and geographic frame are recorded in MAP.md.

## Invariants

Every parsed source record remains in the audit CSV. Mapping and review subsets
partition that audit; malformed source structure or an empty source aborts
publication. A nonempty source with zero mapping records still produces a full
review audit and an explicit warning, not invented locations. Text identifiers
and postal codes remain strings. Derived text is HTML-unescaped, NFC-normalized
and trimmed; raw coordinate strings are retained alongside numeric values.

Only named records with an ID and finite longitude/latitude within world ranges
and the inclusive envelope [-119, 14, -86, 33.5], excluding (0,0), enter the
mapping subset. The envelope deliberately acts only as a coarse sanity filter,
not territorial certification. Missing or suspect coordinates are separated
rather than repaired, so the source's uncertainty remains visible.

Identical repeated IDs retain the first occurrence in the mapping subset;
conflicting repeated IDs are all separated rather than choosing an arbitrary
winner. Distinct IDs at the same numeric coordinate remain separate features
with a shared-coordinate alert: coincidence does not prove duplicate identity.

GeoJSON uses longitude then latitude under an **unconfirmed WGS84 assumption**;
source CRS metadata and reuse licence remain unverified. “Cartografiable” means
passing automated checks, not verified site accuracy or publication readiness.

The manifest binds source bytes, actual acquisition history when known,
generator, data-output hashes, per-state balances and all coincident groups.
Derived outputs are staged and the manifest is replaced last. This is not an
atomic multi-file transaction: consumers must verify hashes after interrupted
runs. Existing destination aliases are checked by filesystem identity to avoid
overwriting the source on case-insensitive filesystems. Raw caches remain
ignored; derived data stays with the project.
