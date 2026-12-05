export const SIDE = 40;
export const HOME_COUNT = SIDE * SIDE;
export const NUCLEUS_IDS = Object.freeze(["A", "B", "C"]);
export const DEFAULT_CONFIG = Object.freeze({
  seed: 2411,
  households: 1200,
  initialVacancies: 0,
  maxTurn: 120,
  stepMs: 200,
  incomeDistribution: "lognormal",
  incomeMean: 29000,
  incomeDeviation: 22000,
  incomeMin: 18000,
  incomeMax: 42000,
  incomeMode: 30000,
  incomeWeibullShape: 3,
  incomeWeibullScale: 33600,
  incomeParetoMin: 18000,
  incomeParetoShape: 2.5,
  incomeSecondMean: 65000,
  incomeSecondDeviation: 12000,
  incomeSecondShare: 0.25,
  rentDistribution: "lognormal",
  rentMean: 11000,
  rentDeviation: 5500,
  rentMin: 4500,
  rentMax: 12500,
  rentMode: 8500,
  rentWeibullShape: 2.8,
  rentWeibullScale: 9500,
  rentParetoMin: 4500,
  rentParetoShape: 2.5,
  rentSecondMean: 17000,
  rentSecondDeviation: 3000,
  rentSecondShare: 0.25,
  smoothing: 2.5,
  targetRentShare: 0.25,
  maxRentShare: 1 / 3,
  lease: 6,
  search: 0.10,
  distance: 0.009,
  rentResponse: 1.6,
  vacancyRadius: 2,
  rentAdaptability: 0.10,
  applicationSurchargeCap: 0.10,
  renewalAdjustment: 0.25,
  attractionStarts: 4,
  attractionRadius: 8,
  attractionBonus: 0.27,
  rowA: 11,
  columnA: 11,
  rowB: 17,
  columnB: 27,
  rowC: 32,
  columnC: 15,
});

const index = (x, y) => y * SIDE + x;
const xs = Array.from({ length: HOME_COUNT }, (_, i) => i % SIDE);
const ys = Array.from({ length: HOME_COUNT }, (_, i) => Math.floor(i / SIDE));
const RENT_NEIGHBOR_RADIUS = 3;
const REBALANCED_RENT_SHARE = 1 / 3;

