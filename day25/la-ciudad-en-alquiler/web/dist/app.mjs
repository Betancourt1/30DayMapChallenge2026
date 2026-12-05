import { SIDE, NUCLEUS_IDS, DEFAULT_CONFIG, createWorld, advance, turnRandomness } from "./model.mjs";
import { scaleForLayer, nucleusColors, regionColor, money, paintMap, paintChart, paintHousingChart } from "./maps.mjs";
import { renderHistogram } from "./histograms.mjs";
import { rectangleBetween, createRegion, measureRegion } from "./region.mjs";
import { createPermanence, housingChange, incomeGroups, rentExitTurn, summarizePermanence, trackPermanence } from "./permanence.mjs";
import { setupPresets } from "./presets.mjs";
import { recordSimulation } from "./video.mjs";

const get = id => document.getElementById(id);
const map = get("city-map");
const brush = get("map-brush");
const selectRegion = get("select-region");
const clearRegion = get("clear-region");
const tapSelection = window.matchMedia("(max-width: 560px), (any-pointer: coarse)");
const layerButtons = [...document.querySelectorAll("[data-layer]")];
const turnRanges = [get("turn-range"), get("rent-turn-range")];
const rentPlay = get("rent-play");
const playButtons = [get("play"), rentPlay];
const rentHistogram = get("rent-histogram");
const incomeHistogram = get("income-histogram");
const attractionTick = get("attraction-tick");
const flowOption = get("flows");
const chart = get("rent-chart");
const housingChart = get("housing-chart");
const videoButton = get("export-video");
const videoProgress = get("video-progress");
const videoStatus = get("video-status");
const cancelVideo = get("cancel-video");
const readyVideo = get("video-ready");
const formatNumber = new Intl.NumberFormat("es-MX", { maximumFractionDigits: 0 });
const formatShare = new Intl.NumberFormat("es-MX", { style: "percent", maximumFractionDigits: 1 });
const form = get("settings-form");
const distributionGroups = [...form.querySelectorAll("[data-distribution-key]")];
for (const group of distributionGroups) {
  const key = group.dataset.distributionKey;
  const controls = get("distribution-controls").content.cloneNode(true);
  controls.querySelector("[data-distribution-title]").textContent =
    key === "income" ? "Distribución de salarios" : "Distribución de rentas";
  for (const field of controls.querySelectorAll("[data-parameter]")) {
    field.name = key + field.dataset.parameter;
  }
  group.append(controls);
}
const fields = [...form.querySelectorAll("input, select")];
const rules = [...document.querySelectorAll("[data-rule]")];
const settingsError = get("settings-error");
const formatParameterShare = new Intl.NumberFormat("es-MX", { style: "percent", maximumFractionDigits: 6 });
const formatShape = new Intl.NumberFormat("es-MX", { maximumFractionDigits: 6 });
const formatCenters = new Intl.ListFormat("es-MX");
let appliedConfig;
let world;
let history;
let permanence;
let turn;
let layer = "offer";
let selected = null;
let region = null;
let drag = null;
let keyboardAnchor = null;
let selectingRegion = false;
let firstRegionCorner = null;
let timer = null;
let videoController = null;

function stop() {
  if (timer !== null) clearInterval(timer);
  timer = null;
  setPlaybackLabel("Reproducir");
}

function setPlaybackLabel(label) {
  for (const button of playButtons) button.textContent = label;
  rentPlay.setAttribute("aria-label", label + " desde el histograma de rentas");
}

function togglePlayback() {
  if (timer !== null) {
    stop();
    return;
  }
  setPlaybackLabel("Pausar");
  timer = setInterval(() => seek(turn + 1), appliedConfig.stepMs);
}

