"""Own private cards and all game mutations. Reasoning receives snapshots only."""

from dataclasses import dataclass
from enum import StrEnum
from threading import RLock
from uuid import uuid4

from griductive.domain.contracts import (
    CancelCheck,
    ClassificationBatch,
    ReasoningStatus,
    ReasoningTrace,
    VerdictVerifier,
)
from griductive.domain.models import (
    BoardStatus,
    Classification,
    Clue,
    IntegrationError,
    KnownVerdict,
    PublicState,
    StateToken,
    Verdict,
)
from griductive.game.puzzle import Puzzle


class SubmitStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    NOT_PROVABLE = "NOT_PROVABLE"
    CONTRADICTED = "CONTRADICTED"
    INCONSISTENT = "INCONSISTENT"
    BACKEND_NOT_READY = "BACKEND_NOT_READY"
    INVALID_INPUT = "INVALID_INPUT"
    ALREADY_REVEALED = "ALREADY_REVEALED"
    STALE = "STALE"
    CANCELLED = "CANCELLED"
    TIMEOUT = "TIMEOUT"
    RECURSION_LIMIT = "RECURSION_LIMIT"
    INVALID_PUZZLE = "INVALID_PUZZLE"


@dataclass(frozen=True)
class RevealEvent:
    before: StateToken
    after: StateToken
    known: KnownVerdict
    clue: Clue
    step: int


@dataclass(frozen=True)
class SubmitResult:
    status: SubmitStatus
    state: PublicState
    message: str
    event: RevealEvent | None = None
    trace: ReasoningTrace | None = None


def validate_batch(batch: ClassificationBatch, state: PublicState) -> None:
    if batch.token != state.token:
        raise IntegrationError("Classification has the wrong state token.")
    unresolved = tuple(
        cell for cell in state.board.cell_ids if cell not in {item.cell_id for item in state.known}
    )
    if batch.status == ReasoningStatus.READY:
        if tuple(item.cell_id for item in batch.cells) != unresolved:
            raise IntegrationError("Classification must cover unresolved cells in row-major order.")
        if any(not isinstance(item.classification, Classification) for item in batch.cells):
            raise IntegrationError("Classification contains an invalid value.")
    elif batch.cells:
        raise IntegrationError("An incomplete classification must not include partial verdicts.")
    if batch.trace:
        active = tuple(clue.id for clue in state.revealed_clues)
        if batch.trace.active_clue_ids != active or batch.trace.step != state.accepted_steps + 1:
            raise IntegrationError("Trace context must match public state.")


class GameEngine:
    def __init__(self, puzzle: Puzzle, verifier: VerdictVerifier):
        """Take a structurally validated puzzle. The verifier has no private-data callbacks."""
        self._puzzle = puzzle
        self._verifier = verifier
        self._lock = RLock()
        self.restart()

    def restart(self) -> PublicState:
        with self._lock:
            self._session = uuid4().hex
            self._revision = 0
            self._accepted_steps = 0
            self._revealed = set(self._puzzle.initial_reveals)
            return self.get_public_state()

    def get_public_state(self) -> PublicState:
        with self._lock:
            visible = tuple(card for card in self._puzzle.cards if card.cell.id in self._revealed)
            return PublicState(
                self._puzzle.board,
                StateToken(self._session, self._revision),
                tuple(KnownVerdict(card.cell.id, card.solution) for card in visible),
                tuple(card.clue for card in visible),
                BoardStatus.SOLVED
                if len(visible) == len(self._puzzle.cards)
                else BoardStatus.ACTIVE,
                self._accepted_steps,
            )

    def _result(
        self, status: SubmitStatus, message: str, *, event=None, trace=None
    ) -> SubmitResult:
        return SubmitResult(status, self.get_public_state(), message, event, trace)

    def submit_verdict(
        self,
        cell_id: str,
        verdict: Verdict,
        *,
        expected: StateToken,
        timeout_seconds: float | None = None,
        cancelled: CancelCheck | None = None,
    ) -> SubmitResult:
        with self._lock:
            state = self.get_public_state()
            if expected != state.token:
                return self._result(SubmitStatus.STALE, "The board changed. Try again.")
            if cancelled and cancelled():
                return self._result(SubmitStatus.CANCELLED, "The request was cancelled.")
            if cell_id not in state.board.cell_ids or not isinstance(verdict, Verdict):
                return self._result(
                    SubmitStatus.INVALID_INPUT, "Choose a board cell and a verdict."
                )
            if cell_id in self._revealed:
                return self._result(SubmitStatus.ALREADY_REVEALED, "This card is already revealed.")
        # Do not hold the state lock while a backend runs.
        batch = self._verifier.classify_all(
            state, timeout_seconds=timeout_seconds, cancelled=cancelled
        )
        with self._lock:
            if expected != self.get_public_state().token:
                return self._result(SubmitStatus.STALE, "The board changed during reasoning.")
            validate_batch(batch, state)
            if cancelled and cancelled():
                return self._result(
                    SubmitStatus.CANCELLED, "The request was cancelled.", trace=batch.trace
                )
            if batch.status != ReasoningStatus.READY:
                statuses = {
                    ReasoningStatus.INCONSISTENT: SubmitStatus.INCONSISTENT,
                    ReasoningStatus.BACKEND_NOT_READY: SubmitStatus.BACKEND_NOT_READY,
                    ReasoningStatus.TIMEOUT: SubmitStatus.TIMEOUT,
                    ReasoningStatus.RECURSION_LIMIT: SubmitStatus.RECURSION_LIMIT,
                    ReasoningStatus.CANCELLED: SubmitStatus.CANCELLED,
                    ReasoningStatus.STALE: SubmitStatus.STALE,
                }
                if batch.status not in statuses:
                    raise IntegrationError("Verifier returned an invalid classification status.")
                return self._result(
                    statuses[batch.status],
                    f"Verdict blocked: {batch.status.value}.",
                    trace=batch.trace,
                )
            classification = next(
                item.classification for item in batch.cells if item.cell_id == cell_id
            )
            if classification == Classification.UNKNOWN:
                return self._result(
                    SubmitStatus.NOT_PROVABLE, "Neither verdict is forced.", trace=batch.trace
                )
            if classification.value != verdict.value:
                return self._result(
                    SubmitStatus.CONTRADICTED, "The opposite verdict is forced.", trace=batch.trace
                )
            card = next(card for card in self._puzzle.cards if card.cell.id == cell_id)
            if card.solution != verdict:
                return self._result(
                    SubmitStatus.INVALID_PUZZLE,
                    "The puzzle or backend is invalid. No card was revealed.",
                    trace=batch.trace,
                )
            self._revealed.add(cell_id)
            self._revision += 1
            self._accepted_steps += 1
            event = RevealEvent(
                expected,
                StateToken(self._session, self._revision),
                KnownVerdict(cell_id, verdict),
                card.clue,
                self._accepted_steps,
            )
            return self._result(
                SubmitStatus.ACCEPTED, "Verdict accepted.", event=event, trace=batch.trace
            )
