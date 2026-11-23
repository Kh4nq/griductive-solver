"""Immutable public values. No value in this file holds a private puzzle."""

from dataclasses import dataclass
from enum import StrEnum


class Verdict(StrEnum):
    CRIMINAL = "CRIMINAL"
    INNOCENT = "INNOCENT"


class BoardStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SOLVED = "SOLVED"


class Classification(StrEnum):
    CRIMINAL = "CRIMINAL"
    INNOCENT = "INNOCENT"
    UNKNOWN = "UNKNOWN"


class ClueKind(StrEnum):
    FACT = "FACT"
    SAME = "SAME"
    DIFFERENT = "DIFFERENT"
    EXACTLY = "EXACTLY"
    AT_LEAST = "AT_LEAST"
    AT_MOST = "AT_MOST"
    PARITY = "PARITY"


class RegionKind(StrEnum):
    ROW = "ROW"
    COLUMN = "COLUMN"
    NEIGHBORS = "NEIGHBORS"
    CELLS = "CELLS"
    INTERSECTION = "INTERSECTION"


class Parity(StrEnum):
    EVEN = "EVEN"
    ODD = "ODD"


@dataclass(frozen=True)
class Region:
    kind: RegionKind
    row: int | None = None
    column: str | None = None
    center: str | None = None
    cells: tuple[str, ...] = ()
    regions: tuple["Region", ...] = ()


@dataclass(frozen=True)
class Clue:
    id: str
    kind: ClueKind
    targets: tuple[str, ...] = ()
    status: Verdict | None = None
    region: Region | None = None
    k: int | None = None
    parity: Parity | None = None
    text: str = ""


@dataclass(frozen=True)
class CellMetadata:
    id: str
    name: str
    occupation: str


@dataclass(frozen=True)
class BoardMetadata:
    puzzle_id: str
    title: str
    size: int
    cells: tuple[CellMetadata, ...]

    @property
    def cell_ids(self) -> tuple[str, ...]:
        return tuple(cell.id for cell in self.cells)

    @property
    def primary_variables(self) -> tuple[tuple[str, int], ...]:
        """Ci is true for Criminal. Number cells from 1 in row-major order."""
        return tuple((cell.id, i) for i, cell in enumerate(self.cells, 1))


@dataclass(frozen=True)
class StateToken:
    session: str
    revision: int


@dataclass(frozen=True)
class KnownVerdict:
    cell_id: str
    verdict: Verdict


@dataclass(frozen=True)
class PublicState:
    board: BoardMetadata
    token: StateToken
    known: tuple[KnownVerdict, ...]
    revealed_clues: tuple[Clue, ...]
    status: BoardStatus
    accepted_steps: int


class PuzzleValidationError(ValueError):
    """The input violates the versioned structural format."""


class BackendNotReady(RuntimeError):
    """A required student implementation is not installed."""


class IntegrationError(RuntimeError):
    """A backend violated the shared contract."""
