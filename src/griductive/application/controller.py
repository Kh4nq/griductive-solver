"""Toolkit-neutral GUI entry point. Workers receive a snapshot and a cancel check."""

from dataclasses import dataclass
from pathlib import Path
from threading import Event, RLock

from griductive.domain.contracts import (
    LogicAgent,
    NextMoveResult,
    ReasoningStatus,
    ReasoningTrace,
)
from griductive.domain.models import (
    BoardStatus,
    IntegrationError,
    PublicState,
    StateToken,
    Verdict,
)
from griductive.domain.regions import referenced_cells
from griductive.game.engine import GameEngine, RevealEvent, SubmitResult, SubmitStatus
from griductive.game.puzzle import load_puzzle


@dataclass(frozen=True)
class ReasoningWork:
    state: PublicState
    cancellation: Event

    def cancelled(self) -> bool:
        return self.cancellation.is_set()


@dataclass(frozen=True)
class TraceEntry:
    """Only an accepted Engine event may supply newly revealed clue content."""

    event: RevealEvent
    reasoning: ReasoningTrace | None


@dataclass(frozen=True)
class StepResult:
    reasoning: NextMoveResult
    submission: SubmitResult | None = None


class Controller:
    def __init__(self, agent: LogicAgent | None = None):
        if agent is None:
            from griductive.agent.service import StudentLogicAgent

            agent = StudentLogicAgent()
        self._agent = agent
        self._engine: GameEngine | None = None
        self._lock = RLock()
        self._pending: ReasoningWork | None = None
        self._trace: tuple[TraceEntry, ...] = ()

    def _require_engine(self) -> GameEngine:
        if self._engine is None:
            raise ValueError("Load a puzzle first.")
        return self._engine

    def cancel_pending_work(self) -> None:
        with self._lock:
            if self._pending is not None:
                self._pending.cancellation.set()
                self._pending = None

    def load_puzzle(self, path: str | Path) -> PublicState:
        """Parse before replacement. A failed load leaves the current game unchanged."""
        puzzle = load_puzzle(path)
        with self._lock:
            self.cancel_pending_work()
            self._engine = GameEngine(puzzle, self._agent)
            self._trace = ()
            return self.get_public_state()

    def get_public_state(self) -> PublicState:
        with self._lock:
            return self._require_engine().get_public_state()

    def restart(self) -> PublicState:
        with self._lock:
            self.cancel_pending_work()
            self._trace = ()
            return self._require_engine().restart()

    def get_trace(self) -> tuple[TraceEntry, ...]:
        with self._lock:
            return self._trace

    def get_clue_cells(self, revealed_clue_id: str) -> tuple[str, ...]:
        state = self.get_public_state()
        for clue in state.revealed_clues:
            if clue.id == revealed_clue_id:
                return referenced_cells(clue, state.board)
        raise ValueError("Select a revealed clue ID.")

    def submit_verdict(
        self,
        cell_id: str,
        verdict: Verdict,
        *,
        expected: StateToken | None = None,
        timeout_seconds: float | None = None,
        work: ReasoningWork | None = None,
    ) -> SubmitResult:
        with self._lock:
            engine = self._require_engine()
            token = expected or (work.state.token if work else engine.get_public_state().token)
        result = engine.submit_verdict(
            cell_id,
            verdict,
            expected=token,
            timeout_seconds=timeout_seconds,
            cancelled=work.cancelled if work else None,
        )
        with self._lock:
            if engine is not self._engine:
                return SubmitResult(
                    SubmitStatus.STALE, self.get_public_state(), "A different puzzle was loaded."
                )
            # A restart may occur after Engine acceptance and before this lock.
            if result.event and self.get_public_state().token.session == result.event.after.session:
                entries = (*self._trace, TraceEntry(result.event, result.trace))
                self._trace = tuple(sorted(entries, key=lambda entry: entry.event.step))
            elif result.event:
                return SubmitResult(
                    SubmitStatus.STALE,
                    self.get_public_state(),
                    "The board changed after reasoning.",
                )
            return result

    def prepare_reasoning(self) -> ReasoningWork:
        """Call on the GUI thread; pass the returned work to a background hint/step call."""
        with self._lock:
            self.cancel_pending_work()
            self._pending = ReasoningWork(self.get_public_state(), Event())
            return self._pending

    def request_hint(
        self, *, work: ReasoningWork | None = None, timeout_seconds: float | None = None
    ) -> NextMoveResult:
        work = work or self.prepare_reasoning()
        if work.state.token != self.get_public_state().token:
            return NextMoveResult(work.state.token, ReasoningStatus.STALE)
        if work.cancelled():
            return NextMoveResult(work.state.token, ReasoningStatus.CANCELLED)
        if work.state.status == BoardStatus.SOLVED:
            return NextMoveResult(work.state.token, ReasoningStatus.SOLVED)
        result = self._agent.choose_next(
            work.state, timeout_seconds=timeout_seconds, cancelled=work.cancelled
        )
        if work.state.token != self.get_public_state().token:
            return NextMoveResult(work.state.token, ReasoningStatus.STALE)
        if work.cancelled():
            return NextMoveResult(work.state.token, ReasoningStatus.CANCELLED)
        if result.token != work.state.token:
            raise IntegrationError("Hint has the wrong state token.")
        if result.status == ReasoningStatus.READY:
            known = {item.cell_id for item in work.state.known}
            if (
                result.move is None
                or result.move.cell_id not in work.state.board.cell_ids
                or result.move.cell_id in known
                or not isinstance(result.move.verdict, Verdict)
            ):
                raise IntegrationError("A ready hint needs an unresolved cell and a verdict.")
        elif result.move is not None:
            raise IntegrationError("A blocked hint must not include a move.")
        if result.trace and (
            result.trace.active_clue_ids != tuple(clue.id for clue in work.state.revealed_clues)
            or result.trace.step != work.state.accepted_steps + 1
        ):
            raise IntegrationError("Hint trace context must match public state.")
        return result

    def solve_one_step(
        self, *, work: ReasoningWork | None = None, timeout_seconds: float | None = None
    ) -> StepResult:
        """Investigate and apply at most one move. Schedule the next step in the GUI."""
        work = work or self.prepare_reasoning()
        result = self.request_hint(work=work, timeout_seconds=timeout_seconds)
        if result.status != ReasoningStatus.READY:
            return StepResult(result)
        submission = self.submit_verdict(
            result.move.cell_id,
            result.move.verdict,
            expected=result.token,
            work=work,
            timeout_seconds=timeout_seconds,
        )
        # Keep investigation and re-verification queries, but attach the reveal only once.
        if submission.event and result.trace:
            combined = ReasoningTrace(
                result.trace.step,
                result.trace.active_clue_ids,
                result.trace.queries + (submission.trace.queries if submission.trace else ()),
            )
            with self._lock:
                self._trace = tuple(
                    TraceEntry(entry.event, combined) if entry.event == submission.event else entry
                    for entry in self._trace
                )
        return StepResult(result, submission)
