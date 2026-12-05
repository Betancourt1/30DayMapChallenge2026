import { downloadBlob } from "./downloads.mjs";
import { DEFAULT_CONFIG } from "./model.mjs";

const STORAGE_KEY = "simulador-alquiler-presets-v1";
const FORMAT = "simulador-alquiler-preset";
const HASH_PREFIX = "#preset=";
const MAX_PAYLOAD_SIZE = 24_000;

export const EXAMPLE_PRESETS = [
  {
    name: "Mercado de referencia",
    description: "Ingresos y rentas lognormales, 1,200 hogares y una renegociación del 25%.",
    overrides: {},
  },
  {
    name: "Demanda excedente",
    description: "2,200 hogares y al menos 100 viviendas vacantes al inicio para observar la búsqueda.",
    overrides: { households: 2200, initialVacancies: 100 },
  },
  {
    name: "Ingresos polarizados",
    description: "Mezcla de hogares con ingresos medios de $16,000 y $60,000. El segundo grupo tiene un peso del 30%.",
    overrides: {
      incomeDistribution: "mixture", incomeMean: 16000, incomeDeviation: 4000,
      incomeSecondMean: 60000, incomeSecondDeviation: 10000, incomeSecondShare: 0.30,
    },
  },
  {
    name: "Núcleos más atractivos",
    description: "Atractivo máximo de 0.55 por núcleo para observar hacia dónde se concentran las mudanzas.",
    overrides: { attractionBonus: 0.55 },
  },
  {
    name: "Renovación ligada al vecindario",
    description: "Renegociación del 85% para ver cómo las ofertas vecinas pasan a las rentas pactadas.",
    overrides: { renewalAdjustment: 0.85 },
  },
].map(({ name, description, overrides }) => ({
  description,
  preset: { format: FORMAT, version: 1, name, config: { ...DEFAULT_CONFIG, ...overrides }, rentSample: 0 },
}));

export function presetURL(preset, baseURL) {
  const data = new TextEncoder().encode(JSON.stringify(preset));
  const encoded = btoa(Array.from(data, byte => String.fromCharCode(byte)).join(""))
    .replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
  const url = new URL(baseURL);
  url.hash = HASH_PREFIX + encoded;
  return url.href;
}

export function presetFromHash(hash) {
  if (!hash.startsWith(HASH_PREFIX)) return null;
  const encoded = hash.slice(HASH_PREFIX.length);
  if (encoded.length > MAX_PAYLOAD_SIZE) throw new Error("El enlace del preset es demasiado largo.");
  const binary = atob(encoded.replaceAll("-", "+").replaceAll("_", "/"));
  return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(Uint8Array.from(binary, char => char.charCodeAt(0))));
}

export function setupPresets(panel, { snapshot, validateConfig, apply }) {
  const form = panel.querySelector("#preset-form");
  const nameField = panel.querySelector("#preset-name");
  const examples = panel.querySelector("#presets-examples");
  const list = panel.querySelector("#presets-list");
  const empty = panel.querySelector("#presets-empty");
  const status = panel.querySelector("#preset-status");
  const shared = panel.querySelector("#preset-share");
  const address = panel.querySelector("#preset-url");
  const file = panel.querySelector("#preset-file");
  let presets = [];

  function validate(data) {
    if (data?.format !== FORMAT || data.version !== 1 || typeof data.name !== "string" ||
        !data.name.trim() || data.name.length > 80 || !Number.isSafeInteger(data.rentSample) || data.rentSample < 0) {
      throw new Error("El archivo o enlace no contiene un preset válido.");
    }
    return {
      format: FORMAT, version: 1, name: data.name.trim(),
      config: validateConfig(data.config), rentSample: data.rentSample,
    };
  }

  function save(next, message) {
    presets = next;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(presets));
      status.textContent = message;
    } catch {
      status.textContent = "El guardado de este navegador no está disponible. Puedes descargar el preset como archivo.";
    }
    render();
  }

  function load(preset, message) {
    apply(preset);
    nameField.value = preset.name;
    status.textContent = message;
  }

  async function copyPreset(preset) {
    address.value = presetURL(preset, location.href);
    shared.hidden = false;
    try {
      await navigator.clipboard.writeText(address.value);
      status.textContent = "Enlace del preset copiado.";
    } catch {
      address.focus();
      address.select();
      status.textContent = "El enlace está seleccionado para que lo copies.";
    }
  }

  function makeRow(preset, { description, remove } = {}) {
    const row = document.createElement("li");
    const info = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = preset.name;
    info.append(title);
    if (description) {
      const detail = document.createElement("p");
      detail.className = "support";
      detail.textContent = description;
      info.append(detail);
    }
    const actions = document.createElement("div");
    actions.className = "preset-actions";
    const commands = [
      ["Cargar", () => load(preset, "Preset cargado.")],
      ["Copiar enlace", () => copyPreset(preset)],
      ["Descargar", () => downloadBlob(new Blob([JSON.stringify(preset, null, 2)], { type: "application/json" }),
        "preset-alquiler.json")],
    ];
    if (remove) commands.push(["Quitar", remove]);
    for (const [label, run] of commands) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = label;
      button.setAttribute("aria-label", label + " · " + preset.name);
      button.addEventListener("click", run);
      actions.append(button);
    }
    row.append(info, actions);
    return row;
  }

  function render() {
    empty.hidden = presets.length > 0;
    list.replaceChildren(...presets.map((preset, index) => makeRow(preset, { remove: () => {
      shared.hidden = true;
      save(presets.filter((_, position) => position !== index), "Preset quitado de este navegador.");
    } })));
  }

  function loadShared() {
    if (!location.hash.startsWith(HASH_PREFIX)) return;
    panel.open = true;
    try {
      load(validate(presetFromHash(location.hash)), "Preset compartido cargado.");
    } catch (error) {
      status.textContent = error instanceof SyntaxError || error instanceof DOMException
        ? "El enlace del preset es inválido." : error.message;
    }
  }

  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
    if (Array.isArray(stored)) {
      for (const item of stored) {
        try { presets.push(validate(item)); } catch { /* Skip invalid stored presets. */ }
      }
    }
  } catch {
    status.textContent = "No se pudieron leer los presets guardados en este navegador.";
  }
  examples.replaceChildren(...EXAMPLE_PRESETS.map(({ preset, description }) => makeRow(preset, { description })));
  render();
  form.addEventListener("submit", event => {
    event.preventDefault();
    const name = nameField.value.trim();
    if (!name) {
      status.textContent = "Escribe un nombre para el preset.";
      nameField.focus();
      return;
    }
    const preset = { format: FORMAT, version: 1, name, ...snapshot() };
    shared.hidden = true;
    save([...presets, preset], "Preset guardado.");
  });
  file.addEventListener("change", async () => {
    const selected = file.files[0];
    if (!selected) return;
    try {
      if (selected.size > MAX_PAYLOAD_SIZE) throw new Error("El archivo del preset es demasiado grande.");
      const preset = validate(JSON.parse(await selected.text()));
      load(preset, "Preset importado.");
      save([...presets, preset], "Preset importado y guardado.");
    } catch (error) {
      status.textContent = error instanceof SyntaxError ? "El archivo del preset es inválido." : error.message;
    } finally {
      file.value = "";
    }
  });
  window.addEventListener("hashchange", loadShared);
  loadShared();
}
