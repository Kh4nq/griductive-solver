# Polish log (direction drafts, round 1)

Screenshots were taken with headless Chromium at 1280×720 (`shot.sh`). `design_lint.py` was
skipped because Python Playwright is not installed; layout and contrast were checked by eye.

## Dog generator
- Faces read as spaniels → lengthened the muzzle, moved the nose down, raised and lengthened the ears.
- Grain darkened light coats → grain opacity 0.22 → 0.10.
- Dapple too busy → 26 → 16 spots, smaller.

## dir-1 Deadpan
- Title scene bled through the board (`#title{display:flex}` beat `.hidden`) → `.scene.hidden{display:none!important}`.
- Narration said "the dogs named." for three references → list every name.
- Open for later: orphan word in "Refers to" line; sausage is small on open board cards.

## dir-2 Tabletop
- Clue text overflowed small open cards → clue chip moved into the tab, foot rule hidden on open cards.
- Dimmed cards turned muddy on felt → opacity 0.68, no scale.
- Stamp covered the dog's face → moved down over the art's lower edge.

## dir-3 Geometric
- Clue text ran into the corner quarter-circle → smaller corner shape, smaller portrait, left-aligned clue.
- Side title collided with the button grid → buttons in one row under the title.
- Wipe dog had one leg block → four rounded legs.

## Extension screens (`screens.html`), round 1 (2026-11-28)

- 5×5 open cards: profession wrapped over the dog and clues overflowed → job on its own line
  under the tab, mini portrait top-right, four-line clamp with "Read full clue". The clamp first
  measured before Literata loaded → it now waits for `document.fonts.ready`.
- Mark badge covered names ("No●h") → moved to the card's right edge, clear of text.
- Tutorial coach mark sat on the top bar for a row-1 card → drawn under the card, pointing up.
- Stats card cut its last two rows → tighter rows; all 13 values fit.
- Checked: all 18 frames, with `&play`, raise no uncaught JavaScript error.
