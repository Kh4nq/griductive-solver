# Extensions to the Tabletop design (awaiting approval)

`screens.html` draws every screen the frozen mockup (`dir-2.html`) does not show. Review it
through `screens-index.html`. Nothing in `dir-2.html` or `shared/` was changed:
`ext/tabletop.css` is the mockup's stylesheet extracted verbatim, and `ext/screens.css`
only adds new classes.

## Data

- `tools/export_states.py` runs all seven production cases through the real Controller,
  Agent and DPLL, one Auto Solve step at a time, and writes `ext/states.js`: public
  snapshots, the clue of each accepted card, per-step query counts, knowledge-base sizes,
  cumulative Auto Solve statistics and the real hint evidence before every step.
  Runtimes in that file are from one run on the author's machine.
- `ext/cast.js`: casting for every case (a name keeps the same dog in every case), the three
  guide dachshunds, the sausage-theme story copy and the clue wording of the mockup.

## Layout decisions

| Need (existing feature) | Where it goes | Why there |
|---|---|---|
| Area choice | Title area chips select; Deal follows the selection | The mockup already shows the chips |
| How to play | Text link under Deal | Quiet, keeps one primary button |
| Case choice | Cases screen, one card per case | Same card grammar as the board |
| Opening dialogue | Guide card on the deck (title position) and typed lines | Mirrors the title composition |
| Details / Clues / History / Stats / Evidence | Pills under the deck pile; the inspector card becomes a ledger card | Empty felt in the mockup; the inspector stays in place |
| Mark | Pencil button beside the inspected card; badge on the card's right edge | Tied to the selected card, clear of names |
| Hint dialogue | Guide slip in the mockup's slip position; Hint becomes "Show next step"; × closes | Reuses the mockup's hint behaviour |
| Leave / Auto Solve confirmation | Dialog card on a dimmed table | Card grammar |
| Busy / error | Status after the counter; rust tag and error slip | Top bar already carries progress |
| Demo mode / tutorial | Mode tag after the title; "Skip tutorial" in the actions; bobbing coach mark | Additive only |
| 3×3 board | Mockup card scaled ×1.3 | Same card, more room |
| 5×5 board | Compact 96×120 card; clue clamps at four lines with "Read full clue" | 12px floor for every label |
| Case closed | Mockup finish card plus the guide's thanks slip | The mockup's solved state |

## Motion for the new parts

| Moment | Motion |
|---|---|
| Area chip | Gold outline moves to the chip; Deal relabels with a 300ms spring pulse |
| Help / Cases enter | Cards dealt from the lower left, 640ms `cubic-bezier(.2,.9,.25,1.05)`, 110ms stagger, overshoot 2% |
| Opening enter | Guide card slides in from the left at −18° and settles at −4° (700ms); copy fades in from 24px right, 70ms stagger; 24ms per character |
| Tab switch | Old card leaves 18px down-right, rotating to 3°, fading (170ms ease-in); new card rises 16px with a spring to 1° (300ms) |
| Ledger entries | Fade up 8px, 35ms stagger |
| Mark | Palette scales from the pencil (320ms spring), swatches stagger 35ms; the chosen dot arcs onto the card (520ms) and pops 1.6→1 |
| Dialog | Veil fades (220ms); card drops from −46px at −5° to −1° (440ms spring) |
| Hint slip | Mockup slip motion; stage 2 target wiggles ±4° (700ms) |
| Coach mark | Bobs 4px, 1.4s loop |
| Reduced motion | Everything final immediately |
