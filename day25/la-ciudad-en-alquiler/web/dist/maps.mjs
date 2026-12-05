import { SIDE, HOME_COUNT } from "./model.mjs";
import { housingChange, incomeGroups, rentExitTurn } from "./permanence.mjs";

const layers = Object.freeze({
  offer: {
    colors: ["#263857", "#805989", "#efa85d"],
  },
  change: {
    bounds: [-35, 0, 35],
    colors: ["#38c3d7", "#282e41", "#f87c49"],
    labels: ["≤ −35 %", "0 %", "≥ +35 %"],
  },
  paid: {
    colors: ["#253451", "#2e8f86", "#b3ed9d"],
  },
});

const VACANT = "#202b3b";
const SCREEN = "#141b2a";
const FLOW = "#f6e678";
const ARRIVAL = "#eef9ff";
const EXIT = "#ff7d98";
const MONO = '"Cascadia Mono", "DejaVu Sans Mono", Consolas, monospace';
const STEP = 22;
const GRID_SIZE = SIDE * STEP;
const BLOCK = 5;
const BLOCKS_PER_SIDE = SIDE / BLOCK;
export const nucleusColors = ["#80ebcd", "#ffe086", "#d6adff"];
export const regionColor = "#a4d9ff";
const rentSeriesColors = [...nucleusColors, regionColor];
const linePatterns = [[], [12, 5], [3, 5], [10, 3, 2, 3]];

export const money = new Intl.NumberFormat("es-MX", {
  style: "currency", currency: "MXN", maximumFractionDigits: 0,
});

function rgb(hex) {
  const n = Number.parseInt(hex.slice(1), 16);
  return [n >> 16, n >> 8 & 255, n & 255];
}

function palette(colors) {
  const stops = colors.map(rgb);
  return Array.from({ length: 201 }, (_, position) => {
    const side = position > 100 ? 1 : 0;
    const weight = (position - 100 * side) / 100;
    const value = stops[side].map((channel, i) => Math.round(channel + (stops[side + 1][i] - channel) * weight));
    return "rgb(" + value.join(",") + ")";
  });
}

const palettes = Object.fromEntries(Object.entries(layers).map(([layer, scale]) => [layer, palette(scale.colors)]));

export function scaleForLayer(world, layer) {
  if (layer === "permanence") {
    return { colors: incomeGroups.map(group => group.color), labels: incomeGroups.map(group => group.label), categorical: true };
  }
  const scale = layers[layer];
  if (layer === "change") return scale;
  const bounds = world.rentBounds;
  const labels = bounds.map((amount, i) => ["≤ ", "", "≥ "][i] + money.format(amount));
  return { colors: scale.colors, bounds, labels };
}

function cellColor(layer, value, bounds) {
  const [min, middle, max] = bounds;
  const n = value < middle ? 100 * (value - min) / (middle - min) : 100 + 100 * (value - middle) / (max - middle);
  return palettes[layer][Math.round(Math.min(200, Math.max(0, n)))];
}

const centerX = cell => (cell % SIDE + .5) * STEP;
const centerY = cell => (Math.floor(cell / SIDE) + .5) * STEP;
const blockOf = cell => Math.floor(cell % SIDE / BLOCK) + BLOCKS_PER_SIDE * Math.floor(Math.floor(cell / SIDE) / BLOCK);

function dot(ctx, cell, radius, fill, outline) {
  ctx.beginPath();
  ctx.arc(centerX(cell), centerY(cell), radius, 0, 2 * Math.PI);
  ctx.fillStyle = fill;
  ctx.fill();
  if (outline) {
    ctx.strokeStyle = outline;
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }
}

function strongestFlows(moves) {
  const flows = new Map();
  for (const { origin, destination } of moves) {
    if (origin === -1) continue;
    const startBlock = blockOf(origin);
    const endBlock = blockOf(destination);
    if (startBlock === endBlock) continue;
    const key = startBlock * BLOCKS_PER_SIDE ** 2 + endBlock;
    if (!flows.has(key)) flows.set(key, { count: 0, x0: 0, y0: 0, x1: 0, y1: 0 });
    const flow = flows.get(key);
    flow.count++;
    flow.x0 += centerX(origin);
    flow.y0 += centerY(origin);
    flow.x1 += centerX(destination);
    flow.y1 += centerY(destination);
  }
  return [...flows.values()].sort((a, b) => b.count - a.count).slice(0, 20).reverse();
}

