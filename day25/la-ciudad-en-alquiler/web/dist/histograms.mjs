const INTERVALS = 16;
const countFormat = new Intl.NumberFormat("es-MX");

function histogramLimit(sorted) {
  const minimum = sorted[0];
  const maximum = sorted.at(-1);
  const p99 = sorted[Math.ceil(.99 * sorted.length) - 1];
  return maximum - minimum > 1.5 * (p99 - minimum) ? p99 : maximum;
}

function countIntervals(sorted, intervals, limit) {
  const counts = new Array(intervals.length).fill(0);
  let index = 0;
  let overflow = 0;

  for (const amount of sorted) {
    if (amount > limit) {
      overflow++;
      continue;
    }
    while (index < intervals.length - 1 && amount >= intervals[index].upper) index++;
    counts[index]++;
  }

  const median = (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.floor(sorted.length / 2)]) / 2;
  return { median, counts, overflow, total: sorted.length };
}

export function buildHistogram(values, baseline = null) {
  const sorted = values.slice().sort((a, b) => a - b);
  const initial = baseline?.slice().sort((a, b) => a - b);
  const minimum = initial ? Math.min(sorted[0], initial[0]) : sorted[0];
  const limit = initial ? Math.max(histogramLimit(sorted), histogramLimit(initial)) : histogramLimit(sorted);
  const span = limit - minimum;
  const size = span === 0 ? 1 : INTERVALS;
  const boundary = index => minimum + span * index / size;
  const intervals = Array.from({ length: size }, (_, index) => ({
    lower: boundary(index),
    upper: index === size - 1 ? limit : boundary(index + 1),
  }));
  const current = countIntervals(sorted, intervals, limit);
  const reference = initial ? countIntervals(initial, intervals, limit) : null;
  return { minimum, limit, intervals, current, reference };
}

export function renderHistogram(panel, values, unit, { baseline, turn } = {}) {
  const summary = panel.querySelector("[data-histogram-summary]");
  const note = panel.querySelector("[data-histogram-overflow]");
  const screen = panel.querySelector(".histogram-screen");
  screen.hidden = values.length === 0;
  if (screen.hidden) {
    summary.textContent = "Sin hogares alojados en la selección.";
    note.hidden = true;
    return;
  }
  const { minimum, limit, intervals, current, reference } = buildHistogram(values, baseline);
  const intervalWidth = limit > minimum ? (limit - minimum) / intervals.length : minimum;
  const precision = Math.min(14, Math.max(0, 1 - Math.floor(Math.log10(intervalWidth))));
  const currency = { style: "currency", currency: "MXN", minimumFractionDigits: 0 };
  const amount = new Intl.NumberFormat("es-MX", { ...currency, maximumFractionDigits: precision });
  const compact = new Intl.NumberFormat("es-MX", { ...currency, notation: "compact", maximumFractionDigits: 2 });
  const axisAmount = limit >= 10_000_000 && limit - minimum > .05 * limit ? compact : amount;
  const referenceOverflow = reference?.overflow ?? 0;
  const hasOverflow = current.overflow > 0 || referenceOverflow > 0;
  const peak = Math.max(current.overflow, referenceOverflow, ...current.counts, ...(reference?.counts ?? []));
  const ceiling = Math.max(2, 2 * Math.ceil(peak / 2));

  summary.textContent =
    countFormat.format(current.total) + " " + unit.toLowerCase() + " · Mediana " + amount.format(current.median) +
    (reference ? " · Mediana inicial " + amount.format(reference.median) : "");

  const plot = panel.querySelector("[data-histogram-plot]");
  plot.style.setProperty("--bin-count", String(intervals.length + Number(hasOverflow)));
  plot.classList.toggle("has-overflow", hasOverflow);
  const scale = plot.querySelector(".histogram-y");
  scale.replaceChildren(...[ceiling, ceiling / 2, 0].map(value => {
    const tick = document.createElement("span");
    tick.textContent = countFormat.format(value);
    return tick;
  }));

  const bars = intervals.map(({ lower, upper }, index) => {
    const interval = lower === upper ? amount.format(lower) : amount.format(lower) +
      (index === intervals.length - 1 ? " a " : " a menos de ") + amount.format(upper);
    return makeBar(interval, current.counts[index], ceiling, turn, reference?.counts[index]);
  });
  if (hasOverflow) {
    const tail = makeBar("Más de " + amount.format(limit), current.overflow, ceiling, turn, reference?.overflow);
    tail.classList.add("histogram-overflow");
    bars.push(tail);
  }
  plot.querySelector(".histogram-bars").replaceChildren(...bars);

  const ticks = plot.querySelector(".histogram-x");
  ticks.classList.toggle("single-value", minimum === limit);
  const tickValues = minimum === limit ? [minimum] : [minimum, minimum + (limit - minimum) / 2, limit];
  ticks.replaceChildren(...tickValues.map(value => {
    const tick = document.createElement("span");
    tick.textContent = axisAmount.format(value);
    return tick;
  }));

  note.hidden = !hasOverflow;
  note.textContent = !hasOverflow ? "" : reference
    ? "La última barra agrupa las ofertas por encima de " + amount.format(limit) + "."
    : "La última barra cuenta " + countFormat.format(current.overflow) +
      (current.overflow === 1 ? " valor" : " valores") + " por encima de " + amount.format(limit) + ".";
}

function makeBar(interval, count, ceiling, turn, referenceCount) {
  const bar = document.createElement("li");
  const label = interval + (referenceCount === undefined ? " · " + countFormat.format(count)
    : " · Turno " + turn + " (" + countFormat.format(count) + ") · Turno 0 (" + countFormat.format(referenceCount) + ")");
  bar.title = label;
  bar.setAttribute("aria-label", label);
  bar.style.setProperty("--bar-height", (100 * count / ceiling) + "%");
  if (referenceCount > 0) {
    bar.classList.add("has-baseline");
    bar.style.setProperty("--baseline-height", (100 * referenceCount / ceiling) + "%");
  }
  return bar;
}