async function exportVideo() {
  stop();
  const controller = new AbortController();
  videoController = controller;
  videoButton.disabled = true;
  get("video-export").hidden = false;
  videoProgress.hidden = false;
  videoProgress.value = 0;
  videoProgress.max = appliedConfig.maxTurn + 1;
  cancelVideo.hidden = false;
  cancelVideo.disabled = false;
  if (!readyVideo.hidden) URL.revokeObjectURL(readyVideo.href);
  readyVideo.hidden = true;
  videoStatus.textContent = "Grabando video sin audio…";
  try {
    const layerLabel = layerButtons.find(button => button.dataset.layer === layer).textContent.trim();
    const blob = await recordSimulation({
      world, initial: history[0], layer, layerLabel, showFlows: flowOption.checked,
      signal: controller.signal, progress: exportTurn => { videoProgress.value = exportTurn + 1; },
    });
    const extension = blob.type.startsWith("video/mp4") ? "mp4" : "webm";
    readyVideo.download = "simulacion-alquiler." + extension;
    readyVideo.href = URL.createObjectURL(blob);
    readyVideo.hidden = false;
    videoStatus.textContent = "Video listo para descargar.";
    readyVideo.click();
  } catch (error) {
    videoStatus.textContent = controller.signal.aborted ? "Grabación cancelada." : error.message;
  } finally {
    videoController = null;
    videoButton.disabled = false;
    cancelVideo.hidden = true;
    videoProgress.hidden = true;
  }
}

const moveReasons = { forced: "por renta", voluntary: "voluntaria", return: "tras espera" };
const rowOf = cell => 1 + Math.floor(cell / SIDE);
const columnOf = cell => 1 + cell % SIDE;

const formatAttraction = new Intl.NumberFormat("es-MX", { maximumFractionDigits: 3 });
const status = get("activity-status");
const rentRows = [...NUCLEUS_IDS, "Selección"].map((id, i) => {
  const row = get("nucleus-stats").insertRow();
  const header = document.createElement("th");
  header.scope = "row";
  const badge = document.createElement("span");
  badge.className = "nucleus-badge";
  badge.textContent = id;
  badge.style.background = nucleusColors[i] ?? regionColor;
  header.append(badge);
  row.append(header);
  return { row, rent: row.insertCell(), occupancy: row.insertCell() };
});
const permanenceRows = incomeGroups.map(({ label, color }) => {
  const key = document.createElement("span");
  const swatch = document.createElement("i");
  swatch.className = "income-swatch";
  swatch.style.background = color;
  swatch.setAttribute("aria-hidden", "true");
  key.append(swatch, label);
  get("income-group-keys").append(key);
  const row = get("permanence-counts").insertRow();
  const header = document.createElement("th");
  header.scope = "row";
  header.append(key.cloneNode(true));
  row.append(header);
  return Array.from({ length: 4 }, () => row.insertCell());
});
const housingChangeLabels = {
  vacant: "Vacante", permanent: "Permanece el hogar inicial", returned: "Regresó el hogar inicial",
  replacement: "Llegó otro hogar", filled: "Se ocupó una vacante inicial",
};

function inspectPermanence(state, resident) {
  const original = permanence.initial.occupants[selected];
  const describe = agent => agent === -1 ? "—" : "Hogar " + formatNumber.format(agent + 1) +
    " · " + incomeGroups[permanence.group[agent]].label + " · " + money.format(world.income[agent]);
  get("inspect-change").textContent = housingChangeLabels[housingChange(permanence, state, selected)];
  get("inspect-initial-resident").textContent = describe(original);
  get("inspect-current-resident").textContent = describe(resident);
  const home = state.homes[original];
  get("inspect-initial-location").textContent = original === -1 ? "—" :
    home === -1 ? "En búsqueda" : home === selected ? "En esta vivienda" :
      "Fila " + rowOf(home) + ", columna " + columnOf(home);
  const exit = rentExitTurn(permanence, state, selected);
  get("inspect-rent-exit").textContent = exit ? "Turno " + exit : "—";
}

