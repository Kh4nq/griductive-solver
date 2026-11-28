"""The areas and cases of Who Took the Sausages?, with their guides and story copy."""

from dataclasses import dataclass
from pathlib import Path

PUZZLES = Path(__file__).resolve().parents[3] / "puzzles"


@dataclass(frozen=True)
class Case:
    title: str
    size: int
    puzzle: str
    art: str
    description: str
    guide: str
    role: str
    opening: tuple[str, ...]
    thanks: str
    layout_only: bool = False
    demo_puzzle: str | None = None

    @property
    def id(self) -> str:
        return self.puzzle.removesuffix(".json")

    def is_layout_preview(self, demo: bool) -> bool:
        return self.layout_only or (demo and self.puzzle != "tutorial-3x3.json")


AREAS = (
    Case(
        "Village Square",
        3,
        "tutorial-3x3.json",
        "village",
        "Dachshunds gather by the fire after the butcher’s string of sausages goes missing.",
        "Mai",
        "Butcher",
        (
            "A whole string of sausages vanished from my hook while we sat by the fire.",
            "Alice has spoken already. Turn the cards over when you are ready.",
        ),
        "Thank you for hearing every dog out. The square can rest now.",
    ),
    Case(
        "Night Market",
        4,
        "night-market-4x4.json",
        "market",
        "Paper lamps and grill smoke fill the lane, and one sausage tray is bare.",
        "Linh",
        "Grill keeper",
        (
            "The grill had cooled when I noticed the tray was empty.",
            "I brought the stall register and marked where every dog stood.",
        ),
        "Thank you for helping me set the stall register straight.",
    ),
    Case(
        "Riverside Pier",
        5,
        "riverside-pier-5x5.json",
        "pier",
        "A ferry waits on the foggy river, and its basket of smoked sausages is empty.",
        "An",
        "Ferry cook",
        (
            "The last ferry is tied up for the night, and the sausage basket is empty.",
            "I wrote down what every dog on the pier told me.",
        ),
        "Thank you for piecing together what happened on my pier.",
        demo_puzzle="riverside-preview-5x5.json",
    ),
)


def _case(area: Case, title: str, puzzle: str, description: str) -> Case:
    return Case(
        title,
        area.size,
        puzzle,
        area.art,
        description,
        area.guide,
        area.role,
        (description, "Read the open statements to find your first lead."),
        area.thanks,
    )


CASES = (
    *AREAS,
    _case(
        AREAS[0],
        "Watchmakers' Row",
        "watchmakers-row-3x3.json",
        "Compare two statements to see why a clockmaker’s count matters.",
    ),
    _case(
        AREAS[0],
        "Orchard Gate",
        "orchard-gate-3x3.json",
        "Start with the dogs around one card, then follow the row and column counts.",
    ),
    _case(
        AREAS[1],
        "Granary Crossing",
        "granary-crossing-4x4.json",
        "Three open cards link the dog on watch at the granary to the dogs outside.",
    ),
    _case(
        AREAS[1],
        "Canal Watch",
        "canal-watch-4x4.json",
        "Combine a count around one dog with a matching pair at the canal.",
    ),
)
