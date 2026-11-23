"""LOGIC entry point. Read docs/tasks/logic.md before implementing."""

from griductive.domain.contracts import EncodedKB
from griductive.domain.models import BackendNotReady, PublicState


class StudentEncoder:
    def encode_public_state(self, state: PublicState) -> EncodedKB:
        """Encode active clues and known units; keep auxiliary IDs above N*N.

        Example input: Controller.load_puzzle('puzzles/tutorial-3x3.json').
        Expected mapping: A1=1, B1=2, C1=3, A2=4, through C3=9.
        TODO(LOGIC): implement all core templates, parity and region intersections.
        """
        raise BackendNotReady("LOGIC: implement StudentEncoder.encode_public_state.")
