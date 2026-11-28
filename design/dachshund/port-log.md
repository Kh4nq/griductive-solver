# Pygame port log

How the Pygame renderer is made to match the frozen mockup, and what was measured.
Differences are reported by `tools/compare.py` against a Chromium screenshot of `dir-2.html`
at 1280×720: mean absolute difference (0–255, worst channel) and the share of pixels that
differ by more than 16 and 64 levels.

## Phase 2: foundation (2026-11-28)

The user approved the extension screens by moving on ("Lets go to phase 2").

### Method

- **Fonts** (`tools/build_fonts.py` → `src/griductive/ui/fonts/`): static instances of the
  OFL fonts from github.com/google/fonts. Figtree at 500/600/700; Literata italic 400 with
  the optical size pinned to each size the design uses (Chrome sets `opsz` to the font size
  in px); Young Serif. Subset to Latin and the symbols the game shows.
- **Shaping**: Pygame's FreeType reads only the legacy `kern` table and applies no
  ligatures, while Chrome shapes with HarfBuzz. Each font ships a JSON table with exact
  advances, flattened GPOS kerning and its default ligatures (mapped to private-use code
  points so FreeType can draw them). `ui/tabletop/text.py` places glyphs at quarter-pixel
  positions, as Skia does, by drawing at 4× and scaling once.
- **Baselines** follow Blink: ascent and descent are rounded separately, the line top snaps
  to the nearest pixel, the half-leading floors. Rounding the baseline any other way put
  names and clue lines 1 px off.
- **Sprites** (`tools/sprites.html`, `tools/build_sprites.py` → `src/griductive/ui/art/tabletop/`):
  Chromium draws the felt, card bases with every highlight shadow, the big card, art blob,
  ribbons, stamps, deck, coordinate tabs and every cast dog at every board size, from the
  frozen CSS and SVG, on a transparent page. Hidden clue content is never baked into an
  image: clue text and chips are drawn at runtime from the public state.
- **Cascade**: card classes resolve in stylesheet order (`cards.resolve`). A selected card
  that its own clue names is drawn as `ref`, exactly as the mockup does.

### Results

| State | Region | Mean | >16 | >64 |
|---|---|---|---|---|
| Text probe (6 fonts/sizes) | all | 1.38 | 2.26% | 0.67% |
| board (initial) | board grid | 0.93 | 1.81% | 0.33% |
| board | closed card B1 | 0.80 | 1.53% | 0.26% |
| board | open card A1 | 2.15 | 4.34% | 0.53% |
| board | deck pile | 1.02 | 1.15% | 0.20% |
| mid (6 proved, Clara selected) | board grid | 1.72 | 1.90% | 0.16% |
| mid | selected and referenced C1 | 3.00 | 5.48% | 1.26% |
| mid | dimmed A3 | 1.72 | 1.04% | 0.05% |

Text positions agree within 0.2 px for every name, profession and clue line measured; ink
density agrees within ±4%. What remains is glyph anti-aliasing (Skia versus FreeType).

### Known gaps for later phases

- No bundled font has ✓, and only Literata has Σ; Chrome draws those with a fallback font.
  The "Case closed" tab (✓) and the Stats tab (Σ) need a matching glyph in phase 3/5.
- The dim filter uses Pygame's grayscale weights (0.299/0.587/0.114) rather than CSS
  `saturate()` (0.213/0.715/0.072); measured difference on dimmed cards is 0.05% above 64.
- 3×3 cards are scaled ×1.3 in the mockup (dogs at 109.2 px); sprites are rendered at 109.

## Phase 3: title and 4×4 board in the game (2026-11-28)

`GRIDUCTIVE_VIEW=tabletop` makes `app.py` use `ui/tabletop/view.py`. The classic view stays
the default until phase 6, so the leader's GUI tests keep passing on every commit. Screens
not ported yet (help, case list, opening, 3×3/5×5, notebook tabs, mark, dialogs) fall back to
the classic drawing.

### Method

- `tools/render_states.py` plays the real game (Controller, Agent, DPLL in the worker thread)
  into each reference state, drawing every frame as the game loop does, and saves what the
  Tabletop view shows. References are Chromium screenshots of `dir-2.html#<state>`.
