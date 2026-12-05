import { HOME_COUNT } from "./model.mjs";

export const incomeGroups = [
  { label: "Bajo", color: "#66caba" },
  { label: "Medio", color: "#f1cb72" },
  { label: "Alto", color: "#ceadfd" },
];

export function createPermanence(income, initial) {
  const sorted = income.slice().sort((a, b) => a - b);
  const lowerCut = sorted[Math.floor((sorted.length - 1) / 3)];
  const upperCut = sorted[Math.floor(2 * (sorted.length - 1) / 3)];
  const group = Uint8Array.from(income, amount => amount < lowerCut ? 0 : amount > upperCut ? 2 : 1);
  return {
    initial, group, lowerCut, upperCut,
    firstDeparture: new Uint16Array(HOME_COUNT),
    firstRentExit: new Uint16Array(HOME_COUNT),
  };
}

export function trackPermanence(trace, previous, state) {
  for (const [cell, resident] of trace.initial.occupants.entries()) {
    if (resident !== -1 && state.occupants[cell] !== resident && trace.firstDeparture[cell] === 0) {
      trace.firstDeparture[cell] = state.turn;
    }
  }
  for (const cell of state.exits) {
    const resident = trace.initial.occupants[cell];
    if (resident !== -1 && previous.occupants[cell] === resident && trace.firstRentExit[cell] === 0) {
      trace.firstRentExit[cell] = state.turn;
    }
  }
}

export function housingChange(trace, state, cell) {
  const resident = state.occupants[cell];
  if (resident === -1) return "vacant";
  const original = trace.initial.occupants[cell];
  if (original === -1) return "filled";
  if (original !== resident) return "replacement";
  const departure = trace.firstDeparture[cell];
  return departure > 0 && departure <= state.turn ? "returned" : "permanent";
}

export function rentExitTurn(trace, state, cell) {
  const exit = trace.firstRentExit[cell];
  return exit > 0 && exit <= state.turn ? exit : 0;
}

export function summarizePermanence(trace, state, region = null) {
  const summary = incomeGroups.map(() => ({ original: 0, remaining: 0, rentExits: 0, arrivals: 0 }));
  const inside = home => home !== -1 && (!region || region.mask[home] === 1);
  for (const cell of region?.cells ?? trace.initial.occupants.keys()) {
    const original = trace.initial.occupants[cell];
    if (original !== -1) {
      const totals = summary[trace.group[original]];
      totals.original++;
      if (inside(state.homes[original])) totals.remaining++;
      if (rentExitTurn(trace, state, cell)) totals.rentExits++;
    }
    const resident = state.occupants[cell];
    if (resident !== -1 && !inside(trace.initial.homes[resident])) summary[trace.group[resident]].arrivals++;
  }
  return summary;
}