function inspect(state, active) {
  get("inspection").hidden = selected === null;
  get("inspection-help").hidden = selected !== null;
  if (selected === null) return;

  const row = rowOf(selected);
  const column = columnOf(selected);
  const nucleus = world.nuclei[world.nucleusByCell[selected]];
  get("cell-label").textContent = "Fila " + row + " · Columna " + column + (nucleus ? " · Núcleo " + nucleus.id : "");
  const agent = state.occupants[selected];
  get("inspect-offer").textContent = money.format(state.offers[selected]);
  get("inspect-paid").textContent = agent === -1 ? "—" : money.format(state.paid[agent]);
  get("inspect-income").textContent = agent === -1 ? "—" : money.format(world.income[agent]);
  get("inspect-attraction").textContent = formatAttraction.format(active ? world.attraction[selected] : 0);
  get("inspect-state").textContent = agent === -1 ? "Vacante" : "Vence en turno " + state.expires[agent];
  const arrival = state.moves.find(move => move.destination === selected && move.agent === agent);
  get("inspect-arrival").textContent = arrival?.reason === "entry" ? "Primer contrato" : arrival
    ? "Fila " + rowOf(arrival.origin) + ", col. " + columnOf(arrival.origin) + " · " + moveReasons[arrival.reason]
    : "—";
  get("inspect-permanence").hidden = layer !== "permanence";
  if (layer === "permanence") inspectPermanence(state, agent);
}

function renderPermanence(state) {
  const summary = summarizePermanence(permanence, state, region);
  for (const [index, totals] of summary.entries()) {
    const values = [totals.original, totals.remaining, totals.rentExits, totals.arrivals];
    permanenceRows[index].forEach((cell, col) => { cell.textContent = formatNumber.format(values[col]); });
  }
  get("permanence-scope").textContent = (region ? "Selección" : "Toda la malla") + " · Turno " + turn;
  get("income-group-cuts").textContent = "Terciles fijos del ingreso inicial. Cortes en " +
    money.format(permanence.lowerCut) + " y " + money.format(permanence.upperCut) + ".";
}

function render() {
  const state = history[turn];
  const results = resultHistory();
  const local = results[turn];
  const { maxTurn, attractionStarts, attractionBonus } = appliedConfig;
  const active = attractionBonus > 0 && turn >= attractionStarts;
  get("turn").textContent = String(turn);
  for (const range of turnRanges) {
    range.value = String(turn);
    range.setAttribute("aria-valuetext", "Turno " + turn + " de " + maxTurn);
  }
  get("previous").disabled = turn === 0;
  get("next").disabled = turn === maxTurn;
  for (const button of playButtons) button.disabled = turn === maxTurn;
  status.textContent = attractionBonus === 0 ? "Atractivo desactivado"
    : active ? "Tres núcleos activos" : "Núcleos desde el turno " + attractionStarts;
  status.classList.toggle("active", active);

  const scale = scaleForLayer(world, layer);
  const showPermanence = layer === "permanence";
  get("rent-map-scale").hidden = showPermanence;
  get("flow-option").hidden = showPermanence;
  get("permanence-key").hidden = !showPermanence;
  get("permanence-panel").hidden = !showPermanence;
  if (showPermanence) {
    renderPermanence(state);
  } else {
    get("gradient").style.background = "linear-gradient(90deg," + scale.colors.join(",") + ")";
    for (const [i, name] of ["low", "middle", "high"].entries()) get("scale-" + name).textContent = scale.labels[i];
  }
  for (const id of ["flow-key", "arrival-key", "exit-key"]) get(id).hidden = showPermanence || !flowOption.checked;

  paintMap(map, world, state, layer, scale.bounds, flowOption.checked, selected, active, showPermanence ? permanence : null);
  get("move-count").textContent = formatNumber.format(local.stats.moves);
  get("entry-count").textContent = formatNumber.format(local.stats.entries);
  get("exit-count").textContent = formatNumber.format(local.stats.exits ?? state.exits.length);
  get("waiting-count").textContent = formatNumber.format(state.stats.waiting);
  get("rental-count").textContent = formatNumber.format(local.stats.rentals);
  get("cumulative-rentals").textContent = formatNumber.format(local.stats.cumulativeRentals);
  get("occupied-count").textContent = formatNumber.format(local.housed);
  get("vacant-count").textContent = formatNumber.format(local.stats.vacancies);
  for (const [i, row] of rentRows.entries()) {
    const area = local.stats.nuclei[i];
    row.row.hidden = !area;
    if (!area) continue;
    row.rent.textContent = money.format(area.rent);
    row.occupancy.textContent = formatShare.format(area.occupancy);
  }
  drawCharts(results);
  inspect(state, active);
}

function resultHistory() {
  if (!region) return history;
  const results = region.history;
  while (results.length <= turn) {
    results.push(measureRegion(history[results.length], region, results.at(-1)?.stats.cumulativeRentals ?? 0));
  }
  return results;
}

