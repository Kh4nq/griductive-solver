# Puzzle format 1.0

The machine schema is [schema-v1.json](../puzzles/schema-v1.json). The authoritative
cross-field validation is [game/puzzle.py](../src/griductive/game/puzzle.py).
JSON Schema checks shape; the Python loader also checks board bounds, completeness,
alphabetical display order, clue IDs and k against the resolved region size.
Validation is structural. It does not assert clue truth, uniqueness or reveal solvability.

## Board and cards

Required top-level fields: schema_version=`"1.0"`, id, title, size, cards and
initial_reveals. Unknown fields and duplicate JSON keys are rejected. Input must be
UTF-8 JSON, at most one megabyte. Size is an integer from 1 to 26; normal fixtures
are 3x3 and 4x4. Booleans are not integer parameters.

Cards cover each coordinate exactly once. Columns are uppercase letters from the
left, rows are positive numbers from the top. A1 is the upper-left cell. Leading
zeroes and coordinates outside the board are invalid. Card order in the JSON is
not significant; loader normalizes row-major order.

Each card has id (coordinate), name, occupation, solution (CRIMINAL/INNOCENT) and
one clue. IDs and clue IDs are unique. Names are distinct after Python `casefold()`
and must be sorted in row-major order using that value, without locale rules.
Names are display metadata, never SAT variable keys. Occupations need not be unique.
Text fields have 1..500 characters and no outer whitespace. All supplied prose is English.
Initial reveal references are distinct valid card IDs. An empty list is legal.

```json
{
  "id": "A1",
  "name": "Alice",
  "occupation": "Teacher",
  "solution": "INNOCENT",
  "clue": {
    "id": "clue-A1",
    "kind": "FACT",
    "targets": ["B1"],
    "status": "CRIMINAL",
    "text": "Ben is criminal."
  }
}
```

This is a card fragment, not a complete puzzle. See [tutorial](../puzzles/tutorial-3x3.json)
for the full document. Private files include every solution and clue; never pass
this JSON or parsed Puzzle to the playing Agent or GUI.

## Clues

Every clue has id and kind, plus optional display text. Logic uses structured
fields, not the display text. Every revealed clue is true regardless of its owner's
status. Names and occupations carry no extra logical rule.

| Kind | Required payload | Meaning |
| --- | --- | --- |
| FACT | targets: one cell; status | That cell has that status |
| SAME | targets: two distinct cells | Their statuses match |
| DIFFERENT | targets: two distinct cells | Their statuses differ |
| EXACTLY | region; k | Criminal count equals k |
| AT_LEAST | region; k | Criminal count is at least k |
| AT_MOST | region; k | Criminal count is at most k |
| PARITY | region; parity: EVEN or ODD | Criminal count has that parity |

Reject fields belonging to another kind. All targets must exist. Counting k is an
integer with 0 <= k <= resolved region size. An empty counting region permits only
k=0. EXACTLY/AT_LEAST/AT_MOST with k=0 on an empty region are all true. PARITY EVEN
on an empty region is true; PARITY ODD is false. A false clue is structurally legal
and must be detected later by semantic validation or public inconsistency checks.

## Regions and fixed extensions

```json
{"kind": "ROW", "row": 2}
{"kind": "COLUMN", "column": "B"}
{"kind": "NEIGHBORS", "center": "B2"}
{"kind": "CELLS", "cells": ["A1", "C3"]}
{"kind": "INTERSECTION", "regions": [
  {"kind": "ROW", "row": 2},
  {"kind": "COLUMN", "column": "B"}
]}
```

These are separate expression examples. ROW includes all cells of a row; COLUMN
includes all cells of a column. NEIGHBORS includes horizontal, vertical and diagonal
neighbors, excluding the center. CELLS requires distinct valid coordinates and may
be empty. Result order is always row-major, with no duplicates.

The two extension specifications are fixed: PARITY of Criminal count and INTERSECTION
of regions. An intersection has two to four structurally distinct operands. Operands
may be nested regions, including intersections. The root has depth one; maximum
depth is four. Empty intersections of cell sets are valid. A zero-operand expression,
duplicate identical operand, extra field or fifth nesting level is rejected. Different
expressions may resolve to the same set; that is legal. No clue-expression nesting,
negation, arbitrary compound clues or natural-language parsing exists in version 1.0.

Leader implements region resolution and GUI reference metadata. LOGIC implements
the clue's Boolean meaning and CNF over those resolved cells. Highlighting a
reference must never reveal that referenced card's own clue.

## Puzzle sets

The production cases are the tutorial, Watchmakers' Row and Orchard Gate (3×3),
and Night Market, Granary Crossing and Canal Watch (4×4). The tutorial has a
FACT chain. The newer cases generate display statements from structured clues
and cover the required regions and both extensions. The [benchmark suite](benchmark.md)
lists the exact inputs. Production tests verify the schema, direct clue truth,
primary-only uniqueness and the progressive solve independently.

- `puzzles/regions-4x4.json` is the original logic region fixture. It has multiple
  full-clue solutions and stalls after two moves. Night Market uses its own file.
- `puzzles/riverside-preview-5x5.json` is a read-only layout preview. It has multiple
  solutions and stalls in the offline benchmark's gameplay run.
- `tests/fixtures/ambiguous.json` leaves unresolved verdicts UNKNOWN and has multiple
  full-clue solutions.
- `tests/fixtures/inconsistent.json` starts with a clue that conflicts with the
  known verdict on B1. The public KB is inconsistent.
- `tests/fixtures/unique-stuck-3x3.json` has one full-clue solution. The initial
  public clue forces no unopened card.
- `tests/fixtures/invalid-duplicates.json` is rejected for duplicate reference cells.
