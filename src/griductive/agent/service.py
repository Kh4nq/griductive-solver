"""AGENT entry points. Constructors accept public reasoning interfaces only."""

from griductive.agent._queries import _QueryRunner, _Stop
from griductive.domain.contracts import (
    CancelCheck,
    CellClassification,
    ClassificationBatch,
    EncodedKB,
    Encoder,
    Move,
    NextMoveResult,
    ReasoningStatus,
    ReasoningTrace,
    SATQuery,
    SATSolver,
    UniquenessResult,
    UniquenessStatus,
)
from griductive.domain.models import (
    BackendNotReady,
    BoardMetadata,
    Classification,
    Clue,
    IntegrationError,
    PublicState,
    Verdict,
)
from griductive.sat.models import SATOutcome


def _trace(state: PublicState, queries: list[SATQuery] | None = None) -> ReasoningTrace:
    active = tuple(clue.id for clue in state.revealed_clues)
    return ReasoningTrace(state.accepted_steps + 1, active, tuple(queries or ()))


def _check_encoding(encoded: EncodedKB, state: PublicState) -> None:
    if encoded.primary_variables != state.board.primary_variables:
        raise IntegrationError("Encoder must keep the board's primary variable map.")
    if encoded.active_clue_ids != tuple(clue.id for clue in state.revealed_clues):
        raise IntegrationError("Encoder active clue IDs must match the public state.")


def _classify_cell(runner: _QueryRunner, cell_id: str, variable: int) -> CellClassification:
    """Test both polarities. A polarity that is UNSAT proves the opposite verdict."""
    can_be_criminal = runner.ask((variable,)).outcome == SATOutcome.SAT
    can_be_innocent = runner.ask((-variable,)).outcome == SATOutcome.SAT
    if can_be_criminal and can_be_innocent:
        return CellClassification(cell_id, Classification.UNKNOWN)
    if can_be_criminal:
        return CellClassification(cell_id, Classification.CRIMINAL)
    if can_be_innocent:
        return CellClassification(cell_id, Classification.INNOCENT)
    raise IntegrationError(f"Both polarities of {cell_id} are UNSAT although the KB is SAT.")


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
        """Check base consistency, then test both literals of every unresolved cell.

        READY lists every unresolved cell in row-major order, using 1 + 2U SAT queries
        for U unresolved cells. INCONSISTENT takes priority over all verdicts. An
        interrupted call returns no cells. One deadline covers all SAT queries.
        """
        if self.encoder is None or self.solver is None:
            return ClassificationBatch(state.token, ReasoningStatus.BACKEND_NOT_READY)
        try:
            encoded = self.encoder.encode_public_state(state)
        except BackendNotReady:
            return ClassificationBatch(
                state.token, ReasoningStatus.BACKEND_NOT_READY, trace=_trace(state)
            )
        _check_encoding(encoded, state)
        runner = _QueryRunner(self.solver, encoded.cnf, timeout_seconds, cancelled)
        try:
            if runner.ask(()).outcome == SATOutcome.UNSAT:
                return ClassificationBatch(
                    state.token,
                    ReasoningStatus.INCONSISTENT,
                    trace=_trace(state, runner.queries),
                )
            known = {item.cell_id for item in state.known}
            cells = tuple(
                _classify_cell(runner, cell_id, variable)
                for cell_id, variable in encoded.primary_variables
                if cell_id not in known
            )
        except _Stop as stop:
            return ClassificationBatch(
                state.token, stop.status, trace=_trace(state, runner.queries)
            )
        return ClassificationBatch(
            state.token, ReasoningStatus.READY, cells, _trace(state, runner.queries)
        )

    def choose_next(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> NextMoveResult:
        """Return the first forced cell in row-major order, or stop without guessing.

        Every unresolved cell is classified before choosing. A hint is a Move plus public
        evidence; it never reveals a card.
        """
        if self.encoder is None or self.solver is None:
            return NextMoveResult(state.token, ReasoningStatus.BACKEND_NOT_READY)
        known = {item.cell_id for item in state.known}
        if all(cell_id in known for cell_id in state.board.cell_ids):
            return NextMoveResult(state.token, ReasoningStatus.SOLVED)
        batch = self.classify_all(state, timeout_seconds=timeout_seconds, cancelled=cancelled)
        if batch.status != ReasoningStatus.READY:
            return NextMoveResult(state.token, batch.status, trace=batch.trace)
        for cell in batch.cells:
            if cell.classification != Classification.UNKNOWN:
                move = Move(cell.cell_id, Verdict(cell.classification.value))
                return NextMoveResult(state.token, ReasoningStatus.READY, move, batch.trace)
        return NextMoveResult(state.token, ReasoningStatus.NO_FORCED_MOVE, trace=batch.trace)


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
