"""Public clue focus and player annotation choices."""

from dataclasses import dataclass
from typing import Literal

from griductive.domain.models import BoardMetadata, Clue, Region
from griductive.domain.regions import resolve_region

MARK_COLORS = {
    "Peach": (239, 162, 130),
    "Gold": (235, 192, 111),
    "Mint": (132, 205, 166),
    "Sky": (131, 188, 224),
    "Plum": (195, 153, 222),
}
REVIEWED = "Reviewed"
FocusRole = Literal["owner", "direct", "member", "unrelated"]


def _anchors(region: Region):
    if region.center is not None:
        yield region.center
    for part in region.regions:
        yield from _anchors(part)


@dataclass(frozen=True)
class ClueFocus:
    clue_id: str
    owner: str
    direct: frozenset[str]
    members: frozenset[str]

    @classmethod
    def from_clue(cls, owner: str, clue: Clue, board: BoardMetadata) -> "ClueFocus":
        """Distinguish explicitly named cells from the resolved counted area."""
        region = clue.region
        return cls(
            clue.id,
            owner,
            frozenset((*clue.targets, *(_anchors(region) if region else ()))),
            frozenset(resolve_region(region, board) if region else ()),
        )

    def role(self, cell: str) -> FocusRole:
        if cell == self.owner:
            return "owner"
        if cell in self.direct:
            return "direct"
        if cell in self.members:
            return "member"
        return "unrelated"