function drawCharts(results) {
  paintChart(chart, results, turn, appliedConfig);
  paintHousingChart(housingChart, results, turn, appliedConfig.maxTurn, formatNumber, region?.cells.length);
}

function renderDistributions(refreshIncome = false) {
  const state = history[turn];
  const offers = step => region ? region.cells.map(cell => history[step].offers[cell]) : history[step].offers;
  const baseline = turn === 0 ? null : offers(0);
  renderHistogram(rentHistogram, offers(turn), "Viviendas", { baseline, turn });
  get("rent-histogram-turn").textContent = String(turn);
  get("rent-baseline-key").hidden = turn === 0;
  if (region) {
    const incomes = region.cells.filter(cell => state.occupants[cell] !== -1)
      .map(cell => world.income[state.occupants[cell]]);
    renderHistogram(incomeHistogram, incomes, "Hogares");
  } else if (refreshIncome) {
    renderHistogram(incomeHistogram, world.income, "Hogares");
  }
}

function seek(target) {
  const maxTurn = appliedConfig.maxTurn;
  const requested = Math.min(maxTurn, Math.max(0, target));
  while (history.length <= requested) {
    const draws = turnRandomness(world, history.length);
    const previous = history.at(-1);
    const state = advance(world, previous, draws);
    trackPermanence(permanence, previous, state);
    history.push(state);
  }
  turn = requested;
  if (turn === maxTurn) stop();
  render();
  renderDistributions();
}

function describeDistribution(config, key) {
  const family = config[key + "Distribution"];
  const amount = suffix => money.format(config[key + suffix]);
  const shape = suffix => formatShape.format(config[key + suffix]);
  const range = () => " entre " + amount("Min") + " y " + amount("Max");
  const normalParams = (prefix = "") => "media de " + amount(prefix + "Mean") +
    " y desviación estándar de " + amount(prefix + "Deviation");
  switch (family) {
    case "uniform":
      return "uniforme" + range();
    case "triangular":
      return "triangular" + range() + ", con moda de " + amount("Mode");
    case "weibull":
      return "Weibull con forma de " + shape("WeibullShape") + " y escala de " + amount("WeibullScale");
    case "pareto":
      return "Pareto con mínimo de " + amount("ParetoMin") + " y exponente de " + shape("ParetoShape");
    case "mixture":
      return "mezcla de dos normales truncadas, con " + normalParams() + " para el grupo 1 y " +
        normalParams("Second") + " para el grupo 2 (peso del " +
        formatParameterShare.format(config[key + "SecondShare"]) + ")";
    case "lognormal":
      return "lognormal con " + normalParams();
    default:
      return "normal truncada con " + normalParams();
  }
}

function updateConfigReadouts(config) {
  const initiallyHoused = history[0].housed;
  const vacancies = history[0].stats.vacancies;
  for (const range of turnRanges) range.max = String(config.maxTurn);
  get("timeline-total").textContent = " / " + config.maxTurn;
  get("initial-households").textContent = formatNumber.format(config.households);
  get("initial-vacancies").textContent = formatNumber.format(vacancies);
  const marksActivation = config.attractionBonus > 0 && config.attractionStarts <= config.maxTurn;
  attractionTick.hidden = !marksActivation;
  get("attraction-key").hidden = !marksActivation;
  attractionTick.style.setProperty("--attraction-position", config.attractionStarts / config.maxTurn);

  const windowSize = 2 * config.vacancyRadius + 1;
  const values = {
    ...config,
    households: formatNumber.format(config.households),
    initiallyHoused: formatNumber.format(initiallyHoused),
    initiallyWaiting: formatNumber.format(history[0].stats.waiting),
    vacancies: formatNumber.format(vacancies),
    rentSample: formatNumber.format(world.rentSample),
    incomeDistribution: describeDistribution(config, "income"),
    rentDistribution: describeDistribution(config, "rent"),
    targetRentShare: formatParameterShare.format(config.targetRentShare),
    maxRentShare: formatParameterShare.format(config.maxRentShare),
    search: formatParameterShare.format(config.search),
    rentAdaptability: formatParameterShare.format(config.rentAdaptability),
    applicationSurchargeCap: formatParameterShare.format(config.applicationSurchargeCap),
    renewalAdjustment: formatParameterShare.format(config.renewalAdjustment),
    maxElapsed: config.lease - 1,
    vacancyWindow: windowSize + " × " + windowSize,
    centers: formatCenters.format(world.nuclei.map(({ id, x, y }) => id + " (" + (y + 1) + ", " + (x + 1) + ")")),
  };
  for (const item of rules) item.textContent = String(values[item.dataset.rule]);
}

