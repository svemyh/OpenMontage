"""Unit tests for lib.verify_scene_pacing.

Focused on the underfill guard, which previously used a hard-coded 5.0s slack
that silently no-opped for scenes <= 5s (see issue #13).
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from lib.verify_scene_pacing import assert_alignment


def pause(seconds: float) -> dict:
    return {"kind": "pause", "seconds": seconds}


def test_underfill_fires_on_short_scene():
    """A 5s scene filled by only 2s of steps must fail the underfill check.

    With the old hard-coded 5.0s slack (scene_duration - 5.0 == 0.0), this
    underfill went completely undetected.
    """
    steps = [pause(2.0)]
    with pytest.raises(AssertionError, match="underfill"):
        assert_alignment(
            steps,
            scene_start=0.0,
            scene_end=5.0,
            narration_cues=[],
        )


def test_short_scene_well_filled_passes():
    """A short scene whose steps fill it within slack must not error."""
    steps = [pause(4.8)]
    assert_alignment(
        steps,
        scene_start=0.0,
        scene_end=5.0,
        narration_cues=[],
    )


def test_underfill_still_fires_on_long_scene():
    """The proportional slack must keep working for longer scenes."""
    steps = [pause(2.0)]
    with pytest.raises(AssertionError, match="underfill"):
        assert_alignment(
            steps,
            scene_start=0.0,
            scene_end=20.0,
            narration_cues=[],
        )


def test_overflow_still_fires():
    """Sanity check that the overflow guard is unaffected by the fix."""
    steps = [pause(10.0)]
    with pytest.raises(AssertionError, match="overflow"):
        assert_alignment(
            steps,
            scene_start=0.0,
            scene_end=5.0,
            narration_cues=[],
        )
