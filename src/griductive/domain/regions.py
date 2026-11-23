"""Resolve validated regions and clue references without reading card contents."""

import re

from griductive.domain.models import (
    BoardMetadata,
    Clue,
    PuzzleValidationError,
    Region,
    RegionKind,
)

MAX_REGION_DEPTH = 4


def coordinates(cell_id: str, size: int) -> tuple[int, int]:
    if not isinstance(cell_id, str) or not re.fullmatch(r"[A-Z][1-9][0-9]*", cell_id):
        raise PuzzleValidationError("Use a coordinate such as A1 or C2.")
    column, row = ord(cell_id[0]) - ord("A"), int(cell_id[1:]) - 1
    if not (0 <= row < size and 0 <= column < size):
        raise PuzzleValidationError(f"Cell {cell_id} is outside the board.")
    return row, column


def resolve_region(region: Region, board: BoardMetadata, *, _depth: int = 1) -> tuple[str, ...]:
    """Return distinct cells in row-major order. Intersection depth is at most four."""
    if _depth > MAX_REGION_DEPTH:
        raise PuzzleValidationError("Region nesting exceeds four levels.")
    kind = region.kind
    used = {
        "row": region.row is not None,
        "column": region.column is not None,
        "center": region.center is not None,
        "cells": bool(region.cells),
        "regions": bool(region.regions),
    }
    allowed = {
        RegionKind.ROW: {"row"},
        RegionKind.COLUMN: {"column"},
        RegionKind.NEIGHBORS: {"center"},
        RegionKind.CELLS: {"cells"},
        RegionKind.INTERSECTION: {"regions"},
    }
    if kind not in allowed or any(
        value and key not in allowed[kind] for key, value in used.items()
    ):
        raise PuzzleValidationError("Region fields do not match its kind.")
    ids = board.cell_ids
    if kind == RegionKind.ROW:
        if type(region.row) is not int or not 1 <= region.row <= board.size:
            raise PuzzleValidationError("Row must be an integer within the board.")
        result = {cell for cell in ids if coordinates(cell, board.size)[0] == region.row - 1}
    elif kind == RegionKind.COLUMN:
        if not isinstance(region.column, str) or len(region.column) != 1:
            raise PuzzleValidationError("Column must be one uppercase letter.")
        coordinates(f"{region.column}1", board.size)
        result = {cell for cell in ids if cell[0] == region.column}
    elif kind == RegionKind.NEIGHBORS:
        row, column = coordinates(region.center, board.size)
        result = {
            cell
            for cell in ids
            if cell != region.center
            and max(
                abs(coordinates(cell, board.size)[0] - row),
                abs(coordinates(cell, board.size)[1] - column),
            )
            <= 1
        }
    elif kind == RegionKind.CELLS:
        if len(set(region.cells)) != len(region.cells):
            raise PuzzleValidationError("Explicit region cells must be distinct.")
        for cell in region.cells:
            coordinates(cell, board.size)
        result = set(region.cells)
    else:
        if not 2 <= len(region.regions) <= 4:
            raise PuzzleValidationError("Intersection needs two to four regions.")
        parts = [resolve_region(child, board, _depth=_depth + 1) for child in region.regions]
        if len(set(region.regions)) != len(region.regions):
            raise PuzzleValidationError("Intersection operands must be distinct.")
        result = set(parts[0]).intersection(*parts[1:])
    return tuple(cell for cell in ids if cell in result)


def referenced_cells(clue: Clue, board: BoardMetadata) -> tuple[str, ...]:
    """References identify cards, never their hidden clues."""
    cells = set(clue.targets)
    for cell in cells:
        coordinates(cell, board.size)
    if clue.region is not None:
        cells.update(resolve_region(clue.region, board))
    return tuple(cell for cell in board.cell_ids if cell in cells)