function restart(config, rentSample = 0) {
  stop();
  const created = createWorld(config, rentSample);
  world = created.world;
  appliedConfig = world.config;
  history = [created.initial];
  permanence = createPermanence(world.income, created.initial);
  selected = null;
  drag = null;
  keyboardAnchor = null;
  endRegionSelection();
  if (region) region = createRegion(world, region.bounds);
  turn = 0;
  updateConfigReadouts(appliedConfig);
  updateRegionReadouts();
  renderDistributions(true);
  render();
}

function displayValue(field, value) {
  return field.hasAttribute("data-percent") ? Number((100 * value).toFixed(6)) : value;
}

function updateDistributionFields() {
  for (const group of distributionGroups) {
    const family = form.elements[group.dataset.distributionKey + "Distribution"].value;
    for (const label of group.querySelectorAll("[data-families]")) {
      label.hidden = !label.dataset.families.split(" ").includes(family);
      label.querySelector("input").disabled = label.hidden;
    }
    for (const labelText of group.querySelectorAll("[data-mixture-label]")) {
      labelText.textContent = family === "mixture" ? labelText.dataset.mixtureLabel : labelText.dataset.simpleLabel;
    }
  }
}

function distributionError(config, key) {
  const family = config[key + "Distribution"];
  if (family !== "uniform" && family !== "triangular") return "";
  const low = config[key + "Min"];
  const high = config[key + "Max"];
  const mode = config[key + "Mode"];
  const variable = key === "income" ? "los salarios" : "las rentas";
  if (low > high) return "Para " + variable + ", el mínimo debe ser menor o igual al máximo.";
  if (family === "triangular" && (mode < low || mode > high)) {
    return "Para " + variable + ", la moda debe estar entre el mínimo y el máximo.";
  }
  return "";
}

function loadFields(config) {
  settingsError.hidden = true;
  for (const field of fields) field.value = String(displayValue(field, config[field.name]));
  updateDistributionFields();
}

function readFields() {
  return Object.fromEntries(fields.map(field => {
    if (field.tagName === "SELECT") return [field.name, field.value];
    const value = field.disabled ? appliedConfig[field.name] : field.valueAsNumber;
    if (!field.hasAttribute("data-percent")) return [field.name, value];
    // Displaying an exact fraction as a decimal percentage should not change the default.
    const original = appliedConfig[field.name];
    const fallback = DEFAULT_CONFIG[field.name];
    const fraction = value === displayValue(field, original) ? original
      : value === displayValue(field, fallback) ? fallback : value / 100;
    return [field.name, fraction];
  }));
}

function configError(config) {
  const positions = new Set(NUCLEUS_IDS.map(id => config["row" + id] * SIDE + config["column" + id]));
  return config.targetRentShare > config.maxRentShare ? "La renta objetivo debe ser menor o igual al tope."
    : positions.size !== NUCLEUS_IDS.length ? "Los núcleos deben ubicarse en celdas distintas."
    : distributionError(config, "income") || distributionError(config, "rent");
}

function validatePresetConfig(input) {
  if (!input || typeof input !== "object" || Array.isArray(input)) throw new Error("Faltan los parámetros del preset.");
  const config = {};
  for (const field of fields) {
    const { name } = field;
    // Presets saved before the surcharge preserve their original pricing behavior.
    const defaultValue = name === "applicationSurchargeCap" ? 0 : DEFAULT_CONFIG[name];
    const value = Object.hasOwn(input, name) ? input[name] : defaultValue;
    if (field.tagName === "SELECT") {
      if (![...field.options].some(option => option.value === value)) {
        throw new Error("El preset contiene una distribución desconocida.");
      }
    } else {
      const scale = field.hasAttribute("data-percent") ? 100 : 1;
      const min = Number(field.min) / scale;
      const max = Number(field.max) / scale;
      if (!Number.isFinite(value) || value < min || value > max || (field.step === "1" && !Number.isInteger(value))) {
        throw new Error("El preset contiene un valor fuera del rango de parámetros.");
      }
    }
    config[name] = value;
  }
  const error = configError(config);
  if (error) throw new Error(error);
  return config;
}

