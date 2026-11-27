# The Last Lantern local preview

Start in the solver repository root with the project's Python 3.11 environment.

```powershell
uv run --locked --extra preview griductive play
uv run --locked --extra preview griductive play --demo
```

Add `--window 1600 900` after `play` to start with a larger window. The default
is 1280×720. The preview scales to the window while keeping the widescreen layout.

| Area | Board | Cases |
| --- | --- | --- |
| Village Square | 3×3 | Village Square, Watchmakers' Row, Orchard Gate |
| Night Market | 4×4 | Night Market, Granary Crossing, Canal Watch |
| Riverside Pier | 5×5 | Riverside Pier |

Choose an area, then a case. The case menu shows each case's completion status.
Normal-mode completion is saved by puzzle ID in `.local/last-lantern-progress.json`.
Back to Cases returns to the current area's list.

The notebook has three tabs, **Clues**, **History**, and **Stats**.
Click an open card to select its full statement and scroll it into view.
Click a statement to select its owner on the board. Scroll with the mouse
wheel over the notebook, or use Page Up and Page Down. The panel below the
board keeps the selected villager's name and occupation visible.

The board highlights one role per card, in this order:

1. Ivory frames the clue owner.
2. Amber frames directly named cards and anchors such as the center of a
   neighborhood.
3. Blue frames the resolved region, including the overlap for an intersection.
4. Other cards dim and remain clickable.

Choose **Clear focus** or select a closed card to restore the board.
History, Stats, and the Hint overlay temporarily suspend the focused clue's
colors. A violet bulb and **Hint** label identify the target of a Hint.

Click a closed card to open its verdict panel. Choose Innocent or Criminal,
or use I or C while the panel is open. A rejected verdict leaves the card
closed and shows the reason. Escape dismisses the current panel first.

**Hint** or H checks the current public evidence. The first stage highlights
supporting clues and any needed open verdicts at the top of **Clues**.
**Show next step** adds the target and supported verdict. Submit it using
the card's verdict panel. **Close** clears the hint overlays. Space or a
click on the speech bubble completes the animated line.

Click **Mark** below the board or on a clue entry. M opens Mark for the
selected villager. Each card holds one annotation: Peach, Gold, Mint, Sky,
Plum, or **Reviewed**. Reviewed is available once a card is open. Choose
another option to replace it, or **Clear mark** to remove it. Marks update
in both places and stay through reveals, Hint, tab changes, and Auto Solve.
They are private notes and never change the evidence used by the solver.
Restart and loading another case clear them.

**Auto Solve** asks for confirmation and opens **Stats**. The current knowledge
base shows the current revision's variables, clauses and active clues. The
run totals start at zero on the current board and include both investigation
and verdict rechecks. Changing tabs keeps the run active. Automatic reveals
preserve the selected tab and clue. Stop
cancels pending work and preserves the recorded totals. Completion and blocked
outcomes also preserve them. Restart, Load and starting a new run clear the old
totals. The reasoning timer excludes rendering, animation and playback delays.

Normal mode uses the real Controller, Logic Agent, CNF Encoder and DPLL.
Demo scripts Village Square verdicts and uses the real solver to verify hints.
Normal Riverside Pier opens three cards. Its Demo layout opens ten example cards
for inspection. Demo's scripted Auto Solve has no measured SAT work.

## Local checks

```powershell
uv run --locked --extra preview pytest tests/handoff/test_gui.py -q
uv run --locked --extra preview pytest -q
```

The launcher tests use the SDL dummy driver by default. Set
`$env:SDL_VIDEODRIVER = 'windows'` to use native Windows rendering.
Set `$env:LAST_LANTERN_SCREENSHOTS = '.local/ui-final-polish'` to save screenshots
from the launcher tests in the ignored local directory.

## Artwork

The scenes and guide portraits were created with the built-in ImageGen tool.
The supplied `Lanternlit Village by the River.png` informed the palette and
title composition. Pygame draws the title, buttons and status icons. The
`cast-lantern.png` atlas contains the sixteen original portraits. The runtime
uses `cast-lantern-cutouts.png`, an RGBA copy in the original tile order and
framing. The backgrounds were removed offline using ISNet through rembg,
with a soft alpha edge and isolated mask fragments removed. The game uses
the cached atlas at both card sizes and needs no image-processing tools.
The 25-card board reuses some portraits.
The images live in [the art folder](../src/griductive/ui/art/).

| Files | Image prompt |
| --- | --- |
| `village.jpg` | Widescreen Southeast Asian riverside village at night. Leave the left 40 percent dark for the live menu. Place villagers around a brazier on stone steps at right, with an octagonal lantern, curved tile roofs and a distant moonlit river. Use restrained indigo, slate and amber. Paint the scene without text or UI. |
| `market.jpg` | After-hours riverside market lane with burgundy and teal awnings, folded cloth, baskets and strings of honey-colored lanterns leading to blue night sky. Use a centered landscape composition and painterly realistic textures. |
| `pier.jpg` | Low view from a wooden ferry jetty with mooring ropes, a roofed ferry, an amber lantern and silver-indigo water. Frame the ferry against a misty wooded bank under the moon. |
| `cast-samples.png` | Four tightly framed, shoulders-up Southeast Asian villagers in one horizontal strip. Paint matching warm lantern light and indigo edges. Give the teacher a bone hairpin, the baker a red kerchief, the nurse a brass earring, and the artist a patterned headcloth. Keep the faces, ages, and outlines distinct at 42 pixels. |
| `cast-lantern.png` | Create a production sprite atlas for The Last Lantern, an original moonlit Southeast Asian village deduction game. EXACT 4 by 4 grid, sixteen different square portrait tiles edge-to-edge, no margins, square output. Perfect equal alignment, each centered bust stays within its own tile, eyes consistent height, faces large from shoulders up, all muted blue-black backgrounds. Painted miniature illustration, believable anatomy, clear features at 48px, warm amber lantern key light from upper left with muted blue rim. Row 1 left to right: composed teacher with a bone hairpin, broad baker with a red neck scarf, young nurse with a brass earring, angular older artist in patterned indigo headwrap. Row 2: smiling cook in ochre, lean ferryman in blue collar, sturdy farmer in sage scarf, bright courier with a dark cap. Row 3: reserved weaver with silver hair, older mechanic with a mustache, young clerk in cool green, potter with wool wrap. Row 4: gardener with gray braid, lantern repairer with narrow features and russet collar, merchant in moss green, youthful guard with shaven sides. Distinct heads and age, restrained costume and colors, same camera scale and lighting. Only sixteen unique portraits as equal continuous squares. No text, letters, digits, icons, decorations, linework frames or UI. |
| `guide-cutouts.png` | Three separate waist-up guides with transparent gutters. Mai holds a brass lantern and wears a russet shawl. Linh holds a ledger and wears a plum scarf. An carries rope and wears an indigo head wrap. Use warm faces, cool rim light, and clear outlines against transparency. |

The [Griductive game](https://knotwise.games/games/griductive) and the supplied
screenshots informed the interaction design.
The reference for distinguishing portraits at small sizes was
[The Case of the Golden Idol](https://store.steampowered.com/app/1677770/).
