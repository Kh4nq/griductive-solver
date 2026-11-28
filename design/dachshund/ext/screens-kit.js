/* Card templates for the screens beyond the mockup, shared by screens.html (the approved
 * frames) and tools/sprites.html (the Pygame sprites), so both draw the same HTML. */
(function (root) {
  'use strict';

  function chips(list) { return list.map((c) => `<span class="chip">${c}</span>`).join(''); }

  // How to play: three rule cards (position and resting rotation as in the approved frame)
  const HELP = [
    { left: 96, top: 166, rot: -2, n: 1, title: 'Read the open cards', stat: 'Every clue is true',
      dog: () => Dogs.castDog({ id: 'A1', occupation: 'Teacher' }), chips: ['=', '≠', '≥2', 'even'],
      txt: 'Each face-up card holds one clue. Select it to see which dogs it names.' },
    { left: 476, top: 156, rot: 0, n: 2, title: 'Prove, then name', stat: 'No guessing',
      dog: () => Dogs.castDog({ id: 'C2', occupation: 'Farmer' }, { expr: 'happy' }), chips: ['I', 'C'],
      txt: 'Pick a face-down card and choose Innocent or Criminal. Only a verdict the open clues prove is accepted.', stamp: 'INNOCENT' },
    { left: 856, top: 166, rot: 2, n: 3, title: 'Ask for help', stat: 'Hint and Auto solve',
      dog: () => Dogs.castDog({ id: 'B1', occupation: 'Baker' }, { expr: 'smug' }), chips: ['?'],
      txt: 'Hint shows the evidence, then the next dog you can prove. Auto solve proves one dog at a time.', stamp: 'CRIMINAL' },
  ];
  function helpCard(h) {
    return `<div class="tab"><b>${h.n}</b><span class="ring"></span></div><h2>${h.title}</h2><div class="stat">${h.stat}</div><div class="art">${h.dog()}</div>
      <div class="row rule">${chips(h.chips)}</div><p class="txt">${h.txt}</p>${h.stamp ? `<div class="stamp ${h.stamp} on">${h.stamp.toLowerCase()}</div>` : ''}`;
  }

  // Case list: one card per case. status: Unsolved | Solved | Demo | Preview
  const CASE_DOG = [0, 5, 10];
  const CASE_ROT = [-1.5, 0.5, 1.5];
  function caseCard(c, i, status) {
    const S = STATES[c.puzzle], N = S.size, pick = CASE_DOG[i] % S.cells.length, cell = S.cells[pick];
    const solved = status === 'Solved';
    const open = S.initial.map(([id]) => Ext.chip(S.clues[id]));
    return {
      cls: `pc cc ${solved ? 'done' : ''}`,
      inner: `<div class="tab">${N}<br>×${N}<span class="ring" style="display:block;margin:8px auto 0"></span></div><h2>${c.title}</h2><div class="stat">Case ${i + 1} · ${status}</div>
        <div class="art">${Ext.dogFor(c.puzzle, cell, pick, { expr: solved ? 'happy' : 'neutral' })}</div><div class="row rule">${chips([...new Set(open)])}</div>
        <p class="txt">${c.description}</p>${solved ? '<div class="stamp INNOCENT on" style="color:var(--green)">solved</div>' : ''}`,
    };
  }

  // Opening: the guide's card for a case, drawn as a big card
  function guideCard(c) {
    const S = STATES[c.puzzle], N = S.size, A = Ext.AREAS[c.area], g = Ext.GUIDES[A.key];
    const letters = [...new Set(S.initial.map(([id]) => id[0]))].slice(0, 3);
    return `<div class="tab"><b>${N}<br>×${N}</b><span class="ring"></span></div><h2>${g.name}</h2><div class="stat">${g.role} · ${A.title}</div><div class="art">${Dogs.dog(Object.assign({ expr: 'neutral' }, g.dog))}</div>
      <div class="row rule">${chips(letters)}</div><p class="txt">Your guide for this case.</p>`;
  }

  root.Kit = { HELP, helpCard, CASE_ROT, caseCard, guideCard };
})(window);