function arrow(ctx, flow) {
  const { count } = flow;
  const x0 = flow.x0 / count;
  const y0 = flow.y0 / count;
  const x1 = flow.x1 / count;
  const y1 = flow.y1 / count;
  const length = Math.hypot(x1 - x0, y1 - y0);
  const normalX = (y0 - y1) / length;
  const normalY = (x1 - x0) / length;
  const bend = Math.min(28, length * .15);
  const controlX = (x0 + x1) / 2 + normalX * bend;
  const controlY = (y0 + y1) / 2 + normalY * bend;
  const direction = Math.atan2(y1 - controlY, x1 - controlX);
  const stroke = 2.5 + 2 * Math.sqrt(count);
  const head = 10 + stroke * .75;
  const endX = x1 - Math.cos(direction) * 7;
  const endY = y1 - Math.sin(direction) * 7;

  ctx.beginPath();
  ctx.moveTo(x0, y0);
  ctx.quadraticCurveTo(controlX, controlY, endX, endY);
  ctx.lineCap = "round";
  ctx.strokeStyle = "rgba(11,17,29,.84)";
  ctx.lineWidth = stroke + 2.3;
  ctx.stroke();
  ctx.strokeStyle = FLOW;
  ctx.lineWidth = stroke;
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(endX, endY);
  ctx.lineTo(endX - head * Math.cos(direction - .55), endY - head * Math.sin(direction - .55));
  ctx.lineTo(endX - head * Math.cos(direction + .55), endY - head * Math.sin(direction + .55));
  ctx.closePath();
  ctx.fillStyle = FLOW;
  ctx.fill();
}

function paintNuclei(ctx, { nuclei, config }, active) {
  for (const [i, { x, y }] of nuclei.entries()) {
    ctx.beginPath();
    ctx.arc((x + .5) * STEP, (y + .5) * STEP, config.attractionRadius * STEP, 0, Math.PI * 2);
    ctx.setLineDash([9, 8]);
    ctx.strokeStyle = "rgba(11,17,29,.87)";
    ctx.lineWidth = 5.5;
    ctx.stroke();
    ctx.strokeStyle = active ? nucleusColors[i] : "#b3c2d9";
    ctx.lineWidth = 2.9;
    ctx.stroke();
  }
  ctx.setLineDash([]);
}

function paintNucleusLabels(ctx, nuclei, active) {
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = "700 22px " + MONO;
  for (const [i, { id, x, y }] of nuclei.entries()) {
    const cx = (x + .5) * STEP;
    const cy = (y + .5) * STEP;
    ctx.beginPath();
    ctx.rect(cx - 15, cy - 15, 30, 30);
    ctx.fillStyle = active ? nucleusColors[i] : SCREEN;
    ctx.fill();
    ctx.lineWidth = 2.8;
    ctx.strokeStyle = active ? SCREEN : nucleusColors[i];
    ctx.stroke();
    ctx.fillStyle = active ? SCREEN : nucleusColors[i];
    ctx.fillText(id, cx, cy + 1);
  }
}

function paintPermanenceMarks(ctx, state, trace) {
  for (const [cell, resident] of state.occupants.entries()) {
    const x = centerX(cell);
    const y = centerY(cell);
    if (resident !== -1) {
      const change = housingChange(trace, state, cell);
      ctx.fillStyle = SCREEN;
      ctx.strokeStyle = SCREEN;
      ctx.lineWidth = 1.7;
      if (change === "replacement") {
        ctx.fillRect(x + 2, y - 8, 6, 6);
      } else if (change === "filled" || change === "returned") {
        ctx.beginPath();
        ctx.arc(x + 5, y - 5, 3, 0, 2 * Math.PI);
        if (change === "filled") ctx.fill();
        else ctx.stroke();
      }
    }
    if (rentExitTurn(trace, state, cell)) {
      ctx.beginPath();
      ctx.moveTo(x - 8, y + 2);
      ctx.lineTo(x - 2, y + 8);
      ctx.moveTo(x - 2, y + 2);
      ctx.lineTo(x - 8, y + 8);
      ctx.strokeStyle = SCREEN;
      ctx.lineWidth = 4;
      ctx.stroke();
      ctx.strokeStyle = EXIT;
      ctx.lineWidth = 2;
      ctx.stroke();
    }
  }
}

