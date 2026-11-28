/* Extension data for the screens beyond the frozen mockup: casting for every case,
 * the dachshund guides, story copy for the sausage theme, and clue wording.
 * Night Market dogs are drawn with Dogs.castDog exactly as in dir-2. */
(function (root) {
  'use strict';
  const NM = { A1: 'Alice', B1: 'Ben', C1: 'Clara', D1: 'David', A2: 'Emma', B2: 'Finn', C2: 'Grace', D2: 'Henry',
    A3: 'Iris', B3: 'Jack', C3: 'Kate', D3: 'Leo', A4: 'Maya', B4: 'Noah', C4: 'Olivia', D4: 'Paul' };
  const BY_NAME = Object.fromEntries(Object.entries(NM).map(([id, n]) => [n, id]));

  // occupation → hat, reusing the six hats from the mockup
  const HAT = {
    Teacher: 'glasses', Baker: 'toque', Cook: 'toque', Nurse: 'nurse', Artist: 'beret', Driver: 'cap', Pilot: 'cap', Farmer: 'straw',
    Repairer: 'glasses', Runner: 'cap', Engraver: 'glasses', Clockmaker: 'glasses', Porter: 'cap', 'Ledger keeper': 'glasses',
    Guard: 'cap', 'Bell maker': 'beret', Picker: 'straw', 'Mill worker': 'cap', 'Fence maker': 'straw', Gardener: 'straw',
    Jammer: 'toque', Cooper: 'cap', Apiarist: 'straw', 'Net maker': 'cap', 'Boat builder': 'cap', 'Bell keeper': 'beret',
    Potter: 'beret', Dockhand: 'cap', 'Paper maker': 'glasses', Oarsmith: 'cap', 'Barge pilot': 'cap', Weaver: 'glasses',
    'Water carrier': 'straw', Carpenter: 'cap', 'Lock keeper': 'cap', Messenger: 'cap', 'Basket maker': 'straw',
    'Watch keeper': 'glasses', Scribe: 'glasses', Fisher: 'straw',
  };
  const NECKS = { Polisher: 'bow', Irrigator: 'scarf', Pruner: 'scarf', Fishmonger: 'scarf', 'Tea seller': 'bow', 'Rope maker': 'scarf', 'Oil seller': 'bow', 'Pearl diver': 'scarf' };
  const POOL = Object.keys(NM).map((id) => Dogs.CAST[id]);
  const HATS = [{ hatA: '#3D5A6C', hatB: '#2C4250' }, { hatA: '#B8443A', hatB: '#8A2F27' }, { hatA: '#3D6B5A', hatB: '#2A4A3E' }, { hatA: '#8A5A2E', hatB: '#5E3C1E' }, { hatA: '#2E3B55', hatB: '#C9A24A' }];
  const NECK_COLORS = ['#B8443A', '#3D6B5A', '#C9A24A', '#3D5A6C', '#8C4F7A', '#D07A3A'];

  function seedOf(id) { return id.charCodeAt(0) * 31 + id.charCodeAt(1) * 7; }
  function hash(s) { let h = 7; for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h; }

  /** Options for Dogs.dog for any cell of any case. */
  function castOpts(puzzleId, cell, index) {
    const [id, name, occupation] = cell;
    if (puzzleId === 'night-market-4x4' || BY_NAME[name]) {
      const nid = puzzleId === 'night-market-4x4' ? id : BY_NAME[name];
      const seed = seedOf(nid);
      return Object.assign({ seed, hat: HAT[occupation], neck: 'collar', neckColor: NECK_COLORS[seed % NECK_COLORS.length] }, Dogs.CAST[nid]);
    }
    const h = hash(name + occupation);
    const base = POOL[(index * 5 + h) % POOL.length];
    const seed = h % 9973;
    return {
      seed, coat: base.coat, hair: base.hair, hat: HAT[occupation], colors: HATS[h % HATS.length],
      neck: NECKS[occupation] || 'collar', neckColor: NECK_COLORS[(h >> 3) % NECK_COLORS.length],
    };
  }
  function dogFor(puzzleId, cell, index, extra) { return Dogs.dog(Object.assign(castOpts(puzzleId, cell, index), extra || {})); }
  function coatLabelFor(puzzleId, cell, index) {
    const o = castOpts(puzzleId, cell, index);
    return `${Dogs.COATS[o.coat].label} · ${{ smooth: 'smooth', long: 'longhaired', wire: 'wirehaired' }[o.hair]}`;
  }

  const GUIDES = {
    village: { name: 'Mai', role: 'Butcher', dog: { coat: 'wheaten', hair: 'wire', hat: 'toque', neck: 'scarf', neckColor: '#B5553D', seed: 41 } },
    market: { name: 'Linh', role: 'Grill keeper', dog: { coat: 'shadedRed', hair: 'smooth', hat: 'straw', neck: 'scarf', neckColor: '#E3C27A', seed: 52, colors: { hatA: '#3D6B5A' } } },
    pier: { name: 'An', role: 'Ferry cook', dog: { coat: 'blueTan', hair: 'wire', hat: 'cap', neck: 'scarf', neckColor: '#B5553D', seed: 63, colors: { hatA: '#2E3B55', hatB: '#C9A24A' } } },
  };

  // Story copy, sausage theme (replaces the lantern story; same structure as ui/cases.py)
  const AREAS = [
    { key: 'village', title: 'Village Square', size: 3, description: 'Dachshunds gather by the fire after the butcher’s string of sausages goes missing.',
      opening: ['A whole string of sausages vanished from my hook while we sat by the fire.', 'Alice has spoken already. Turn the cards over when you are ready.'],
      thanks: 'Thank you for hearing every dog out. The square can rest now.' },
    { key: 'market', title: 'Night Market', size: 4, description: 'Paper lamps and grill smoke fill the lane, and one sausage tray is bare.',
      opening: ['The grill had cooled when I noticed the tray was empty.', 'I brought the stall register and marked where every dog stood.'],
      thanks: 'Thank you for helping me set the stall register straight.' },
    { key: 'pier', title: 'Riverside Pier', size: 5, description: 'A ferry waits on the foggy river, and its basket of smoked sausages is empty.',
      opening: ['The last ferry is tied up for the night, and the sausage basket is empty.', 'I wrote down what every dog on the pier told me.'],
      thanks: 'Thank you for piecing together what happened on my pier.' },
  ];
  const CASES = [
    { area: 0, title: 'Village Square', puzzle: 'tutorial-3x3', description: AREAS[0].description },
    { area: 0, title: "Watchmakers' Row", puzzle: 'watchmakers-row-3x3', description: 'Compare two statements to see why a clockmaker’s count matters.' },
    { area: 0, title: 'Orchard Gate', puzzle: 'orchard-gate-3x3', description: 'Start with the dogs around one card, then follow the row and column counts.' },
    { area: 1, title: 'Night Market', puzzle: 'night-market-4x4', description: AREAS[1].description },
    { area: 1, title: 'Granary Crossing', puzzle: 'granary-crossing-4x4', description: 'Three open cards link the dog on watch at the granary to the dogs outside.' },
    { area: 1, title: 'Canal Watch', puzzle: 'canal-watch-4x4', description: 'Combine a count around one dog with a matching pair at the canal.' },
    { area: 2, title: 'Riverside Pier', puzzle: 'riverside-pier-5x5', description: AREAS[2].description },
  ];

  // Clue wording from the mockup (game-core.js), generalised to any case.
  function clueText(clue, names) {
    if (clue.text) return clue.text;
    const nm = (id) => names[id];
    const list = (ids) => ids.map(nm).join(', ').replace(/, ([^,]*)$/, ' and $1');
    const regionText = (r) => r.kind === 'ROW' ? `row ${r.row}` : r.kind === 'COLUMN' ? `column ${r.column}`
      : r.kind === 'NEIGHBORS' ? `the dogs around ${nm(r.center)}` : r.kind === 'CELLS' ? list(r.cells) : 'the overlap of ' + r.regions.map(regionText).join(' and ');
    switch (clue.kind) {
      case 'FACT': return `${nm(clue.targets[0])} is ${clue.status.toLowerCase()}.`;
      case 'SAME': return `${nm(clue.targets[0])} and ${nm(clue.targets[1])} have the same verdict.`;
      case 'DIFFERENT': return `${nm(clue.targets[0])} and ${nm(clue.targets[1])} have different verdicts.`;
      case 'PARITY': return `An ${clue.parity.toLowerCase()} number of criminals among ${regionText(clue.region)}.`;
    }
    const r = clue.region;
    const where = r.kind === 'CELLS' ? `among ${regionText(r)}` : r.kind === 'NEIGHBORS' ? `around ${nm(r.center)}` : `in ${regionText(r)}`;
    if (clue.k === 0 && clue.kind !== 'AT_LEAST') return `No criminals ${where}.`;
    const q = { EXACTLY: 'Exactly', AT_LEAST: 'At least', AT_MOST: 'At most' }[clue.kind];
    return `${q} ${clue.k} criminal${clue.k === 1 ? '' : 's'} ${where}.`;
  }
  function chip(clue) {
    switch (clue.kind) {
      case 'FACT': return clue.status === 'CRIMINAL' ? 'C' : 'I';
      case 'SAME': return '=';
      case 'DIFFERENT': return '≠';
      case 'EXACTLY': return String(clue.k);
      case 'AT_LEAST': return '≥' + clue.k;
      case 'AT_MOST': return '≤' + clue.k;
      case 'PARITY': return clue.parity === 'EVEN' ? 'even' : 'odd';
    }
    return '?';
  }
  function refs(clue, size) {
    const cols = 'ABCDE'.slice(0, size), ids = [];
    for (let r = 1; r <= size; r++) for (const c of cols) ids.push(c + r);
    const reg = (x) => x.kind === 'ROW' ? ids.filter((i) => +i.slice(1) === x.row) : x.kind === 'COLUMN' ? ids.filter((i) => i[0] === x.column)
      : x.kind === 'NEIGHBORS' ? ids.filter((i) => i !== x.center && Math.abs(cols.indexOf(i[0]) - cols.indexOf(x.center[0])) <= 1 && Math.abs(+i.slice(1) - +x.center.slice(1)) <= 1)
      : x.kind === 'CELLS' ? ids.filter((i) => x.cells.includes(i)) : x.regions.map(reg).reduce((a, b) => a.filter((i) => b.includes(i)));
    return clue.region ? reg(clue.region) : clue.targets.slice();
  }

  root.Ext = { castOpts, dogFor, coatLabelFor, GUIDES, AREAS, CASES, clueText, chip, refs, HAT };
})(window);
