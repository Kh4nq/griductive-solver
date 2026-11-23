## Goal and owner role

GUI owns rendering, interactions, highlights, playback, progress and trace display.
Assign this issue to yourself when permitted. Choose the toolkit with the team.

## Scope, inputs and outputs

- [GUI guide](https://github.com/Kh4nq/griductive-solver/blob/main/docs/tasks/gui.md)
- [Controller contracts](https://github.com/Kh4nq/griductive-solver/blob/main/docs/interfaces.md)
- Files: src/griductive/ui/contract.py and GUI-owned modules; tests/handoff/test_gui.py.
- Input: Controller and public response fixtures from development/gui_fixtures.py.
- Output: a playable GUI with Load, Restart, Hint and Auto Solve controls.
- Project: https://github.com/users/Kh4nq/projects/3

## Dependencies and acceptance

Start with public development fixtures; no solver is required for the first screen.
Call only Controller. Render names, professions, coordinates, face-down cards,
known verdicts and revealed clues. Show rejection states without flipping a card.
Highlight referenced cells without opening their clues. Run background reasoning
with the provided cancel/session hook; drop stale results. Auto Solve schedules
one step at a time, offers Stop and stops on blocked outcomes. Integrate one real
Agent move early. Active clues must not be described as a minimal proof or unsat core.

## Phase checklist

- [ ] Contract/examples understood.
- [ ] First usable implementation / mock integration: public board and response states.
- [ ] Real integration: one real reveal, background controls and trace playback.
- [ ] Tests and report section: interaction checks and demo notes.
- [ ] Final review.

## Report duties and linked PRs

Later: GUI controls, public boundary, highlights, playback and narrated demo plan.
Do not create a video or report now. Use `Refs #N` for incremental PRs; close this
issue only after the whole module is accepted. Record blockers and PR links here.
