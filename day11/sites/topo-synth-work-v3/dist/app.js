/**
 * topo synth — topographic synthesizer (Day 11: Senses: Sound)
 * Interactive global topographic map, route tracer, elevation profiler & 48 kHz DSP synthesizer.
 */

(() => {
  "use strict";

  const SAMPLE_RATE = 48000;
  const mobileLayout = window.matchMedia("(max-width: 760px), (max-width: 960px) and (max-height: 600px) and (pointer: coarse)");
  const synthDefaults = { alt: 0.58, pend: 0.46, rug: 0.38, spd: 0.50, exc: 0.62 };

  // Musical scales in semitone offsets from root
  const SCALES = {
    "A min": { rootMidi: 45, intervals: [0, 2, 3, 5, 7, 8, 10] },      // A2 Aeolian
    "D dor": { rootMidi: 50, intervals: [0, 2, 3, 5, 7, 9, 10] },      // D3 Dorian
    "E phry": { rootMidi: 40, intervals: [0, 1, 3, 5, 7, 8, 10] },     // E2 Phrygian
    "C maj": { rootMidi: 48, intervals: [0, 2, 4, 5, 7, 9, 11] },      // C3 Ionian
    "G pent": { rootMidi: 43, intervals: [0, 2, 4, 7, 9] },            // G2 Major Pentatonic
    "Continuous": { rootMidi: 45, intervals: null },
  };

  // Built-in fallback presets (also fetched from presets.json)
  const DEFAULT_PRESETS = [
    {
      id: "gdl",
      code: "GDL",
      name: "Guadalajara: Sierra de Cerro Viejo — Cumbre Norte",
      region: "Jalisco, México",
      center: [20.376, -103.447],
      display_coords: "GDL — 20.677° N, 103.347° W",
      zoom: 13,
      coordinates: [
        [-103.481, 20.352],
        [-103.475, 20.365],
        [-103.469, 20.376],
        [-103.460, 20.391],
        [-103.448, 20.391],
        [-103.437, 20.389],
        [-103.426, 20.385],
        [-103.413, 20.382],
      ],
    },
    {
      id: "teide",
      code: "TFS",
      name: "El Teide: Del Océano a la Caldera y la Cumbre",
      region: "Tenerife, Islas Canarias, España",
      center: [28.272, -16.642],
      display_coords: "TFS — 28.272° N, 16.642° W",
      zoom: 11,
      coordinates: [
        [-16.550, 28.415],
        [-16.575, 28.360],
        [-16.605, 28.305],
        [-16.642, 28.272],
        [-16.685, 28.200],
        [-16.717, 28.052],
      ],
    },
    {
      id: "grand_canyon",
      code: "GCN",
      name: "Gran Cañón del Colorado: North Rim a South Rim",
      region: "Arizona, Estados Unidos",
      center: [36.125, -112.095],
      display_coords: "GCN — 36.107° N, 112.090° W",
      zoom: 12,
      coordinates: [
        [-112.052, 36.213],
        [-112.091, 36.140],
        [-112.090, 36.100],
        [-112.095, 36.080],
        [-112.143, 36.058],
      ],
    },
    {
      id: "fuji",
      code: "FUJ",
      name: "Monte Fuji: De la Bahía de Suruga al Cráter",
      region: "Honshu, Japón",
      center: [35.360, 138.727],
      display_coords: "FUJ — 35.360° N, 138.727° E",
      zoom: 11,
      coordinates: [
        [138.650, 35.150],
        [138.685, 35.250],
        [138.727, 35.360],
        [138.765, 35.450],
      ],
    },
    {
      id: "ordesa",
      code: "ORD",
      name: "Pirineos: Cañón de Añisclo y Monte Perdido",
      region: "Huesca, Pirineo Aragonés, España",
      center: [42.655, 0.005],
      display_coords: "ORD — 42.675° N, 0.034° E",
      zoom: 12,
      coordinates: [
        [0.055, 42.560],
        [0.045, 42.630],
        [0.034, 42.675],
        [-0.055, 42.655],
        [-0.100, 42.625],
      ],
    },
    {
      id: "popocatepetl",
      code: "POP",
      name: "Eje Neovolcánico: Paso de Cortés y Popocatépetl",
      region: "Puebla / Estado de México, México",
      center: [19.045, -98.640],
      display_coords: "POP — 19.022° N, 98.627° W",
      zoom: 11,
      coordinates: [
        [-98.765, 19.125],
        [-98.647, 19.087],
        [-98.627, 19.022],
        [-98.540, 18.960],
      ],
    },
    {
      id: "matterhorn",
      code: "ZMT",
      name: "Alpes Peninos: Zermatt al Cervino (Matterhorn)",
      region: "Valais, Suiza / Italia",
      center: [45.988, 7.695],
      display_coords: "ZMT — 45.976° N, 7.658° E",
      zoom: 12,
      coordinates: [
        [7.749, 46.020],
        [7.715, 45.995],
        [7.676, 45.982],
        [7.658, 45.976],
        [7.625, 45.945],
      ],
    },
  ];

  // Application State
  const state = {
    presets: [...DEFAULT_PRESETS],
    currentPresetIndex: 0,
    regionCode: "GDL",
    activeTool: "freehand", // 'pan' | 'freehand' | 'polyline'
    mapStyle: "litho",      // 'litho' | 'topo' | 'relief'
    routeWaypoints: [],     // [[lon, lat], ...]
    isDrawingFreehand: false,
    freehandTempLatLngs: [],
    profile: {
      distances_km: [],
      elevations_m: [],
      lats: [],
      lons: [],
      slopes_deg: [],
      roughness: [],
      total_distance_km: 12.4,
      elevation_gain_m: 756,
    },
    metrics: {
      min_elevation_m: 1624,
      max_elevation_m: 2380,
      elevation_gain_m: 756,
      total_distance_km: 12.4,
      estimated_bpm: 74,
      musical_key: "A min",
      sample_rate_khz: 48,
    },
    synthParams: {
      alt: 0.58,
      pend: 0.46,
      rug: 0.38,
      spd: 0.50,
      exc: 0.62,
      scale: "A min",
      engine: "poly_fm",
    },
    // Audio playback state
    audioCtx: null,
    audioBuffer: null,
    audioDataFloat: null,
    sourceNode: null,
    gainNode: null,
    audioNodes: {
      initialized: false,
      fmPeaking: null,
      highShelf: null,
      toneFilter: null,
      driveGain: null,
      delay: null,
      delayFeedback: null,
      delayMix: null,
      masterGain: null,
    },
    isPlaying: false,
    isLooping: true,
    playheadProgress: 0.35, // [0, 1]
    playbackDurationSec: 9.5,
    displayDurationSec: 158, // 02:38 aesthetic route time scaled by distance/speed
    playStartTimestamp: 0,
    playStartOffsetProgress: 0,
    rafId: null,
    // Client-side decoded DEM tile cache: key `${z}_${x}_${y}` -> Float32Array(256*256)
    demTileCache: new Map(),
  };

  // ============================================================================
  // 1. REAL-TIME TERRARIUM HILLSHADE & CONTOUR MAP LAYER (GLOBAL AT ANY ZOOM)
  // ============================================================================
  function decodeTerrariumPixel(r, g, b) {
    return (r * 256.0 + g + b / 256.0) - 32768.0;
  }

  function createTopoLithoLayer() {
    const TopoLayer = L.GridLayer.extend({
      createTile: function (coords, done) {
        const tile = document.createElement("canvas");
        tile.width = 256;
        tile.height = 256;
        const ctx = tile.getContext("2d");

        const z = coords.z;
        const nTiles = 1 << z;
        const x = ((coords.x % nTiles) + nTiles) % nTiles;
        const y = Math.max(0, Math.min(nTiles - 1, coords.y));
        // Terrarium max zoom is 15; if user zooms deeper, overzoom from z=14
        const demZ = Math.min(z, 14);
        const scaleShift = z - demZ;
        const demX = x >> scaleShift;
        const demY = y >> scaleShift;

        const subSize = 256 >> scaleShift;
        const offsetX = (x - (demX << scaleShift)) * subSize;
        const offsetY = (y - (demY << scaleShift)) * subSize;

        loadDemTileGrid(demZ, demX, demY)
          .then((elevGrid) => {
            renderLithoTile(ctx, elevGrid, z, offsetX, offsetY, subSize);
            done(null, tile);
          })
          .catch(() => {
            ctx.fillStyle = "#EAE6DC";
            ctx.fillRect(0, 0, 256, 256);
            done(null, tile);
          });

        return tile;
      },
    });
    return new TopoLayer({ tileSize: 256, maxZoom: 18, minZoom: 2 });
  }

  function loadDemTileGrid(z, x, y) {
    const key = `${z}_${x}_${y}`;
    if (state.demTileCache.has(key)) {
      return Promise.resolve(state.demTileCache.get(key));
    }

    return new Promise((resolve, reject) => {
      const img = new Image();
      img.crossOrigin = "anonymous";

      img.onload = () => {
        try {
          const off = document.createElement("canvas");
          off.width = 256;
          off.height = 256;
          const octx = off.getContext("2d");
          octx.drawImage(img, 0, 0, 256, 256);
          const rgba = octx.getImageData(0, 0, 256, 256).data;
          const grid = new Float32Array(256 * 256);
          for (let i = 0, p = 0; i < grid.length; i++, p += 4) {
            grid[i] = decodeTerrariumPixel(rgba[p], rgba[p + 1], rgba[p + 2]);
          }
          if (state.demTileCache.size > 180) {
            const oldestKey = state.demTileCache.keys().next().value;
            state.demTileCache.delete(oldestKey);
          }
          state.demTileCache.set(key, grid);
          resolve(grid);
        } catch (err) {
          reject(err);
        }
      };

      img.onerror = () => reject(new Error("Tile load failed"));

      // Use the same public Terrarium source as the local frontend.
      img.src = `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/${z}/${x}/${y}.png`;
    });
  }

  /**
   * Renders monochrome shaded relief + topographic contour lines matching the reference image.
   */
  function renderLithoTile(ctx, elevGrid, zoom, offsetX, offsetY, subSize) {
    const imgData = ctx.createImageData(256, 256);
    const out = imgData.data;

    // Choose contour interval based on zoom level
    let minorStep = 25;
    if (zoom <= 6) minorStep = 250;
    else if (zoom <= 8) minorStep = 120;
    else if (zoom <= 10) minorStep = 60;
    else if (zoom <= 12) minorStep = 30;
    else if (zoom === 13) minorStep = 20;
    else minorStep = 12;
    const majorStep = minorStep * 5;

    // Pixel ground resolution approximation for hillshade z-factor
    const cellMeters = (40075016.686 / (256 * Math.pow(2, Math.min(zoom, 14)))) * 0.85;
    const zExaggeration = zoom < 9 ? 3.2 : 2.1;

    // NW Sun vector (azimuth 315 deg, altitude 43 deg)
    const lx = -0.515;
    const ly = -0.515;
    const lz = 0.685;

    const showContours = state.mapStyle !== "relief";

    for (let py = 0; py < 256; py++) {
      const gy = Math.min(254, Math.max(1, Math.floor(offsetY + (py / 256) * subSize)));
      for (let px = 0; px < 256; px++) {
        const gx = Math.min(254, Math.max(1, Math.floor(offsetX + (px / 256) * subSize)));
        const idx = gy * 256 + gx;
        const eCenter = elevGrid[idx];

        const idxOut = (py * 256 + px) * 4;

        // Water / Sea level check
        if (eCenter <= 0.1) {
          out[idxOut] = 223;
          out[idxOut + 1] = 226;
          out[idxOut + 2] = 228;
          out[idxOut + 3] = 255;
          continue;
        }

        const eLeft = elevGrid[idx - 1];
        const eRight = elevGrid[idx + 1];
        const eUp = elevGrid[idx - 256];
        const eDown = elevGrid[idx + 256];

        const dzdx = ((eRight - eLeft) * zExaggeration) / (2.0 * cellMeters);
        const dzdy = ((eDown - eUp) * zExaggeration) / (2.0 * cellMeters);

        // Surface normal (-dzdx, -dzdy, 1) normalized
        const norm = Math.sqrt(dzdx * dzdx + dzdy * dzdy + 1.0);
        const shade = Math.max(0.0, (-dzdx * lx - dzdy * ly + lz) / norm);

        // Warm off-white paper to charcoal shadow ramp matching screenshot
        const curve = Math.pow(shade, 0.88);
        let r = Math.round(115 + curve * 135);
        let g = Math.round(113 + curve * 134);
        let b = Math.round(108 + curve * 129);

        // Subtle cool alpine tint near high peaks
        if (eCenter > 2250) {
          const alpine = Math.min(1, (eCenter - 2250) / 1200);
          r = Math.round(r * (1 - 0.04 * alpine));
          b = Math.round(Math.min(255, b + 8 * alpine));
        }

        // Contour line detection (marching threshold crossing)
        if (showContours) {
          const cMajor0 = Math.floor(eCenter / majorStep);
          const cMajorR = Math.floor(eRight / majorStep);
          const cMajorD = Math.floor(eDown / majorStep);

          if (cMajor0 !== cMajorR || cMajor0 !== cMajorD) {
            // Bold index contour
            r = Math.round(r * 0.42);
            g = Math.round(g * 0.41);
            b = Math.round(b * 0.39);
          } else {
            const cMinor0 = Math.floor(eCenter / minorStep);
            const cMinorR = Math.floor(eRight / minorStep);
            const cMinorD = Math.floor(eDown / minorStep);
            if (cMinor0 !== cMinorR || cMinor0 !== cMinorD) {
              // Intermediate contour line
              r = Math.round(r * 0.67);
              g = Math.round(g * 0.66);
              b = Math.round(b * 0.64);
            }
          }
        }

        out[idxOut] = r;
        out[idxOut + 1] = g;
        out[idxOut + 2] = b;
        out[idxOut + 3] = 255;
      }
    }

    ctx.putImageData(imgData, 0, 0);
  }

  // ============================================================================
  // 2. MAP INITIALIZATION & INTERACTION
  // ============================================================================
  let map;
  let lithoLayer;
  let openTopoLayer;
  let routePolylineCasing;
  let routePolylineMain;
  let startMarker;
  let endMarker;
  let playheadMarker;
  let vertexMarkers = [];
  let hintTimer = null;

  function showMapHint(msg) {
    const hintEl = document.getElementById("map-hint-badge");
    if (!hintEl) return;
    hintEl.textContent = msg;
    hintEl.classList.add("visible");
    if (hintTimer) clearTimeout(hintTimer);
    hintTimer = setTimeout(() => {
      hintEl.classList.remove("visible");
    }, 3200);
  }

  function initMap() {
    const initialPreset = state.presets[0];
    map = L.map("map", {
      center: initialPreset.center,
      zoom: initialPreset.zoom,
      zoomControl: false,
      attributionControl: false,
    });

    L.control.zoom({ position: "topright" }).addTo(map);

    // Custom Lithographic DEM Hillshade + Contour Layer (100% watermark-free global elevation)
    lithoLayer = createTopoLithoLayer();
    lithoLayer.addTo(map);

    // Optional OpenTopoMap layer (for 'topo' style with full labels/roads)
    openTopoLayer = L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", {
      maxZoom: 17,
      opacity: 0.42,
    });

    map.on("move zoom", () => {
      updateHeaderCoordinates();
      updateMapScaleBar();
    });

    setupMapDrawingInteractions();
    updateMapScaleBar();
  }

  function setMapStyle(styleName) {
    state.mapStyle = styleName;
    document.querySelectorAll(".btn-layer").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.style === styleName);
    });

    if (styleName === "topo") {
      if (!map.hasLayer(openTopoLayer)) openTopoLayer.addTo(map);
      openTopoLayer.setOpacity(0.55);
    } else {
      if (map.hasLayer(openTopoLayer)) map.removeLayer(openTopoLayer);
    }
    lithoLayer.redraw();
  }

  function updateHeaderCoordinates() {
    if (!map) return;
    const c = map.getCenter();
    const latDir = c.lat >= 0 ? "N" : "S";
    const lonDir = c.lng >= 0 ? "E" : "W";
    const latStr = `${Math.abs(c.lat).toFixed(3)}° ${latDir}`;
    const lonStr = `${Math.abs(c.lng).toFixed(3)}° ${lonDir}`;
    const textEl = document.getElementById("coord-readout-text");
    if (textEl) {
      textEl.textContent = `${state.regionCode} — ${latStr}, ${lonStr}`;
    }
  }

  function updateMapScaleBar() {
    if (!map) return;
    const center = map.getCenter();
    const zoom = map.getZoom();
    // Meters per pixel at current latitude
    const metersPerPx =
      (156543.03392 * Math.cos((center.lat * Math.PI) / 180)) / Math.pow(2, zoom);
    const targetMeters = metersPerPx * 68;

    const niceSteps = [
      50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000, 500000,
    ];
    let chosen = niceSteps[0];
    for (const s of niceSteps) {
      if (s <= targetMeters * 1.35) chosen = s;
    }

    const barPx = Math.max(42, Math.min(110, Math.round(chosen / metersPerPx)));
    const labelEl = document.getElementById("scale-label");
    const lineEl = document.getElementById("scale-bar-line");
    if (labelEl && lineEl) {
      labelEl.textContent = chosen >= 1000 ? `${chosen / 1000} km` : `${chosen} m`;
      lineEl.style.width = `${barPx}px`;
    }
  }

  // ============================================================================
  // 3. ROUTE DRAWING & GEODESIC SAMPLING
  // ============================================================================
  function selectTool(toolName) {
    if (toolName === "search") {
      const searchInput = document.getElementById("map-search-input");
      const dropdown = document.getElementById("map-search-dropdown");
      dropdown?.classList.remove("hidden");
      searchInput?.focus();
      return;
    }
    if (toolName === "erase") {
      clearRoute();
      return;
    }
    if (toolName === "fit") {
      fitOrGenerateRoute();
      return;
    }

    state.activeTool = toolName;
    document.querySelectorAll(".tool-btn").forEach((btn) => {
      btn.classList.remove("active", "active-orange");
      if (["pan", "freehand", "polyline"].includes(btn.dataset.tool)) {
        btn.setAttribute("aria-pressed", String(btn.dataset.tool === toolName));
      }
    });

    const activeBtn = document.querySelector(`.tool-btn[data-tool="${toolName}"]`);
    if (activeBtn) {
      if (toolName === "freehand" || toolName === "polyline") {
        activeBtn.classList.add("active-orange");
      } else {
        activeBtn.classList.add("active");
      }
    }

    const mapContainer = map.getContainer();

    if (toolName === "pan") {
      map.dragging.enable();
      mapContainer.style.cursor = "grab";
      showMapHint(mobileLayout.matches ? "Mueve con un dedo · Pellizca para zoom · Elige Dibujar para trazar" : "Modo navegación: Arrastra para mover el mapa · Haz zoom a cualquier parte del mundo");
    } else if (toolName === "freehand") {
      map.dragging.disable();
      mapContainer.style.cursor = "crosshair";
      showMapHint(mobileLayout.matches ? "Dibuja con un dedo · Usa dos dedos para hacer zoom" : "Arrastra sobre el mapa para trazar tu trayectoria sonora · Rueda para hacer zoom");
    } else if (toolName === "polyline") {
      map.dragging.enable();
      mapContainer.style.cursor = "crosshair";
      showMapHint(mobileLayout.matches ? "Toca varios puntos para ampliar la ruta · Borrar para empezar otra" : "Haz clic en varios puntos del mapa para construir la ruta · Rueda para zoom");
    }
  }

  function setupMapDrawingInteractions() {
    const container = map.getContainer();

    // Freehand drawing via pointer events on map container
    map.on("mousedown", (e) => {
      if (state.activeTool !== "freehand") return;
      if (e.originalEvent.sourceCapabilities?.firesTouchEvents) return;
      if (e.originalEvent.button !== 0) return; // only left click
      state.isDrawingFreehand = true;
      state.freehandTempLatLngs = [[e.latlng.lng, e.latlng.lat]];
      state.regionCode = "USR";
      renderRouteOnMap(state.freehandTempLatLngs, false);
    });

    map.on("mousemove", (e) => {
      if (!state.isDrawingFreehand || state.activeTool !== "freehand") return;
      const last = state.freehandTempLatLngs[state.freehandTempLatLngs.length - 1];
      const dKm = haversineKm(last[1], last[0], e.latlng.lat, e.latlng.lng);
      const minStepKm = Math.max(0.03, 18.0 / Math.pow(2, map.getZoom() - 8));
      if (dKm >= minStepKm) {
        state.freehandTempLatLngs.push([e.latlng.lng, e.latlng.lat]);
        renderRouteOnMap(state.freehandTempLatLngs, false);
      }
    });

    window.addEventListener("mouseup", () => {
      if (!state.isDrawingFreehand) return;
      state.isDrawingFreehand = false;
      if (state.freehandTempLatLngs.length >= 2) {
        state.routeWaypoints = simplifyWaypoints(state.freehandTempLatLngs, 28);
        processRouteWaypoints(state.routeWaypoints, true);
      }
    });

    // Polyline point-by-point click
    map.on("click", (e) => {
      if (state.activeTool !== "polyline") return;
      if (mobileLayout.matches) ensureAudioContext();
      state.regionCode = "USR";
      state.routeWaypoints.push([e.latlng.lng, e.latlng.lat]);
      if (state.routeWaypoints.length === 1) {
        renderRouteOnMap(state.routeWaypoints, false);
      } else {
        processRouteWaypoints(state.routeWaypoints, true);
      }
    });

    // Keep touch drawing separate from mouse drawing. A second finger cancels
    // the provisional stroke so pinch zoom never overwrites the existing route.
    let touchStroke = false;
    let multiTouchGesture = false;
    const cancelTouchStroke = () => {
      if (!touchStroke) return;
      touchStroke = false;
      state.isDrawingFreehand = false;
      state.freehandTempLatLngs = [];
      renderRouteOnMap(state.routeWaypoints, true);
    };
    container.addEventListener(
      "touchstart",
      (ev) => {
        if (ev.touches.length > 1) {
          multiTouchGesture = true;
          cancelTouchStroke();
          return;
        }
        if (state.activeTool !== "freehand" || multiTouchGesture || ev.target.closest(".leaflet-control")) return;
        ensureAudioContext();
        const touch = ev.touches[0];
        const latlng = map.mouseEventToLatLng(touch);
        touchStroke = true;
        state.isDrawingFreehand = true;
        state.freehandTempLatLngs = [[latlng.lng, latlng.lat]];
      },
      { passive: true }
    );

    container.addEventListener(
      "touchmove",
      (ev) => {
        if (!touchStroke || multiTouchGesture || state.activeTool !== "freehand" || ev.touches.length !== 1) return;
        ev.preventDefault();
        const touch = ev.touches[0];
        const latlng = map.mouseEventToLatLng(touch);
        const last = state.freehandTempLatLngs[state.freehandTempLatLngs.length - 1];
        const previousPoint = map.latLngToContainerPoint([last[1], last[0]]);
        if (previousPoint.distanceTo(map.latLngToContainerPoint(latlng)) < 4) return;
        state.freehandTempLatLngs.push([latlng.lng, latlng.lat]);
        renderRouteOnMap(state.freehandTempLatLngs, false);
      },
      { passive: false }
    );

    container.addEventListener("touchend", (ev) => {
      if (ev.touches.length > 0) return;
      multiTouchGesture = false;
      if (!touchStroke) return;
      touchStroke = false;
      state.isDrawingFreehand = false;
      if (state.freehandTempLatLngs.length >= 2) {
        state.regionCode = "USR";
        state.routeWaypoints = simplifyWaypoints(state.freehandTempLatLngs, 28);
        processRouteWaypoints(state.routeWaypoints, true);
      } else {
        renderRouteOnMap(state.routeWaypoints, true);
      }
    });
    container.addEventListener("touchcancel", () => {
      multiTouchGesture = false;
      cancelTouchStroke();
    });
  }

  function clearRoute() {
    stopAudioPlayback();
    state.routeWaypoints = [];
    if (routePolylineCasing) map.removeLayer(routePolylineCasing);
    if (routePolylineMain) map.removeLayer(routePolylineMain);
    if (startMarker) map.removeLayer(startMarker);
    if (endMarker) map.removeLayer(endMarker);
    if (playheadMarker) map.removeLayer(playheadMarker);
    vertexMarkers.forEach((m) => map.removeLayer(m));
    vertexMarkers = [];

    const hintEl = document.getElementById("map-hint-badge");
    if (hintEl) {
      hintEl.textContent = "Ruta borrada · Arrastra sobre cualquier parte del mapa para trazar una nueva trayectoria";
    }
  }

  function fitOrGenerateRoute() {
    if (state.routeWaypoints.length >= 2) {
      const latlngs = state.routeWaypoints.map((pt) => [pt[1], pt[0]]);
      map.fitBounds(L.latLngBounds(latlngs), { padding: [45, 45] });
    } else {
      // Generate a scenic topographic route across the current map bounds
      const b = map.getBounds();
      const south = b.getSouth();
      const north = b.getNorth();
      const west = b.getWest();
      const east = b.getEast();
      const dLat = north - south;
      const dLon = east - west;

      state.routeWaypoints = [
        [west + dLon * 0.16, south + dLat * 0.18],
        [west + dLon * 0.31, south + dLat * 0.42],
        [west + dLon * 0.46, south + dLat * 0.56],
        [west + dLon * 0.61, south + dLat * 0.48],
        [west + dLon * 0.74, south + dLat * 0.72],
        [west + dLon * 0.85, south + dLat * 0.79],
      ];
      processRouteWaypoints(state.routeWaypoints, true);
    }
  }

  function simplifyWaypoints(coords, maxPoints = 28) {
    if (coords.length <= maxPoints) return coords;
    const result = [];
    for (let i = 0; i < maxPoints; i++) {
      const idx = Math.min(
        coords.length - 1,
        Math.round((i / (maxPoints - 1)) * (coords.length - 1))
      );
      result.push(coords[idx]);
    }
    return result;
  }

  /**
   * Catmull-Rom spline interpolation for smooth organic mountain path rendering
   */
  function smoothCoordsCatmullRom(coords, subdivisions = 8) {
    if (coords.length < 3) return coords;
    const out = [];
    for (let i = 0; i < coords.length - 1; i++) {
      const p0 = coords[Math.max(0, i - 1)];
      const p1 = coords[i];
      const p2 = coords[i + 1];
      const p3 = coords[Math.min(coords.length - 1, i + 2)];

      for (let step = 0; step < subdivisions; step++) {
        const t = step / subdivisions;
        const t2 = t * t;
        const t3 = t2 * t;

        const lon =
          0.5 *
          (2 * p1[0] +
            (-p0[0] + p2[0]) * t +
            (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
            (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3);
        const lat =
          0.5 *
          (2 * p1[1] +
            (-p0[1] + p2[1]) * t +
            (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
            (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3);
        out.push([lon, lat]);
      }
    }
    out.push(coords[coords.length - 1]);
    return out;
  }

  function renderRouteOnMap(coords, shouldSmooth = true) {
    if (routePolylineCasing) map.removeLayer(routePolylineCasing);
    if (routePolylineMain) map.removeLayer(routePolylineMain);
    if (startMarker) map.removeLayer(startMarker);
    if (endMarker) map.removeLayer(endMarker);
    if (playheadMarker) map.removeLayer(playheadMarker);
    vertexMarkers.forEach((m) => map.removeLayer(m));
    vertexMarkers = [];

    if (!coords || coords.length === 0) return;

    const displayCoords = shouldSmooth && coords.length >= 3 ? smoothCoordsCatmullRom(coords, 10) : coords;
    const latlngs = displayCoords.map((c) => [c[1], c[0]]);

    if (latlngs.length >= 2) {
      routePolylineCasing = L.polyline(latlngs, {
        color: "#181816",
        weight: 5.5,
        opacity: 0.42,
        lineCap: "round",
        lineJoin: "round",
      }).addTo(map);

      routePolylineMain = L.polyline(latlngs, {
        color: "#FF6214",
        weight: 3.4,
        opacity: 1.0,
        lineCap: "round",
        lineJoin: "round",
      }).addTo(map);
    }

    // Start Marker
    const first = latlngs[0];
    startMarker = L.marker(first, {
      icon: L.divIcon({
        className: "route-node-start",
        iconSize: [12, 12],
        iconAnchor: [6, 6],
      }),
      interactive: false,
    }).addTo(map);

    // End Marker
    if (latlngs.length >= 2) {
      const last = latlngs[latlngs.length - 1];
      endMarker = L.marker(last, {
        icon: L.divIcon({
          className: "route-node-end",
          iconSize: [13, 13],
          iconAnchor: [6.5, 6.5],
        }),
        interactive: false,
      }).addTo(map);

      // Playhead Marker along route
      const playIdx = Math.min(
        latlngs.length - 1,
        Math.max(0, Math.floor(state.playheadProgress * (latlngs.length - 1)))
      );
      playheadMarker = L.marker(latlngs[playIdx], {
        icon: L.divIcon({
          className: "route-node-playhead",
          iconSize: [14, 14],
          iconAnchor: [7, 7],
        }),
        interactive: false,
        zIndexOffset: 1000,
      }).addTo(map);
    }
  }

  function updateMapPlayheadPosition() {
    if (!playheadMarker) return;
    const lats = state.profile.lats;
    const lons = state.profile.lons;
    if (!lats || lats.length < 2) return;

    const exactIdx = state.playheadProgress * (lats.length - 1);
    const i0 = Math.max(0, Math.min(lats.length - 1, Math.floor(exactIdx)));
    const i1 = Math.min(lats.length - 1, i0 + 1);
    const frac = exactIdx - i0;

    const lat = lats[i0] + frac * (lats[i1] - lats[i0]);
    const lon = lons[i0] + frac * (lons[i1] - lons[i0]);
    playheadMarker.setLatLng([lat, lon]);
  }

  // ============================================================================
  // 4. ELEVATION PROFILE SAMPLING
  // ============================================================================
  function haversineKm(lat1, lon1, lat2, lon2) {
    const R = 6371.0088;
    const toRad = Math.PI / 180;
    const dLat = (lat2 - lat1) * toRad;
    const dLon = (lon2 - lon1) * toRad;
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(lat1 * toRad) * Math.cos(lat2 * toRad) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)));
  }

  function deg2TileFloat(lat, lon, zoom) {
    const latRad = (Math.max(-85.05, Math.min(85.05, lat)) * Math.PI) / 180;
    const n = Math.pow(2, zoom);
    const x = ((lon + 180.0) / 360.0) * n;
    const y = ((1.0 - Math.asinh(Math.tan(latRad)) / Math.PI) / 2.0) * n;
    return [x, y];
  }

  async function sampleElevationPathClient(waypoints, numSamples = 280) {
    const denseCoords =
      waypoints.length >= 3 && waypoints.length <= 15
        ? smoothCoordsCatmullRom(waypoints, 8)
        : waypoints;

    const legs = [];
    let totalKm = 0;
    for (let i = 0; i < denseCoords.length - 1; i++) {
      const [lon1, lat1] = denseCoords[i];
      const [lon2, lat2] = denseCoords[i + 1];
      const d = haversineKm(lat1, lon1, lat2, lon2);
      legs.push(d);
      totalKm += d;
    }
    if (totalKm <= 0.0001) totalKm = 0.05;

    const cumLegs = [0];
    for (const l of legs) cumLegs.push(cumLegs[cumLegs.length - 1] + l);

    const distances = [];
    const lats = [];
    const lons = [];

    let legIdx = 0;
    for (let s = 0; s < numSamples; s++) {
      const targetD = (s / (numSamples - 1)) * totalKm;
      while (legIdx < legs.length - 1 && targetD > cumLegs[legIdx + 1]) {
        legIdx++;
      }
      const legLen = legs[legIdx] || 0.0001;
      const frac = Math.max(0, Math.min(1, (targetD - cumLegs[legIdx]) / legLen));
      const [lon1, lat1] = denseCoords[legIdx];
      const [lon2, lat2] = denseCoords[legIdx + 1];
      distances.push(targetD);
      lons.push(lon1 + frac * (lon2 - lon1));
      lats.push(lat1 + frac * (lat2 - lat1));
    }

    // Choose optimal DEM zoom based on path length
    let demZoom = 12;
    if (totalKm <= 3) demZoom = 13;
    else if (totalKm <= 18) demZoom = 12;
    else if (totalKm <= 80) demZoom = 11;
    else if (totalKm <= 250) demZoom = 9;
    else demZoom = 8;

    const nTiles = 1 << demZoom;
    const neededTiles = new Set();
    for (let i = 0; i < numSamples; i++) {
      const [xf, yf] = deg2TileFloat(lats[i], lons[i], demZoom);
      const xt = ((Math.floor(xf) % nTiles) + nTiles) % nTiles;
      const yt = Math.max(0, Math.min(nTiles - 1, Math.floor(yf)));
      neededTiles.add(`${ xt }_${ yt }`);
    }

    // Ensure needed DEM tiles are loaded in memory
    await Promise.all(
      Array.from(neededTiles).map((pair) => {
        const [xt, yt] = pair.split("_").map(Number);
        return loadDemTileGrid(demZoom, xt, yt).catch(() => null);
      })
    );

    // Sample bilinear elevation at each point
    const elevations = [];
    for (let i = 0; i < numSamples; i++) {
      const [xf, yf] = deg2TileFloat(lats[i], lons[i], demZoom);
      const xt = ((Math.floor(xf) % nTiles) + nTiles) % nTiles;
      const yt = Math.max(0, Math.min(nTiles - 1, Math.floor(yf)));
      const grid = state.demTileCache.get(`${demZoom}_${xt}_${yt}`);
      if (!grid) {
        elevations.push(i > 0 ? elevations[i - 1] : 1200);
        continue;
      }
      const u = (xf - Math.floor(xf)) * 256 - 0.5;
      const v = (yf - Math.floor(yf)) * 256 - 0.5;
      const u0 = Math.max(0, Math.min(255, Math.floor(u)));
      const u1 = Math.max(0, Math.min(255, u0 + 1));
      const v0 = Math.max(0, Math.min(255, Math.floor(v)));
      const v1 = Math.max(0, Math.min(255, v0 + 1));
      const du = Math.max(0, Math.min(1, u - u0));
      const dv = Math.max(0, Math.min(1, v - v0));

      const e00 = grid[v0 * 256 + u0];
      const e10 = grid[v0 * 256 + u1];
      const e01 = grid[v1 * 256 + u0];
      const e11 = grid[v1 * 256 + u1];
      const top = (1 - du) * e00 + du * e10;
      const bot = (1 - du) * e01 + du * e11;
      elevations.push((1 - dv) * top + dv * bot);
    }

    // Compute cumulative positive elevation gain, slopes & roughness
    let gainM = 0;
    const smoothE = [];
    for (let i = 0; i < numSamples; i++) {
      let sum = 0,
        cnt = 0;
      for (let k = -2; k <= 2; k++) {
        const j = Math.max(0, Math.min(numSamples - 1, i + k));
        sum += elevations[j];
        cnt++;
      }
      smoothE.push(sum / cnt);
    }
    for (let i = 1; i < smoothE.length; i++) {
      const diff = smoothE[i] - smoothE[i - 1];
      if (diff > 0) gainM += diff;
    }

    const stepMeters = Math.max(1, (totalKm * 1000) / (numSamples - 1));
    const slopes = [];
    const roughness = [];

    for (let i = 0; i < numSamples; i++) {
      const prev = elevations[Math.max(0, i - 1)];
      const next = elevations[Math.min(numSamples - 1, i + 1)];
      const dz = Math.abs(next - prev) / (i === 0 || i === numSamples - 1 ? 1 : 2);
      slopes.push((Math.atan2(dz, stepMeters) * 180) / Math.PI);

      let mean = 0,
        cnt = 0;
      for (let k = -2; k <= 2; k++) {
        const j = Math.max(0, Math.min(numSamples - 1, i + k));
        mean += elevations[j];
        cnt++;
      }
      mean /= cnt;
      let variance = 0;
      for (let k = -2; k <= 2; k++) {
        const j = Math.max(0, Math.min(numSamples - 1, i + k));
        variance += (elevations[j] - mean) ** 2;
      }
      roughness.push(Math.sqrt(variance / cnt));
    }

    return {
      distances_km: distances,
      elevations_m: elevations,
      lats,
      lons,
      slopes_deg: slopes,
      roughness,
      total_distance_km: totalKm,
      elevation_gain_m: gainM,
    };
  }

  async function processRouteWaypoints(waypoints, autoPlay = false) {
    if (!waypoints || waypoints.length < 2) return;

    const statusPill = document.getElementById("synth-status-pill");
    if (statusPill) statusPill.textContent = "SINTETIZANDO...";

    renderRouteOnMap(waypoints, true);

    // 1. Fast client-side DEM sampling + Web Audio synthesis (< 25ms)
    const profile = await sampleElevationPathClient(waypoints, 280);
    state.profile = profile;

    const zMin = Math.min(...profile.elevations_m);
    const zMax = Math.max(...profile.elevations_m);
    const meanSlope =
      profile.slopes_deg.reduce((a, b) => a + b, 0) / Math.max(1, profile.slopes_deg.length);
    const estBpm = Math.max(54, Math.min(144, Math.round(62 + meanSlope * 1.65)));

    state.metrics = {
      min_elevation_m: zMin,
      max_elevation_m: zMax,
      elevation_gain_m: profile.elevation_gain_m,
      total_distance_km: profile.total_distance_km,
      estimated_bpm: estBpm,
      musical_key: state.synthParams.scale === "Continuous" ? "A min" : state.synthParams.scale.split(" ").slice(0, 2).join(" "),
      sample_rate_khz: 48,
    };

    // Route display duration (e.g., 12.4 km -> 02:38) and actual audible buffer duration
    state.displayDurationSec = Math.max(
      24,
      Math.round(profile.total_distance_km * 12.74 * (1.35 - 0.7 * state.synthParams.spd))
    );
    state.playbackDurationSec = Math.max(
      4.5,
      Math.min(18.0, 9.0 * (1.4 - 0.8 * state.synthParams.spd))
    );

    updateTelemetryUI();
    renderElevationChart();
    synthesizeClientAudioAndSpectrogram();

    if (statusPill) statusPill.textContent = "48 kHz ACTIVO";

    if (autoPlay) {
      state.playheadProgress = 0;
      startAudioPlayback(0);
    }

  }

  // ============================================================================
  // 5. TELEMETRY & ELEVATION PROFILE CHART RENDERING
  // ============================================================================
  function formatIntegerWithComma(n) {
    return Math.round(n).toLocaleString("en-US");
  }

  function formatTimeMMSS(totalSec) {
    const s = Math.max(0, Math.round(totalSec));
    const mins = Math.floor(s / 60);
    const secs = s % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  function updateTelemetryUI() {
    const dist = state.metrics.total_distance_km;
    document.getElementById("val-distance").textContent =
      dist >= 100 ? Math.round(dist).toString() : dist.toFixed(1);
    document.getElementById("val-gain").textContent = formatIntegerWithComma(
      state.metrics.elevation_gain_m
    );
    document.getElementById("val-elev-min").textContent = formatIntegerWithComma(
      state.metrics.min_elevation_m
    );
    document.getElementById("val-elev-max").textContent = formatIntegerWithComma(
      state.metrics.max_elevation_m
    );
    document.getElementById("val-duration").textContent = formatTimeMMSS(
      state.displayDurationSec
    );
    document.getElementById("val-sr").textContent = "48 kHz";
    document.getElementById("val-bpm").textContent = String(state.metrics.estimated_bpm);
    document.getElementById("val-key").textContent = state.metrics.musical_key;

    updateTransportPlayheadUI();
  }

  function renderElevationChart() {
    const canvas = document.getElementById("elevation-canvas");
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(10, Math.floor(rect.width * dpr));
    canvas.height = Math.max(10, Math.floor(rect.height * dpr));

    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    const W = rect.width;
    const H = rect.height;
    ctx.clearRect(0, 0, W, H);

    const elevs = state.profile.elevations_m;
    const totalKm = state.profile.total_distance_km || 12.4;
    if (!elevs || elevs.length < 2) return;

    const padLeft = 38;
    const padRight = 12;
    const padTop = 10;
    const padBottom = 22;
    const plotW = Math.max(20, W - padLeft - padRight);
    const plotH = Math.max(20, H - padTop - padBottom);

    const rawMin = Math.min(...elevs);
    const rawMax = Math.max(...elevs);
    const span = Math.max(80, rawMax - rawMin);
    const step = span <= 300 ? 50 : span <= 900 ? 200 : span <= 2000 ? 400 : 1000;
    const yMin = Math.floor(rawMin / step) * step;
    const yMax = Math.ceil((rawMax + step * 0.15) / step) * step;

    // Horizontal dashed gridlines & Y labels
    ctx.font = '500 9.5px "IBM Plex Mono", monospace';
    ctx.fillStyle = "#3A3832";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";

    const numGrid = 4;
    for (let i = 0; i <= numGrid; i++) {
      const val = yMin + (i / numGrid) * (yMax - yMin);
      const y = padTop + plotH - (i / numGrid) * plotH;

      ctx.save();
      ctx.strokeStyle = "#CFCAC0";
      ctx.lineWidth = 1;
      if (i > 0) ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(padLeft, y);
      ctx.lineTo(padLeft + plotW, y);
      ctx.stroke();
      ctx.restore();

      ctx.fillText(Math.round(val).toLocaleString("en-US"), padLeft - 6, y);
    }

    // Left vertical axis line
    ctx.strokeStyle = "#4A4842";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padLeft, padTop);
    ctx.lineTo(padLeft, padTop + plotH);
    ctx.lineTo(padLeft + plotW, padTop + plotH);
    ctx.stroke();

    // X-axis distance ticks (5 ticks: 0 km, 25%, 50%, 75%, 100%)
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (let i = 0; i <= 4; i++) {
      const frac = i / 4;
      const x = padLeft + frac * plotW;
      const dVal = (frac * totalKm).toFixed(1);
      const label = i === 0 ? "0 km" : dVal;
      ctx.fillText(label, x, padTop + plotH + 6);
    }

    // Terrain area silhouette
    ctx.beginPath();
    for (let i = 0; i < elevs.length; i++) {
      const x = padLeft + (i / (elevs.length - 1)) * plotW;
      const normY = (elevs[i] - yMin) / Math.max(1, yMax - yMin);
      const y = padTop + plotH - Math.max(0, Math.min(1, normY)) * plotH;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.lineTo(padLeft + plotW, padTop + plotH);
    ctx.lineTo(padLeft, padTop + plotH);
    ctx.closePath();
    ctx.fillStyle = "#1E1E1C";
    ctx.fill();

    // Top ridge stroke
    ctx.beginPath();
    for (let i = 0; i < elevs.length; i++) {
      const x = padLeft + (i / (elevs.length - 1)) * plotW;
      const normY = (elevs[i] - yMin) / Math.max(1, yMax - yMin);
      const y = padTop + plotH - Math.max(0, Math.min(1, normY)) * plotH;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = "#181816";
    ctx.lineWidth = 1.8;
    ctx.stroke();

    // Playhead indicator on elevation chart
    const playX = padLeft + state.playheadProgress * plotW;
    const playIdx = Math.min(
      elevs.length - 1,
      Math.max(0, Math.round(state.playheadProgress * (elevs.length - 1)))
    );
    const playY =
      padTop +
      plotH -
      Math.max(0, Math.min(1, (elevs[playIdx] - yMin) / Math.max(1, yMax - yMin))) * plotH;

    ctx.save();
    ctx.strokeStyle = "rgba(255, 98, 20, 0.75)";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(playX, padTop);
    ctx.lineTo(playX, padTop + plotH);
    ctx.stroke();

    ctx.fillStyle = "#FF6214";
    ctx.beginPath();
    ctx.arc(playX, playY, 4.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#FAF8F3";
    ctx.lineWidth = 1.2;
    ctx.stroke();
    ctx.restore();

    // Start circle marker (white with black border)
    const yStart =
      padTop +
      plotH -
      Math.max(0, Math.min(1, (elevs[0] - yMin) / Math.max(1, yMax - yMin))) * plotH;
    ctx.fillStyle = "#FAF8F3";
    ctx.strokeStyle = "#181816";
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.arc(padLeft + 2, yStart, 3.8, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // End circle marker (orange with black border)
    const yEnd =
      padTop +
      plotH -
      Math.max(0, Math.min(1, (elevs[elevs.length - 1] - yMin) / Math.max(1, yMax - yMin))) *
        plotH;
    ctx.fillStyle = "#FF6214";
    ctx.strokeStyle = "#181816";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(padLeft + plotW, yEnd, 4.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }

  // ============================================================================
  // 6. 48 kHz DSP SYNTHESIZER, WAVEFORM & REAL STFT SPECTROGRAM
  // ============================================================================
  function ensureAudioContext() {
    if (!state.audioCtx) {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      state.audioCtx = new AudioContextClass({ sampleRate: SAMPLE_RATE });
    }
    if (state.audioCtx.state === "suspended") {
      state.audioCtx.resume();
    }
    return state.audioCtx;
  }

  function midiToFreq(midi) {
    return 440.0 * Math.pow(2, (midi - 69) / 12.0);
  }

  function quantizeElevationToFreq(normZ, scaleName, pAlt) {
    const scaleObj = SCALES[scaleName] || SCALES["A min"];
    const baseMidi = scaleObj.rootMidi + Math.round((pAlt - 0.5) * 14);
    const spanSemitones = 14 + pAlt * 22;
    const rawOffset = normZ * spanSemitones;

    if (!scaleObj.intervals) {
      return midiToFreq(baseMidi + rawOffset);
    }

    // Soft quantization to scale degrees with gentle portamento
    const octave = Math.floor(rawOffset / 12);
    const rem = rawOffset - octave * 12;
    let nearest = scaleObj.intervals[0];
    let minDiff = 99;
    for (const deg of scaleObj.intervals) {
      const diff = Math.abs(rem - deg);
      if (diff < minDiff) {
        minDiff = diff;
        nearest = deg;
      }
    }
    const quantizedMidi = baseMidi + octave * 12 + nearest;
    const continuousMidi = baseMidi + rawOffset;
    // Blend 75% quantized musical scale + 25% topographic micro-contour
    return midiToFreq(quantizedMidi * 0.75 + continuousMidi * 0.25);
  }

  function synthesizeClientAudioAndSpectrogram(restartPlayback = true) {
    const elevs = state.profile.elevations_m;
    const slopes = state.profile.slopes_deg;
    const roughs = state.profile.roughness;
    if (!elevs || elevs.length < 2) return;

    const durationSec = state.playbackDurationSec;
    const numSamples = Math.floor(durationSec * SAMPLE_RATE);
    const out = new Float32Array(numSamples);

    const zMin = Math.min(...elevs);
    const zMax = Math.max(...elevs);
    const relief = Math.max(1.0, zMax - zMin);
    const maxRough = Math.max(4.0, ...roughs);

    const { alt: pAlt, pend: pPend, rug: pRug, exc: pExc, scale, engine } = state.synthParams;

    let phase = 0;
    let subPhase = 0;
    let fifthPhase = 0;
    let lfoPhase = 0;
    let noiseState = 1337;
    let lpFilter1 = 0;
    let lpFilter2 = 0;

    const nPts = elevs.length;

    for (let i = 0; i < numSamples; i++) {
      const prog = i / numSamples;
      const fIdx = prog * (nPts - 1);
      const i0 = Math.floor(fIdx);
      const i1 = Math.min(nPts - 1, i0 + 1);
      const frac = fIdx - i0;

      const z = elevs[i0] + frac * (elevs[i1] - elevs[i0]);
      const slope = slopes[i0] + frac * (slopes[i1] - slopes[i0]);
      const rough = roughs[i0] + frac * (roughs[i1] - roughs[i0]);

      const zNorm = (z - zMin) / relief;
      const slopeNorm = Math.min(1.0, slope / 34.0);
      const roughNorm = Math.min(1.0, rough / maxRough);

      const baseFreq = quantizeElevationToFreq(zNorm, scale, pAlt);

      // Vibrato modulated by terrain roughness & RUG knob
      const lfoRate = 4.2 + 5.0 * roughNorm * pRug;
      lfoPhase += (2 * Math.PI * lfoRate) / SAMPLE_RATE;
      const vibrato = 1.0 + 0.011 * pRug * (0.3 + 0.7 * roughNorm) * Math.sin(lfoPhase);

      const instFreq = baseFreq * vibrato;
      const dPhase = (2 * Math.PI * instFreq) / SAMPLE_RATE;
      phase += dPhase;
      subPhase += dPhase * 0.5;
      fifthPhase += dPhase * 1.498307;

      // FM index from slope & PEND knob
      const fmIndex = (0.12 + 2.1 * pPend) * (0.22 + 0.78 * slopeNorm);
      const fmMod = fmIndex * Math.sin(phase * 2.0 + 0.35 * Math.sin(phase * 3.0));

      let sig = 0;
      if (engine === "harmonic_flute") {
        sig =
          0.62 * Math.sin(phase + 0.35 * fmMod) +
          (0.2 + 0.35 * pExc) * Math.sin(2 * phase) +
          (0.12 + 0.25 * pPend * slopeNorm) * Math.sin(3 * phase) +
          0.18 * Math.sin(fifthPhase);
      } else if (engine === "wavetable") {
        const wtIdx = ((phase / (2 * Math.PI)) % 1.0 + 1.0) % 1.0;
        const pWt = wtIdx * (nPts - 1);
        const w0 = Math.floor(pWt);
        const w1 = Math.min(nPts - 1, w0 + 1);
        const wSample =
          ((elevs[w0] + (pWt - w0) * (elevs[w1] - elevs[w0]) - zMin) / relief) * 2 - 1;
        sig = 0.55 * wSample + 0.45 * Math.sin(phase + fmMod);
      } else {
        // Default 'poly_fm': Rich topographic FM + fifth resonance + sub-bass
        const h1 = Math.sin(phase + fmMod);
        const h2 = (0.22 + 0.45 * pExc) * (0.28 + 0.72 * slopeNorm) * Math.sin(2 * phase + 0.5 * fmMod);
        const h3 = (0.1 + 0.38 * pExc) * (0.2 + 0.8 * roughNorm) * Math.sin(3 * phase);
        const h4 = (0.05 + 0.28 * pExc * pPend) * Math.sin(4 * phase);
        const fifth = (0.14 + 0.22 * pExc) * Math.sin(fifthPhase);
        const sub = (0.3 + 0.25 * (1 - pAlt)) * (1 - 0.45 * zNorm) * Math.sin(subPhase);
        sig = h1 + h2 + h3 + h4 + fifth + sub;
      }

      // Deterministic PRNG for resonant mountain wind / roughness noise
      noiseState = (noiseState * 1664525 + 1013904223) >>> 0;
      const white = (noiseState / 2147483648.0) - 1.0;
      // 2-pole lowpass filter modulated by elevation & excitation
      const cutoff = 0.04 + 0.18 * zNorm + 0.12 * pExc;
      lpFilter1 += cutoff * (white - lpFilter1);
      lpFilter2 += cutoff * (lpFilter1 - lpFilter2);
      const windNoise = (white - lpFilter2) * (0.02 + 0.24 * pRug) * (0.25 + 0.75 * roughNorm);

      // Dynamic terrain articulation envelope (swells on ridges/slopes, breathes in valleys)
      const macroBell = Math.sin(Math.PI * Math.pow(prog, 0.85)) ** 0.38;
      const ridgePulse =
        0.22 +
        0.52 * slopeNorm +
        0.26 * Math.abs(Math.sin(2 * Math.PI * prog * 5.5 + zNorm * 4.2)) +
        0.18 * Math.pow(0.5 + 0.5 * Math.sin(2 * Math.PI * prog * 23.0 + roughNorm * 3.0), 3);

      let sample = (sig * 0.48 + windNoise) * macroBell * ridgePulse;

      // Soft harmonic saturation driven by EXC knob
      const drive = 0.85 + 1.15 * pExc;
      sample = Math.tanh(sample * drive);

      out[i] = sample;
    }

    // Add canyon echo / spatial reflection
    const delaySamples = Math.floor(0.068 * SAMPLE_RATE);
    const echoMix = 0.14 + 0.18 * pExc;
    for (let i = delaySamples; i < numSamples; i++) {
      out[i] += out[i - delaySamples] * echoMix;
    }

    // Smooth fade-in and fade-out + normalization
    const fadeIn = Math.floor(0.055 * SAMPLE_RATE);
    const fadeOut = Math.floor(0.085 * SAMPLE_RATE);
    let peak = 0.001;
    for (let i = 0; i < numSamples; i++) {
      if (i < fadeIn) out[i] *= (i / fadeIn) ** 1.5;
      else if (i > numSamples - fadeOut) out[i] *= ((numSamples - i) / fadeOut) ** 1.5;
      const abs = Math.abs(out[i]);
      if (abs > peak) peak = abs;
    }
    const normGain = 0.92 / peak;
    for (let i = 0; i < numSamples; i++) {
      out[i] *= normGain;
    }

    state.audioDataFloat = out;

    // Update Web Audio buffer if context exists
    if (state.audioCtx) {
      const buf = state.audioCtx.createBuffer(1, numSamples, SAMPLE_RATE);
      buf.getChannelData(0).set(out);
      state.audioBuffer = buf;
    }

    renderWaveformCanvas(out);
    renderSpectrogramCanvas(out);

    // If currently playing, optionally hot-swap playback (disabled during smooth real-time knob drag)
    if (state.isPlaying && restartPlayback) {
      startAudioPlayback(state.playheadProgress);
    }
  }

  function renderWaveformCanvas(audioData) {
    const canvas = document.getElementById("waveform-canvas");
    if (!canvas || !audioData) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(10, Math.floor(rect.width * dpr));
    canvas.height = Math.max(10, Math.floor(rect.height * dpr));

    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    const W = rect.width;
    const H = rect.height;
    const midY = H / 2;

    ctx.clearRect(0, 0, W, H);

    // Center axis baseline
    ctx.strokeStyle = "#181816";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, midY);
    ctx.lineTo(W, midY);
    ctx.stroke();

    // Fine vertical transient spikes matching the reference waveform
    const numBins = Math.floor(W);
    const samplesPerBin = Math.max(1, Math.floor(audioData.length / numBins));

    ctx.fillStyle = "#181816";
    for (let x = 0; x < numBins; x++) {
      const start = x * samplesPerBin;
      const end = Math.min(audioData.length, start + samplesPerBin);
      let maxPos = 0;
      let maxNeg = 0;
      let sumSq = 0;
      let cnt = 0;
      for (let i = start; i < end; i += 3) {
        const v = audioData[i];
        if (v > maxPos) maxPos = v;
        if (-v > maxNeg) maxNeg = -v;
        sumSq += v * v;
        cnt++;
      }
      const rms = Math.sqrt(sumSq / Math.max(1, cnt));
      // Spike modulation for authentic high-resolution audio oscillogram texture
      const transient = 0.55 + 0.45 * Math.abs(Math.sin(x * 1.9 + maxPos * 11.0));
      const topH = Math.max(0.8, Math.pow(maxPos * 0.55 + rms * 0.55, 1.25) * transient * (midY - 2));
      const botH = Math.max(0.8, Math.pow(maxNeg * 0.55 + rms * 0.55, 1.25) * transient * (midY - 2));
      ctx.fillRect(x, midY - topH, 1, topH + botH);
    }
  }

  /**
   * In-place Radix-2 Cooley-Tukey FFT for real-time Spectrogram calculation
   */
  function fftRadix2(re, im) {
    const n = re.length;
    for (let i = 1, j = 0; i < n; i++) {
      let bit = n >> 1;
      for (; j & bit; bit >>= 1) j ^= bit;
      j ^= bit;
      if (i < j) {
        let t = re[i]; re[i] = re[j]; re[j] = t;
        t = im[i]; im[i] = im[j]; im[j] = t;
      }
    }
    for (let len = 2; len <= n; len <<= 1) {
      const ang = (-2 * Math.PI) / len;
      const wlenRe = Math.cos(ang);
      const wlenIm = Math.sin(ang);
      for (let i = 0; i < n; i += len) {
        let wRe = 1;
        let wIm = 0;
        const half = len >> 1;
        for (let j = 0; j < half; j++) {
          const uRe = re[i + j];
          const uIm = im[i + j];
          const vRe = re[i + j + half] * wRe - im[i + j + half] * wIm;
          const vIm = re[i + j + half] * wIm + im[i + j + half] * wRe;
          re[i + j] = uRe + vRe;
          im[i + j] = uIm + vIm;
          re[i + j + half] = uRe - vRe;
          im[i + j + half] = uIm - vIm;
          const nextWRe = wRe * wlenRe - wIm * wlenIm;
          wIm = wRe * wlenIm + wIm * wlenRe;
          wRe = nextWRe;
        }
      }
    }
  }

  function renderSpectrogramCanvas(audioData) {
    const canvas = document.getElementById("spectrogram-canvas");
    if (!canvas || !audioData) return;
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const W = Math.max(10, Math.floor(rect.width * dpr));
    const H = Math.max(10, Math.floor(rect.height * dpr));
    canvas.width = W;
    canvas.height = H;

    const ctx = canvas.getContext("2d");
    const imgData = ctx.createImageData(W, H);
    const pixels = imgData.data;

    const fftSize = 512;
    const hann = new Float32Array(fftSize);
    for (let i = 0; i < fftSize; i++) {
      hann[i] = 0.5 * (1 - Math.cos((2 * Math.PI * i) / (fftSize - 1)));
    }

    const re = new Float32Array(fftSize);
    const im = new Float32Array(fftSize);
    const maxBin = 72;

    for (let x = 0; x < W; x++) {
      const centerSample = Math.floor((x / W) * (audioData.length - fftSize));
      let colEnergy = 0;
      for (let k = 0; k < fftSize; k++) {
        const s = audioData[centerSample + k] || 0;
        re[k] = s * hann[k];
        im[k] = 0;
        colEnergy += s * s;
      }
      colEnergy = Math.sqrt(colEnergy / fftSize);
      fftRadix2(re, im);

      for (let y = 0; y < H; y++) {
        // y=0 is high freq, y=H-1 is low freq
        const normFreq = Math.pow(1.0 - y / H, 1.35);
        const binFloat = 1 + normFreq * (maxBin - 2);
        const b0 = Math.floor(binFloat);
        const b1 = Math.min(maxBin, b0 + 1);
        const frac = binFloat - b0;

        const mag0 = Math.sqrt(re[b0] * re[b0] + im[b0] * im[b0]);
        const mag1 = Math.sqrt(re[b1] * re[b1] + im[b1] * im[b1]);
        const mag = (1 - frac) * mag0 + frac * mag1;

        // High-contrast dark-background sonogram mapping
        const db = 20 * Math.log10(mag + 1e-4);
        let intensity = Math.max(0, Math.min(1, (db + 18) / 38));
        intensity = Math.pow(intensity, 1.65) * (0.35 + 0.65 * Math.min(1, colEnergy * 2.5));

        // Add subtle horizontal harmonic band resonance in lower-mid spectrum
        const bandMod =
          0.5 + 0.5 * Math.cos((y / H) * Math.PI * 11.0);
        const lowBoost = Math.pow(y / H, 1.8) * colEnergy * bandMod * 0.55;
        const totalLuma = Math.min(1.0, intensity * 0.85 + lowBoost);

        let val = Math.round(14 + totalLuma * 238);

        // Subtle horizontal harmonic reference lines
        if (y > 4 && y % Math.max(7, Math.floor(H / 8)) === 0) {
          val = Math.min(255, Math.round(val * 0.82 + 42));
        }

        const pIdx = (y * W + x) * 4;
        pixels[pIdx] = val;
        pixels[pIdx + 1] = val;
        pixels[pIdx + 2] = Math.max(12, val - 2);
        pixels[pIdx + 3] = 255;
      }
    }

    ctx.putImageData(imgData, 0, 0);
  }

  // ============================================================================
  // 7. REAL-TIME WEB AUDIO DSP GRAPH & PLAYBACK
  // ============================================================================
  function setupLiveAudioGraph() {
    const ctx = ensureAudioContext();
    if (state.audioNodes && state.audioNodes.initialized) return state.audioNodes;

    // 1. FM Peaking Filter (Slope harmonics: resonant ridge distortion & brightness)
    const fmPeaking = ctx.createBiquadFilter();
    fmPeaking.type = "peaking";
    fmPeaking.frequency.value = 1650;
    fmPeaking.Q.value = 1.0 + state.synthParams.pend * 3.5;
    fmPeaking.gain.value = (state.synthParams.pend - 0.5) * 28;

    // 2. High Shelf Filter (Roughness / wind texture presence)
    const highShelf = ctx.createBiquadFilter();
    highShelf.type = "highshelf";
    highShelf.frequency.value = 3100;
    highShelf.gain.value = (state.synthParams.rug - 0.5) * 22;

    // 3. Low Pass Tone Filter (Altitude resonance & air absorption)
    const toneFilter = ctx.createBiquadFilter();
    toneFilter.type = "lowpass";
    toneFilter.frequency.value = Math.max(160, Math.min(18000, 260 * Math.pow(22, state.synthParams.alt)));
    toneFilter.Q.value = 1.2;

    // 4. Drive / Saturation pre-gain
    const driveGain = ctx.createGain();
    driveGain.gain.value = 0.9 + state.synthParams.exc * 1.8;

    // 5. Canyon Delay (Spatial reflection / echo)
    const delay = ctx.createDelay(0.4);
    delay.delayTime.value = 0.068;
    const delayFeedback = ctx.createGain();
    delayFeedback.gain.value = Math.min(0.55, 0.08 + state.synthParams.exc * 0.38);
    const delayMix = ctx.createGain();
    delayMix.gain.value = 0.28;

    delay.connect(delayFeedback);
    delayFeedback.connect(delay);
    delay.connect(delayMix);

    // 6. Master Output Gain
    const masterGain = ctx.createGain();
    masterGain.gain.value = 0.92;
    masterGain.connect(ctx.destination);

    // Connect node chain:
    // source -> fmPeaking -> highShelf -> toneFilter -> driveGain -> masterGain
    // driveGain -> delay -> delayMix -> masterGain
    fmPeaking.connect(highShelf);
    highShelf.connect(toneFilter);
    toneFilter.connect(driveGain);
    driveGain.connect(masterGain);
    driveGain.connect(delay);
    delayMix.connect(masterGain);

    state.audioNodes = {
      initialized: true,
      fmPeaking,
      highShelf,
      toneFilter,
      driveGain,
      delay,
      delayFeedback,
      delayMix,
      masterGain,
    };
    return state.audioNodes;
  }

  function updateLiveSynthAudioParams(key, val) {
    if (!state.audioCtx) return;
    const ctx = state.audioCtx;
    const t = ctx.currentTime;
    const ramp = 0.025; // 25ms smooth ramp to prevent any digital clicks

    setupLiveAudioGraph();
    const nodes = state.audioNodes;

    if (key === "alt") {
      if (state.sourceNode) {
        // Continuous pitch shifting in real-time
        const cents = (val - 0.5) * 3600;
        state.sourceNode.detune.setTargetAtTime(cents, t, ramp);
      }
      const cutoff = Math.max(160, Math.min(18000, 260 * Math.pow(22, val)));
      nodes.toneFilter.frequency.setTargetAtTime(cutoff, t, ramp);
    } else if (key === "pend") {
      const gainDb = (val - 0.5) * 28;
      nodes.fmPeaking.gain.setTargetAtTime(gainDb, t, ramp);
      nodes.fmPeaking.Q.setTargetAtTime(1.0 + val * 4.0, t, ramp);
    } else if (key === "rug") {
      const shelfDb = (val - 0.5) * 22;
      nodes.highShelf.gain.setTargetAtTime(shelfDb, t, ramp);
    } else if (key === "spd") {
      if (state.sourceNode) {
        const rate = Math.max(0.35, Math.min(2.5, 0.4 + val * 1.6));
        state.sourceNode.playbackRate.setTargetAtTime(rate, t, ramp);
      }
    } else if (key === "exc") {
      const drive = 0.9 + val * 1.8;
      nodes.driveGain.gain.setTargetAtTime(drive, t, ramp);
      const fb = Math.min(0.55, 0.08 + val * 0.38);
      nodes.delayFeedback.gain.setTargetAtTime(fb, t, ramp);
    }
  }

  function startAudioPlayback(fromProgress = state.playheadProgress) {
    const ctx = ensureAudioContext();
    if (!state.audioBuffer && state.audioDataFloat) {
      const buf = ctx.createBuffer(1, state.audioDataFloat.length, SAMPLE_RATE);
      buf.getChannelData(0).set(state.audioDataFloat);
      state.audioBuffer = buf;
    }
    if (!state.audioBuffer) return;

    if (state.sourceNode) {
      try {
        state.sourceNode.onended = null;
        state.sourceNode.stop();
        state.sourceNode.disconnect();
      } catch (_) {}
      state.sourceNode = null;
    }

    setupLiveAudioGraph();

    const clampedProg = fromProgress >= 0.995 ? 0 : Math.max(0, Math.min(0.995, fromProgress));
    const offsetSec = clampedProg * state.audioBuffer.duration;

    const source = ctx.createBufferSource();
    source.buffer = state.audioBuffer;
    source.loop = true; // Continuous looping synthesizer

    // Apply real-time pitch and playback speed
    source.detune.value = (state.synthParams.alt - 0.5) * 3600;
    source.playbackRate.value = Math.max(0.35, Math.min(2.5, 0.4 + state.synthParams.spd * 1.6));

    source.connect(state.audioNodes.fmPeaking);
    source.start(0, offsetSec);

    state.sourceNode = source;
    state.isPlaying = true;
    state.playStartTimestamp = performance.now();
    state.playStartOffsetProgress = clampedProg;

    updatePlayButtonVisuals();
    if (state.rafId) cancelAnimationFrame(state.rafId);
    state.rafId = requestAnimationFrame(tickPlaybackLoop);
  }

  function pauseAudioPlayback() {
    if (state.sourceNode) {
      try {
        state.sourceNode.onended = null;
        state.sourceNode.stop();
        state.sourceNode.disconnect();
      } catch (_) {}
      state.sourceNode = null;
    }
    state.isPlaying = false;
    if (state.rafId) {
      cancelAnimationFrame(state.rafId);
      state.rafId = null;
    }
    updatePlayButtonVisuals();
  }

  function stopAudioPlayback(keepAtEnd = false) {
    pauseAudioPlayback();
    state.playheadProgress = keepAtEnd ? 1.0 : 0.0;
    updateTransportPlayheadUI();
    renderElevationChart();
    updateMapPlayheadPosition();
  }

  function tickPlaybackLoop(now) {
    if (!state.isPlaying || !state.audioBuffer) return;
    const elapsedSec = (now - state.playStartTimestamp) / 1000.0;
    const totalDur = state.audioBuffer.duration || state.playbackDurationSec;
    const curRate = Math.max(0.35, Math.min(2.5, 0.4 + state.synthParams.spd * 1.6));
    let prog = (state.playStartOffsetProgress + (elapsedSec * curRate) / totalDur) % 1.0;

    state.playheadProgress = prog;
    updateTransportPlayheadUI();
    renderElevationChart();
    updateMapPlayheadPosition();

    state.rafId = requestAnimationFrame(tickPlaybackLoop);
  }

  function seekToProgress(newProg) {
    const clamped = Math.max(0, Math.min(1, newProg));
    state.playheadProgress = clamped;
    updateTransportPlayheadUI();
    renderElevationChart();
    updateMapPlayheadPosition();
    if (state.isPlaying) {
      startAudioPlayback(clamped);
    }
  }

  function updatePlayButtonVisuals() {
    const btnPlay = document.getElementById("btn-play");
    const iconPlay = document.getElementById("icon-play");
    const iconPause = document.getElementById("icon-pause");
    if (!btnPlay) return;
    btnPlay.classList.toggle("playing", state.isPlaying);
    iconPlay.classList.toggle("hidden", state.isPlaying);
    iconPause.classList.toggle("hidden", !state.isPlaying);
  }

  function updateTransportPlayheadUI() {
    const pct = (state.playheadProgress * 100).toFixed(2);
    const scopeLine = document.getElementById("scope-playhead-line");
    const scrubberFill = document.getElementById("scrubber-fill");
    const slider = document.getElementById("transport-slider");
    const timeEl = document.getElementById("transport-time");

    if (scopeLine) scopeLine.style.left = `${pct}%`;
    if (scrubberFill) scrubberFill.style.width = `${pct}%`;
    if (slider) slider.value = String(Math.round(state.playheadProgress * 1000));
    if (timeEl) {
      const curSec = state.playheadProgress * state.displayDurationSec;
      timeEl.textContent = `${formatTimeMMSS(curSec)} / ${formatTimeMMSS(state.displayDurationSec)}`;
    }
  }

  // ============================================================================
  // 8. ROTARY HARDWARE KNOBS (REAL-TIME SVG + IMMEDIATE DSP MODULATION)
  // ============================================================================
  function createKnobSVG(val) {
    const deg = -135 + val * 270;
    const arcTotal = 84.82;
    const arcVal = Math.max(0.01, val * arcTotal).toFixed(2);

    return `
      <svg class="knob-svg" viewBox="0 0 44 44" width="44" height="44" aria-hidden="true">
        <!-- Background Track Arc (270 degrees from 7 o'clock to 5 o'clock) -->
        <circle
          class="knob-track-bg"
          cx="22" cy="22" r="18"
          fill="none"
          stroke="#D8D4C8"
          stroke-width="2.5"
          stroke-dasharray="84.82 200"
          stroke-linecap="round"
          transform="rotate(135 22 22)"
        />
        <!-- Active Progress Arc in Signal Orange -->
        <circle
          class="knob-track-active"
          cx="22" cy="22" r="18"
          fill="none"
          stroke="#FF6214"
          stroke-width="2.8"
          stroke-dasharray="${arcVal} 200"
          stroke-linecap="round"
          transform="rotate(135 22 22)"
        />
        <!-- Physical Rotary Knob Cap with Dark Border -->
        <circle
          class="knob-cap"
          cx="22" cy="22" r="13.5"
          fill="#FAF8F3"
          stroke="#181816"
          stroke-width="1.8"
        />
        <!-- Rotating Radial Pointer Line -->
        <g class="knob-pointer-group" transform="rotate(${deg.toFixed(1)} 22 22)">
          <line
            x1="22" y1="20"
            x2="22" y2="10"
            stroke="#181816"
            stroke-width="2.4"
            stroke-linecap="round"
          />
          <circle cx="22" cy="22" r="2.2" fill="#181816" />
        </g>
      </svg>
    `;
  }

  function formatKnobValueBadge(key, val) {
    if (key === "spd") {
      const rate = 0.4 + val * 1.6;
      return `${rate.toFixed(1)}x`;
    }
    if (key === "alt") {
      const semitones = Math.round((val - 0.5) * 24);
      return semitones > 0 ? `+${semitones} st` : semitones < 0 ? `${semitones} st` : "0 st";
    }
    return `${Math.round(val * 100)}%`;
  }

  function updateKnobRotationVisual(knobUnit, val, key) {
    const deg = -135 + val * 270;
    const arcTotal = 84.82;
    const arcVal = Math.max(0.01, val * arcTotal).toFixed(2);

    const activeArc = knobUnit.querySelector(".knob-track-active");
    if (activeArc) {
      activeArc.setAttribute("stroke-dasharray", `${arcVal} 200`);
    }

    const pointerGroup = knobUnit.querySelector(".knob-pointer-group");
    if (pointerGroup) {
      pointerGroup.setAttribute("transform", `rotate(${deg.toFixed(1)} 22 22)`);
    }

    const valBadge = knobUnit.querySelector(".knob-val-badge");
    if (valBadge) {
      valBadge.textContent = formatKnobValueBadge(key, val);
    }
    const mobileInput = document.getElementById(`mobile-${key}`);
    if (mobileInput) {
      mobileInput.value = String(Math.round(val * 100));
      mobileInput.setAttribute("aria-valuetext", formatKnobValueBadge(key, val));
      document.getElementById(`mobile-value-${key}`).textContent = formatKnobValueBadge(key, val);
    }
  }

  let recalcTimer = null;
  function scheduleDebouncedRecalc() {
    state.displayDurationSec = Math.max(
      24,
      Math.round(state.profile.total_distance_km * 12.74 * (1.35 - 0.7 * state.synthParams.spd))
    );
    state.playbackDurationSec = Math.max(
      4.5,
      Math.min(18.0, 9.0 * (1.4 - 0.8 * state.synthParams.spd))
    );
    updateTelemetryUI();

    if (recalcTimer) clearTimeout(recalcTimer);
    recalcTimer = setTimeout(() => {
      // Recomputes waveform & spectrogram buffers cleanly without restarting playback
      synthesizeClientAudioAndSpectrogram(false);
    }, 140);
  }

  function initRotaryKnobs() {
    const knobUnits = document.querySelectorAll(".knob-unit");
    const defaults = synthDefaults;

    knobUnits.forEach((unit) => {
      const key = unit.dataset.knob;
      const initVal = parseFloat(unit.dataset.value || defaults[key] || 0.5);
      state.synthParams[key] = initVal;

      const dialContainer = unit.querySelector(".knob-dial");
      if (dialContainer) {
        dialContainer.innerHTML = createKnobSVG(initVal);
      }
      updateKnobRotationVisual(unit, initVal, key);

      let dragging = false;
      let startY = 0;
      let startVal = initVal;

      unit.addEventListener("mousedown", (e) => {
        ensureAudioContext();
        dragging = true;
        startY = e.clientY;
        startVal = state.synthParams[key];
        unit.classList.add("dragging");
        document.body.style.cursor = "ns-resize";
        e.preventDefault();
      });

      window.addEventListener("mousemove", (e) => {
        if (!dragging) return;
        const dy = startY - e.clientY;
        // Sensitivity: 125 pixels vertically sweeps full 0 to 1 range
        const nextVal = Math.max(0.02, Math.min(1.0, startVal + dy / 125.0));
        state.synthParams[key] = nextVal;
        unit.dataset.value = nextVal.toFixed(2);
        updateKnobRotationVisual(unit, nextVal, key);
        updateLiveSynthAudioParams(key, nextVal);
        scheduleDebouncedRecalc();
      });

      window.addEventListener("mouseup", () => {
        if (!dragging) return;
        dragging = false;
        unit.classList.remove("dragging");
        document.body.style.cursor = "";
      });

      // Mouse wheel fine continuous adjustment
      unit.addEventListener(
        "wheel",
        (e) => {
          e.preventDefault();
          ensureAudioContext();
          const delta = e.deltaY < 0 ? 0.03 : -0.03;
          const nextVal = Math.max(0.02, Math.min(1.0, state.synthParams[key] + delta));
          state.synthParams[key] = nextVal;
          unit.dataset.value = nextVal.toFixed(2);
          updateKnobRotationVisual(unit, nextVal, key);
          updateLiveSynthAudioParams(key, nextVal);
          scheduleDebouncedRecalc();
        },
        { passive: false }
      );

      // Double-click to reset to factory default
      unit.addEventListener("dblclick", () => {
        ensureAudioContext();
        const defVal = defaults[key] || 0.5;
        state.synthParams[key] = defVal;
        unit.dataset.value = defVal.toFixed(2);
        updateKnobRotationVisual(unit, defVal, key);
        updateLiveSynthAudioParams(key, defVal);
        scheduleDebouncedRecalc();
      });
    });
  }

  function applySynthKnobChanges() {
    scheduleDebouncedRecalc();
  }

  async function searchWorldLocation(query) {
    const q = (query || "").trim();
    if (!q) return;
    const statusEl = document.getElementById("search-status");
    if (statusEl) statusEl.textContent = "Buscando coordenadas...";

    // Check if user entered raw coordinates like "20.677, -103.347"
    const coordMatch = q.match(/^(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)$/);
    if (coordMatch) {
      const lat = parseFloat(coordMatch[1]);
      const lon = parseFloat(coordMatch[2]);
      if (lat >= -85 && lat <= 85 && lon >= -180 && lon <= 180) {
        flyToWorldSpot(lat, lon, "LOC", 12);
        showMapHint(`Ubicación: ${lat.toFixed(3)}°, ${lon.toFixed(3)}°`);
        return;
      }
    }

    try {
      showMapHint(`Buscando "${q}"...`);
      const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(q)}`;
      const res = await fetch(url, { headers: { "Accept-Language": "es,en" } });
      const data = await res.json();
      if (data && data.length > 0) {
        const item = data[0];
        const lat = parseFloat(item.lat);
        const lon = parseFloat(item.lon);
        const nameCode = (item.name || q).replace(/[^a-zA-Z]/g, "").slice(0, 3).toUpperCase() || "LOC";
        flyToWorldSpot(lat, lon, nameCode, 12);
        showMapHint(`✓ ${item.display_name.slice(0, 48)}`);
      } else {
        showMapHint("No se encontró el lugar. Prueba con otro nombre.");
      }
    } catch (_) {
      showMapHint("Error al consultar el geocodificador.");
    }
  }

  function flyToWorldSpot(lat, lon, code = "LOC", zoom = 12) {
    state.regionCode = code;
    map.setView([lat, lon], zoom, { animate: true });

    // Generate an immediate scenic transect across the new world location so it can be played right away
    const span = 0.08 * Math.pow(2, 12 - zoom);
    state.routeWaypoints = [
      [lon - span * 0.9, lat - span * 0.55],
      [lon - span * 0.45, lat - span * 0.15],
      [lon - span * 0.05, lat + span * 0.12],
      [lon + span * 0.35, lat - span * 0.05],
      [lon + span * 0.85, lat + span * 0.5],
    ];
    processRouteWaypoints(state.routeWaypoints, false);
  }

  function loadPresetByIndex(idx, autoPlay = false) {
    const preset = state.presets[idx];
    if (!preset) return;
    state.currentPresetIndex = idx;
    state.regionCode = preset.code || preset.id.slice(0, 3).toUpperCase();
    state.routeWaypoints = preset.coordinates.map((c) => [c[0], c[1]]);

    const latlngs = state.routeWaypoints.map((pt) => [pt[1], pt[0]]);
    map.fitBounds(L.latLngBounds(latlngs), { padding: [36, 36], animate: false });

    if (preset.display_coords) {
      const textEl = document.getElementById("coord-readout-text");
      if (textEl) textEl.textContent = preset.display_coords;
    }

    document.querySelectorAll(".preset-dropdown-item").forEach((btn, i) => {
      btn.classList.toggle("active", i === idx);
    });

    processRouteWaypoints(state.routeWaypoints, autoPlay);
  }

  function populatePresetsMenu() {
    const listEl = document.getElementById("preset-dropdown-list");
    if (!listEl) return;
    listEl.innerHTML = "";

    state.presets.forEach((p, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `preset-dropdown-item ${idx === state.currentPresetIndex ? "active" : ""}`;
      const code = p.code || p.id.slice(0, 3).toUpperCase();
      btn.innerHTML = `<span class="code-pill">${code}</span><span>${p.name}</span>`;
      btn.addEventListener("click", () => {
        if (mobileLayout.matches) {
          ensureAudioContext();
          document.getElementById("map-search-input")?.blur();
        }
        loadPresetByIndex(idx, true);
        document.getElementById("map-search-dropdown")?.classList.add("hidden");
      });
      listEl.appendChild(btn);
    });
  }

  function exportCurrentWavFile() {
    if (!state.audioDataFloat) return;
    const samples = state.audioDataFloat;
    const numSamples = samples.length;
    const buffer = new ArrayBuffer(44 + numSamples * 2);
    const view = new DataView(buffer);

    const writeStr = (offset, str) => {
      for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
    };

    writeStr(0, "RIFF");
    view.setUint32(4, 36 + numSamples * 2, true);
    writeStr(8, "WAVE");
    writeStr(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // Mono
    view.setUint32(24, SAMPLE_RATE, true);
    view.setUint32(28, SAMPLE_RATE * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeStr(36, "data");
    view.setUint32(40, numSamples * 2, true);

    let offset = 44;
    for (let i = 0; i < numSamples; i++, offset += 2) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    }

    const blob = new Blob([buffer], { type: "audio/wav" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `topo-synth-${state.regionCode.toLowerCase()}-48khz.wav`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  // ============================================================================
  // 9. UI EVENT BINDINGS & STARTUP
  // ============================================================================
  function renderVisiblePanels() {
    renderElevationChart();
    if (state.audioDataFloat) {
      renderWaveformCanvas(state.audioDataFloat);
      renderSpectrogramCanvas(state.audioDataFloat);
    }
  }

  function initMobileControls() {
    const toolLabels = { pan: "Mover", freehand: "Dibujar", polyline: "Puntos", search: "Buscar", erase: "Borrar", fit: "Centrar" };
    document.querySelectorAll(".tool-btn").forEach((button) => {
      const label = document.createElement("span");
      label.className = "mobile-tool-label";
      label.textContent = toolLabels[button.dataset.tool];
      button.appendChild(label);
      button.setAttribute("aria-label", button.title);
    });

    const chassis = document.querySelector(".chassis");
    document.querySelectorAll(".mobile-panel-tabs button").forEach((button) => {
      button.addEventListener("click", () => {
        chassis.dataset.mobilePanel = button.dataset.mobilePanel;
        document.querySelectorAll(".mobile-panel-tabs button").forEach((tab) => {
          tab.setAttribute("aria-pressed", String(tab === button));
        });
        requestAnimationFrame(renderVisiblePanels);
      });
    });

    const controls = document.getElementById("mobile-synth-controls");
    const labels = { alt: "Altitud · tono", pend: "Pendiente · armónicos", rug: "Rugosidad · textura", spd: "Velocidad", exc: "Excitación · eco" };
    const setValue = (key, value) => {
      state.synthParams[key] = value;
      const unit = document.querySelector(`.knob-unit[data-knob="${key}"]`);
      unit.dataset.value = value.toFixed(2);
      updateKnobRotationVisual(unit, value, key);
      updateLiveSynthAudioParams(key, value);
    };
    Object.entries(labels).forEach(([key, label]) => {
      const row = document.createElement("div");
      row.className = "mobile-range-row";
      row.innerHTML = `<label for="mobile-${key}">${label}</label><output id="mobile-value-${key}" for="mobile-${key}">${formatKnobValueBadge(key, state.synthParams[key])}</output><input type="range" id="mobile-${key}" min="2" max="100" step="1" value="${Math.round(state.synthParams[key] * 100)}" aria-valuetext="${formatKnobValueBadge(key, state.synthParams[key])}">`;
      row.querySelector("input").addEventListener("input", (event) => {
        ensureAudioContext();
        setValue(key, Number(event.target.value) / 100);
        scheduleDebouncedRecalc();
      });
      controls.appendChild(row);
    });
    const reset = document.createElement("button");
    reset.type = "button";
    reset.className = "mobile-reset";
    reset.textContent = "Restablecer deslizadores";
    reset.addEventListener("click", () => {
      ensureAudioContext();
      Object.entries(synthDefaults).forEach(([key, value]) => setValue(key, value));
      scheduleDebouncedRecalc();
    });
    controls.appendChild(reset);

    // Only non-mouse pointers use this path; desktop scrubbing is unchanged.
    const bindTouchScrub = (element, getProgress) => {
      let pointerId = null;
      element.addEventListener("pointerdown", (event) => {
        if (event.pointerType === "mouse" || !mobileLayout.matches || !event.isPrimary) return;
        pointerId = event.pointerId;
        ensureAudioContext();
        element.setPointerCapture(pointerId);
        seekToProgress(getProgress(event));
      });
      element.addEventListener("pointermove", (event) => {
        if (event.pointerId === pointerId) seekToProgress(getProgress(event));
      });
      const end = () => { pointerId = null; };
      element.addEventListener("pointerup", end);
      element.addEventListener("pointercancel", end);
      element.addEventListener("lostpointercapture", end);
    };
    bindTouchScrub(document.getElementById("oscilloscope-panel"), (event) => {
      const rect = document.getElementById("scope-playhead-track").getBoundingClientRect();
      return Math.max(0, Math.min(1, (event.clientX - rect.left) / Math.max(1, rect.width)));
    });
    bindTouchScrub(document.getElementById("elevation-canvas"), (event) => {
      const rect = document.getElementById("elevation-canvas").getBoundingClientRect();
      return Math.max(0, Math.min(1, (event.clientX - rect.left - 38) / Math.max(20, rect.width - 50)));
    });
    mobileLayout.addEventListener("change", () => {
      requestAnimationFrame(() => {
        map.invalidateSize({ pan: false });
        renderVisiblePanels();
      });
    });
  }

  function bindUIEvents() {
    // Left toolbar buttons
    document.querySelectorAll(".tool-btn").forEach((btn) => {
      btn.addEventListener("click", () => selectTool(btn.dataset.tool));
    });

    // Locate / fit route button
    document.getElementById("btn-locate-route")?.addEventListener("click", () => {
      fitOrGenerateRoute();
    });

    // Map Search Bar & Dropdown
    const searchContainer = document.getElementById("map-search-container");
    const searchInput = document.getElementById("map-search-input");
    const searchDropdown = document.getElementById("map-search-dropdown");

    searchInput?.addEventListener("focus", () => {
      searchDropdown?.classList.remove("hidden");
    });
    searchInput?.addEventListener("click", () => {
      searchDropdown?.classList.remove("hidden");
    });

    document.addEventListener("click", (e) => {
      if (searchContainer && !searchContainer.contains(e.target) && e.target.id !== "tool-search") {
        searchDropdown?.classList.add("hidden");
      }
    });

    document.getElementById("map-search-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const val = searchInput?.value;
      searchDropdown?.classList.add("hidden");
      if (mobileLayout.matches) searchInput?.blur();
      searchWorldLocation(val);
    });

    // World / style Popover toggle
    const popover = document.getElementById("world-popover");
    document.getElementById("btn-menu-toggle")?.addEventListener("click", (e) => {
      e.stopPropagation();
      popover?.classList.toggle("hidden");
    });
    document.getElementById("coord-readout-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      searchDropdown?.classList.remove("hidden");
      searchInput?.focus();
    });

    document.addEventListener("click", (e) => {
      if (popover && !popover.contains(e.target) && e.target.id !== "btn-menu-toggle") {
        popover.classList.add("hidden");
      }
    });

    // Layer style buttons
    document.querySelectorAll(".btn-layer").forEach((btn) => {
      btn.addEventListener("click", () => setMapStyle(btn.dataset.style));
    });

    // Export WAV buttons (in Synth panel and in menu)
    document.getElementById("btn-download-wav")?.addEventListener("click", exportCurrentWavFile);
    document.getElementById("btn-menu-download-wav")?.addEventListener("click", exportCurrentWavFile);

    // Direct Scale and Synth Engine dropdowns
    document.getElementById("select-scale")?.addEventListener("change", (e) => {
      state.synthParams.scale = e.target.value;
      state.metrics.musical_key =
        e.target.value === "Continuous"
          ? "Libre"
          : e.target.value.split(" ").slice(0, 2).join(" ");
      updateTelemetryUI();
      synthesizeClientAudioAndSpectrogram();
    });

    document.getElementById("select-engine")?.addEventListener("change", (e) => {
      state.synthParams.engine = e.target.value;
      synthesizeClientAudioAndSpectrogram();
    });

    // Transport buttons
    document.getElementById("btn-play")?.addEventListener("click", () => {
      if (state.isPlaying) pauseAudioPlayback();
      else startAudioPlayback(state.playheadProgress);
    });

    document.getElementById("btn-stop")?.addEventListener("click", () => {
      stopAudioPlayback(false);
    });

    document.getElementById("btn-prev")?.addEventListener("click", () => {
      if (state.playheadProgress > 0.08) {
        seekToProgress(0);
      } else {
        const prevIdx =
          (state.currentPresetIndex - 1 + state.presets.length) % state.presets.length;
        loadPresetByIndex(prevIdx, state.isPlaying);
      }
    });

    document.getElementById("btn-next")?.addEventListener("click", () => {
      const nextIdx = (state.currentPresetIndex + 1) % state.presets.length;
      loadPresetByIndex(nextIdx, state.isPlaying);
    });

    // Transport range slider
    document.getElementById("transport-slider")?.addEventListener("input", (e) => {
      const prog = parseFloat(e.target.value) / 1000.0;
      seekToProgress(prog);
    });

    // Scrubbing on Waveform / Spectrogram panel
    const scopePanel = document.getElementById("oscilloscope-panel");
    let scrubbingScope = false;
    const scrubScopeFromEvent = (e) => {
      const track = document.getElementById("scope-playhead-track");
      if (!track) return;
      const rect = track.getBoundingClientRect();
      const prog = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      seekToProgress(prog);
    };
    scopePanel?.addEventListener("mousedown", (e) => {
      scrubbingScope = true;
      scrubScopeFromEvent(e);
    });
    window.addEventListener("mousemove", (e) => {
      if (scrubbingScope) scrubScopeFromEvent(e);
    });
    window.addEventListener("mouseup", () => {
      scrubbingScope = false;
    });

    // Scrubbing on Elevation Profile Chart
    const elevCanvas = document.getElementById("elevation-canvas");
    let scrubbingElev = false;
    const scrubElevFromEvent = (e) => {
      if (!elevCanvas) return;
      const rect = elevCanvas.getBoundingClientRect();
      const padLeft = 38;
      const padRight = 12;
      const plotW = Math.max(20, rect.width - padLeft - padRight);
      const prog = Math.max(0, Math.min(1, (e.clientX - rect.left - padLeft) / plotW));
      seekToProgress(prog);
    };
    elevCanvas?.addEventListener("mousedown", (e) => {
      scrubbingElev = true;
      scrubElevFromEvent(e);
    });
    window.addEventListener("mousemove", (e) => {
      if (scrubbingElev) scrubElevFromEvent(e);
    });
    window.addEventListener("mouseup", () => {
      scrubbingElev = false;
    });

    // Keyboard shortcuts (Space = Play/Pause, V = Pan, D = Freehand, P = Polyline)
    window.addEventListener("keydown", (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
      if (e.code === "Space") {
        e.preventDefault();
        if (state.isPlaying) pauseAudioPlayback();
        else startAudioPlayback(state.playheadProgress);
      } else if (e.key === "v" || e.key === "V") {
        selectTool("pan");
      } else if (e.key === "d" || e.key === "D") {
        selectTool("freehand");
      } else if (e.key === "p" || e.key === "P") {
        selectTool("polyline");
      } else if (e.key === "b" || e.key === "B") {
        e.preventDefault();
        selectTool("search");
      }
    });

    window.addEventListener("resize", () => {
      renderElevationChart();
      if (state.audioDataFloat) {
        renderWaveformCanvas(state.audioDataFloat);
        renderSpectrogramCanvas(state.audioDataFloat);
      }
    });
  }

  async function initApp() {
    initMap();
    initRotaryKnobs();
    initMobileControls();
    bindUIEvents();

    try {
      const res = await fetch("presets.json");
      if (res.ok) {
        const serverPresets = await res.json();
        if (Array.isArray(serverPresets) && serverPresets.length > 0) {
          state.presets = serverPresets;
        }
      }
    } catch (_) {}

    populatePresetsMenu();
    selectTool(mobileLayout.matches ? "pan" : "freehand");
    loadPresetByIndex(0, false);
  }

  window.addEventListener("DOMContentLoaded", initApp);
})();
