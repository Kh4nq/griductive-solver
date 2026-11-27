"""Case presentation and descriptions of public clues."""

from dataclasses import dataclass
from pathlib import Path

from griductive.domain.models import BoardMetadata, Clue, ClueKind, Region, RegionKind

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
        "Villagers gather by the fire after the watch lantern goes missing.",
        "Mai",
        "Lantern keeper",
        (
            "The watch lantern vanished while we gathered by the fire.",
            "Alice has given her statement. Open the notebook when you're ready.",
        ),
        "Thank you for taking the time to hear everyone. The square can rest now.",
    ),
    Case(
        "Night Market",
        4,
        "night-market-4x4.json",
        "market",
        "Canvas stalls and strings of oil lamps line the shuttered market lane.",
        "Linh",
        "Market clerk",
        (
            "The stalls had closed when I found the market seal missing.",
            "I brought the register and marked where everyone stood.",
        ),
        "Thank you for helping me put the market register in order.",
    ),
    Case(
        "Riverside Pier",
        5,
        "riverside-pier-5x5.json",
        "pier",
        "A moored ferry waits under a single lantern on the foggy river.",
        "An",
        "Ferryman",
        (
            "The last ferry is tied up for the night, and its signal lantern is gone.",
            "I've recorded what the people on the pier had to say.",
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
        "Compare two statements to see why a clockmaker's count matters.",
    ),
    _case(
        AREAS[0],
        "Orchard Gate",
        "orchard-gate-3x3.json",
        "Start with the neighbors of a card, then follow the row and column counts.",
    ),
    _case(
        AREAS[1],
        "Granary Crossing",
        "granary-crossing-4x4.json",
        "Three open statements link the watch at the granary to the people outside.",
    ),
    _case(
        AREAS[1],
        "Canal Watch",
        "canal-watch-4x4.json",
        "Combine a neighbor count and a matching pair at the canal.",
    ),
)


def describe_region(region: Region) -> str:
    match region.kind:
        case RegionKind.ROW:
            return f"row {region.row}"
        case RegionKind.COLUMN:
            return f"column {region.column}"
        case RegionKind.NEIGHBORS:
            return f"the cards around {region.center} (including diagonals)"
        case RegionKind.CELLS:
            return (
                f"the listed cards ({', '.join(region.cells)})"
                if region.cells
                else "the empty group"
            )
        case RegionKind.INTERSECTION:
            return "the overlap of " + " and ".join(map(describe_region, region.regions))
    raise ValueError("Unsupported region.")


def clue_text(clue: Clue, board: BoardMetadata) -> str:
    if clue.text:
        return clue.text
    names = {cell.id: cell.name for cell in board.cells}
    match clue.kind:
        case ClueKind.FACT:
            return f"{names[clue.targets[0]]} is {clue.status.value.lower()}."
        case ClueKind.SAME | ClueKind.DIFFERENT:
            first, second = (names[cell] for cell in clue.targets)
            relation = "the same" if clue.kind == ClueKind.SAME else "different"
            return f"{first} and {second} have {relation} verdicts."
        case ClueKind.PARITY:
            return (
                f"There is an {clue.parity.value.lower()} number of criminals "
                f"in {describe_region(clue.region)}."
            )
        case _:
            quantity = {
                ClueKind.EXACTLY: "Exactly",
                ClueKind.AT_LEAST: "At least",
                ClueKind.AT_MOST: "At most",
            }[clue.kind]
            region = describe_region(clue.region)
            if clue.k == 1:
                return f"{quantity} 1 person in {region} is criminal."
            return f"{quantity} {clue.k} people in {region} are criminal."
