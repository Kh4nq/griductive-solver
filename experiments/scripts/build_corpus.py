"""Rebuild the seven original finalization puzzles before freezing their hashes."""

import json
from collections import deque
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[2]
NAMES = (
    "Alden Bess Cora Della Elio Fern Glen Hester Iona Jules Kira Lyle Mara "
    "Nell Otto Pia Quinn Rosa Soren Tamsin Una Vera Wynn Xara Yvette"
).split()
OCCUPATIONS = ("Mason", "Baker", "Weaver", "Cook", "Gardener", "Clerk", "Porter")


def listed(cells):
    return {"kind": "CELLS", "cells": cells}


def make_case(size, family, seed, title, path):
    rng = Random(seed)
    cells = [f"{chr(65 + col)}{row}" for row in range(1, size + 1) for col in range(size)]
    if family == "branching":
        initial = cells[-2:]
        values = {initial[0]: False, initial[1]: True, cells[0]: True, cells[1]: True}
    elif family == "counting":
        initial = cells[: size + 1]
        values = {cell: index % 2 == 0 for index, cell in enumerate(initial)}
        first_group = cells[len(initial) : min(len(cells), 10, 2 * len(initial) + 1)]
        values.update(dict.fromkeys(first_group, False))
    else:
        initial = ["A1", "C2", "D4"]
        values = {"A1": False, "C2": True, "D4": False, "B1": True, "C1": True}
    for cell in cells:
        if cell not in values:
            values[cell] = rng.choice((False, True))
    waiting = deque(initial)
    clues = {}

    def add(kind, *, targets=None, region=None, members=None):
        owner = waiting.popleft()
        clue = {"id": f"clue-{owner}", "kind": kind}
        if targets is not None:
            clue["targets"] = targets
        if region is not None:
            clue["region"] = region
            count = sum(values[cell] for cell in members)
            if kind == "PARITY":
                clue["parity"] = "ODD" if count % 2 else "EVEN"
            else:
                clue["k"] = count
        clues[owner] = clue

    known = set(initial)
    if family == "branching":
        pair = cells[:2]
        add("SAME", targets=pair)
        add("AT_LEAST", region=listed(pair), members=[pair[0]])
        # SAME permits both false and both true. At least one eliminates both false.
        known.update(pair)
        waiting.extend(pair)
    elif family == "counting":
        group = initial + first_group
        add("AT_MOST", region=listed(group), members=group)
        known.update(first_group)
        waiting.extend(first_group)
    else:
        # Ada's row count becomes decisive after the other two public statements.
        row = cells[:size]
        values["D1"] = values["E1"] = False
        add("EXACTLY", region={"kind": "ROW", "row": 1}, members=row)
        add("SAME", targets=["B1", "C1"])
        add("AT_LEAST", region=listed(["B1", "C1"]), members=["B1"])
        targets = ["B1", "C1", "D1", "E1"]
        known.update(targets)
        waiting.extend(targets)

    for index, target in enumerate(cell for cell in cells if cell not in known):
        anchors = rng.sample(sorted(known), min(4, len(known)))
        if index % 6 == 0:
            anchor = anchors[0]
            kind = "SAME" if values[anchor] == values[target] else "DIFFERENT"
            add(kind, targets=[anchor, target])
        elif index % 6 == 1:
            group = sorted([target, *anchors])
            add("PARITY", region=listed(group), members=group)
        else:
            group = sorted([target, *anchors])
            row = int(target[1])
            col = target[0]
            row_cells = [cell for cell in cells if cell[1] == str(row)]
            col_cells = [cell for cell in cells if cell[0] == col]
            neighbors = [
                cell
                for cell in cells
                if abs(ord(cell[0]) - ord(col)) <= 1 and abs(int(cell[1]) - row) <= 1
            ]
            region = listed(group)
            for candidate, members in (
                ({"kind": "ROW", "row": row}, row_cells),
                ({"kind": "COLUMN", "column": col}, col_cells),
                ({"kind": "NEIGHBORS", "center": target}, neighbors),
            ):
                if set(members) - known == {target} and len(members) >= 3:
                    group = members
                    region = candidate
                    if region["kind"] == "NEIGHBORS":
                        # The resolver excludes its center; an intersection gives the
                        # same group using the neighbor region of a different anchor.
                        center = next(
                            (
                                c
                                for c in sorted(known)
                                if all(
                                    other != c
                                    and abs(ord(c[0]) - ord(other[0])) <= 1
                                    and abs(int(c[1]) - int(other[1])) <= 1
                                    for other in members
                                )
                            ),
                            None,
                        )
                        region = listed(group)
                        if center:
                            region = {
                                "kind": "INTERSECTION",
                                "regions": [{"kind": "NEIGHBORS", "center": center}, region],
                            }
                    break
            if family == "counting" and index % 3 == 2:
                group = sorted([target, *rng.sample(sorted(known), min(6, len(known)))])
                region = listed(group)
            bound = "AT_LEAST" if values[target] else "AT_MOST"
            kind = bound if index % 2 or family == "counting" else "EXACTLY"
            add(kind, region=region, members=group)
        known.add(target)
        waiting.append(target)

    # Offline checks exclude the initial known units. Anchor both verdict groups
    # with clues owned by cards at the end of the construction.
    for value in (False, True):
        group = sorted(cell for cell in initial if values[cell] == value)
        if group:
            add("EXACTLY", region=listed(group), members=group)
    while waiting:
        owner = waiting[0]
        group = sorted([owner, *rng.sample(sorted(known - {owner}), 3)])
        add("PARITY", region=listed(group), members=group)

    if family == "riverside":
        preview = json.loads((ROOT / "puzzles/riverside-preview-5x5.json").read_text())
        cast = [(card["name"], card["occupation"]) for card in preview["cards"]]
    else:
        cast = [(name, OCCUPATIONS[index % len(OCCUPATIONS)]) for index, name in enumerate(NAMES)]
    cards = [
        {
            "id": cell,
            "name": name,
            "occupation": occupation,
            "solution": "CRIMINAL" if values[cell] else "INNOCENT",
            "clue": clues[cell],
        }
        for cell, (name, occupation) in zip(cells, cast[: len(cells)], strict=True)
    ]
    document = {
        "schema_version": "1.0",
        "id": path.stem,
        "title": title,
        "size": size,
        "cards": cards,
        "initial_reveals": initial,
    }
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def main():
    make_case(5, "riverside", 4175, "Riverside Pier", ROOT / "puzzles/riverside-pier-5x5.json")
    for size in (3, 4, 5):
        for index, family in enumerate(("counting", "branching")):
            stem = f"{family}-{size}x{size}"
            make_case(
                size,
                family,
                4800 + 10 * size + index,
                f"{family.title()} Study {size}x{size}",
                ROOT / "experiments/corpus" / f"{stem}.json",
            )


if __name__ == "__main__":
    main()
