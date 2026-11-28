/* Dachshund portrait generator (front-facing seated bust, viewBox 0 0 200 200)
 * and a side-profile long dog whose body length can stretch.
 * Every dog is pure SVG so the same drawing can later be rasterised for Pygame. */
(function (root) {
  'use strict';

  const COATS = {
    red:        { label: 'Red',             base: '#C2652F', shade: '#9E4E22', points: null,      nose: '#2A1C17' },
    shadedRed:  { label: 'Shaded red',      base: '#B95A28', shade: '#7F3A1B', points: null,      nose: '#2A1C17' },
    blackTan:   { label: 'Black & tan',     base: '#2B2422', shade: '#191412', points: '#C78A4D', nose: '#120D0B' },
    blackCream: { label: 'Black & cream',   base: '#2B2422', shade: '#191412', points: '#E6CFA2', nose: '#120D0B' },
    chocTan:    { label: 'Chocolate & tan', base: '#5A3322', shade: '#3F2317', points: '#C88A55', nose: '#3A2218' },
    blueTan:    { label: 'Blue & tan',      base: '#5D6670', shade: '#454C55', points: '#C99A6E', nose: '#3E444B' },
    isabella:   { label: 'Isabella',        base: '#9B7F78', shade: '#7E655F', points: '#D6AE88', nose: '#6E5650' },
    cream:      { label: 'Cream',           base: '#E7C798', shade: '#CFA972', points: null,      nose: '#3A2A22' },
    wheaten:    { label: 'Wheaten',         base: '#D5A766', shade: '#B8884A', points: null,      nose: '#2A1C17' },
    wildBoar:   { label: 'Wild boar',       base: '#6A5744', shade: '#4A3C2F', points: '#B79266', nose: '#1E1714', grizzle: '#9C8B76' },
    dapple:     { label: 'Dapple',          base: '#8C8681', shade: '#6F6964', points: '#C4905C', nose: '#1E1714', spots: ['#2E2926', '#BDB6AD'] },
    redDapple:  { label: 'Red dapple',      base: '#B8683A', shade: '#94502A', points: null,      nose: '#2A1C17', spots: ['#5A2E18', '#E3B488'] },
    piebald:    { label: 'Piebald',         base: '#F2ECE1', shade: '#DCD3C4', points: null,      nose: '#2A1C17', patch: '#B4612F' },
    brindle:    { label: 'Brindle',         base: '#7C4C2C', shade: '#5C3720', points: '#C08A55', nose: '#1E1714', stripes: '#2F1D14' },
  };

  let uid = 0;
  function rng(seed) {
    let s = seed >>> 0 || 1;
    return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  }
  const mirror = (d) => d.replace(/(-?\d+\.?\d*) (-?\d+\.?\d*)/g, (m, x, y) => `${(200 - +x).toFixed(1)} ${y}`);

  // ---------- geometry ----------
  const HEAD = 'M100 30 C124 30 140 47 139 70 C138 86 130 96 123 106 C118 128 111 154 100 154 C89 154 82 128 77 106 C70 96 62 86 61 70 C60 47 76 30 100 30 Z';
  const MUZZLE = 'M80 104 C87 96 113 96 120 104 C117 130 110 154 100 154 C90 154 83 130 80 104 Z';
  const EARS = {
    smooth: 'M73 44 C55 45 41 60 39 86 C37 113 40 140 48 155 C54 164 67 161 71 149 C75 131 75 100 78 64 Z',
    long:   'M73 42 C54 44 37 60 35 88 C33 118 34 150 39 170 C43 176 48 174 50 169 C53 176 59 175 61 168 C65 173 72 169 72 160 C77 140 76 102 79 64 Z',
    wire:   'M73 46 C59 47 48 58 46 78 C44 98 48 116 57 121 C66 125 72 114 74 98 Z',
  };
  const BODY = 'M64 200 C62 176 69 158 82 146 L118 146 C131 158 138 176 136 200 Z';

  function hat(kind, c) {
    switch (kind) {
      case 'glasses':
        return `<g fill="none" stroke="#2A211C" stroke-width="2.6"><circle cx="85" cy="80" r="12"/><circle cx="115" cy="80" r="12"/><path d="M97 79 Q100 76 103 79"/></g>`;
      case 'beret':
        return `<g><ellipse cx="106" cy="38" rx="31" ry="10" fill="${c.hatA}" transform="rotate(-10 106 38)"/><path d="M80 40 C86 24 126 20 134 34 C122 38 96 44 80 40 Z" fill="${c.hatA}"/><rect x="104" y="18" width="5" height="7" rx="2" fill="${c.hatA}"/></g>`;
      case 'toque':
        return `<g fill="#FBF8F2" stroke="#D8D0C2" stroke-width="1.4"><circle cx="84" cy="22" r="12"/><circle cx="116" cy="22" r="12"/><circle cx="100" cy="15" r="14"/><rect x="80" y="22" width="40" height="18" rx="3"/></g><rect x="79" y="34" width="42" height="7" rx="2" fill="#E9E1D3"/>`;
      case 'cap':
        return `<g><path d="M70 44 C70 22 130 22 130 44 Z" fill="${c.hatA}"/><path d="M76 44 C88 52 112 52 124 44 C112 47 88 47 76 44 Z" fill="${c.hatB}"/><ellipse cx="100" cy="45" rx="31" ry="5" fill="${c.hatB}"/><circle cx="100" cy="24" r="3" fill="${c.hatB}"/></g>`;
      case 'nurse':
        return `<g><path d="M78 38 L82 22 L118 22 L122 38 Z" fill="#FBF8F2" stroke="#D8D0C2" stroke-width="1.4"/><rect x="97" y="25" width="6" height="11" fill="#C84B3C"/><rect x="94.5" y="27.5" width="11" height="6" fill="#C84B3C"/></g>`;
      case 'straw':
        return `<g><ellipse cx="100" cy="40" rx="54" ry="9" fill="#D9B66A"/><path d="M76 40 C76 20 124 20 124 40 Z" fill="#E4C57E"/><path d="M77 34 C90 37 110 37 123 34 L124 39 C110 42 90 42 76 39 Z" fill="${c.hatA}"/></g>`;
      default:
        return '';
    }
  }

  function neckwear(kind, color) {
    if (kind === 'bow') {
      return `<g><path d="M100 157 L82 148 L82 167 Z" fill="${color}"/><path d="M100 157 L118 148 L118 167 Z" fill="${color}"/><rect x="95" y="152" width="10" height="10" rx="3" fill="${color}"/><path d="M84 152 L92 156 M84 163 L92 159 M116 152 L108 156 M116 163 L108 159" stroke="rgba(0,0,0,.18)" stroke-width="1.4"/></g>`;
    }
    if (kind === 'collar') {
      return `<path d="M80 147 C92 155 108 155 120 147 L121 153 C108 161 92 161 79 153 Z" fill="${color}"/><circle cx="100" cy="162" r="5" fill="#E2B44E" stroke="#B88B2C" stroke-width="1"/>`;
    }
    if (kind === 'scarf') {
      return `<path d="M78 136 C92 146 108 146 122 136 L124 146 C110 156 90 156 76 146 Z" fill="${color}"/><path d="M108 148 L120 170 L106 166 Z" fill="${color}"/>`;
    }
    return '';
  }

  function eyes(expr, c) {
    const L = 85, R = 115, Y = 80;
    const dark = '#16100D';
    if (expr === 'happy') {
      return `<g fill="none" stroke="${dark}" stroke-width="3.4" stroke-linecap="round"><path d="M78 83 Q85 74 92 83"/><path d="M108 83 Q115 74 122 83"/></g>`;
    }
    const sclera = `<ellipse cx="${L}" cy="${Y}" rx="8.5" ry="9" fill="#FBF7EF"/><ellipse cx="${R}" cy="${Y}" rx="8.5" ry="9" fill="#FBF7EF"/>`;
    const fixed = expr === 'smug' ? 'translate(3.2px,1.2px)' : expr === 'worried' ? 'translate(0px,-2.4px)' : 'translate(var(--lx,0px),var(--ly,0px))';
    const pupils = `<g class="dog-pupils" style="transform:${fixed};transition:transform .45s cubic-bezier(.2,.8,.2,1)"><circle cx="${L}" cy="${Y + 0.5}" r="5.2" fill="${dark}"/><circle cx="${R}" cy="${Y + 0.5}" r="5.2" fill="${dark}"/><circle cx="${L + 1.8}" cy="${Y - 1.8}" r="1.6" fill="#fff"/><circle cx="${R + 1.8}" cy="${Y - 1.8}" r="1.6" fill="#fff"/></g>`;
    let lids = '';
    if (expr === 'smug') {
      lids = `<path d="M75 80 C77 69 93 69 95 80 Z" fill="${c.base}"/><path d="M105 80 C107 69 123 69 125 80 Z" fill="${c.base}"/><path d="M75.5 80 L94.5 80 M105.5 80 L124.5 80" stroke="${dark}" stroke-width="2" stroke-linecap="round"/>`;
    }
    if (expr === 'worried') {
      lids = `<path d="M75 68 L92 65 M108 65 L125 68" stroke="${c.points || '#16100D'}" stroke-width="3.2" stroke-linecap="round" transform="rotate(0)"/>`;
    }
    return sclera + pupils + lids;
  }

  function mouth(expr, c) {
    const dark = '#16100D';
    if (expr === 'happy') {
      return `<path d="M90 140 Q100 152 110 140 Q100 144 90 140 Z" fill="#3A1C17"/><path d="M95 143 C94 158 106 158 105 143 Z" fill="#E07A86"/><path d="M100 144 v8" stroke="#C25E6B" stroke-width="1.2"/>`;
    }
    if (expr === 'smug') {
      // the stolen sausage
      return `<g><rect x="66" y="137" width="68" height="13" rx="6.5" fill="#B4503A"/><rect x="70" y="139.5" width="50" height="3" rx="1.5" fill="#D97B5E" opacity=".75"/><path d="M66 143.5 L60 139 M66 143.5 L60 148 M134 143.5 L140 139 M134 143.5 L140 148" stroke="#8A3626" stroke-width="2" stroke-linecap="round"/></g>`;
    }
    if (expr === 'worried') {
      return `<path d="M93 145 Q100 140 107 145" fill="none" stroke="${dark}" stroke-width="2" stroke-linecap="round"/>`;
    }
    return `<path d="M100 135 v5 M93 143 Q97 146 100 140 Q103 146 107 143" fill="none" stroke="${dark}" stroke-width="1.9" stroke-linecap="round"/>`;
  }

  /**
   * dog({coat, hair, expr, hat, neck, neckColor, seed, ink, grain})
   */
  function dog(o) {
    const c = Object.assign({ hatA: '#3D5A6C', hatB: '#2C4250' }, COATS[o.coat] || COATS.red, o.colors || {});
    const hair = o.hair || 'smooth';
    const expr = o.expr || 'neutral';
    const id = 'dg' + (++uid);
    const r = rng(o.seed || 7);
    const ink = o.ink ? ` stroke="${o.ink}" stroke-width="${o.inkWidth || 2.2}" stroke-linejoin="round"` : '';
    const earL = EARS[hair], earR = mirror(EARS[hair]);
    const earFill = c.patch ? c.patch : c.shade;
    const muzzleFill = c.points || shadeHex(c.base, hair === 'wire' ? 0 : 0.12);
    let s = `<svg class="dog" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">`;
    s += `<defs><clipPath id="${id}c"><path d="${HEAD}"/><path d="${earL}"/><path d="${earR}"/><path d="${BODY}"/></clipPath>`;
    if (o.grain) {
      s += `<filter id="${id}g" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="1.6" numOctaves="2" seed="${(o.seed || 3) % 97}"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .55 0"/><feComposite in2="SourceGraphic" operator="in"/></filter>`;
    }
    s += `</defs>`;

    // body + legs
    s += `<path d="${BODY}" fill="${c.base}"${ink}/>`;
    if (c.points) s += `<path d="M86 150 C92 172 108 172 114 150 Z" fill="${c.points}"/>`;
    if (c.patch) s += `<path d="M64 200 C62 180 66 164 74 154 C84 162 82 186 92 200 Z" fill="${c.patch}"/>`;
    const legFill = c.points || c.base;
    s += `<g fill="${legFill}"${ink}><rect x="76" y="172" width="19" height="40" rx="9"/><rect x="105" y="172" width="19" height="40" rx="9"/></g>`;
    s += `<g fill="${legFill}"><ellipse cx="85" cy="195" rx="12" ry="7"/><ellipse cx="115" cy="195" rx="12" ry="7"/></g>`;
    if (hair === 'long') s += `<path d="M78 160 q5 10 10 2 q5 10 12 0 q7 10 12 0 q5 8 10 -2 L118 150 L82 150 Z" fill="${c.points || shadeHex(c.base, .1)}"/>`;

    // ears + head
    s += `<path d="${earL}" fill="${earFill}"${ink}/><path d="${earR}" fill="${earFill}"${ink}/>`;
    s += `<path d="${HEAD}" fill="${c.base}"${ink}/>`;

    // coat patterns (clipped to the whole silhouette)
    let pat = '';
    if (c.spots) {
      for (let i = 0; i < 16; i++) {
        const x = 40 + r() * 120, y = 38 + r() * 160, rad = 3 + r() * 6;
        pat += `<ellipse cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" rx="${rad.toFixed(1)}" ry="${(rad * (0.6 + r() * 0.5)).toFixed(1)}" fill="${c.spots[i % 2]}" opacity="${i % 2 ? .75 : .9}"/>`;
      }
    }
    if (c.stripes) {
      for (let i = 0; i < 18; i++) {
        const x = 46 + i * 6.4 + r() * 3;
        pat += `<path d="M${x.toFixed(1)} 36 q${(4 - r() * 8).toFixed(1)} 40 ${(2 - r() * 4).toFixed(1)} 80 t${(3 - r() * 6).toFixed(1)} 84" stroke="${c.stripes}" stroke-width="${(1.2 + r() * 1.4).toFixed(1)}" fill="none" opacity=".4"/>`;
      }
    }
    if (c.patch) {
      pat += `<ellipse cx="80" cy="68" rx="21" ry="25" fill="${c.patch}" transform="rotate(-18 80 68)"/>`;
      for (let i = 0; i < 7; i++) pat += `<circle cx="${(120 + r() * 18).toFixed(1)}" cy="${(48 + r() * 30).toFixed(1)}" r="${(1.6 + r() * 2.4).toFixed(1)}" fill="${c.patch}"/>`;
      pat += `<ellipse cx="124" cy="178" rx="9" ry="7" fill="${c.patch}"/>`;
    }
    if (c.grizzle) {
      for (let i = 0; i < 60; i++) {
        const x = 46 + r() * 108, y = 36 + r() * 120;
        pat += `<path d="M${x.toFixed(1)} ${y.toFixed(1)} l${(r() * 3 - 1.5).toFixed(1)} 4" stroke="${c.grizzle}" stroke-width="1.3" stroke-linecap="round" opacity=".8"/>`;
      }
    }
    if (pat) s += `<g clip-path="url(#${id}c)">${pat}</g>`;
    // soft cheek shading on the ears' inner edge reads as depth
    s += `<g clip-path="url(#${id}c)"><path d="M62 70 C60 92 66 104 76 112 L74 60 Z" fill="#000" opacity=".07"/><path d="M138 70 C140 92 134 104 124 112 L126 60 Z" fill="#000" opacity=".07"/></g>`;

    // muzzle + points
    if (c.patch) s += `<path d="M96 36 C92 66 90 92 86 104 L114 104 C110 92 108 66 104 36 Z" fill="${c.base}"/>`;
    s += `<path d="${MUZZLE}" fill="${muzzleFill}"/>`;
    if (c.points) s += `<ellipse cx="85" cy="66" rx="5.4" ry="3.4" fill="${c.points}"/><ellipse cx="115" cy="66" rx="5.4" ry="3.4" fill="${c.points}"/>`;

    // wire coat: brows + beard
    if (hair === 'wire') {
      const wf = c.grizzle || shadeHex(c.base, .25);
      s += `<path d="M81 118 C77 138 83 160 90 170 L94 162 L98 172 L102 162 L106 172 L110 162 C117 156 123 138 119 118 C111 124 89 124 81 118 Z" fill="${wf}"/>`;
      s += `<path d="M73 73 L81 63 L85 69 L89 61 L95 71 Z" fill="${wf}"/><path d="M127 73 L119 63 L115 69 L111 61 L105 71 Z" fill="${wf}"/>`;
    }

    s += eyes(expr, c);
    s += `<path d="M89 126 C89 119 111 119 111 126 C111 132 105 136 100 136 C95 136 89 132 89 126 Z" fill="${c.nose}"/><ellipse cx="96" cy="123" rx="3.4" ry="1.8" fill="#fff" opacity=".35"/>`;
    s += mouth(expr, c);
    s += neckwear(o.neck || 'none', o.neckColor || '#B8443A');
    s += hat(o.hat, c);
    if (o.grain) s += `<g filter="url(#${id}g)" opacity=".1" clip-path="url(#${id}c)"><rect width="200" height="200" fill="#000"/></g>`;
    s += `</svg>`;
    return s;
  }

  function shadeHex(hex, amt) {
    const n = parseInt(hex.slice(1), 16);
    let r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    r = Math.round(r + (255 - r) * amt); g = Math.round(g + (255 - g) * amt); b = Math.round(b + (255 - b) * amt);
    return '#' + ((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1);
  }

  /** Side-profile long dog. `len` is the body length in px (≥60). Height 100. Facing right. */
  function longDog(o) {
    const c = Object.assign({}, COATS[o.coat] || COATS.red, o.colors || {});
    const len = Math.max(60, o.len || 160);
    const x0 = 40, x1 = x0 + len; // body from x0 to x1
    const w = x1 + 88;
    const pts = c.points || c.base;
    const legs = (x) => `<rect x="${x}" y="58" width="13" height="30" rx="6" fill="${pts}"/>`;
    let s = `<svg class="longdog" viewBox="0 0 ${w} 100" width="${o.width || w}" height="${o.height || 100}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">`;
    s += `<path class="ld-tail" d="M${x0 + 6} 44 C${x0 - 14} 40 ${x0 - 26} 26 ${x0 - 30} 12" stroke="${c.base}" stroke-width="7" stroke-linecap="round" fill="none"/>`;
    s += `<g class="ld-legs-back">${legs(x0 + 6)}${legs(x0 + 24)}</g><g class="ld-legs-front">${legs(x1 - 30)}${legs(x1 - 12)}</g>`;
    s += `<rect x="${x0}" y="30" width="${len}" height="38" rx="19" fill="${c.base}"/>`;
    if (c.points) s += `<path d="M${x1 - 34} 62 C${x1 - 14} 72 ${x1 + 4} 64 ${x1 + 10} 52 L${x1 + 4} 60 Z" fill="${pts}"/>`;
    if (c.spots) { const r = rng(o.seed || 5); for (let i = 0; i < len / 9; i++) s += `<circle cx="${(x0 + 8 + r() * (len - 16)).toFixed(1)}" cy="${(36 + r() * 26).toFixed(1)}" r="${(2.5 + r() * 4).toFixed(1)}" fill="${c.spots[i % 2]}" opacity=".85"/>`; }
    if (c.patch) { const r = rng(o.seed || 5); for (let i = 0; i < len / 40; i++) s += `<ellipse cx="${(x0 + 20 + r() * (len - 40)).toFixed(1)}" cy="${(40 + r() * 10).toFixed(1)}" rx="${(10 + r() * 10).toFixed(1)}" ry="9" fill="${c.patch}"/>`; }
    // head
    s += `<g class="ld-head">`;
    s += `<path d="M${x1 - 8} 34 C${x1 - 6} 14 ${x1 + 24} 6 ${x1 + 38} 18 C${x1 + 52} 22 ${x1 + 72} 30 ${x1 + 82} 38 C${x1 + 86} 44 ${x1 + 80} 50 ${x1 + 70} 50 C${x1 + 52} 52 ${x1 + 34} 54 ${x1 + 20} 54 C${x1 + 4} 54 ${x1 - 8} 48 ${x1 - 8} 34 Z" fill="${c.base}"/>`;
    if (c.points) s += `<path d="M${x1 + 40} 44 C${x1 + 56} 44 ${x1 + 72} 44 ${x1 + 80} 44 C${x1 + 78} 50 ${x1 + 70} 51 ${x1 + 60} 51 C${x1 + 50} 52 ${x1 + 42} 52 ${x1 + 36} 50 Z" fill="${pts}"/><ellipse cx="${x1 + 30}" cy="20" rx="4" ry="2.6" fill="${pts}"/>`;
    s += `<circle cx="${x1 + 30}" cy="27" r="4.4" fill="#FBF7EF"/><circle cx="${x1 + 31.5}" cy="27.5" r="2.8" fill="#16100D"/>`;
    s += `<ellipse cx="${x1 + 82}" cy="39" rx="6" ry="5" fill="${c.nose}"/>`;
    s += `<path class="ld-ear" d="M${x1 + 6} 20 C${x1 - 6} 26 ${x1 - 6} 52 ${x1 + 4} 62 C${x1 + 12} 66 ${x1 + 18} 56 ${x1 + 18} 44 C${x1 + 18} 32 ${x1 + 16} 24 ${x1 + 6} 20 Z" fill="${c.patch || c.shade}"/>`;
    s += `</g></svg>`;
    return s;
  }

  // Casting for Night Market (4×4). Hats follow the occupation so jobs read at a glance.
  const HAT = { Teacher: 'glasses', Baker: 'toque', Cook: 'toque', Nurse: 'nurse', Artist: 'beret', Driver: 'cap', Pilot: 'cap', Farmer: 'straw' };
  const CAST = {
    A1: { coat: 'blackTan', hair: 'smooth' }, B1: { coat: 'cream', hair: 'long' },
    C1: { coat: 'dapple', hair: 'smooth' },   D1: { coat: 'chocTan', hair: 'wire', colors: { hatA: '#B8443A' } },
    A2: { coat: 'red', hair: 'smooth' },      B2: { coat: 'wildBoar', hair: 'wire', colors: { hatA: '#5B6B3A', hatB: '#3F4A28' } },
    C2: { coat: 'piebald', hair: 'smooth', colors: { hatA: '#B8443A' } }, D2: { coat: 'blueTan', hair: 'smooth', colors: { hatA: '#2E3B55', hatB: '#C9A24A' } },
    A3: { coat: 'shadedRed', hair: 'long' },  B3: { coat: 'brindle', hair: 'smooth' },
    C3: { coat: 'isabella', hair: 'smooth' }, D3: { coat: 'blackCream', hair: 'long', colors: { hatA: '#3D6B5A' } },
    A4: { coat: 'wheaten', hair: 'wire' },    B4: { coat: 'chocTan', hair: 'long', colors: { hatA: '#8A5A2E', hatB: '#5E3C1E' } },
    C4: { coat: 'redDapple', hair: 'long', colors: { hatA: '#3D6B5A' } }, D4: { coat: 'blackTan', hair: 'wire', colors: { hatA: '#2E3B55', hatB: '#C9A24A' } },
  };
  const NECK = ['#B8443A', '#3D6B5A', '#C9A24A', '#3D5A6C', '#8C4F7A', '#D07A3A'];

  function castDog(card, extra) {
    const base = CAST[card.id] || { coat: 'red', hair: 'smooth' };
    const seed = card.id.charCodeAt(0) * 31 + card.id.charCodeAt(1) * 7;
    return dog(Object.assign({ seed, hat: HAT[card.occupation], neck: 'collar', neckColor: NECK[seed % NECK.length] }, base, extra || {}));
  }
  function coatLabel(card) {
    const b = CAST[card.id]; if (!b) return '';
    const hair = { smooth: 'smooth', long: 'longhaired', wire: 'wirehaired' }[b.hair];
    return `${COATS[b.coat].label} · ${hair}`;
  }

  root.Dogs = { COATS, CAST, dog, longDog, castDog, coatLabel, shadeHex };
})(window);