export function paintMap(canvas, world, state, layer, bounds, showFlows, selection, active, permanence = null) {
  const ctx = canvas.getContext("2d");
  ctx.setTransform(canvas.width / GRID_SIZE, 0, 0, canvas.height / GRID_SIZE, 0, 0);
  ctx.fillStyle = SCREEN;
  ctx.fillRect(0, 0, GRID_SIZE, GRID_SIZE);

  for (const [cell, agent] of state.occupants.entries()) {
    if (permanence) {
      ctx.fillStyle = agent === -1 ? VACANT : incomeGroups[permanence.group[agent]].color;
    } else {
      let value = state.offers[cell];
      if (layer === "change") value = 100 * (value / world.baseRents[cell] - 1);
      if (layer === "paid" && agent !== -1) value = state.paid[agent];
      ctx.fillStyle = layer === "paid" && agent === -1 ? VACANT : cellColor(layer, value, bounds);
    }
    ctx.fillRect(cell % SIDE * STEP, Math.floor(cell / SIDE) * STEP, STEP - .9, STEP - .9);
    if (agent === -1) {
      ctx.fillStyle = SCREEN;
      ctx.fillRect(centerX(cell) - 3, centerY(cell) - 3, 6, 6);
      ctx.fillStyle = "#e2edf7";
      ctx.fillRect(centerX(cell) - 1.5, centerY(cell) - 1.5, 3, 3);
    }
  }

  ctx.beginPath();
  for (let position = BLOCK; position < SIDE; position += BLOCK) {
    const coordinate = position * STEP - .5;
    ctx.moveTo(coordinate, 0);
    ctx.lineTo(coordinate, GRID_SIZE);
    ctx.moveTo(0, coordinate);
    ctx.lineTo(GRID_SIZE, coordinate);
  }
  ctx.lineWidth = 1.3;
  ctx.strokeStyle = "rgba(184,201,229,.37)";
  ctx.stroke();
  paintNuclei(ctx, world, active);

  if (showFlows && !permanence) {
    for (const flow of strongestFlows(state.moves)) arrow(ctx, flow);
    for (const { destination } of state.moves) dot(ctx, destination, 4.5, ARRIVAL, SCREEN);
    for (const source of state.exits) dot(ctx, source, 5, EXIT, SCREEN);
  }

  paintNucleusLabels(ctx, world.nuclei, active);
  if (permanence) paintPermanenceMarks(ctx, state, permanence);

  if (selection !== null) {
    ctx.strokeStyle = SCREEN;
    ctx.lineWidth = 6;
    ctx.strokeRect(centerX(selection) - STEP / 2, centerY(selection) - STEP / 2, STEP, STEP);
    ctx.strokeStyle = "#f6f8ff";
    ctx.lineWidth = 2.6;
    ctx.strokeRect(centerX(selection) - STEP / 2, centerY(selection) - STEP / 2, STEP, STEP);
  }
}

function prepareChart(canvas) {
  const { clientWidth: width, clientHeight: height } = canvas;
  if (!width || !height) return null;
  const pixelRatio = window.devicePixelRatio;
  const pixelWidth = Math.round(width * pixelRatio);
  const pixelHeight = Math.round(height * pixelRatio);
  if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
    canvas.width = pixelWidth;
    canvas.height = pixelHeight;
  }

  const ctx = canvas.getContext("2d");
  ctx.setTransform(pixelWidth / width, 0, 0, pixelHeight / height, 0, 0);
  ctx.fillStyle = SCREEN;
  ctx.fillRect(0, 0, width, height);
  return { ctx, width, height };
}