function rng(seed) {
  return () => {
    seed = (seed + 0x6D2B79F5) >>> 0;
    let value = Math.imul(seed ^ (seed >>> 15), seed | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function standardNormal(random) {
  const radius = Math.sqrt(-2 * Math.log(1 - random()));
  return radius * Math.cos(2 * Math.PI * random());
}

function positiveNormal(random, mean, deviation) {
  let value;
  do {
    value = Math.round(mean + deviation * standardNormal(random));
  } while (value <= 0);
  return value;
}

function drawInitialValues(random, count, config, key) {
  const family = config[key + "Distribution"];
  const mean = config[key + "Mean"];
  const deviation = config[key + "Deviation"];
  const low = config[key + "Min"];
  const high = config[key + "Max"];

  if (family === "uniform") {
    return Float64Array.from({ length: count }, () => low + Math.floor(random() * (high - low + 1)));
  }
  if (family === "triangular") {
    if (low === high) return new Float64Array(count).fill(low);
    const mode = config[key + "Mode"];
    const width = high - low;
    const split = (mode - low) / width;
    return Float64Array.from({ length: count }, () => {
      const probability = random();
      const amount = probability < split ? low + Math.sqrt(probability * width * (mode - low))
        : high - Math.sqrt((1 - probability) * width * (high - mode));
      return Math.round(amount);
    });
  }
  if (family === "lognormal") {
    // Convert the mean and standard deviation in pesos to log-space parameters.
    const logVariance = Math.log1p((deviation / mean) ** 2);
    const logMean = Math.log(mean) - logVariance / 2;
    const logDeviation = Math.sqrt(logVariance);
    return Float64Array.from({ length: count }, () =>
      Math.max(1, Math.round(Math.exp(logMean + logDeviation * standardNormal(random))))
    );
  }
  if (family === "weibull") {
    const scale = config[key + "WeibullScale"];
    const inverseShape = 1 / config[key + "WeibullShape"];
    return Float64Array.from({ length: count }, () =>
      Math.max(1, Math.round(scale * (-Math.log1p(-random())) ** inverseShape))
    );
  }
  if (family === "pareto") {
    const minimum = config[key + "ParetoMin"];
    const inverseShape = 1 / config[key + "ParetoShape"];
    return Float64Array.from({ length: count }, () =>
      Math.round(minimum * (1 - random()) ** -inverseShape)
    );
  }
  if (family === "mixture") {
    const secondMean = config[key + "SecondMean"];
    const secondDeviation = config[key + "SecondDeviation"];
    const secondShare = config[key + "SecondShare"];
    return Float64Array.from({ length: count }, () =>
      random() < secondShare ? positiveNormal(random, secondMean, secondDeviation)
        : positiveNormal(random, mean, deviation)
    );
  }
  return Float64Array.from({ length: count }, () => positiveNormal(random, mean, deviation));
}

function arrangeInitialRents(sample, orderedRents, smoothing) {
  if (smoothing === 0) return sample;
  const radius = Math.ceil(3 * smoothing);
  const weights = Array.from({ length: radius + 1 }, (_, offset) =>
    Math.exp(-0.5 * (offset / smoothing) ** 2)
  );
  const spatialScore = Float64Array.from(xs, (x, cell) => {
    const y = ys[cell];
    let weightedRent = 0;
    let weightSum = 0;

    for (let row = Math.max(0, y - radius); row <= Math.min(SIDE - 1, y + radius); row++) {
      for (let column = Math.max(0, x - radius); column <= Math.min(SIDE - 1, x + radius); column++) {
        const weight = weights[Math.abs(row - y)] * weights[Math.abs(column - x)];
        weightedRent += weight * sample[index(column, row)];
        weightSum += weight;
      }
    }
    return weightedRent / weightSum;
  });

  // Match ranks so the spatial smoothing keeps every sampled rent.
  const cellsByScore = [...sample.keys()].sort((a, b) => spatialScore[a] - spatialScore[b] || a - b);
  const rents = new Float64Array(HOME_COUNT);
  for (const [rank, cell] of cellsByScore.entries()) rents[cell] = orderedRents[rank];
  return rents;
}

function vacancy(occupants, radius) {
  const stride = SIDE + 1;
  const summed = new Uint16Array(stride * stride);
  for (let y = 0; y < SIDE; y++) {
    let row = 0;
    for (let x = 0; x < SIDE; x++) {
      row += occupants[index(x, y)] === -1 ? 1 : 0;
      summed[(y + 1) * stride + x + 1] = summed[y * stride + x + 1] + row;
    }
  }

  return Float64Array.from(xs, (x, cell) => {
    const y = ys[cell];
    const left = Math.max(0, x - radius);
    const right = Math.min(SIDE, x + radius + 1);
    const top = Math.max(0, y - radius);
    const bottom = Math.min(SIDE, y + radius + 1);
    const count = summed[bottom * stride + right] - summed[bottom * stride + left]
      - summed[top * stride + right] + summed[top * stride + left];
    return count / ((right - left) * (bottom - top));
  });
}

function neighborRentMean(rents, cell) {
  const x = xs[cell];
  const y = ys[cell];
  const firstRow = Math.max(0, y - RENT_NEIGHBOR_RADIUS);
  const lastRow = Math.min(SIDE - 1, y + RENT_NEIGHBOR_RADIUS);
  const firstCol = Math.max(0, x - RENT_NEIGHBOR_RADIUS);
  const lastCol = Math.min(SIDE - 1, x + RENT_NEIGHBOR_RADIUS);
  let sum = 0;
  let count = 0;
  for (let row = firstRow; row <= lastRow; row++) {
    for (let col = firstCol; col <= lastCol; col++) {
      const neighbor = index(col, row);
      if (neighbor === cell) continue;
      sum += rents[neighbor];
      count++;
    }
  }
  return sum / count;
}

function updateOffers(world, previous, latestVacancy) {
  const { rentResponse, rentAdaptability, applicationSurchargeCap } = world.config;
  if (rentAdaptability === 0 && applicationSurchargeCap === 0) {
    // With vacancy as the only adjustment, its changes telescope exactly from the initial reference.
    return Float64Array.from(world.baseRents, (rent, cell) =>
      rent * Math.exp(rentResponse * (world.initialVacancy[cell] - latestVacancy[cell]))
    );
  }

  const priorVacancy = previous.vacancyAtStart;
  const provisional = Float64Array.from(previous.offers, (rent, cell) =>
    rent * Math.exp(rentResponse * (priorVacancy[cell] - latestVacancy[cell]))
  );
  return Float64Array.from(provisional, (rent, cell) => {
    const adapted = rentAdaptability === 0 ? rent
      : (1 - rentAdaptability) * rent + rentAdaptability * neighborRentMean(provisional, cell);
    const applications = Math.max(1, previous.applicationCounts[cell]);
    return adapted * (1 + applicationSurchargeCap * (1 - 1 / applications));
  });
}

function median(values) {
  values.sort((a, b) => a - b);
  return (values[Math.floor((values.length - 1) / 2)] + values[Math.floor(values.length / 2)]) / 2;
}

export function measureCells(state, cells) {
  if (cells.length === 0) return null;
  const rents = cells.map(cell => state.offers[cell]);
  const occupied = cells.reduce((sum, cell) => sum + Number(state.occupants[cell] !== -1), 0);
  return { rent: median(rents), occupancy: occupied / cells.length };
}

function measure(world, state, priorRentals = 0) {
  const entries = state.moves.filter(move => move.origin === -1).length;
  const rentals = state.rentalDestinations.length;
  return {
    nuclei: world.nucleusCells.map(cells => measureCells(state, cells)),
    moves: state.moves.length - entries,
    entries,
    waiting: world.income.length - state.housed,
    rentals,
    cumulativeRentals: priorRentals + rentals,
    vacancies: HOME_COUNT - state.housed,
  };
}

export function createWorld(options = {}, rentSample = 0) {
  const config = { ...DEFAULT_CONFIG, ...options };
  const random = rng(config.seed);
  const income = drawInitialValues(random, config.households, config, "income");
  const originalRents = drawInitialValues(random, HOME_COUNT, config, "rent");
  // Keep the seed's initial contract ages independent of rent resampling.
  const expires = Uint16Array.from(income, () => {
    const elapsed = Math.floor(random() * config.lease);
    return config.lease - elapsed;
  });
  const initialRents = rentSample === 0 ? originalRents : drawInitialValues(
    rng((config.seed ^ Math.imul(rentSample, 0x85EBCA6B) ^ 0xA511E9B3) >>> 0), HOME_COUNT, config, "rent"
  );
  const capacity = Math.min(config.households, HOME_COUNT - config.initialVacancies);
  const lottery = Array.from(income.keys());
  if (capacity < lottery.length) shuffle(lottery, random);
  const priority = lottery.splice(0, capacity).sort((a, b) => income[a] - income[b]);
  const orderedRents = initialRents.slice().sort();
  const baseRents = arrangeInitialRents(initialRents, orderedRents, config.smoothing);
  const rentAt = fraction => orderedRents[Math.round((HOME_COUNT - 1) * fraction)];
  const middle = rentAt(.5);
  const padding = Math.max(.01, middle * .05);
  const rentBounds = [Math.max(0, Math.min(rentAt(.05), middle - padding)), middle,
    Math.max(rentAt(.95), middle + padding)];
  const occupants = new Int16Array(HOME_COUNT).fill(-1);
  const homes = new Int16Array(config.households).fill(-1);
  const paid = new Float64Array(config.households);
  const budgets = income.map(amount => amount * config.maxRentShare);

  let housed = 0;
  for (const agent of priority.concat(lottery)) {
    if (housed === capacity) break;
    const maximum = budgets[agent];
    if (maximum < orderedRents[0]) continue;
    const target = income[agent] * config.targetRentShare;
    let home = -1;
    let gap = Infinity;
    for (let cell = 0; cell < HOME_COUNT; cell++) {
      const rent = baseRents[cell];
      if (occupants[cell] !== -1 || rent > maximum) continue;
      const difference = Math.abs(rent - target);
      if (difference < gap) {
        gap = difference;
        home = cell;
      }
    }
    if (home === -1) continue;
    occupants[home] = agent;
    homes[agent] = home;
    paid[agent] = baseRents[home];
    housed++;
  }

  for (let agent = 0; agent < homes.length; agent++) {
    if (homes[agent] === -1) expires[agent] = 0;
  }

  const nuclei = NUCLEUS_IDS.map(id => ({
    id, x: config["column" + id] - 1, y: config["row" + id] - 1,
  }));
  const attraction = new Float64Array(HOME_COUNT);
  const nucleusByCell = new Int8Array(HOME_COUNT).fill(-1);
  const nucleusCells = nuclei.map(() => []);
  const radiusSquared = config.attractionRadius ** 2;
  for (let cell = 0; cell < HOME_COUNT; cell++) {
    let closest = radiusSquared;
    for (const [nucleus, { x, y }] of nuclei.entries()) {
      const distanceSquared = (xs[cell] - x) ** 2 + (ys[cell] - y) ** 2;
      if (distanceSquared >= closest) continue;
      closest = distanceSquared;
      nucleusByCell[cell] = nucleus;
    }
    const nucleus = nucleusByCell[cell];
    if (nucleus !== -1) {
      attraction[cell] = config.attractionBonus * (1 - closest / radiusSquared);
      nucleusCells[nucleus].push(cell);
    }
  }
  const world = {
    config, rentSample, income, budgets, baseRents, rentBounds, initialVacancy: vacancy(occupants, config.vacancyRadius),
    attraction, nuclei, nucleusByCell, nucleusCells,
  };
  const initial = {
    turn: 0, occupants, homes, lastHomes: homes.slice(), paid, expires, offers: baseRents,
    applicationCounts: new Uint16Array(HOME_COUNT),
    moves: [], exits: [], rentalDestinations: [], housed, vacancyAtStart: world.initialVacancy,
  };
  initial.stats = measure(world, initial);
  return { world, initial };
}

export function turnRandomness(world, turn) {
  const { seed, households, search: searchRate } = world.config;
  const random = rng((seed ^ Math.imul(turn, 0x9E3779B1)) >>> 0);
  const order = Array.from({ length: households }, (_, agent) => agent);
  const search = Uint8Array.from(order, () => Number(random() < searchRate));
  shuffle(order, random);
  return { order, search };
}

function shuffle(order, random) {
  for (let i = order.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [order[i], order[j]] = [order[j], order[i]];
  }
}

export function advance(world, previous, randomness) {
  const turn = previous.turn + 1;
  const { config, budgets } = world;
  const { renewalAdjustment } = config;
  const active = Number(turn >= config.attractionStarts);
  const { occupants, homes, lastHomes, paid, expires } = {
    occupants: previous.occupants.slice(),
    homes: previous.homes.slice(),
    lastHomes: previous.lastHomes.slice(),
    paid: previous.paid.slice(),
    expires: previous.expires.slice(),
  };
  const latestVacancy = vacancy(previous.occupants, config.vacancyRadius);
  const offers = updateOffers(world, previous, latestVacancy);
  const available = [...previous.occupants.keys()].filter(cell => previous.occupants[cell] === -1);
  const lowestOffer = Math.min(...available.map(cell => offers[cell]));
  const { order, search } = randomness;
  const expired = new Uint8Array(config.households);
  const rebalanced = new Uint8Array(config.households);
  const renewals = new Map();
  const moves = [];
  const exits = [];
  const rentalDestinations = [];
  let housed = previous.housed;

  for (const agent of order) {
    const home = previous.homes[agent];
    if (home === -1 || turn < previous.expires[agent]) continue;
    const currentRent = previous.paid[agent];
    const income = world.income[agent];
    const shouldRebalance = income >= 4 * currentRent;
    rebalanced[agent] = Number(shouldRebalance);
    const renewal = shouldRebalance ? income * REBALANCED_RENT_SHARE
      : (1 - renewalAdjustment) * currentRent + renewalAdjustment * neighborRentMean(offers, home);
    if (renewal <= budgets[agent]) {
      renewals.set(agent, renewal);
    } else {
      expired[agent] = 1;
      exits.push(home);
    }
  }

  function bestVacancy(agent, origin, minimumScore) {
    const maximum = budgets[agent];
    if (maximum < lowestOffer) return -1;
    const income = world.income[agent];
    let best = -1;
    for (const cell of available) {
      if (offers[cell] > maximum) continue;
      const distance = origin === -1 ? 0 : Math.abs(xs[cell] - xs[origin]) + Math.abs(ys[cell] - ys[origin]);
      const score = active * world.attraction[cell] - offers[cell] / income - config.distance * distance;
      if (score > minimumScore) {
        best = cell;
        minimumScore = score;
      }
    }
    return best;
  }

  const needsHome = agent => previous.homes[agent] === -1 || expired[agent] === 1;
  const applications = new Map();
  for (const agent of order) {
    const looking = needsHome(agent);
    if (!looking && !rebalanced[agent] && !search[agent]) continue;
    const origin = previous.lastHomes[agent];
    let minimumScore = -Infinity;
    if (!looking) {
      const stayRent = renewals.get(agent) ?? previous.paid[agent];
      minimumScore = active * world.attraction[origin] - stayRent / world.income[agent] + 1e-10;
    }
    const destination = bestVacancy(agent, origin, minimumScore);
    if (destination === -1) continue;
    if (!applications.has(destination)) applications.set(destination, []);
    applications.get(destination).push(agent);
  }

  // Applicants with equal income retain their order in the seeded draw.
  const assignments = new Map();
  const applicationCounts = new Uint16Array(HOME_COUNT);
  for (const [destination, applicants] of applications) {
    applicationCounts[destination] = applicants.length;
    const priority = applicants.filter(needsHome);
    const eligible = priority.length > 0 ? priority : applicants;
    const winner = eligible.reduce((best, agent) => world.income[agent] > world.income[best] ? agent : best);
    assignments.set(winner, destination);
  }

  // Commit every move and renewal after deciding all assignments for this turn.
  for (const agent of order) {
    const home = previous.homes[agent];
    const destination = assignments.get(agent);
    if (destination !== undefined) {
      if (home === -1) housed++;
      else occupants[home] = -1;
      occupants[destination] = agent;
      homes[agent] = destination;
      lastHomes[agent] = destination;
      expires[agent] = turn + config.lease;
      paid[agent] = offers[destination];
      rentalDestinations.push(destination);
      const origin = previous.lastHomes[agent];
      const reason = origin === -1 ? "entry" : expired[agent] ? "forced" : home === -1 ? "return" : "voluntary";
      if (origin !== destination) moves.push({ agent, origin, destination, reason });
    } else if (expired[agent]) {
      occupants[home] = -1;
      homes[agent] = -1;
      paid[agent] = 0;
      expires[agent] = 0;
      housed--;
    } else if (renewals.has(agent)) {
      paid[agent] = renewals.get(agent);
      expires[agent] = turn + config.lease;
    }
  }

  const state = {
    turn, occupants, homes, lastHomes, paid, expires, offers,
    applicationCounts, moves, exits, rentalDestinations, housed, vacancyAtStart: latestVacancy,
  };
  state.stats = measure(world, state, previous.stats.cumulativeRentals);
  return state;
}
