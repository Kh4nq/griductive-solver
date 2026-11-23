import pytest

pytestmark = pytest.mark.handoff


def test_gui_interactions_and_background_playback():
    """Replace this skip with toolkit tests after the team chooses a GUI.

    Render all public_scenarios; rejected cards must stay face-down. Select clue-A1
    and highlight B1 without showing clue-B1. Load/restart while a worker is active
    and ignore the stale response. Auto Solve must apply at most one step per tick,
    stop on NO_FORCED_MOVE/INCONSISTENT/BACKEND_NOT_READY, and support Stop.
    See docs/tasks/gui.md for the complete manual acceptance checklist.
    """
    pytest.skip("GUI TODO: toolkit and GUI implementation are not supplied in the foundation.")