export function paintChart(canvas, history, turn, { maxTurn, attractionStarts, attractionBonus }) {
  const surface = prepareChart(canvas);
  if (!surface) return;
  const { ctx, width, height } = surface;
  const values = history.slice(0, turn + 1);
  const amounts = values.flatMap(state => state.stats.nuclei.filter(Boolean).map(nucleus => nucleus.rent));
  const padding = amounts[0] * .065;
  const low = Math.floor(Math.min(...amounts, amounts[0] - padding) / 500) * 500;
  const high = Math.ceil(Math.max(...amounts, amounts[0] + padding) / 500) * 500;
  const labels = [low, (low + high) / 2, high];
  ctx.font = "12px " + MONO;
  const left = Math.max(58, ...labels.map(amount => ctx.measureText(money.format(amount)).width + 12));
  const right = width - Math.max(14, ctx.measureText(String(maxTurn)).width / 2 + 5);
  const top = 12;
  const bottom = height - 26;
  const x = t => left + (right - left) * t / maxTurn;
  const y = rent => bottom - (bottom - top) * (rent - low) / (high - low);
  ctx.fillStyle = "#c6d4e7";
  ctx.lineWidth = 1;
  ctx.strokeStyle = "#475570";
  for (const amount of labels) {
    ctx.beginPath();
    ctx.moveTo(left, y(amount));
    ctx.lineTo(right, y(amount));
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText(money.format(amount), left - 6, y(amount) + 4);
  }

  ctx.textAlign = "center";
  const ticks = new Set([0, .25, .5, .75, 1].map(fraction => Math.round(maxTurn * fraction)));
  for (const tick of ticks) ctx.fillText(String(tick), x(tick), height - 7);
  if (attractionBonus > 0 && attractionStarts <= maxTurn) {
    ctx.setLineDash([3, 4]);
    ctx.strokeStyle = "#cc91a8";
    ctx.beginPath();
    ctx.moveTo(x(attractionStarts), top);
    ctx.lineTo(x(attractionStarts), bottom);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  for (const [nucleus, color] of rentSeriesColors.entries()) {
    if (!values[0].stats.nuclei[nucleus]) continue;
    ctx.beginPath();
    for (const [i, state] of values.entries()) {
      const ordinate = y(state.stats.nuclei[nucleus].rent);
      if (i === 0) ctx.moveTo(x(i), ordinate);
      else ctx.lineTo(x(i), ordinate);
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.setLineDash(linePatterns[nucleus]);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.arc(x(turn), y(values[turn].stats.nuclei[nucleus].rent), 2.7, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
  }
}

function countCeiling(values) {
  const peak = Math.max(1, ...values);
  const magnitude = 10 ** Math.floor(Math.log10(peak));
  return [1, 2, 5, 10].find(step => step * magnitude >= peak) * magnitude;
}

export function paintHousingChart(canvas, history, turn, maxTurn, formatNumber, totalHomes = HOME_COUNT) {
  const surface = prepareChart(canvas);
  if (!surface) return;
  const { ctx, width, height } = surface;
  const states = history.slice(0, turn + 1);
  const rentals = states.map(state => state.stats.rentals);
  const cumulative = states.map(state => state.stats.cumulativeRentals);
  const occupied = states.map(state => state.housed);
  const vacant = states.map(state => state.stats.vacancies);
  const lanes = [
    { label: "Alquileres por turno", ceiling: countCeiling(rentals) },
    { label: "Alquileres acumulados", ceiling: countCeiling(cumulative) },
    { label: "Ocupadas y vacantes al cierre", ceiling: totalHomes },
  ];
  const left = 57;
  const right = width - 21;
  const laneHeight = (height - 27) / lanes.length;
  const x = step => left + (right - left) * step / maxTurn;
  const stepWidth = (right - left) / maxTurn;
  const barWidth = Math.max(1, Math.min(12, stepWidth * .75));

  for (const [index, { label, ceiling }] of lanes.entries()) {
    const top = 27 + laneHeight * index;
    const bottom = laneHeight * (index + 1) + 1;
    const y = value => bottom - (bottom - top) * value / ceiling;
    ctx.font = "12px " + MONO;
    ctx.textAlign = "left";
    ctx.fillStyle = "#dbe5f2";
    ctx.fillText(label, 10, top - 12);

    ctx.font = "11px " + MONO;
    ctx.textAlign = "right";
    for (const value of [0, ceiling]) {
      ctx.fillStyle = "#bac8db";
      ctx.fillText(formatNumber.format(value), left - 7, y(value) + 4);
      ctx.strokeStyle = "#475570";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(left, y(value));
      ctx.lineTo(right, y(value));
      ctx.stroke();
    }
    ctx.strokeStyle = "#8696ad";
    ctx.beginPath();
    ctx.moveTo(x(turn), top - 2);
    ctx.lineTo(x(turn), bottom);
    ctx.stroke();

    if (index === 0) {
      ctx.fillStyle = "#80d9ef";
      rentals.forEach((value, step) => {
        if (value > 0) ctx.fillRect(x(step) - barWidth / 2, y(value), barWidth, bottom - y(value));
      });
      ctx.beginPath();
      ctx.arc(x(turn), y(rentals[turn]), 2.7, 0, 2 * Math.PI);
      ctx.fill();
      continue;
    }

    const lines = index === 1
      ? [{ values: cumulative, color: "#d6adff", dash: [] }]
      : [{ values: occupied, color: "#94e5ba", dash: [] }, { values: vacant, color: "#ffe086", dash: [4, 4] }];
    for (const { values, color, dash } of lines) {
      ctx.beginPath();
      ctx.moveTo(x(0), y(values[0]));
      for (let step = 1; step < values.length; step++) ctx.lineTo(x(step), y(values[step]));
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.setLineDash(dash);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(x(turn), y(values[turn]), 2.7, 0, 2 * Math.PI);
      ctx.fill();
    }
  }

  ctx.textAlign = "center";
  ctx.fillStyle = "#bac8db";
  const ticks = new Set([0, .25, .5, .75, 1].map(fraction => Math.round(maxTurn * fraction)));
  for (const tick of ticks) ctx.fillText(String(tick), x(tick), height - 7);
}
