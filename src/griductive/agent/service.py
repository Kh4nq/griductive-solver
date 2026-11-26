"""AGENT entry points. Constructors accept public reasoning interfaces only."""

from griductive.agent._queries import _QueryRunner, _Stop
from griductive.agent.explain import HintExplanation, _supporting_clues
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
    BoardStatus,
    Classification,
    Clue,
    IntegrationError,
    PublicState,
    StateToken,
    Verdict,
)
from griductive.sat.models import CNF, SATOutcome, SATResult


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


def _primary_values(result: SATResult, variables: tuple[int, ...]) -> tuple[bool, ...]:
    """Project a complete SAT model onto the primary variables."""
    return tuple(result.assignment[variable - 1] for variable in variables)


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

    def explain_move(
        self,
        state: PublicState,
        move: Move,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> HintExplanation:
        """Prove a move from public knowledge and name revealed clues that are enough.

        One query checks the knowledge base and one the opposite of the move. The rest
        solve smaller clue sets, at most 2n queries for n revealed clues. Their formulas
        differ, so each SATQuery records only the assumption. Ties follow the snapshot's
        row-major clue order. One deadline covers all queries. This reads public state
        only and never applies the move.
        """
        if self.encoder is None or self.solver is None:
            return HintExplanation(state.token, ReasoningStatus.BACKEND_NOT_READY)
        variable = dict(state.board.primary_variables).get(move.cell_id)
        if (
            variable is None
            or move.cell_id in {item.cell_id for item in state.known}
            or not isinstance(move.verdict, Verdict)
        ):
            raise ValueError("Explain a verdict for an unresolved board cell.")
        negated = -variable if move.verdict == Verdict.CRIMINAL else variable

        def encode(snapshot: PublicState) -> EncodedKB:
            encoded = self.encoder.encode_public_state(snapshot)
            _check_encoding(encoded, snapshot)
            return encoded

        try:
            encoded = encode(state)
        except BackendNotReady:
            return HintExplanation(state.token, ReasoningStatus.BACKEND_NOT_READY)
        runner = _QueryRunner(self.solver, encoded.cnf, timeout_seconds, cancelled)
        try:
            if runner.ask(()).outcome == SATOutcome.UNSAT:
                status = ReasoningStatus.INCONSISTENT
            elif runner.ask((negated,)).outcome == SATOutcome.SAT:
                status = ReasoningStatus.NO_FORCED_MOVE
            else:
                clue_ids = _supporting_clues(state, negated, encode, runner)
                return HintExplanation(
                    state.token, ReasoningStatus.READY, move, clue_ids, tuple(runner.queries)
                )
        except _Stop as stop:
            status = stop.status
        return HintExplanation(state.token, status, queries=tuple(runner.queries))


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
        """Offline: report zero, one or multiple primary assignments for the full clue set.

        Solve the formula, block the first primary assignment, then solve again. Auxiliary
        values are never blocked, so they cannot count as a second board solution. The
        second SATQuery has empty assumptions although its formula holds the blocking
        clause. The input carries no known verdicts or solution labels. This service sees
        unrevealed clues: never use it for playing hints.
        """
        if self.encoder is None or self.solver is None:
            return UniquenessResult(UniquenessStatus.BACKEND_NOT_READY)
        state = PublicState(
            board_metadata,
            StateToken("offline-uniqueness", 0),
            known=(),
            revealed_clues=tuple(full_clues),
            status=BoardStatus.ACTIVE,
            accepted_steps=0,
        )
        try:
            encoded = self.encoder.encode_public_state(state)
        except BackendNotReady:
            return UniquenessResult(UniquenessStatus.BACKEND_NOT_READY)
        _check_encoding(encoded, state)
        runner = _QueryRunner(self.solver, encoded.cnf, timeout_seconds, cancelled)
        variables = tuple(variable for _, variable in encoded.primary_variables)
        try:
            first = runner.ask(())
            if first.outcome == SATOutcome.UNSAT:
                return UniquenessResult(UniquenessStatus.ZERO, queries=tuple(runner.queries))
            witness = _primary_values(first, variables)
            # At least one primary variable must differ from the first assignment.
            blocking = tuple(
                -variable if value else variable
                for variable, value in zip(variables, witness, strict=True)
            )
            blocked = CNF(encoded.cnf.variable_count, (*encoded.cnf.clauses, blocking))
            second = runner.ask_cnf(blocked, ())
        except _Stop as stop:
            status = UniquenessStatus(stop.status.value)
            return UniquenessResult(status, queries=tuple(runner.queries))
        if second.outcome == SATOutcome.UNSAT:
            return UniquenessResult(UniquenessStatus.ONE, (witness,), tuple(runner.queries))
        other = _primary_values(second, variables)
        if other == witness:
            raise IntegrationError("Solver repeated the blocked primary assignment.")
        return UniquenessResult(UniquenessStatus.MULTIPLE, (witness, other), tuple(runner.queries))
