"""Explicit development doubles. These do not implement logic or read a puzzle."""

from griductive.domain.contracts import (
    CancelCheck,
    CellClassification,
    ClassificationBatch,
    Move,
    NextMoveResult,
    ReasoningStatus,
    ReasoningTrace,
)
from griductive.domain.models import Classification, PublicState, Verdict


class ScriptedPublicAgent:
    """Replay a declared classification script against public snapshots.

    This is an integration double, not a logical verifier. No SAT calls are made.
    A script maps an active clue ID to the next declared Move. Missing entries
    leave all unresolved cells UNKNOWN. Never enable this in ordinary wiring.
    """

    def __init__(
        self,
        script: tuple[tuple[str, Move], ...] = (),
        *,
        status: ReasoningStatus = ReasoningStatus.READY,
    ):
        self.script = script
        self.status = status

    def classify_all(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> ClassificationBatch:
        status = ReasoningStatus.CANCELLED if cancelled and cancelled() else self.status
        trace = ReasoningTrace(
            state.accepted_steps + 1, tuple(clue.id for clue in state.revealed_clues)
        )
        if status != ReasoningStatus.READY:
            return ClassificationBatch(state.token, status, trace=trace)
        known = {item.cell_id for item in state.known}
        active = set(trace.active_clue_ids)
        moves = {
            move.cell_id: move.verdict
            for clue_id, move in self.script
            if clue_id in active and move.cell_id not in known
        }
        cells = tuple(
            CellClassification(
                cell, Classification(moves[cell].value) if cell in moves else Classification.UNKNOWN
            )
            for cell in state.board.cell_ids
            if cell not in known
        )
        return ClassificationBatch(state.token, status, cells, trace)

    def choose_next(
        self,
        state: PublicState,
        *,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> NextMoveResult:
        batch = self.classify_all(state, timeout_seconds=timeout_seconds, cancelled=cancelled)
        if batch.status != ReasoningStatus.READY:
            return NextMoveResult(state.token, batch.status, trace=batch.trace)
        for cell in batch.cells:
            if cell.classification != Classification.UNKNOWN:
                return NextMoveResult(
                    state.token,
                    ReasoningStatus.READY,
                    Move(cell.cell_id, Verdict(cell.classification.value)),
                    batch.trace,
                )
        return NextMoveResult(state.token, ReasoningStatus.NO_FORCED_MOVE, trace=batch.trace)


def tutorial_script() -> tuple[tuple[str, Move], ...]:
    """A fixed demo sequence. This function does not derive any verdict."""
    return (
        ("clue-A1", Move("B1", Verdict.CRIMINAL)),
        ("clue-B1", Move("C1", Verdict.INNOCENT)),
        ("clue-C1", Move("A2", Verdict.CRIMINAL)),
        ("clue-A2", Move("B2", Verdict.INNOCENT)),
        ("clue-B2", Move("C2", Verdict.CRIMINAL)),
        ("clue-C2", Move("A3", Verdict.INNOCENT)),
        ("clue-A3", Move("B3", Verdict.CRIMINAL)),
        ("clue-B3", Move("C3", Verdict.INNOCENT)),
    )


class TutorialPreviewAgent(ScriptedPublicAgent):
    """Play scripted tutorial moves and independently prove any displayed hint."""

    def __init__(self):
        from griductive.agent.service import StudentLogicAgent
        from griductive.logic.encoder import StudentEncoder
        from griductive.sat.solver import StudentDPLL

        super().__init__(tutorial_script())
        self._proof_agent = StudentLogicAgent(StudentEncoder(), StudentDPLL())

    def explain_move(self, state: PublicState, move: Move, **options):
        return self._proof_agent.explain_move(state, move, **options)