- New sprite groups: `ui` (brand, every top-bar button with its hover look, the verdict pair,
  slip backgrounds, the title deck and the title copy for each selected area, with the chip
  and Deal rectangles recorded for hit testing) and `chips` (every chip label in every style).
- The served web fonts cover no ≥ ≠ ≤ ✓, so Chrome draws those from a fallback font. Chips
  and the ✓/? big-card tabs are sprites, which keeps exactly the mockup's glyphs. (The
  bundled fonts were checked against the files Google serves: same version, metrics and
  advances.)
- Sprites that need measuring wait for the web fonts to load first; measuring earlier used
  fallback fonts and gave wrong crops.

### Behaviour aligned with the mockup

- A slip shows for 1.8 s after an accepted verdict and 2.6 s otherwise; selecting another
  card dismisses it. The hint stays active after its slip leaves (the Hint button reads
  "Show next step"). The guide's closing words stay until clicked.
- When the case closes, nothing stays selected or highlighted (`app.py`).
- Buttons are never greyed for a closed case; only work in progress or a missing backend
  fades one.
- Additions the mockup has no equivalent for: a × on the hint slip (the game can dismiss a
  hint), "· Checking the verdict…" in the top bar with the verdict pair faded while a verdict
  is checked, an error slip for backend failures, the guide's thanks on the case-closed screen.

### Results (whole 1280×720 frame)

| State | Mean | >16 | >64 |
|---|---|---|---|
| title | 0.10 | 0.05% | 0.04% |
| board | 0.70 | 1.28% | 0.25% |
| closed (face-down card picked up) | 1.04 | 1.94% | 0.33% |
| clue (open card, references raised) | 1.39 | 2.00% | 0.25% |
| reject (not provable slip) | 1.26 | 2.43% | 0.36% |
| hint (evidence, stage 1) | 1.00 | 1.13% | 0.18% |
| mid (six proved, Clara) | 1.50 | 2.24% | 0.28% |
| solved | 5.62 | 5.60% | 3.06% |

The solved reference differs for two reasons that are not design differences:
- `dir-2.html#solved` reaches the end without ever picking a card up, so its "Case closed"
  card rotates about its centre (the CSS default). In real play the pick-up animation has
  already set the origin to the top-left, which is what the game draws. Rotated about the
  centre for comparison, the inspector region matches: 0.15% above 64.
- The mockup's victory wave promotes every card to a compositor layer, and Chrome then
  rasterises their text slightly softer. The reference is stable over time (4 s and 8 s give
  the same image).

## Phase 4: motion (2026-11-28)

`ui/tabletop/motion.py` reproduces the browser's timing model: CSS `cubic-bezier()` easing,
Web Animations keyframes (easing over the whole iteration; a property missing from a
keyframe is skipped, not reset) and CSS transitions that restart from the current value.
The view watches the app state from frame to frame and turns each change into the mockup's
animation, with dir-2's own durations and curves.

| Moment | What plays |
|---|---|
| Load / Restart | Each card flies from the deck (560 ms, 55 ms stagger); open cards travel face-down, then turn over one after another |
| Hover, select, clue, hint | Lift, tilt, cream/gold rings, ribbons and dimming ease over 350 ms (`transform`, `opacity`, `filter`, `box-shadow` transitions) |
| Select | The big card grows out of the board card (520 ms, origin top-left) |
| Accepted | Board and big card flip (440 / 520 ms), the deck's top card slides to the board; after both flips the counts, pip pop, highlights, the slip and a renewed pick-up follow, as `verdict()` does after `await` |
| Not provable / Contradicted | Big card and board card tilt (1100 ms) or shake (460 ms); the slip springs in |
| Hint, next step | The target wiggles for 700 ms, then is selected |
| Case closed | 900 ms later the "Case closed" card swings in and every card waves (diagonal 60 ms stagger) |
| Buttons | Background eases to the hover look in 200 ms |
| Reduced motion | `GRIDUCTIVE_REDUCED_MOTION=1` shows final states at once |

Where the mockup's code and its intent part ways, the port follows what the player sees:
- After an accepted verdict `select()` rebuilds the big card, so the stamp's landing
  animation never shows; the card is picked up again with the stamp already on. The port
  does the same.
