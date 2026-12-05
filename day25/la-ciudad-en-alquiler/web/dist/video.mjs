import { advance, turnRandomness } from "./model.mjs";
import { paintMap, scaleForLayer } from "./maps.mjs";
import { createPermanence, trackPermanence } from "./permanence.mjs";

export const VIDEO_TURNS_PER_SECOND = 12;
const MAP_SIZE = 880;
const VIDEO_SCALE = 2;
const VIDEO_BITRATE = 12_000_000;
const number = new Intl.NumberFormat("es-MX");
const mimeTypes = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm", "video/mp4"];

const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));

export async function recordSimulation({ world, initial, layer, layerLabel, showFlows, signal, progress }) {
  const canvas = document.createElement("canvas");
  canvas.width = (MAP_SIZE + 24) * VIDEO_SCALE;
  canvas.height = (MAP_SIZE + 136) * VIDEO_SCALE;
  if (typeof canvas.captureStream !== "function" || typeof MediaRecorder === "undefined") {
    throw new Error("Este navegador no permite grabar el mapa como video.");
  }

  const mimeType = mimeTypes.find(type => MediaRecorder.isTypeSupported(type));
  const stream = canvas.captureStream(30);
  let recorder;
  try {
    recorder = new MediaRecorder(stream, { ...(mimeType ? { mimeType } : {}), videoBitsPerSecond: VIDEO_BITRATE });
    const chunks = [];
    const result = new Promise(resolve => {
      recorder.addEventListener("dataavailable", event => {
        if (event.data.size > 0) chunks.push(event.data);
      });
      recorder.addEventListener("error", event =>
        resolve({ error: event.error ?? new Error("Falló la grabación del video.") }), { once: true });
      recorder.addEventListener("stop", () =>
        resolve({ blob: new Blob(chunks, { type: recorder.mimeType || mimeType || "video/webm" }) }), { once: true });
    });

    const map = document.createElement("canvas");
    map.width = MAP_SIZE * VIDEO_SCALE;
    map.height = MAP_SIZE * VIDEO_SCALE;
    const scale = scaleForLayer(world, layer);
    const permanence = scale.categorical ? createPermanence(world.income, initial) : null;
    const { maxTurn, attractionBonus, attractionStarts } = world.config;
    let state = initial;
    recorder.start();
    for (let turn = 0; turn <= maxTurn && recorder.state === "recording"; turn++) {
      signal.throwIfAborted();
      if (turn > 0) {
        const previous = state;
        state = advance(world, previous, turnRandomness(world, turn));
        if (permanence) trackPermanence(permanence, previous, state);
      }
      const active = attractionBonus > 0 && turn >= attractionStarts;
      paintMap(map, world, state, layer, scale.bounds, showFlows, null, active, permanence);
      drawFrame(canvas, map, state, maxTurn, layerLabel, scale);
      progress(turn, maxTurn);
      const duration = turn === 0 || turn === maxTurn ? 330 : 1000 / VIDEO_TURNS_PER_SECOND;
      await wait(duration);
    }
    signal.throwIfAborted();
    const interrupted = recorder.state === "inactive";
    if (!interrupted) recorder.stop();
    const { blob, error } = await result;
    signal.throwIfAborted();
    if (error) throw error;
    if (interrupted) throw new Error("La grabación se interrumpió antes del último turno.");
    if (!blob.size) throw new Error("No se generaron fotogramas. Intenta grabar otra vez.");
    return blob;
  } finally {
    if (recorder && recorder.state !== "inactive") recorder.stop();
    for (const track of stream.getTracks()) track.stop();
  }
}

function drawFrame(canvas, map, state, maxTurn, layerLabel, { colors, labels, categorical }) {
  const ctx = canvas.getContext("2d");
  const width = canvas.width / VIDEO_SCALE;
  const height = canvas.height / VIDEO_SCALE;
  ctx.setTransform(VIDEO_SCALE, 0, 0, VIDEO_SCALE, 0, 0);
  ctx.fillStyle = "#141b2a";
  ctx.fillRect(0, 0, width, height);
  ctx.drawImage(map, 12, 81, MAP_SIZE, MAP_SIZE);

  ctx.fillStyle = "#eef9ff";
  ctx.textAlign = "left";
  ctx.font = "bold 25px monospace";
  ctx.fillText("Simulador de alquiler", 12, 33);
  ctx.textAlign = "right";
  ctx.fillText("Turno " + state.turn + " / " + maxTurn, width - 12, 33);
  ctx.textAlign = "left";
  ctx.font = "17px monospace";
  ctx.fillStyle = "#bac8db";
  ctx.fillText(
    "Ocupadas " + number.format(state.housed) + "  ·  Vacantes " + number.format(state.stats.vacancies) +
      "  ·  En búsqueda " + number.format(state.stats.waiting), 12, 61
  );

  const legendWidth = 290;
  const legendX = width - legendWidth - 12;
  if (categorical) {
    colors.forEach((color, index) => {
      ctx.fillStyle = color;
      ctx.fillRect(legendX + legendWidth * index / colors.length, height - 41, legendWidth / colors.length - 1, 9);
    });
  } else {
    const gradient = ctx.createLinearGradient(legendX, 0, width - 12, 0);
    colors.forEach((color, index) => gradient.addColorStop(index / (colors.length - 1), color));
    ctx.fillStyle = gradient;
    ctx.fillRect(legendX, height - 41, legendWidth, 9);
  }
  ctx.fillStyle = "#eef9ff";
  ctx.fillText(layerLabel, 12, height - 20);
  ctx.font = "14px monospace";
  for (const [index, label] of labels.entries()) {
    ctx.textAlign = categorical ? "center" : ["left", "center", "right"][index];
    const position = categorical ? (index + .5) / labels.length : index / (labels.length - 1);
    ctx.fillText(label, legendX + legendWidth * position, height - 13);
  }
}
