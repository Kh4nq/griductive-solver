# Who Took the Sausages? local preview

Start in the solver repository root with the project's Python 3.11 environment.

```powershell
uv run --locked --extra preview griductive play
uv run --locked --extra preview griductive play --demo
```

Add `--window 1600 900` after `play` to start with a larger window. The default
is 1280×720. A larger window keeps the widescreen layout and is drawn at its own
resolution, sharp up to 2560×1440; beyond that, and below 1280×720, the picture is
stretched or shrunk.

| Area | Board | Cases |
| --- | --- | --- |
| Village Square | 3×3 | Village Square, Watchmakers' Row, Orchard Gate |
| Night Market | 4×4 | Night Market, Granary Crossing, Canal Watch |
| Riverside Pier | 5×5 | Riverside Pier |

The title doubles as the area picker: choose an area, then **Deal** (or press Enter).
The case list shows each case's completion status. Normal-mode completion is saved
by puzzle ID in `.local/griductive-progress.json`; set `GRIDUCTIVE_PROGRESS` to use
another file. Cases solved under the game's earlier name still count.
**How to play** explains the rules in three cards. Each case opens with its guide
(Mai the butcher, Linh the grill keeper or An the ferry cook) telling the story.

Every card shows the dog's name and job. A face-up card shows its clue, with a
tab in the verdict's colour; a long clue ends in **Read full clue**. Selecting a
card picks it up into the large card on the right, highlights the dogs its clue
names and dims the rest. **Clues** lists the face-up clues, **History** the
proved verdicts and **Stats** the solver's numbers. Scroll a list with the wheel,
or use Page Up and Page Down.

Select a face-down card and choose **Innocent** or **Criminal** below the large
card, or press I or C. A proved verdict turns the card over with its stamp and
reveals its clue. A refused verdict shakes the card and shows a slip with the
reason; selecting a card puts the slip away. Escape closes the verdict pair first.

**Hint** or H checks the current public evidence. The first stage highlights the
supporting clues and any needed open verdicts in **Evidence**. **Show next step**
makes the next provable dog wiggle and selects it; submit its verdict as usual.
The slip's × clears the hint. Space or a click on a guide's slip completes the
typed line.

Select a card and click the pencil beside it to **Mark** it. Choose one of five
colours or clear the mark. The badge stays on the card, face-down or face-up.
Marks are your notes, not verdicts. They clear on Restart or on leaving the case.

**Auto solve** asks for confirmation and opens **Stats**. The current knowledge
base shows the current revision's variables, clauses and active clues. The run
totals start at zero on the current board and include both investigation and
verdict rechecks. Switching tabs keeps the run going. **Stop** cancels pending
work and keeps the recorded totals. Completion and blocked outcomes also keep
them. Restart, Load and starting a new run clear the old totals. The reasoning
timer excludes rendering, animation and playback delays.

Normal mode uses the real Controller, Logic Agent, CNF Encoder and DPLL.
Demo scripts the Village Square tutorial and uses the real solver to verify hints.
Normal Riverside Pier opens three cards. Its Demo layout opens ten example cards
for inspection. Demo's scripted Auto solve has no measured SAT work.

Set `GRIDUCTIVE_REDUCED_MOTION=1` to turn the animations off.

## Local checks

```powershell
uv run --locked --extra preview pytest tests/handoff/test_gui.py tests/test_tabletop.py -q
uv run --locked --extra preview pytest -q
```

The launcher tests use the SDL dummy driver by default. Set
`$env:SDL_VIDEODRIVER = 'windows'` to use native Windows rendering.
Set `$env:GRIDUCTIVE_SCREENSHOTS = '.local/playtest'` to save screenshots
from the launcher tests in the ignored local directory.

## Artwork

The interface follows the approved Tabletop design in
[design/dachshund/dir-2.html](../design/dachshund/dir-2.html) and its extension screens
in [screens.html](../design/dachshund/screens.html). The dachshunds, cards, felt and
buttons are drawn there as SVG and CSS. Headless Chromium renders them into the
sprite atlases in [the art folder](../src/griductive/ui/art/tabletop/) with
`design/dachshund/tools/build_sprites.py`, so the game shows exactly what the design
shows. Clue text is not baked into sprites; the game draws it from the public state.
A second set at twice the size, in `art/tabletop/2x/`, serves larger windows. After
changing a design, build both sets:

```sh
.venv/bin/python design/dachshund/tools/build_sprites.py
uv run --no-project --with pillow --with numpy python design/dachshund/tools/build_sprites.py --sharp
```

The fonts are Young Serif, Literata and Figtree, all under the SIL Open Font
License; the files and licences are in [the fonts folder](../src/griductive/ui/fonts/).
[design/dachshund/port-log.md](../design/dachshund/port-log.md) records how each screen
was compared with the design.

The [Griductive game](https://knotwise.games/games/griductive) informed the
interaction design.
