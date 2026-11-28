# Griductive redesign: spec and direction cards

## Spec (shared by every direction)

- **What**: full UX/UI redesign of the Griductive no-guess deduction game (CSC14003 Project 2).
  Theme moves from "The Last Lantern" villagers to a village of dachshunds. Working title:
  **Who Took the Sausages?** A criminal is a dog who stole sausages; an innocent one did not.
- **Platform**: the shipping game is Pygame at a fixed 1280×720 stage (scaled to the window).
  These demos are HTML mockups at the same 1280×720 stage. Motion is limited to 2D translate,
  scale, rotate and opacity, plus scale-X card flips, so the chosen direction can be ported to Pygame.
- **Must show** (brief section 4.1): the N×N grid with row/column coordinates; every dog's name and
  occupation; known verdicts; face-up clues; face-down cards; Innocent/Criminal verdict input;
  accept → mark status + flip to reveal clue; reject without revealing, distinguishing
  NOT_PROVABLE and CONTRADICTED; select a clue → highlight referenced cells; Load, Restart,
  Hint, Auto Solve.
- **Content**: real Night Market 4×4 (`puzzles/night-market-4x4.json`), initial reveals A1, D1.
  Logic in `shared/game-core.js` enumerates models of the public KB only.
- **Characters**: 16 dachshunds, 14 coat varieties × smooth/long/wire, occupation hats
  (`shared/dogs.js`). Criminals are revealed holding the stolen sausage; innocents smile.
- **Tone**: simple, refined, beautiful (user). Past preference: cluttered = rejected; keep the
  board calm and spend energy in one place plus motion.
- **References from the user**: `ref/card-1.jpg` (cream card, sage tab, centred serif title,
  icon row between rules, italic text), `ref/card-2.jpg` (stat card), `ref/card-3.jpg`
  (ornamental bestiary), `ref/char-1..3.jpg` (dachshund coat varieties).

## Six candidates

| # | Logic & source | Borrowed rules | Hero material | Skeleton | Where the nerve goes | Form comes from |
|---|---|---|---|---|---|---|
| 1 | Best designer: Jon Klassen's deadpan picture-book thinking (not his drawings) | Lots of empty field; small calm serif text; flat muted shapes; the eyes do all the acting; a beat of stillness before every reaction | Dogs' eyes | Board floats in a dusk field, one large plate on the right for the selected dog, text-only controls | Every dog on the board glances at whatever you select | The game is about who looks guilty |
| 2 | Best designer: Ikko Tanaka geometric posters (style library east #9, specimen viewed) | Square/quarter-circle grid; red, black, mustard, steel blue; heavy vertical title; info blocks under small red labels; thin black rule | Long dog as a geometric bar; colour blocks | Board is the poster's composition; vertical title and info column on the right; a row of 16 bars as progress | A long dog runs across the screen as the scene wipe | A dachshund is literally a long bar |
| 3 | Real reference: the user's `card-1.jpg` (tabletop card) | Cream card, sage tab with number + ring glyph top-left, centred serif title, small-caps stat line, icon row between rules, italic grey-teal text | Illustrated cards on a felt table | Dealt 4×4 grid on the table, deck on the left, the selected card at full size on the right | Deal and flip choreography | Deduction games are played with cards |
| 4 | Real reference: the user's `card-3.jpg` (bestiary cards) | Parchment, double-rule ornamental frame, icon column on the left, banner title | Framed dog portraits | Ornate cards, icon column = clue kinds | Ornament | Old casebook |
| 5 | Roulette, app #12 Editorial Reader (second 23) | Reading column first, highlights as the interaction | Typography | Clue text column left, small board right | Highlighter marks | Clues are sentences |
| 6 | Roulette, east #12 Japanese lifestyle magazine dense (second 23) | Thick black grid, yellow marker underline, red/blue hand annotations | Breed catalogue | Board as a catalogue page | Hand annotations | A field guide to dachshund coats |

Picked for full versions: **1 Deadpan**, **3 Tabletop**, **2 Geometric**. They differ in skeleton
(floating field / table + big card / poster grid) and temperature (quiet dusk / warm tactile /
bold flat). 4, 5 and 6 remain as thumbnails: 4 is ornate (risks clutter), 6 is dense by design,
5 is close to 1 in temperature.
