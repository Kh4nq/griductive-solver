"""The Tabletop view: the title and the 4×4 board drawn as the frozen mockup draws them.

Screens the port has not reached yet fall back to the classic PreviewView, so the game stays
playable end to end. Hit targets keep the classic names, so app.py drives both views.
"""

from typing import TYPE_CHECKING

import pygame

from griductive.domain.contracts import ReasoningStatus
from griductive.domain.models import BoardStatus, Verdict
from griductive.game.engine import SubmitStatus
from griductive.ui.tabletop import cards, shapes, sprites, text, wording
from griductive.ui.tabletop.inspector import BigFace, Slip, big_card, blit_rotated, slip
from griductive.ui.view import PreviewView

if TYPE_CHECKING:
    from griductive.ui.app import Preview

CREAM = (0xF1, 0xEA, 0xDB)
MUTED = (0xC8, 0xD3, 0xCE)
LABEL = (0x9F, 0xB2, 0xAC)
GREEN = (0x6F, 0x90, 0x78)
RUST = (0xB5, 0x55, 0x3D)
GRID = (192, 72)
STEP = (134, 162)
# The mockup shows a slip for 1.8 s after an accepted verdict and 2.6 s otherwise; the hint
# itself stays active after its slip leaves. The guide's closing words stay until clicked.
ACCEPTED_SLIP_MS = 1800
SLIP_MS = 2600
REFUSED = {
    SubmitStatus.BACKEND_NOT_READY: "Reasoning unavailable",
    SubmitStatus.INCONSISTENT: "The clues conflict",
    SubmitStatus.TIMEOUT: "Reasoning timed out",
    SubmitStatus.RECURSION_LIMIT: "Reasoning too deep",
}


