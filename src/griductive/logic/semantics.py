"""Direct clue evaluation is owned by LOGIC, separate from the encoder."""

from collections.abc import Mapping

from griductive.domain.models import BackendNotReady, BoardMetadata, Clue


class StudentSemanticEvaluator:
    def evaluate(
        self, clue: Clue, assignment: Mapping[str, bool], board_context: BoardMetadata
    ) -> bool:
        """True means the structured clue holds. True assignment values mean Criminal.

        TODO(LOGIC): validate a complete assignment and evaluate each clue directly.
        Use domain.regions.resolve_region; do not call the CNF encoder.
        """
        raise BackendNotReady("LOGIC: implement StudentSemanticEvaluator.evaluate.")
