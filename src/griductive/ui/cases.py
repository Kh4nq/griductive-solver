"""Case presentation and descriptions of public clues."""

from dataclasses import dataclass
from pathlib import Path

from griductive.domain.models import BoardMetadata, Clue, ClueKind, Region, RegionKind

PUZZLES = Path(__file__).resolve().parents[3] / "puzzles"
# Riverside uses the same four samples to review the smaller card art.
PORTRAIT_SAMPLES = {
    "Alice": 0,
    "Ben": 1,
    "Clara": 2,
    "David": 3,
    "Ada": 0,
    "Bao": 1,
    "Cam": 2,
    "Dara": 3,
}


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


CASES = (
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
        "regions-4x4.json",
        "market",
        "Canvas stalls and strings of oil lamps line the shuttered market lane.",
        "Linh",
        "Market clerk",
        (
            "The stalls had closed when I found the market seal missing.",
            "I brought the register and marked where everyone stood.",
        ),
        "Thank you for helping me put the market register in order.",
        layout_only=True,
    ),
    Case(
        "Riverside Pier",
        5,
        "riverside-preview-5x5.json",
        "pier",
        "A moored ferry waits under a single lantern on the foggy river.",
        "An",
        "Ferryman",
        (
            "The last ferry is tied up for the night, and its signal lantern is gone.",
            "I've recorded what the people on the pier had to say.",
        ),
        "Thank you for piecing together what happened on my pier.",
        layout_only=True,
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
            return ", ".join(region.cells)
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
            return f"{quantity} {clue.k} in {describe_region(clue.region)} are criminal."
