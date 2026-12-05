import { HOME_COUNT, SIDE, measureCells } from "./model.mjs";

export function rectangleBetween(first, last) {
  const firstCol = first % SIDE;
  const lastCol = last % SIDE;
  const firstRow = Math.floor(first / SIDE);
  const lastRow = Math.floor(last / SIDE);
  return {
    left: Math.min(firstCol, lastCol), right: Math.max(firstCol, lastCol),
    top: Math.min(firstRow, lastRow), bottom: Math.max(firstRow, lastRow),
  };
}

export function createRegion(world, bounds) {
  const cells = [];
  const mask = new Uint8Array(HOME_COUNT);
  for (let row = bounds.top; row <= bounds.bottom; row++) {
    for (let col = bounds.left; col <= bounds.right; col++) {
      const cell = row * SIDE + col;
      cells.push(cell);
      mask[cell] = 1;
    }
  }
  const nucleusCells = world.nucleusCells.map(nucleus => nucleus.filter(cell => mask[cell]));
  return { bounds, cells, mask, nucleusCells, history: [] };
}

export function measureRegion(state, region, priorRentals = 0) {
  const { cells, mask, nucleusCells } = region;
  const housed = cells.reduce((total, cell) => total + Number(state.occupants[cell] !== -1), 0);
  const rentals = state.rentalDestinations.reduce((total, destination) => total + mask[destination], 0);
  let moves = 0;
  let entries = 0;
  for (const { origin, destination } of state.moves) {
    if (!mask[destination]) continue;
    if (origin === -1) entries++;
    else moves++;
  }
  return {
    housed,
    stats: {
      nuclei: [...nucleusCells, cells].map(area => measureCells(state, area)),
      rentals, cumulativeRentals: priorRentals + rentals, vacancies: cells.length - housed,
      moves, entries,
      exits: state.exits.reduce((total, origin) => total + mask[origin], 0),
    },
  };
}
