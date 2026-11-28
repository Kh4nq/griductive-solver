/* Prototype game core for the design demos.
 * Real Night Market data (puzzles/night-market-4x4.json). Entailment is checked by
 * enumerating every assignment consistent with the PUBLIC knowledge only
 * (revealed clues + accepted verdicts), which matches KB |= C semantics on a 4×4 board.
 * The real game uses the Python Agent + DPLL; this file only drives the mockups. */
(function (root) {
  'use strict';
  const R = (kind, x) => Object.assign({ kind }, x);
  const PUZZLE = {
    id: 'night-market-4x4', title: 'Night Market', size: 4, initial: ['A1', 'D1'],
    cards: [
      ['A1', 'Alice', 'Teacher', 'I', { kind: 'EXACTLY', k: 2, region: R('CELLS', { cells: ['B1', 'C1', 'B2'] }) }],
      ['B1', 'Ben', 'Baker', 'C', { kind: 'AT_MOST', k: 0, region: R('INTERSECTION', { regions: [R('ROW', { row: 2 }), R('CELLS', { cells: ['B2', 'C2', 'D3'] })] }) }],
      ['C1', 'Clara', 'Nurse', 'C', { kind: 'PARITY', parity: 'EVEN', region: R('CELLS', { cells: ['C1', 'D2'] }) }],
      ['D1', 'David', 'Artist', 'I', { kind: 'SAME', targets: ['B1', 'C1'] }],
      ['A2', 'Emma', 'Cook', 'C', { kind: 'AT_LEAST', k: 2, region: R('COLUMN', { column: 'A' }) }],
      ['B2', 'Finn', 'Driver', 'I', { kind: 'EXACTLY', k: 5, region: R('NEIGHBORS', { center: 'B2' }) }],
      ['C2', 'Grace', 'Farmer', 'I', { kind: 'AT_MOST', k: 0, region: R('CELLS', { cells: ['A3', 'D3'] }) }],
      ['D2', 'Henry', 'Pilot', 'C', { kind: 'FACT', targets: ['A1'], status: 'INNOCENT' }],
      ['A3', 'Iris', 'Teacher', 'I', { kind: 'SAME', targets: ['A2', 'A4'] }],
      ['B3', 'Jack', 'Baker', 'C', { kind: 'EXACTLY', k: 2, region: R('ROW', { row: 4 }) }],
      ['C3', 'Kate', 'Nurse', 'C', { kind: 'FACT', targets: ['D1'], status: 'INNOCENT' }],
      ['D3', 'Leo', 'Artist', 'I', { kind: 'PARITY', parity: 'EVEN', region: R('CELLS', { cells: ['B3', 'D4'] }) }],
      ['A4', 'Maya', 'Cook', 'C', { kind: 'AT_LEAST', k: 2, region: R('COLUMN', { column: 'A' }) }],
      ['B4', 'Noah', 'Driver', 'I', { kind: 'SAME', targets: ['B4', 'C4'] }],
      ['C4', 'Olivia', 'Farmer', 'I', { kind: 'DIFFERENT', targets: ['C4', 'D4'] }],
      ['D4', 'Paul', 'Pilot', 'C', { kind: 'EXACTLY', k: 2, region: R('ROW', { row: 1 }) }],
    ].map(([id, name, occupation, sol, clue]) => ({ id, name, occupation, solution: sol === 'C' ? 'CRIMINAL' : 'INNOCENT', clue: Object.assign({ id: 'clue-' + id }, clue) })),
  };

  const N = PUZZLE.size, COLS = 'ABCDE'.slice(0, N);
  const IDS = PUZZLE.cards.map((c) => c.id);
  const IDX = Object.fromEntries(IDS.map((id, i) => [id, i]));
  const byId = Object.fromEntries(PUZZLE.cards.map((c) => [c.id, c]));
  const colOf = (id) => COLS.indexOf(id[0]), rowOf = (id) => +id.slice(1);

  function region(r) {
    switch (r.kind) {
      case 'ROW': return IDS.filter((id) => rowOf(id) === r.row);
      case 'COLUMN': return IDS.filter((id) => id[0] === r.column);
      case 'NEIGHBORS': return IDS.filter((id) => id !== r.center && Math.abs(colOf(id) - colOf(r.center)) <= 1 && Math.abs(rowOf(id) - rowOf(r.center)) <= 1);
      case 'CELLS': return IDS.filter((id) => r.cells.includes(id));
      case 'INTERSECTION': return r.regions.map(region).reduce((a, b) => a.filter((x) => b.includes(x)));
    }
    return [];
  }
  function refs(clue) { return clue.region ? region(clue.region) : clue.targets.slice(); }

  function holds(clue, crim) { // crim: bit mask
    const isC = (id) => (crim >> IDX[id]) & 1;
    if (clue.kind === 'FACT') return !!isC(clue.targets[0]) === (clue.status === 'CRIMINAL');
    if (clue.kind === 'SAME') return isC(clue.targets[0]) === isC(clue.targets[1]);
    if (clue.kind === 'DIFFERENT') return isC(clue.targets[0]) !== isC(clue.targets[1]);
    const n = region(clue.region).reduce((s, id) => s + isC(id), 0);
    if (clue.kind === 'EXACTLY') return n === clue.k;
    if (clue.kind === 'AT_LEAST') return n >= clue.k;
    if (clue.kind === 'AT_MOST') return n <= clue.k;
    if (clue.kind === 'PARITY') return (n % 2 === 0) === (clue.parity === 'EVEN');
    return true;
  }

  function regionText(r) {
    switch (r.kind) {
      case 'ROW': return `row ${r.row}`;
      case 'COLUMN': return `column ${r.column}`;
      case 'NEIGHBORS': return `the dogs around ${byId[r.center].name}`;
      case 'CELLS': return r.cells.map((c) => byId[c].name).join(', ').replace(/, ([^,]*)$/, ' and $1');
      case 'INTERSECTION': return 'the overlap of ' + r.regions.map(regionText).join(' and ');
    }
  }
  function clueText(clue) {
    const nm = (id) => byId[id].name;
    switch (clue.kind) {
      case 'FACT': return `${nm(clue.targets[0])} is ${clue.status.toLowerCase()}.`;
      case 'SAME': return `${nm(clue.targets[0])} and ${nm(clue.targets[1])} have the same verdict.`;
      case 'DIFFERENT': return `${nm(clue.targets[0])} and ${nm(clue.targets[1])} have different verdicts.`;
      case 'PARITY': return `An ${clue.parity.toLowerCase()} number of criminals among ${regionText(clue.region)}.`;
    }
    const rk = clue.region.kind;
    const where = rk === 'CELLS' ? `among ${regionText(clue.region)}` : rk === 'NEIGHBORS' ? `around ${byId[clue.region.center].name}` : `in ${regionText(clue.region)}`;
    if (clue.k === 0 && clue.kind !== 'AT_LEAST') return `No criminals ${where}.`;
    const q = { EXACTLY: 'Exactly', AT_LEAST: 'At least', AT_MOST: 'At most' }[clue.kind];
    return `${q} ${clue.k} criminal${clue.k === 1 ? '' : 's'} ${where}.`;
  }
  const KIND_LABEL = { FACT: 'Fact', SAME: 'Same', DIFFERENT: 'Different', EXACTLY: 'Exactly', AT_LEAST: 'At least', AT_MOST: 'At most', PARITY: 'Parity' };

  class Game {
    constructor() { this.reset(); }
    reset() {
      this.verdict = {}; // id -> 'CRIMINAL' | 'INNOCENT'
      this.history = [];
      for (const id of PUZZLE.initial) this.verdict[id] = byId[id].solution;
      this._models = null; this.queries = 0;
    }
    get revealedClues() { return IDS.filter((id) => this.verdict[id]).map((id) => byId[id].clue); }
    models(clues) {
      clues = clues || this.revealedClues;
      const out = [];
      for (let m = 0; m < 1 << IDS.length; m++) {
        let ok = true;
        for (const id of IDS) { const v = this.verdict[id]; if (v && (((m >> IDX[id]) & 1) === 1) !== (v === 'CRIMINAL')) { ok = false; break; } }
        if (ok) for (const c of clues) if (!holds(c, m)) { ok = false; break; }
        if (ok) out.push(m);
      }
      return out;
    }
    classify(id, clues) {
      const ms = clues ? this.models(clues) : (this._models || (this._models = this.models()));
      this.queries += 2;
      if (!ms.length) return 'INCONSISTENT';
      const b = IDX[id];
      const allC = ms.every((m) => (m >> b) & 1), allI = ms.every((m) => !((m >> b) & 1));
      return allC ? 'CRIMINAL' : allI ? 'INNOCENT' : 'UNKNOWN';
    }
    /** returns {result:'ACCEPTED'|'NOT_PROVABLE'|'CONTRADICTED', forced} */
    submit(id, v) {
      if (this.verdict[id]) return { result: 'ALREADY' };
      const forced = this.classify(id);
      if (forced === v) {
        this.verdict[id] = v; this._models = null;
        this.history.push({ step: this.history.length + 1, id, verdict: v, clue: byId[id].clue.id });
        return { result: 'ACCEPTED', forced };
      }
      return { result: forced === 'UNKNOWN' ? 'NOT_PROVABLE' : 'CONTRADICTED', forced };
    }
    nextForced() {
      for (const id of IDS) { if (this.verdict[id]) continue; const f = this.classify(id); if (f === 'CRIMINAL' || f === 'INNOCENT') return { id, verdict: f }; }
      return null;
    }
    /** Hint: the next forced card plus a minimal set of revealed clues that still force it. */
    hint() {
      const nf = this.nextForced(); if (!nf) return null;
      const all = this.revealedClues;
      for (const c of all) if (this.classify(nf.id, [c]) === nf.verdict) return Object.assign(nf, { clues: [c.id] });
      let keep = all.slice();
      for (const c of all) { const t = keep.filter((x) => x !== c); if (this.classify(nf.id, t) === nf.verdict) keep = t; }
      return Object.assign(nf, { clues: keep.map((c) => c.id) });
    }
    get solved() { return IDS.every((id) => this.verdict[id]); }
    get openCount() { return IDS.filter((id) => this.verdict[id]).length; }
  }

  root.Core = { PUZZLE, IDS, byId, N, COLS, refs, region, clueText, KIND_LABEL, Game, rowOf, colOf };
})(window);
