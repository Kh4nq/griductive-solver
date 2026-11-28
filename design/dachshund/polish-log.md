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

## Pygame port, polish round 1 (2026-11-28)

Every frame of the mockup and of `screens.html` rendered from the game and viewed beside it,
including six frames never compared before (Stats during Auto Solve, both hint steps, a
verdict being checked, a missing backend, case closed).

- The Stats ledger gave the status row 26px instead of 21px, so it overflowed and showed a
  scrollbar → fixed.
- The second hint step selected the dog behind the Evidence ledger → turns to the Card tab.
- The card selected before a hint kept its outline and Mark pencil → cleared, as the
  mockup's `hint()` does.
- The closing slip was plain → the guide's slip with portrait, job and "Click to look over
  the board"; the sprite page's dog sizing had to be overridden for the 44px avatar.
- Missing-backend slip wording → the design's.

Decision by the user: where `dir-2.html` and `screens.html` draw the hint slip differently,
keep `dir-2.html` (plain slip, gone after 2.6 s).

## Pygame port, polish round 2 (2026-11-28)

Hint, Mark, refusal, Stats, History and case closed on the 3×3 and 5×5 boards, where no
frame exists; the same walk with reduced motion.

- A verdict refused after a hint showed no slip → fixed, with a test.
- Round 1's drawn thanks slip would have hidden "completion could not be saved" → later
  closing lines use the plain slip.

## Differences that remain, and why (share of pixels more than 64 levels off)

| Frame | Share | Reason |
|---|---|---|
| screens.html#board-hint2 | 27.60% | Follows `dir-2.html`: selecting the hinted card clears the dimming |
| m-hint (dir-2) | 5.81% | The approved notebook adds tabs and the Evidence ledger |
| screens.html#board-error | 4.78% | With no backend no verdict is ever accepted, so the board differs |
| screens.html#board-hint | 4.19% | The user's choice of the dir-2 hint slip |
| m-solved | 3.58% | Phase 3: the mockup's pivot and compositor layer |
| screens.html#closed | 3.41% | Hint and Auto solve stay as in `dir-2.html`; same pivot |
| screens.html#board-stats | 2.21% | The live run had reached another step |
| every other frame | ≤ 2.12% | Antialiasing, notebook tabs, query counts, coach placement |
