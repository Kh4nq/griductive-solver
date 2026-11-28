/* Small helpers shared by the direction prototypes.
 * Motion is kept to 2D transforms + opacity so it can be ported to Pygame. */
(function (root) {
  'use strict';
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  function fitStage(stage) {
    const fit = () => {
      const s = Math.min(innerWidth / 1280, innerHeight / 720);
      stage.style.transform = `translate(${(innerWidth - 1280 * s) / 2}px, ${(innerHeight - 720 * s) / 2}px) scale(${s})`;
    };
    addEventListener('resize', fit); fit();
  }

  const wait = (ms) => new Promise((r) => setTimeout(r, reduced ? 0 : ms));

  /** Scale-X card flip: shrink to an edge, swap the face, grow back. */
  async function flip(el, swap, dur = 420, lift = 10) {
    if (reduced) { swap(); return; }
    const half = dur / 2;
    await el.animate([{ transform: 'translateY(0) scaleX(1)' }, { transform: `translateY(-${lift}px) scaleX(0)` }], { duration: half, easing: 'cubic-bezier(.5,0,.9,.4)', fill: 'forwards' }).finished;
    swap();
    await el.animate([{ transform: `translateY(-${lift}px) scaleX(0)` }, { transform: 'translateY(0) scaleX(1)' }], { duration: half * 1.25, easing: 'cubic-bezier(.2,1.4,.4,1)', fill: 'forwards' }).finished;
  }

  function shake(el, amp = 7) {
    if (reduced) return Promise.resolve();
    return el.animate([0, -amp, amp, -amp * .7, amp * .5, -amp * .25, 0].map((x) => ({ transform: `translateX(${x}px)` })), { duration: 460, easing: 'ease-out' }).finished;
  }
  function tilt(el, deg = 8) {
    if (reduced) return Promise.resolve();
    return el.animate([{ transform: 'rotate(0)' }, { transform: `rotate(${deg}deg)`, offset: .35 }, { transform: `rotate(${deg}deg)`, offset: .7 }, { transform: 'rotate(0)' }], { duration: 1100, easing: 'cubic-bezier(.4,0,.2,1)' }).finished;
  }

  /** Point every dog's pupils at a target (stage coords). max = pupil travel in SVG units. */
  function lookAt(cards, target, max = 3.2) {
    cards.forEach((el) => {
      if (!target) { el.style.setProperty('--lx', '0px'); el.style.setProperty('--ly', '0px'); return; }
      const r = el._center || (el._center = centerOf(el));
      let dx = target.x - r.x, dy = target.y - r.y; const d = Math.hypot(dx, dy);
      if (d < 4) { dx = 0; dy = 0; } else { dx = dx / d * max; dy = dy / d * max * .8; }
      el.style.setProperty('--lx', dx.toFixed(2) + 'px'); el.style.setProperty('--ly', dy.toFixed(2) + 'px');
    });
  }
  function centerOf(el) {
    // stage-space centre, independent of the stage's scale transform
    let x = el.offsetWidth / 2, y = el.offsetHeight / 3, n = el;
    while (n && n.id !== 'stage') { x += n.offsetLeft; y += n.offsetTop; n = n.offsetParent; }
    return { x, y };
  }

  root.Proto = { reduced, fitStage, wait, flip, shake, tilt, lookAt, centerOf };
})(window);
