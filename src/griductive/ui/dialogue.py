"""Time-based text and entrance animation for one guide conversation."""

from dataclasses import dataclass, field

CHAR_MS = 24
SLIDE_MS = 280


@dataclass
class Speech:
    lines: tuple[str, ...]
    entered_at: int
    index: int = 0
    line_at: int = field(init=False)
    completed: bool = False

    def __post_init__(self) -> None:
        self.line_at = self.entered_at

    @property
    def line(self) -> str:
        return self.lines[self.index]

    def count(self, now: int) -> int:
        if self.completed:
            return len(self.line)
        return min(len(self.line), max(0, (now - self.line_at) // CHAR_MS))

    def advance(self, now: int) -> bool:
        """Finish the current line or move to the next. Return true at the end."""
        if self.count(now) < len(self.line):
            self.completed = True
        elif self.index + 1 < len(self.lines):
            self.index += 1
            self.line_at, self.completed = now, False
        else:
            return True
        return False

    def replace(self, line: str, now: int) -> None:
        """Keep the guide in place while the hint result starts a new line."""
        self.lines = (line,)
        self.index, self.line_at, self.completed = 0, now, False

    def slide(self, now: int, distance: int) -> int:
        fraction = max(0, 1 - (now - self.entered_at) / SLIDE_MS)
        return round(distance * fraction**3)
