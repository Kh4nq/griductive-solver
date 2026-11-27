"""Shared backend contracts. See docs/interfaces.md for behavioral requirements."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from griductive.domain.models import (
    BoardMetadata,
    Classification,
    Clue,
    PublicState,
    StateToken,
    Verdict,
)
from griductive.sat.models import CNF, SATResult

CancelCheck = Callable[[], bool]


class ReasoningStatus(StrEnum):
    READY = "READY"
    NO_FORCED_MOVE = "NO_FORCED_MOVE"
    INCONSISTENT = "INCONSISTENT"
    BACKEND_NOT_READY = "BACKEND_NOT_READY"
    TIMEOUT = "TIMEOUT"
    RECURSION_LIMIT = "RECURSION_LIMIT"
    CANCELLED = "CANCELLED"
    STALE = "STALE"
    SOLVED = "SOLVED"


@dataclass(frozen=True)
class EncodedKB:
    cnf: CNF
    primary_variables: tuple[tuple[str, int], ...]
    active_clue_ids: tuple[str, ...]


@dataclass(frozen=True)
class SATQuery:
    """Assumptions are temporary literals. An empty tuple is the base-KB check."""

    assumptions: tuple[int, ...]
    result: SATResult


@dataclass(frozen=True)
class CellClassification:
    cell_id: str
    classification: Classification


@dataclass(frozen=True)
class ReasoningTrace:
    """Active clues are context, not a minimal proof or an unsat core."""

    step: int
    active_clue_ids: tuple[str, ...] = ()
    queries: tuple[SATQuery, ...] = ()


@dataclass(frozen=True)
class ClassificationBatch:
    token: StateToken
    status: ReasoningStatus
    cells: tuple[CellClassification, ...] = ()
    trace: ReasoningTrace | None = None


@dataclass(frozen=True)
class Move:
    cell_id: str
    verdict: Verdict


@dataclass(frozen=True)
class NextMoveResult:
    token: StateToken
    status: ReasoningStatus
    move: Move | None = None
    trace: ReasoningTrace | None = None


class UniquenessStatus(StrEnum):
    ZERO = "ZERO"
    ONE = "ONE"
    MULTIPLE = "MULTIPLE"
    BACKEND_NOT_READY = "BACKEND_NOT_READY"
    TIMEOUT = "TIMEOUT"
    RECURSION_LIMIT = "RECURSION_LIMIT"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class UniquenessResult:
    status: UniquenessStatus
    """At most two primary assignments, ordered by board primary variable index."""
    witnesses: tuple[tuple[bool, ...], ...] = ()
    queries: tuple[SATQuery, ...] = ()


class Encoder(Protocol):
    def encode_public_state(self, state: PublicState) -> EncodedKB:
        """Encode only revealed clues and known verdict units. Keep primary IDs stable."""
        ...


class SemanticEvaluator(Protocol):
    def evaluate(
        self, clue: Clue, assignment: Mapping[str, bool], board_context: BoardMetadata
    ) -> bool:
        """Evaluate directly. Require a complete board assignment; never call Encoder."""
        ...


class SATSolver(Protocol):
    def solve(
        self,
        cnf: CNF,
        *,
        assumptions: tuple[int, ...] = (),
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> SATResult:
        """Return a complete declared assignment on SAT. Never mutate cnf or assumptions."""
        ...


class LogicAgent(Protocol):
    def classify_all(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> ClassificationBatch:
        """Check KB consistency first, then classify every unresolved cell in row-major order."""
        ...

    def choose_next(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> NextMoveResult:
        """Choose the first forced cell. Stop with NO_FORCED_MOVE rather than guess."""
        ...


class UniquenessChecker(Protocol):
    def check(
        self,
        full_clues: tuple[Clue, ...],
        board_metadata: BoardMetadata,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> UniquenessResult:
        """Offline only. Block primary assignments, not auxiliary assignments."""
        ...


class VerdictVerifier(Protocol):
    def classify_all(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> ClassificationBatch:
        """Public classification contract. A LogicAgent can implement this directly."""
        ...
