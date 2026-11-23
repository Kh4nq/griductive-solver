"""AGENT entry points. Constructors accept public reasoning interfaces only."""

from griductive.domain.contracts import (
    CancelCheck,
    ClassificationBatch,
    Encoder,
    NextMoveResult,
    ReasoningStatus,
    SATSolver,
    UniquenessResult,
    UniquenessStatus,
)
from griductive.domain.models import BoardMetadata, Clue, PublicState


class StudentLogicAgent:
    def __init__(self, encoder: Encoder | None = None, solver: SATSolver | None = None):
        self.encoder = encoder
        self.solver = solver

    def classify_all(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> ClassificationBatch:
        """TODO(AGENT): check base consistency, then test both literals of every unknown cell.

        Return READY only with a complete row-major classification and public query trace.
        INCONSISTENT takes priority over all verdicts. Never inspect a private puzzle.
        """
        return ClassificationBatch(state.token, ReasoningStatus.BACKEND_NOT_READY)

    def choose_next(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> NextMoveResult:
        """TODO(AGENT): classify all, choose the first forced cell, or stop without guessing.

        A hint returns a Move and public evidence. It never reveals a card itself.
        """
        return NextMoveResult(state.token, ReasoningStatus.BACKEND_NOT_READY)


class StudentUniquenessChecker:
    def __init__(self, encoder: Encoder | None = None, solver: SATSolver | None = None):
        self.encoder = encoder
        self.solver = solver

    def check(
        self,
        full_clues: tuple[Clue, ...],
        board_metadata: BoardMetadata,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> UniquenessResult:
        """TODO(AGENT): offline check for zero, one or multiple primary assignments.

        Build an all-clues PublicState locally with no known solution labels, or coordinate
        an encoding helper with LOGIC. Block only primary values after the first model.
        This service must never be injected into the playing Controller.
        """
        return UniquenessResult(UniquenessStatus.BACKEND_NOT_READY)
