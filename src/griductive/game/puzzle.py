"""Private puzzle IO. Only the Engine and offline tools should import Puzzle."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from griductive.domain.models import (
    BoardMetadata,
    CellMetadata,
    Clue,
    ClueKind,
    Parity,
    PuzzleValidationError,
    Region,
    RegionKind,
    Verdict,
)
from griductive.domain.regions import coordinates, resolve_region

SCHEMA_VERSION = "1.0"
MAX_PUZZLE_BYTES = 1_000_000


@dataclass(frozen=True)
class PrivateCard:
    cell: CellMetadata
    solution: Verdict
    clue: Clue


@dataclass(frozen=True)
class Puzzle:
    schema_version: str
    board: BoardMetadata
    cards: tuple[PrivateCard, ...]
    initial_reveals: tuple[str, ...]


def _object(value: Any, required: set[str], optional: set[str] | None = None) -> dict:
    if not isinstance(value, dict):
        raise PuzzleValidationError("Expected a JSON object.")
    if set(value) - required - (optional or set()) or required - set(value):
        raise PuzzleValidationError(f"Expected fields: {', '.join(sorted(required))}.")
    return value


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise PuzzleValidationError(f"{label} must be nonempty text without outer spaces.")
    if len(value) > 500:
        raise PuzzleValidationError(f"{label} is too long.")
    return value


def _list(value: Any, label: str) -> list:
    if not isinstance(value, list):
        raise PuzzleValidationError(f"{label} must be a list.")
    return value


def _enum(enum_type, value):
    try:
        return enum_type(value)
    except (ValueError, TypeError) as error:
        raise PuzzleValidationError(f"Unsupported {enum_type.__name__} value.") from error


def _distinct(values: list | tuple, label: str) -> None:
    if len(set(values)) != len(values):
        raise PuzzleValidationError(f"{label} must be distinct.")


def parse_region(data: Any, board: BoardMetadata, depth: int = 1) -> Region:
    if depth > 4:
        raise PuzzleValidationError("Region nesting exceeds four levels.")
    if not isinstance(data, dict):
        raise PuzzleValidationError("Region must be an object.")
    kind = _enum(RegionKind, data.get("kind"))
    key = {
        RegionKind.ROW: "row",
        RegionKind.COLUMN: "column",
        RegionKind.NEIGHBORS: "center",
        RegionKind.CELLS: "cells",
        RegionKind.INTERSECTION: "regions",
    }[kind]
    _object(data, {"kind", key})
    value = data[key]
    if key == "cells":
        value = tuple(_text(cell, "Cell") for cell in _list(value, "Cells"))
    elif key == "regions":
        value = tuple(parse_region(child, board, depth + 1) for child in _list(value, "Regions"))
    region = Region(kind, **{key: value})
    resolve_region(region, board)
    return region


def parse_clue(data: Any, board: BoardMetadata) -> Clue:
    if not isinstance(data, dict):
        raise PuzzleValidationError("Clue must be an object.")
    kind = _enum(ClueKind, data.get("kind"))
    fields = {"id", "kind"}
    if kind == ClueKind.FACT:
        fields |= {"targets", "status"}
    elif kind in (ClueKind.SAME, ClueKind.DIFFERENT):
        fields |= {"targets"}
    elif kind == ClueKind.PARITY:
        fields |= {"region", "parity"}
    else:
        fields |= {"region", "k"}
    _object(data, fields, {"text"})
    clue_id = _text(data["id"], "Clue ID")
    text = _text(data["text"], "Clue text") if "text" in data else ""
    targets = tuple(_text(cell, "Target") for cell in _list(data.get("targets", []), "Targets"))
    _distinct(targets, "Clue targets")
    for cell in targets:
        coordinates(cell, board.size)
    if "targets" in fields and len(targets) != (1 if kind == ClueKind.FACT else 2):
        raise PuzzleValidationError("FACT needs one target; SAME and DIFFERENT need two.")
    region = parse_region(data["region"], board) if "region" in fields else None
    k = data.get("k")
    if "k" in fields and (type(k) is not int or not 0 <= k <= len(resolve_region(region, board))):
        raise PuzzleValidationError("Counting k must be an integer from zero to the region size.")
    return Clue(
        clue_id,
        kind,
        targets,
        _enum(Verdict, data["status"]) if "status" in fields else None,
        region,
        k,
        _enum(Parity, data["parity"]) if "parity" in fields else None,
        text,
    )


def parse_puzzle(data: Any) -> Puzzle:
    """Validate structure only. Truth, uniqueness and reveal solvability are separate."""
    _object(data, {"schema_version", "id", "title", "size", "cards", "initial_reveals"})
    if data["schema_version"] != SCHEMA_VERSION:
        raise PuzzleValidationError("Supported schema_version is 1.0.")
    size = data["size"]
    if type(size) is not int or not 1 <= size <= 26:
        raise PuzzleValidationError("Board size must be an integer from 1 to 26.")
    expected = tuple(
        f"{chr(65 + column)}{row + 1}" for row in range(size) for column in range(size)
    )
    raw_cards = _list(data["cards"], "Cards")
    metadata = []
    for card in raw_cards:
        _object(card, {"id", "name", "occupation", "solution", "clue"})
        metadata.append(
            CellMetadata(
                _text(card["id"], "Cell ID"),
                _text(card["name"], "Name"),
                _text(card["occupation"], "Occupation"),
            )
        )
    ids = tuple(cell.id for cell in metadata)
    if len(ids) != len(expected) or set(ids) != set(expected):
        raise PuzzleValidationError("Cards must cover every board coordinate exactly once.")
    pairs = sorted(
        zip(metadata, raw_cards, strict=True), key=lambda pair: expected.index(pair[0].id)
    )
    metadata = tuple(pair[0] for pair in pairs)
    names = tuple(cell.name.casefold() for cell in metadata)
    _distinct(names, "Display names")
    if names != tuple(sorted(names)):
        raise PuzzleValidationError("Display names must be alphabetical in row-major order.")
    board = BoardMetadata(
        _text(data["id"], "Puzzle ID"), _text(data["title"], "Title"), size, metadata
    )
    cards = tuple(
        PrivateCard(cell, _enum(Verdict, raw["solution"]), parse_clue(raw["clue"], board))
        for cell, raw in pairs
    )
    _distinct(tuple(card.clue.id for card in cards), "Clue IDs")
    reveals = tuple(
        _text(cell, "Initial reveal") for cell in _list(data["initial_reveals"], "Initial reveals")
    )
    _distinct(reveals, "Initial reveals")
    for cell in reveals:
        coordinates(cell, size)
    return Puzzle(SCHEMA_VERSION, board, cards, tuple(cell for cell in expected if cell in reveals))


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise PuzzleValidationError(f"Duplicate JSON key: {key}.")
        result[key] = value
    return result


def load_puzzle(path: str | Path) -> Puzzle:
    path = Path(path)
    if path.stat().st_size > MAX_PUZZLE_BYTES:
        raise PuzzleValidationError("Puzzle file exceeds one megabyte.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    except (json.JSONDecodeError, UnicodeError, RecursionError) as error:
        raise PuzzleValidationError("Puzzle must contain valid UTF-8 JSON.") from error
    return parse_puzzle(data)
