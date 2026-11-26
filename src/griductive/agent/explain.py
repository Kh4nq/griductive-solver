"""Public evidence for a hint: which revealed clues are enough to prove a move.

Known verdicts stay in the knowledge base throughout. Only revealed clues are removed.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

from griductive.agent._queries import _QueryRunner
from griductive.domain.contracts import EncodedKB, Move, ReasoningStatus, SATQuery
from griductive.domain.models import Clue, PublicState, StateToken
from griductive.sat.models import SATOutcome


@dataclass(frozen=True)
class HintExplanation:
    """READY carries the move and the IDs of revealed clues that are enough to prove it.

    Removing any listed clue loses the proof. The list has one clue whenever a single
    revealed clue suffices; a longer list is not guaranteed to be the smallest one.
    Other statuses carry no move and no clue IDs.
    """

    token: StateToken
    status: ReasoningStatus
    move: Move | None = None
    supporting_clue_ids: tuple[str, ...] = ()
    queries: tuple[SATQuery, ...] = ()


def _supporting_clues(
    state: PublicState,
    negated: int,
    encode: Callable[[PublicState], EncodedKB],
    runner: _QueryRunner,
) -> tuple[str, ...]:
    """Choose clues that keep the opposite verdict UNSAT. All clues together must do so."""

    def proves(clues: tuple[Clue, ...]) -> bool:
        cnf = encode(replace(state, revealed_clues=clues)).cnf
        return runner.ask_cnf(cnf, (negated,)).outcome == SATOutcome.UNSAT

    # One sufficient clue is the clearest hint, so look for it first.
    for clue in state.revealed_clues:
        if proves((clue,)):
            return (clue.id,)
    # Otherwise drop clues one at a time and keep only the necessary ones.
    kept = state.revealed_clues
    for clue in state.revealed_clues:
        candidate = tuple(other for other in kept if other.id != clue.id)
        if proves(candidate):
            kept = candidate
    return tuple(clue.id for clue in kept)