- Not copied: a flip's `fill: forwards` keeps `translateY(0)` on the card afterwards, which
  would cancel hover and selection lifts on every flipped card; the static references show
  the lifts, so the port keeps them.
- The mockup ignores card clicks during a flip; the game accepts them, so the verdict pair
  hides only while the proved card itself is turning.

### Checked against Chrome

`tools/motion_frames.py` renders the game at chosen times after an action; a copy of
`dir-2.html` with a scenario script (in the scratchpad, never the frozen file) pauses the
animations the action started and seeks them to the same times. Share of pixels more than
64 levels off, board region / big-card region:

| Scenario | Frames (ms) | Worst |
|---|---|---|
| pick-up | 0 60 120 200 300 520 | 0.74% / 0.83% |
| tilt (not provable) | 0 200 385 600 900 1100 | 0.31% / 0.77% |
| shake (contradicted) | 0 60 150 230 320 460 | 0.43% / 0.63% |
| flip, first half | 0 110 220 | 0.42% / 0.76% |
| deal | 0 200 500 800 1100 1385 | 0.72% / 0.35% |

Steps that start after an `await` (second flip half, renewed pick-up) cannot be frozen this
way and follow the source timings. The eight static states are unchanged (same numbers as
phase 3).

### Frame cost

Median 1.6–3.5 ms per frame, 95th percentile at most 7.3 ms. One frame per sequence (first
composition of a new face) takes 26–29 ms. Resting transforms are cached, dimming blends a
cached plain card with a cached dimmed one, and cards are composed while the guide speaks.

### Still to do (phase 5)

Title hover and the transitions between title, case list, opening and board belong with the
new case list and opening screens.

## Phase 5: the approved extension screens and every board size (2026-11-28)

The Tabletop view now draws every screen; nothing falls back to the classic view while
`GRIDUCTIVE_VIEW=tabletop` is set. References are the approved frames of `screens.html`
(the help, case and guide card templates now live in `ext/screens-kit.js`, shared with the
sprite page, so both draw the same HTML; the frames were unchanged by the move).

| Screen / state | Reference | Share >64 levels off |
|---|---|---|
| Title (now with hover-ready chips and Deal) | dir-2 | 0.04% (unchanged) |
| How to play | screens.html#help | 0.05% |
| Case list (Night Market solved) | #cases | 0.05% |
| Opening | #opening | 0.64% (the guide's line is still the lantern story until phase 6) |
| Notebook: Clues | #board-clues | 0.65% |
| Notebook: History | #board-history | 0.65% (query counts differ: the frame used Auto Solve's investigation plus re-check, the driver submits verdicts by hand) |
| Mark palette open | #board-mark | 0.38% |
| Leave dialog / Auto solve dialog | #dialog-leave, #dialog-auto | 0.30% / 0.16% |
| Riverside Pier 5×5 | #riverside | 0.82% |
| Village Square 3×3 tutorial | #village-tutorial | 1.71% |

Decisions while porting:
- The tutorial coach under a row-1 card sits 12 px under it. The approved frame placed it
  lower because its script scaled the 3×3 card height by 1.3 twice; the intent (just under
  the card) is kept.
- The Mark palette leaves the verdict pair in place, as the frame shows (`app.py` keeps the
  verdict action open when the view asks for it).
- On the notebook's other tabs the board shows no clue highlights, as the frames show.
- Ledger entries reserve CSS's 1px top border (transparent next to a highlight) and the
  query note's `line-height: normal` (15px): without both the list drifted a few pixels.

Motion, from the approved frames: cards dealt from the lower left on How to play and the case
list, copy fading up; the guide's card sliding in with its line typing (24 ms per character);
notebook tab swap and entry entrance; palette pop, the colour's dot flying to the card and the
badge popping; dialogs dropping onto a dimmed table; coach marks bobbing; title chips and Deal
lifting on hover, Deal pulsing when the area changes; and a 0.24 s fade from the previous
screen on every scene change.

