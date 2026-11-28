"""The notebook (screens.css `.nb` and `.ledger`): tab pills under the deck, and the ledger
card that takes the inspector's place for Clues, History, Stats and Evidence."""

from typing import TYPE_CHECKING

import pygame

from griductive.ui.tabletop import ledger, motion, sprites, wording
from griductive.ui.tabletop.motion import EASE, OUT, Anim, Transition, bezier, frames

if TYPE_CHECKING:
    from griductive.ui.app import Preview

TABS = (("details", "Card"), ("clues", "Clues"), ("history", "History"), ("stats", "Stats"))
SWAP_OUT, SWAP_IN = 170, 300
CARD = (790, 76)


def measured(value, partial=False, *, available=True) -> str:
    """Stats value as the classic view reports it."""
    if not available or (partial and not value):
        return "Unavailable"
    number = f"{value:.4f} s" if isinstance(value, float) else f"{value:,}"
    return f"{number} (partial)" if partial else number


class NotebookMixin:
    """Mixed into TabletopView; uses self.canvas, self.hits, self.mouse, self.motion."""

    def _notebook_tabs(self, app: "Preview") -> None:
        """`.nb`: 36px pills, 6px apart, at (32, 476); hover eases the background in 0.2 s and
        nudges the pill 2px right."""
        now, m = app.now, self.motion
        tabs = list(TABS) + ([("evidence", "Evidence")] if app.hint_stage else [])
        for index, (key, label) in enumerate(tabs):
            rect = pygame.Rect(32, 476 + index * 42, 128, 36)
            hovered = rect.collidepoint(self.mouse) and not app.dialog
            fade = m.tab_hover.setdefault(label, Transition(0.0, 200, EASE))
            nudge = m.tab_nudge.setdefault(label, Transition(0.0, 200, OUT))
            fade.set(1.0 if hovered else 0.0, now)
            nudge.set(2.0 if hovered else 0.0, now)
            self._busy |= fade.moving(now) or nudge.moving(now)
            on = app.tab == key
            image, ox, oy = sprites.sprite("screens", f"nb{'-on' if on else ''}:{label}")
            x = 32 + nudge.get(now)
            level = 0.0 if on else fade.get(now)
            if level > 0.001:
                over, _, _ = sprites.sprite("screens", f"nb-hover:{label}")
                motion.draw(self.canvas, image, ox, oy, x, rect.y, {"opacity": 1 - level}, (0, 0))
                motion.draw(self.canvas, over, ox, oy, x, rect.y, {"opacity": level}, (0, 0))
            else:
                motion.draw(self.canvas, image, ox, oy, x, rect.y, {}, (0, 0))
            self.hits.append((rect, "tab", key))

    def _ledger_blocks(self, app: "Preview", known: dict, names: dict):
        """The ledger's context line and its blocks (entry and stats surfaces)."""
        state, tab = app.state, app.tab
        blocks, items = [], []
        if tab in ("clues", "evidence"):
            evidence = app.hint_evidence if app.hint_stage else None
            for cell in state.board.cells:
                if cell.id not in known:
                    continue
                verdict, clue = known[cell.id]
                used = evidence is not None and clue.id in evidence.clue_ids
                if tab == "evidence" and not used:
                    continue
                items.append(
                    ledger.Entry(
                        "clue",
                        cell.id,
                        cell.name,
                        verdict,
                        wording.clue_text(clue, names),
                        focus=tab == "clues" and clue.id == app.active_clue,
                        evidence=tab == "evidence",
                        clue_id=clue.id,
                    )
                )
            if tab == "evidence" and evidence:
                for item in evidence.known:
                    verdict = item.verdict.value
                    items.append(
                        ledger.Entry(
                            "known",
                            item.cell_id,
                            names[item.cell_id],
                            verdict,
                            f"Open verdict · {verdict.lower()}",
                            evidence=True,
                        )
                    )
            stat = (
                f"{len(items)} face-up · select one to see who it names"
                if tab == "clues"
                else "What the hint is built on"
            )
        elif tab == "history":
            for entry in app.trace:
                event = entry.event
                if event.after.session != state.token.session or event.step > state.accepted_steps:
                    continue
                count = len(entry.reasoning.queries) if entry.reasoning else 0
                items.append(
                    ledger.Entry(
                        "history",
                        event.known.cell_id,
                        names[event.known.cell_id],
                        event.known.verdict.value,
                        wording.clue_text(event.clue, names),
                        number=event.step,
                        queries=count,
                    )
                )
            items.reverse()
            stat = f"{len(items)} verdict{'' if len(items) == 1 else 's'} proved · newest first"
        else:
            stat = "Live numbers from the DPLL solver"
            blocks = [ledger.section(s) for s in self._stats_sections(app)]
            return stat, blocks, []
        previous = None
        for item in items:
            plain = not (item.focus or item.evidence)
            border = previous is not None and plain and not (previous.focus or previous.evidence)
            blocks.append(ledger.entry(item, previous is None, border))
            previous = item
        if not items:
            note = "No verdicts recorded yet." if tab == "history" else "No clues are open yet."
            blocks.append(ledger.section(ledger.Section("", (), note=note)))
        return stat, blocks, items

    def _stats_sections(self, app: "Preview"):
        kb = app.knowledge
        unavailable = "Unavailable"
        rows = (
            ledger.Row("Primary variables", str(kb.primary_variables) if kb else unavailable),
            ledger.Row("Auxiliary variables", str(kb.auxiliary_variables) if kb else unavailable),
            ledger.Row("CNF clauses", str(kb.clauses) if kb else unavailable),
            ledger.Row("Active revealed clues", str(len(app.state.revealed_clues))),
        )
        first = ledger.Section("Current knowledge base", rows)
        run = app.auto_stats
        if run is None:
            return [
                first,
                ledger.Section("Auto Solve", (), "Start Auto Solve to measure a run.", 14),
            ]
        ok = bool(run.solver)
        partial = run.partial_sat
        rows = (
            ledger.Row("Solver", run.solver or unavailable),
            ledger.Row("Status", run.status, status=True),
            ledger.Row("Progress", f"{run.accepted} / {run.remaining_at_start}"),
            ledger.Row("SAT calls", measured(run.sat_calls, partial, available=ok)),
            ledger.Row("Decisions", measured(run.decisions, partial, available=ok)),
            ledger.Row("Unit propagations", measured(run.propagations, partial, available=ok)),
            ledger.Row("Backtracks", measured(run.backtracks, partial, available=ok)),
            ledger.Row("SAT runtime", measured(run.sat_seconds, partial, available=ok)),
            ledger.Row("Reasoning runtime", measured(run.reasoning_seconds, run.partial_reasoning)),
        )
        return [first, ledger.Section("Auto Solve", rows, gap=14)]

    def _ledger_image(self, app: "Preview", known: dict, names: dict):
        """The ledger card for the current tab, with scrolling, hits and the entrance."""
        now, m = app.now, self.motion
        stat, blocks, items = self._ledger_blocks(app, known, names)
        heights = [b.get_height() for b in blocks]
        total = sum(heights)
        self.scroll_limit = max(0, total - ledger.LIST.height)
        if app.focus_record:
            offset = 0
            for item, height in zip(items, heights, strict=False):
                if item.focus:
                    app.scroll = offset
                    break
                offset += height
            app.focus_record = False
        app.scroll = max(0, min(self.scroll_limit, app.scroll))
        offsets = {}
        if m.swap_at is not None and not motion.REDUCED:
            for index in range(len(blocks)):
                start = m.swap_at + SWAP_OUT + 120 + index * 35
                if now < start + 300:
                    rise = Anim(
                        start,
                        300,
                        frames({"ty": 8, "opacity": 0}, {"ty": 0, "opacity": 1}),
                        bezier(0.2, 0.8, 0.2, 1),
                        fill_backwards=True,
                    ).value(now)
                    offsets[index] = (rise["ty"], rise["opacity"])
                    self._busy = True
        image, ox, oy, _, rects = ledger.compose(app.tab, stat, blocks, app.scroll, offsets)
        window = pygame.Rect(
            CARD[0] + ledger.LIST.x, CARD[1] + ledger.LIST.y, ledger.LIST.width, ledger.LIST.height
        )
        self.record_area = window
        for item, rect in zip(items, rects, strict=False):
            if item.clue_id:
                hit = rect.move(CARD).clip(window)
                if hit.height:
                    self.hits.append((hit, "clue", item.clue_id))
        return image, ox, oy

    def _swap(self, app: "Preview", image, ox, oy, base: float):
        """Switching tabs swaps the inspector card like flipping through a stack: the old
        card leaves down-right (0.17 s), the new one rises with a spring (0.3 s)."""
        now, m = app.now, self.motion
        if app.tab != m.tab:
            m.swap_at, m.swap_from, m.tab = now, m.last_inspector, app.tab
        m.last_inspector = (image, ox, oy, base)
        if m.swap_at is None or motion.REDUCED:
            return None
        if now < m.swap_at + SWAP_OUT and m.swap_from:
            old, oox, ooy, old_base = m.swap_from
            out = Anim(
                m.swap_at,
                SWAP_OUT,
                frames(
                    {"rot": old_base, "opacity": 1}, {"tx": 18, "ty": 14, "rot": 3, "opacity": 0}
                ),
                bezier(0.5, 0, 0.9, 0.4),
            )
            motion.draw(self.canvas, old, oox, ooy, *CARD, out.value(now), (0, 0))
            self._busy = True
            return "hidden"
        start = m.swap_at + SWAP_OUT
        if now < start + SWAP_IN:
            self._busy = True
            keys = [
                (0, {"ty": 16, "rot": -1.5, "opacity": 0}),
                (0.7, {"rot": 1.4, "opacity": 1}),
                (1, {"rot": base, "opacity": 1}),
            ]
            return Anim(start, SWAP_IN, keys, bezier(0.2, 1.2, 0.4, 1)).value(now)
        return None