function select(cell) {
  selected = cell;
  render();
}

for (const button of playButtons) button.addEventListener("click", togglePlayback);
get("previous").addEventListener("click", () => { stop(); seek(turn - 1); });
get("next").addEventListener("click", () => { stop(); seek(turn + 1); });
get("reset").addEventListener("click", () => restart(appliedConfig, world.rentSample + 1));
videoButton.addEventListener("click", exportVideo);
cancelVideo.addEventListener("click", () => {
  videoController?.abort();
  cancelVideo.disabled = true;
});
for (const range of turnRanges) {
  range.addEventListener("input", () => { stop(); seek(Number(range.value)); });
}
flowOption.addEventListener("change", render);
form.addEventListener("submit", event => {
  event.preventDefault();
  const config = readFields();
  const error = configError(config);
  settingsError.textContent = error;
  settingsError.hidden = !error;
  if (error) return;
  restart(config);
  loadFields(appliedConfig);
  const settings = get("settings");
  settings.open = false;
  settings.querySelector("summary").focus();
});
get("load-defaults").addEventListener("click", () => loadFields(DEFAULT_CONFIG));
form.addEventListener("input", event => {
  settingsError.hidden = true;
  if (event.target.tagName === "SELECT") updateDistributionFields();
});
for (const button of layerButtons) {
  button.addEventListener("click", () => {
    layer = button.dataset.layer;
    for (const option of layerButtons) option.setAttribute("aria-pressed", String(option === button));
    render();
  });
}

function cellAt(event) {
  const bounds = map.getBoundingClientRect();
  const x = Math.max(0, Math.min(SIDE - 1, Math.floor((event.clientX - bounds.left) / bounds.width * SIDE)));
  const y = Math.max(0, Math.min(SIDE - 1, Math.floor((event.clientY - bounds.top) / bounds.height * SIDE)));
  return y * SIDE + x;
}

function drawBrush(bounds) {
  brush.hidden = !bounds;
  if (!bounds) return;
  const { left, right, top, bottom } = bounds;
  const percent = cells => 100 * cells / SIDE + "%";
  brush.style.left = percent(left);
  brush.style.top = percent(top);
  brush.style.width = percent(right - left + 1);
  brush.style.height = percent(bottom - top + 1);
}

function endRegionSelection() {
  selectingRegion = false;
  firstRegionCorner = null;
}

function drawRegionSelection() {
  brush.classList.toggle("anchor", firstRegionCorner !== null);
  drawBrush(firstRegionCorner === null ? region?.bounds : rectangleBetween(firstRegionCorner, firstRegionCorner));
}

function updateRegionReadouts() {
  drawRegionSelection();
  selectRegion.setAttribute("aria-pressed", String(selectingRegion));
  clearRegion.hidden = !region;
  get("region-mobility-help").hidden = !region;
  get("waiting-label").textContent = region ? "Sin vivienda (ciudad)" : "Sin vivienda";
  get("rent-series-heading").textContent = region ? "Rentas en la selección" : "Rentas en los núcleos";
  get("rent-series-help").textContent = region ? "Medianas de la selección y sus intersecciones con los núcleos."
    : "Mediana ofertada de las viviendas de cada núcleo.";
  chart.setAttribute("aria-label", region ? "Evolución de la renta mediana dentro de la selección"
    : "Evolución de la renta mediana ofertada en los núcleos A, B y C");
  get("income-histogram-heading").textContent = region ? "Salarios de los hogares alojados en la selección" : "Salarios mensuales";
  get("distribution-region").hidden = !region;
  let label = tapSelection.matches ? "Toca una celda para verla."
    : "Arrastra sobre el mapa para filtrar los gráficos.";
  if (region) {
    const { left, right, top, bottom } = region.bounds;
    const range = (from, to) => from === to ? String(from + 1) : (from + 1) + "–" + (to + 1);
    label = "Filas " + range(top, bottom) + " · Columnas " + range(left, right) + " · " +
      formatNumber.format(region.cells.length) + (region.cells.length === 1 ? " vivienda" : " viviendas");
    get("distribution-region-label").textContent = label;
  }
  get("region-status").textContent = selectingRegion
    ? (firstRegionCorner === null ? "Toca la primera esquina de la zona." : "Ahora toca la esquina opuesta.")
    : label;
}

