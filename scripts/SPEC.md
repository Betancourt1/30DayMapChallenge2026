---
id: daily-map-starter-workflow
type: module-design
status: draft
title: Daily Map Starter Workflow
parent: 30-day-map-challenge
---

## Responsibility

Implement the common acquisition and raw-input checking contract for the 30
November 2026 kits. This is a starter workflow, not a GIS engine or a completed
map generator. Operational commands and input-format limits live in the root
README; individual `MAP.md` files own visual intent, scientific assumptions,
source interpretation and completion criteria.

## Boundary and dependencies

Starter entry points depend on the shared helper and their local `day.json`.
The helper depends only on the Python standard library, declarative source
settings and explicitly requested public endpoints. It never imports a daily
renderer; starter entry points pass their local render hook in. Implemented
days may own normal rendering invocation while retaining shared acquisition and
offline raw checks. This keeps common network/error handling separate from each
map's data-processing and rendering needs.

`day.json` owns machine-readable acquisition settings and a processing outline;
it is not executable map logic. Configurations require a matching day/date,
source IDs, source/attribution instructions and supported raw formats. Source
filenames use portable lowercase ASCII basenames and cannot overlap each other
or any generated provenance filename. Restricting the namespace prevents both
path escapes and destructive aliases on case-insensitive filesystems. CSV sources
may declare a supported explicit encoding (UTF-8, UTF-8 with BOM, cp1252 or
Latin-1); UTF-8 with BOM support remains the default. Decoding is strict and
never rewrites cached bytes. This permits legacy public directories without
silently damaging names or changing the interpretation of other daily inputs.

Map-specific filtering, reprojection, geometry conversion, relation assembly,
scientific raster processing, layout and export belong in daily work. They must
not leak into the common acquisition layer. No mapping or notebook dependencies
are installed by the starter workflow.

## Acquisition and cache integrity

Listing, help and raw-input checking make no data requests or output directories.
Only explicit preparation downloads access public HTTPS sources, with no
embedded credentials, automatic fallback service, retry loop or cross-day bulk
acquisition. Bounded Overpass requests retain their query; large raster selection
and human observations remain explicit manual work. This avoids hidden network
costs and fabricated or unreviewed scientific inputs.

Raw inputs and provenance sidecars stay under each day's ignored `data/raw/`.
Downloaded provenance records the original URL/query, UTC retrieval time, size
and SHA-256. Cache reuse requires source identity, hash and structural checks;
changed or damaged caches require deliberate refresh rather than silent reuse.

A new response is size-bounded, staged and validated before publication. Data and
metadata each use atomic replacement; failure publishing metadata rolls data
back to the previous snapshot, or removes new unpaired data if none existed.
If rollback itself fails, preserve the recovery copy and report its path rather
than silently discarding it. This protects prior snapshots from ordinary I/O
failures; it is not a multi-process transaction or a crash-recovery journal.
Run acquisition serially within a given day.

## Readiness is not completion

Missing or invalid required raw inputs block readiness. Missing or invalid
optional inputs are reported without blocking. Empty feature/observation sets
produce explicit warnings. Checks establish only the format-specific raw
structure described in the README, not geographic correctness, scientific
validity or the truth of observations. Manually supplied inputs have no fabricated
automatic acquisition history; their provenance remains the maker's responsibility.

Unimplemented starter hooks fail clearly after input checks instead of emitting
a dummy map. Implemented daily renderers own validation of their processed data
and exports; a raw-input readiness pass never certifies rendering or geography.
Day 30 may pass raw-input checks without an optional reference, but its final
artifact must still be hand-drawn and photographed/scanned. Other special-day
requirements remain human-verifiable checks in the relevant brief, not assertions
that a successful CLI exit can certify.

