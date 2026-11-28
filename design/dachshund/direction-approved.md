# Approved direction: 2 · Tabletop (frozen)

## Decision

- Date: 2026-11-28
- User's words: «Tôi muốn bán thiết kế giống 100% với mẫu 2 Table top mà không đổi bất cứ thứ gì»
  (read as *bản thiết kế*: the final design must be 100% identical to Tabletop, nothing changed).
- Shown before the choice: `thumbs.html` (six candidates), full builds `dir-1.html` Deadpan,
  `dir-2.html` Tabletop, `dir-3.html` Geometric; backups 4 Bestiary, 5 Case notes, 6 Coat catalogue.

## Freeze rule

The approved design is exactly these files at commit `6b50afc` (dir-2) and `d1d354d` (shared):

| File | sha256 |
|---|---|
| `dir-2.html` | `8428fddb7c252a21d9ab0dbd0b5781de149c04eb968ac960b4ff4e84f67992bc` |
| `shared/dogs.js` | `0439871f756d7d48fb048c0a571631972d9d8f7e3e2eb45cea5ca649186b456d` |
| `shared/game-core.js` | `1562afbed92acd5c779fa3476f81753998faa7b9405c761222cf6ffe17d9f1b4` |
| `shared/proto.js` | `ef40fc23ac591e37fc473bf4bc5033e17742a6a68b3a69172f7cdf0913ba784a` |

- No polish rounds: the user explicitly asked for no changes, so the post-selection polish loop
  is waived.
- Do not edit these files. `dir-2.html` renders the dogs through `shared/`, so changing a shared
  file changes the approved design too. Any change needs the user's approval first.
- An implementation (for example the Pygame port) is correct when it matches the reference
  screens and the motion table below.

## Reference screens (1280×720)

`screens/dir-2/`: `title.jpg`, `board.jpg` (nothing selected), `closed.jpg` (face-down card
selected, verdict buttons), `clue.jpg` (open card selected, referenced cards raised),
`reject.jpg` (NOT_PROVABLE slip), `hint.jpg` (hint stage 1, evidence), `mid.jpg` (8 of 16),
`solved.jpg` (case closed). Regenerate with `./shot.sh dir-2.html out.png 1280 720 <state>`.

## Tokens

| Token | Value |
|---|---|
| Felt | `#1F3934`, centre `#2A4A43`, edge `#162925`, overlay noise 22% |
| Card / edge / ink | `#F7F2E6` / `#E6DDCB` / `#2B2723` |
| Sage tab / dark / ink | `#8DA29E` / `#5E7672` / `#4D6662` |
| Innocent / Criminal / Gold | `#6F9078` / `#B5553D` / `#E3C27A` |
| Type | Young Serif (titles, names), Literata italic (clue text), Figtree 500–700 (UI) |
| Board card | 122×152, radius 10, column step 134, row step 162, grid origin (192, 72) |
| Big card | 380×518 at (790, 76), resting rotation 1° |

## Motion (from the code; port these values)

| Moment | Motion |
|---|---|
| Title → board | Copy fades and moves 40px right (380ms, ease-in); deck shrinks to the pile position (520ms, `cubic-bezier(.6,0,.3,1)`) |
| Deal | Each card flies from the deck with rotation `(i%3-1)·6°` to `(i%5-2)·0.6°`, 560ms, `cubic-bezier(.2,.9,.25,1.05)`, 55ms stagger, row-major; then A1 and D1 flip |
| Hover | Lift 6px, rotate −0.6°, deeper shadow, 350ms `cubic-bezier(.2,.8,.2,1)` |
| Select (pick-up) | Big card grows from the board card (scale 122/380 → 1, rotate to 1.2° then 1°), 520ms, `cubic-bezier(.2,.9,.3,1)` |
| Flip | Scale-X 1→0 with 12px (board) or 16px (big) lift in half the time, `cubic-bezier(.5,0,.9,.4)`; swap face; 0→1 in 1.25× half, `cubic-bezier(.2,1.4,.4,1)`. Board 440ms, big 520ms |
| Accept | Top deck card slides toward the board card and fades (420ms); both cards flip; stamp lands scale 1.8→0.94→1 at −12° (360ms); card thud 3px at +250ms (180ms); pip pops scale 1.8→1 (380ms); green slip for 1.8s |
| NOT_PROVABLE | Big card tilts 3°, board card 4°, hold, return (1100ms); sage slip for 2.6s |
| CONTRADICTED | Shake 460ms, amplitude 10px (big) / 6px (board); rust slip for 2.6s |
| Clue selected | Referenced cards rise 8px with cream ring and ribbon; others fade to 68%, desaturate |
| Hint | Stage 1: evidence cards rise with gold ring and ribbon, others fade. Stage 2: target wiggles ±4° (700ms), then is selected |
| Solved | Big "Case closed" card enters from 40px below at −6° (600ms spring); cards wave 12px up, 640ms, delay (row+col)·60ms |
| Reduced motion | All motion off; final states applied instantly |