class TabletopView(PreviewView):
    def title_action(self, app: "Preview") -> tuple:
        return ("area", app.title_area)

    def draw(self, app: "Preview", mouse: tuple[int, int]) -> None:
        self.mouse = mouse
        self.hits.clear()
        board = app.screen in ("board", "closed") and app.state and app.state.board.size == 4
        if app.screen == "title":
            self._tabletop_title(app)
        elif board:
            self._tabletop_board(app)
        else:
            super().draw(app, mouse)
            return
        if app.dialog:
            self._confirmation(app.dialog)

    # ------------------------------------------------------------------ title
    def _tabletop_title(self, app: "Preview") -> None:
        canvas = self.canvas
        canvas.blit(sprites.felt(), (0, 0))
        sprites.blit(canvas, "ui", "title-deck", 140, 170)
        copy = f"title-copy-{app.title_area}"
        sprites.blit(canvas, "ui", copy, 520, 150)
        meta = sprites.info("ui", copy)["meta"]
        for index, (x, y, w, h) in enumerate(meta["chips"]):
            self.hits.append(
                (pygame.Rect(round(520 + x), round(150 + y), w, h), "pick-area", index)
            )
        x, y, w, h = meta["deal"]
        deal = pygame.Rect(round(520 + x), round(150 + y), round(w), h)
        self.hits.append((deal, "area", app.title_area))
        sprites.blit(canvas, "ui", "howto", 520, 590)
        info = sprites.info("ui", "howto")
        self.hits.append(
            (pygame.Rect(520, 590, round(info["bw"]), round(info["bh"])), "help", None)
        )

    # ------------------------------------------------------------------ board
    def _tabletop_board(self, app: "Preview") -> None:
        state = app.state
        canvas = self.canvas
        canvas.blit(sprites.felt(), (0, 0))
        self.record_area, self.scroll_limit = pygame.Rect(0, 0, 0, 0), 0
        pairs = zip(state.known, state.revealed_clues, strict=True)
        known = {item.cell_id: (item.verdict.value, clue) for item, clue in pairs}
        names = {cell.id: cell.name for cell in state.board.cells}
        self._top_bar(app, known)
        self._deck(state)
        self._cards(app, known, names)
        self._inspector(app, known, names)
        slip_shown = self._slip(app, known, names)
        self._verdicts(app, hidden=slip_shown)

    def _top_bar(self, app: "Preview", known: dict) -> None:
        """.top: brand, sixteen pips, the settled count and the right-aligned actions."""
        canvas, state = self.canvas, app.state
        sprites.blit(canvas, "ui", "brand", 40, 22)
        x = 40 + sprites.info("ui", "brand")["bw"] + 36
        empty = (241, 234, 219, 46)
        for index, cell in enumerate(state.board.cells):
            verdict = known.get(cell.id, (None,))[0]
            color = {"INNOCENT": GREEN, "CRIMINAL": RUST}.get(verdict, empty)
            canvas.blit(shapes.rounded_rect(10, 14, 2, color), (round(x + index * 14), 29))
        x += len(state.board.cells) * 14 - 4 + 26
        count = f"{len(state.known)} of {len(state.board.cells)} settled"
        x += text.draw(canvas, "Figtree-500", count, 14, MUTED, x, 27.5, 17)
        if app.pending and app.pending.kind == "verdict":
            text.draw(canvas, "Figtree-500", "· Checking the verdict…", 14, MUTED, x + 10, 27.5, 17)
        busy = app.pending is not None
        unavailable = app.backend == ReasoningStatus.BACKEND_NOT_READY
        # The mockup never greys a button; only work in progress or a missing backend fades one.
        hint = (
            ("Show next step", "next-hint", True)
            if app.hint_stage == 1
            else ("Hint", "hint", not (busy or app.auto or unavailable))
        )
        auto = (
            ("Stop", "stop", True)
            if app.auto
            else ("Auto solve", "auto", not (unavailable or (busy and app.pending.kind != "hint")))
        )
        buttons = [hint, auto, ("Restart", "restart", True), ("Load", "cases", True)]
        widths = [sprites.info("ui", f"btn:{label}")["bw"] for label, _, _ in buttons]
        x = 1240 - sum(widths) - 8 * (len(buttons) - 1)
        for (label, action, enabled), width in zip(buttons, widths, strict=True):
            rect = pygame.Rect(round(x), 18, round(width), 37)
            hover = enabled and rect.collidepoint(self.mouse) and not app.dialog
            image, ox, oy = sprites.sprite("ui", f"btn{'-hover' if hover else ''}:{label}")
            if not enabled:
                image = _faded(image, 0.42)
            canvas.blit(image, (round(x) - ox, 18 - oy))
            if enabled:
                self.hits.append((rect, action, None))
            x += width + 8

    def _deck(self, state) -> None:
        """.deckpile with the hidden-clue count, and the column and row labels."""
        canvas = self.canvas
        sprites.blit(canvas, "chrome", "deckpile", 44, 250)
        hidden = str(len(state.board.cells) - len(state.known))
        text.draw(
            canvas, cards.YOUNG, hidden, 30, CREAM, 31, 406, 40.5, align="center", box_width=130
        )
        text.draw(
            canvas,
            "Figtree-500",
            "clues still face-down",
            13,
            MUTED,
            31,
            446.5,
            17.55,
            align="center",
            box_width=130,
        )
        for index, letter in enumerate("ABCD"):
            text.draw(
                canvas,
                "Figtree-600",
                letter,
                12,
                LABEL,
                GRID[0] + index * STEP[0],
                56,
                14,
                align="center",
                box_width=122,
            )
        for row in range(4):
            text.draw(
                canvas,
                "Figtree-600",
                str(row + 1),
                12,
                LABEL,
                174,
                GRID[1] + row * STEP[1] + 66,
                14,
            )

    def _cards(self, app: "Preview", known: dict, names: dict) -> None:
        state = app.state
        focus = self._focused_clue(app, known)
        refs = set(app.references) if focus else set()
        hint = app.hint_evidence if app.hint_stage else None
        evidence = set()
        if hint:
            evidence = {cell for cell, (_, clue) in known.items() if clue.id in hint.clue_ids}
            evidence |= {item.cell_id for item in hint.known}
        self.card_rects.clear()
        for cell in state.board.cells:
            col, row = "ABCD".index(cell.id[0]), int(cell.id[1:]) - 1
            rect = pygame.Rect(GRID[0] + col * STEP[0], GRID[1] + row * STEP[1], 122, 152)
            self.card_rects[cell.id] = rect
            classes, dim = set(), False
            if rect.collidepoint(self.mouse) and not app.dialog:
                classes.add("hover")
            if cell.id == app.selected:
                classes.add("sel")
            if cell.id in refs:
                classes.add("ref")
            elif focus and cell.id != app.selected:
                dim = True
            if hint:
                if cell.id in evidence:
                    classes.add("evidence")
                elif cell.id == app.hint_cell:
                    classes.add("target")
                else:
                    dim = True
            verdict, clue = known.get(cell.id, (None, None))
            variant, lift, _ = cards.resolve(classes)
            face = cards.Face(
                cell.id,
                cell.name,
                cell.occupation,
                verdict,
                wording.clue_text(clue, names) if clue else "",
                wording.tab_chip(clue) if clue else "",
                variant,
                dim,
            )
            image, ox, oy = cards.board_card(face)
            self.canvas.blit(image, (rect.x - ox, rect.y + lift - oy))
            self.hits.append((rect, "card", cell.id))
            if clue:
                self.hits.append((rect, "clue-marker", clue.id))

    @staticmethod
    def _focused_clue(app: "Preview", known: dict) -> str | None:
        """The clue of the selected open card, which raises the cards it names."""
        if app.selected in known and app.active_clue == known[app.selected][1].id:
            return app.active_clue
        return None

    def _inspector(self, app: "Preview", known: dict, names: dict) -> None:
        state, case = app.state, app.case
        size = state.board.size
        if state.status == BoardStatus.SOLVED:
            thieves = sum(verdict == "CRIMINAL" for verdict, _ in known.values())
            face = BigFace(
                "tab-big:✓",
                "Case closed",
                f"{case.title} · {thieves} thieves found",
                "mock:closed|happy",
                (f"big:{len(state.board.cells)}",),
                "Every verdict was proved, none were guessed.",
                "Restart or load another case",
            )
            angle = 1.0
        elif app.selected:
            cell = next(c for c in state.board.cells if c.id == app.selected)
            verdict, clue = known.get(cell.id, (None, None))
            dog = sprites.dog_key(cell.name, cell.occupation, cards.EXPRESSION[verdict])
            coat = sprites.info("dogs-226", dog).get("meta", {}).get("coat", "")
            stat = f"{cell.occupation} · {coat}" if coat else cell.occupation
            if clue:
                named = ", ".join(names[c] for c in app.controller.get_clue_cells(clue.id))
                face = BigFace(
                    f"tab-big-{verdict}:{cell.id}",
                    cell.name,
                    stat,
                    dog,
                    (f"big-{verdict}:{wording.chip(clue)}",),
                    wording.clue_text(clue, names),
                    f"Refers to {named}",
                    verdict,
                )
            else:
                face = BigFace(
                    f"tab-big:{cell.id}",
                    cell.name,
                    stat,
                    dog,
                    ("big:?", "big:?"),
                    f"Face-down. {cell.name}'s clue turns over once you prove the verdict.",
                )
            angle = 1.0
        else:
            opened = [cell for cell in state.board.cells if cell.id in known]
            listed = [names[cell.id] for cell in opened]
            who = (
                " and ".join(listed)
                if len(listed) <= 2
                else (", ".join(listed[:-1]) + " and " + listed[-1])
            )
            sentence = (
                f"{who} are face-up. Their clues are your only evidence."
                if len(listed) > 1
                else f"{who} is face-up. Its clue is your only evidence."
            )
            letters = tuple(dict.fromkeys(cell.id[0] for cell in opened))[:3]
            face = BigFace(
                "tab-big:?",
                "Pick a card",
                f"{case.title} · {size} × {size}",
                "mock:idle|neutral",
                tuple(f"big:{letter}" for letter in letters),
                sentence,
                "Select a card to inspect it",
            )
            angle = 0.0
        image, ox, oy = big_card(face)
        blit_rotated(self.canvas, image, ox, oy, 790, 76, angle)

    _slip_since: tuple = (None, 0)

    def _slip(self, app: "Preview", known: dict, names: dict) -> bool:
        content = self._slip_content(app, known, names)
        if content != self._slip_since[0]:
            self._slip_since = (content, app.now)
        if content is None:
            return False
        lasting = app.screen == "closed" or content.kind == "ACCEPTED"
        if not lasting and app.now - self._slip_since[1] >= SLIP_MS:
            return False
        speech = bool(app.speech)
        image, ox, oy, height = slip(content)
        rect = blit_rotated(self.canvas, image, ox, oy, 806, 612, -1.0, (174, height / 2))
        if speech:
            self.hits.append((pygame.Rect(806, 612, 348, round(height)), "speech", None))
        if content.closable:
            self.hits.append((pygame.Rect(806 + 348 - 34, 616, 26, 26), "dismiss-hint", None))
        return rect is not None

    def _slip_content(self, app: "Preview", known: dict, names: dict) -> Slip | None:
        if app.speech and app.screen == "closed":
            return Slip("ACCEPTED", app.case.guide, app.speech.line)
        if app.speech:
            evidence = app.hint_evidence
            if app.hint_stage == 2 and app.hint_cell and evidence and evidence.move:
                verdict = evidence.move.verdict.value.lower()
                return Slip(
                    "NOT_PROVABLE",
                    "Next step",
                    f"{names[app.hint_cell]} can be proved {verdict}.",
                    True,
                )
            if app.hint_stage == 1 and evidence:
                return Slip(
                    "NOT_PROVABLE", "Evidence", _evidence_sentence(evidence, known, names), True
                )
            body = app.hint_message or "Checking the clues…"
            return Slip("NOT_PROVABLE", "Evidence" if not app.hint_message else "Hint", body, True)
        if app.error:
            cell = app.action_card or app.selected
            name = names.get(cell, "")
            if app.rejection == SubmitStatus.NOT_PROVABLE:
                return Slip(
                    "NOT_PROVABLE",
                    "Not provable yet",
                    f"Neither verdict for {name} follows from the open cards. "
                    "Nothing was revealed.",
                )
            if app.rejection == SubmitStatus.CONTRADICTED and app.submitted:
                forced = "innocent" if app.submitted.value == "CRIMINAL" else "criminal"
                return Slip(
                    "CONTRADICTED",
                    "Contradicted",
                    f"The open cards prove {name} is {forced}. Nothing was revealed.",
                )
            return Slip("ERROR", REFUSED.get(app.rejection, "Not checked"), app.message)
        # Selecting another card dismisses the slip, as in the mockup.
        fresh = app.flip and app.now - app.flip[1] < ACCEPTED_SLIP_MS
        if fresh and app.flip[0] in known and app.selected == app.flip[0]:
            name, verdict = names[app.flip[0]], known[app.flip[0]][0]
            title = (
                f"{name} took the sausages." if verdict == "CRIMINAL" else f"{name} is innocent."
            )
            return Slip("ACCEPTED", title, "Proved by the open cards. A new clue is face-up.")
        return None

    def _verdicts(self, app: "Preview", *, hidden: bool) -> None:
        """.verdicts: shown for a selected face-down card while no slip covers them."""
        if not app.action_card or hidden or app.auto:
            return
        pending = app.pending is not None and app.pending.kind == "verdict"
        image, ox, oy = sprites.sprite("ui", "verdicts")
        self.canvas.blit(_faded(image, 0.45) if pending else image, (790 - ox, 612 - oy))
        self.hits.append((pygame.Rect(790, 612, 380, 58), "panel", None))
        if not pending:
            self.hits.append((pygame.Rect(790, 612, 184, 54), "verdict", Verdict.INNOCENT))
            self.hits.append((pygame.Rect(986, 612, 184, 54), "verdict", Verdict.CRIMINAL))


def _evidence_sentence(evidence, known: dict, names: dict) -> str:
    owners = [names[cell] for cell, (_, clue) in known.items() if clue.id in evidence.clue_ids]
    if evidence.full_public_evidence:
        return "All the open cards together settle one dog."
    if owners:
        who = (
            " and ".join(owners)
            if len(owners) <= 2
            else (", ".join(owners[:-1]) + " and " + owners[-1])
        )
        return f"{who} already {'says' if len(owners) == 1 else 'say'} enough to settle one dog."
    return "The open verdicts already settle one dog."


def _faded(image: pygame.Surface, opacity: float) -> pygame.Surface:
    faded = image.copy()
    faded.fill((255, 255, 255, round(255 * opacity)), special_flags=pygame.BLEND_RGBA_MULT)
    return faded