Frame cost (median / 95th percentile): title 0.9 / 1.1 ms, How to play 2.3 / 6.1, case list
1.8 / 5.8, opening 2.6 / 4.1, deal 2.6 / 5.0, tab swap 4.4 / 8.0. Atlases are decoded while the
title is on screen, so later screens do not stall on their first frame.

`tools/record_motion.py OUT.mp4 tour` records a walk through every screen.

## Phase 6: one view, one name (2026-11-28)

The game is now Who Took the Sausages? and the Tabletop view is the only view:
`GRIDUCTIVE_VIEW` is gone, as are the classic `ui/view.py`, `ui/style.py` and the
painted lantern art (about 2 MB). The story copy in `ui/cases.py` is the approved
copy of `ext/cast.js` (Mai the butcher, Linh the grill keeper, An the ferry cook),
and the long-text 5×5 preview speaks of dogs instead of people. Progress moves to
`GRIDUCTIVE_PROGRESS` / `.local/griductive-progress.json`; the old file is still read,
so earlier solves count. Launcher screenshots use `GRIDUCTIVE_SCREENSHOTS`.

The handoff GUI tests now drive the Tabletop screens. Their routes changed where
the design differs: the title doubles as the area picker, Escape cancels a verdict,
and clicks wait for targets the motion brings on later (clues after the deal, the
hint slip after the hinted card is selected, the guide's thanks after the solved
wave). A refused verdict shows its slip in place of the verdict pair. One of those
tests found a port bug: selecting the refused card again left the slip up, while the
mockup's `select()` puts it away; fixed.

After the rename, against the approved frames (share >64 levels off): the opening
fell from 0.64% to 0.19% now that the guide speaks the sausage story; every other
screen is unchanged from phase 5 (title 0.04%, help 0.05%, cases 0.05%, notebook
0.65%, Mark 0.38%, dialogs 0.30% / 0.16%, Riverside 0.82%, tutorial 1.71%).

## Phase 8: the window's own resolution (2026-11-28)

The view drew 1280×720 and stretched the result, so a maximised window (about 1905×1071 on
the author's 1920-wide screen) looked blurred. Every earlier comparison was made at 1280×720
and could not show it.

- All layout stays in the mockup's CSS pixels; `ui/tabletop/pixels.py` converts to the
  window's pixels at the moment of drawing. Scale = window width / 1280, from 1 to 2.
- At scale 1 every argument goes to Pygame untouched: 42 renders before and after the change
  are identical pixel for pixel, so the tables above still hold.
- Above 1, sprites come from `art/tabletop/2x/` (about 21 MB in the repository).
- Found on the way: `smoothscale` darkens colours by two levels when it shrinks by an odd
  ratio (enlarge to twice the target, then halve); text must snap in device pixels, as
  Chrome lays out at the device scale; the 2x sheet's layout differs from the 1x one by a
  few pixels of text.

Against Chromium screenshots of the same pages at 1.5× (share of pixels more than 64 levels
off, after a 0.8px blur to take out the felt's grain; Chrome's 1.5× screenshot sits one
device pixel below the CSS positions, which is compensated):

| Frame | Drawn at 1.5× | Stretched 1280×720 |
|---|---|---|
| title / opening / help / cases | 0.10–0.38% | 0.28–0.72% |
| dialogs | 0.26% / 0.41% | 0.23% / 0.38% |
| board states (dir-2) | 0.99–1.12% | 0.91–1.49% |
| notebook and Mark | 0.57–0.80% | 0.86–1.01% |
| rejected verdict | 4.60% | 4.84% |
| 5×5 / tutorial | 0.73% / 1.61% | 0.62% / 1.66% |

The numbers understate the difference: a stretched picture is wrong by a little at every
edge. Pixels more than 16 levels off fall from 2–11% to 1–9%.

| Scale (window) | Frame median | Frame p95 | Peak memory |
|---|---|---|---|
| 1 (1280×720) | 1–5 ms | 10 ms | 279 MB |
| 1.5 (1920×1080) | 3–10 ms | 21 ms | 346 MB |
| 2 (2560×1440) | 4–16 ms | 38 ms | 577 MB |

Not handled: Windows display scaling. SDL is not DPI aware by default, so Windows itself
stretches the window at 125% or 150%.

