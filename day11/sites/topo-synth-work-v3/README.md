# topo synth — Sites deployment

Standalone static deployment of the Day 11 working-copy frontend. The original Python application remains in `day11/`.

Serve `dist/` with a static HTTP server for preview. No dependency installation or build is required. Sites hosting is configured by `.openai/hosting.json`.

See `ACCEPTANCE.md` for scope and the three deliberate hosting adaptations. Audio synthesis and WAV export use the existing browser implementation. Elevation tiles, alternate OpenTopoMap tiles, Nominatim search, fonts, and Leaflet retain the original external providers.
