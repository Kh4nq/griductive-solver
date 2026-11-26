# The Last Lantern local preview

Start in the solver repository root with the project's Python 3.11 environment.

```powershell
uv run --locked --extra preview griductive play
uv run --locked --extra preview griductive play --demo
```

Add `--window 1600 900` after `play` to start with a larger window. The default
is 1280×720. The preview scales to the window while keeping the widescreen layout.

| Case | Board | What to try |
| --- | --- | --- |
| Village Square | 3×3 | In Demo mode, select Alice's clue, choose B1, submit Criminal and read Ben's new clue. Follow the clue chain or use Auto Solve to reach Case Closed. |
| Night Market | 4×4 | Explore the public state of the existing region fixture. |
| Riverside Pier | 5×5 | Select A1 to see its verdict, selection marker and reference pin together. Scroll the notebook to read the other long statements. |

Select a notebook clue to select its source card and pin the references. Click
an open card or its speech icon to focus the full clue. Use the mouse wheel or
Page Up and Page Down to scroll the notebook. The selected-card details show
the person's full name and occupation.

Click a closed card to open its verdict panel. Choose Innocent or Criminal,
or use I or C while the panel is open. Cancel or Escape dismisses the panel.
A rejected verdict leaves the card closed and shows the reason in that panel.
Use Skip tutorial or Tutorial to hide or reopen the prompts beside the clue
and card.

Hint or H brings in the guide while checking. A returned move adds a Hint
pointer without revealing the card. The current backend contract lists active
clues as context and supplies no proof-specific clue IDs. Click the speech
bubble or press Space to finish its current line.

Auto Solve asks for Start or Keep playing. During playback, Stop cancels work.
Back to Cases and Escape ask for Leave or Stay when a playable case has progress
or pending work. Escape first closes an open verdict panel or hint dialogue.

The 3×3 Demo replays the existing scripted public moves with real Controller
and Engine transitions. Normal mode uses the default Controller and displays the
reasoning backend's availability. The larger cases are read-only layout previews.
The 5×5 fixture exercises layout with 25 cards and 10 initial reveals.

## Local checks

```powershell
uv run --locked --extra preview pytest tests/handoff/test_gui.py -q
uv run --locked pytest -m "not handoff" -q
uv run --locked --extra preview pytest -m handoff -q
```

The launcher tests use the SDL dummy driver by default. Set
`$env:SDL_VIDEODRIVER = 'windows'` to use native Windows rendering.
Set `$env:LAST_LANTERN_SCREENSHOTS = '.local/last-lantern-polish'` to save screenshots
from the launcher tests in the ignored local directory.

## Artwork

The scenes and guide portraits were created with the built-in ImageGen tool.
The supplied `Lanternlit Village by the River.png` informed the palette and
title composition. The title, buttons, status icons and corner markers are
drawn by Pygame. The four painted face samples appear on Alice, Ben, Clara
and David and on the first four Riverside cards for scale review. The rest of
the cast uses stable monograms. Portraits stay the same when a card opens.
The images live in [the art folder](../src/griductive/ui/art/).

| Files | Image prompt |
| --- | --- |
| `village.jpg` | Widescreen Southeast Asian riverside village at night. Leave the left 40 percent dark for the live menu. Place villagers around a brazier on stone steps at right, with an octagonal lantern, curved tile roofs and a distant moonlit river. Use restrained indigo, slate and amber. Paint the scene without text or UI. |
| `market.jpg` | After-hours riverside market lane with burgundy and teal awnings, folded cloth, baskets and strings of honey-colored lanterns leading to blue night sky. Use a centered landscape composition and painterly realistic textures. |
| `pier.jpg` | Low view from a wooden ferry jetty with mooring ropes, a roofed ferry, an amber lantern and silver-indigo water. Frame the ferry against a misty wooded bank under the moon. |
| `cast-samples.png` | Four tightly framed, shoulders-up Southeast Asian villagers in one horizontal strip. Paint matching warm lantern light and indigo edges. Give the teacher a bone hairpin, the baker a red kerchief, the nurse a brass earring, and the artist a patterned headcloth. Keep the faces, ages, and outlines distinct at 42 pixels. |
| `guide-cutouts.png` | Three separate waist-up guides with transparent gutters. Mai holds a brass lantern and wears a russet shawl. Linh holds a ledger and wears a plum scarf. An carries rope and wears an indigo head wrap. Use warm faces, cool rim light, and clear outlines against transparency. |

The interaction reference was the [Griductive guide](https://knotwise.games/games/griductive/how-to-play).
The reference for distinguishing portraits at small sizes was
[The Case of the Golden Idol](https://store.steampowered.com/app/1677770/).