function filterRegion(bounds) {
  endRegionSelection();
  region = bounds ? createRegion(world, bounds) : null;
  updateRegionReadouts();
  render();
  renderDistributions(true);
}

selectRegion.addEventListener("click", () => {
  if (selectingRegion) endRegionSelection();
  else selectingRegion = true;
  keyboardAnchor = null;
  updateRegionReadouts();
});
tapSelection.addEventListener("change", () => {
  if (!tapSelection.matches) endRegionSelection();
  updateRegionReadouts();
});
clearRegion.addEventListener("click", () => {
  keyboardAnchor = null;
  filterRegion(null);
  map.focus({ preventScroll: true });
});

map.addEventListener("pointerdown", event => {
  if (!event.isPrimary || event.button !== 0) return;
  keyboardAnchor = null;
  drag = { pointerId: event.pointerId, x: event.clientX, y: event.clientY, start: cellAt(event), moved: false };
  map.setPointerCapture(event.pointerId);
});
map.addEventListener("pointermove", event => {
  if (drag?.pointerId !== event.pointerId) return;
  if (!drag.moved && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 5) return;
  drag.moved = true;
  if (event.pointerType !== "touch" && !selectingRegion) drawBrush(rectangleBetween(drag.start, cellAt(event)));
});
map.addEventListener("pointerup", event => {
  if (drag?.pointerId !== event.pointerId) return;
  const { start, moved } = drag;
  drag = null;
  if (moved && (event.pointerType === "touch" || selectingRegion)) return;
  const cell = cellAt(event);
  if (selectingRegion && firstRegionCorner === null) {
    firstRegionCorner = cell;
    updateRegionReadouts();
  } else if (selectingRegion || moved) {
    selected = null;
    filterRegion(rectangleBetween(firstRegionCorner ?? start, cell));
  } else {
    select(cell);
  }
});
function cancelMapPointer(event) {
  if (drag?.pointerId !== event.pointerId) return;
  drag = null;
  drawRegionSelection();
}
map.addEventListener("pointercancel", cancelMapPointer);
map.addEventListener("lostpointercapture", cancelMapPointer);
map.addEventListener("keydown", event => {
  if (event.key === "Escape" && (selectingRegion || region)) {
    event.preventDefault();
    keyboardAnchor = null;
    if (selectingRegion) {
      endRegionSelection();
      updateRegionReadouts();
    } else {
      filterRegion(null);
    }
    return;
  }
  const offsets = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  const direction = offsets[event.key];
  if (!direction) return;
  event.preventDefault();
  const current = selected ?? Math.floor(SIDE / 2) * (SIDE + 1);
  const x = Math.min(SIDE - 1, Math.max(0, current % SIDE + direction[0]));
  const y = Math.min(SIDE - 1, Math.max(0, Math.floor(current / SIDE) + direction[1]));
  const cell = y * SIDE + x;
  if (event.shiftKey) {
    keyboardAnchor ??= current;
    selected = cell;
    filterRegion(rectangleBetween(keyboardAnchor, cell));
  } else {
    keyboardAnchor = null;
    select(cell);
  }
});

loadFields(DEFAULT_CONFIG);
restart(DEFAULT_CONFIG);
setupPresets(get("presets"), {
  snapshot: () => ({ config: appliedConfig, rentSample: world.rentSample }),
  validateConfig: validatePresetConfig,
  apply: preset => {
    restart(preset.config, preset.rentSample);
    loadFields(appliedConfig);
  },
});
const chartResize = new ResizeObserver(() => drawCharts(resultHistory()));
chartResize.observe(chart);
chartResize.observe(housingChart);
