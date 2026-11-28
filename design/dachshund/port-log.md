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
