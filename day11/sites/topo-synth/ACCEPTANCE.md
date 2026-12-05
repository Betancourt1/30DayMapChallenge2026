# Favicon acceptance contract

- Outcome: replace the generic browser icon for the existing topo synth Site with a readable custom terrain/sound icon, then publish it.
- Scope: Sites project appgprj_6af54f4d2738819195c23a912d187d8d; live `/` head metadata and new favicon assets; current source baseline 79962b4341fafb7d65c931da71e70b5d7bec42d9, not a historical restoration.
- Appearance: dark rounded tile, orange terrain/waveform stroke and cream route endpoints consistent with the existing UI; clear at 16 and 32 px.
- Unchanged: app HTML body, CSS, JavaScript, presets, Python originals, parent history, current public audience, Site identity and URL.
- Authorized mutations: refresh this Site's source credential; official helper open/fetch (fast-forward only if needed); edit the Sites source favicon assets and head links plus this acceptance document; official helper commit/non-force push only this nested Site repo; package exact source, save and deploy it using public-audience operations. No parent-repo commit/push or access change.
- Validation: SVG/XML and PNG/ICO readability, exact scoped diff, local rendering/icon inspection, remote head equals committed state, saved version provenance, live asset/hash/head checks and browser tab icon inspection when available.
- Independent read-only auditor must approve final diff and exact commit/push/save/deploy sequence before publication, then verify observed production state afterward.
