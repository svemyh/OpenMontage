"""Tests for cost-efficiency scoring in lib/scoring.py.

Regression coverage for GitHub issue #8: a tool whose ``estimate_cost``
raises must not be scored as FREE (the best cost-efficiency). An estimation
failure should look pessimistic, never free.
"""
from __future__ import annotations

import logging

from lib.scoring import _compute_cost_efficiency, score_provider


class _StubTool:
    """Minimal BaseTool-like stub for scoring."""

    def __init__(self, *, raises: bool = False, cost: float = 0.0):
        self.name = "stub_tool"
        self._raises = raises
        self._cost = cost

    def get_info(self) -> dict:
        return {
            "provider": "stub",
            "best_for": [],
            "supports": {},
            "stability": "production",
            "runtime": "api",
            "capability": "image_generation",
        }

    class _Status:
        value = "available"

    def get_status(self):
        return self._Status()

    def estimate_cost(self, inputs: dict) -> float:
        if self._raises:
            raise RuntimeError("boom: estimation is broken")
        return self._cost


def test_free_tool_scores_max_cost_efficiency():
    assert _compute_cost_efficiency(0.0, None) == 1.0


def test_broken_estimate_cost_is_not_scored_as_free(caplog):
    tool = _StubTool(raises=True)
    with caplog.at_level(logging.WARNING):
        score = score_provider(tool, {"asset_type": "image"})

    # The bug: a thrown estimate_cost used to yield cost_efficiency == 1.0.
    assert score.cost_efficiency == 0.0
    # A broken tool must not out-score an equivalent working free tool here.
    working = score_provider(_StubTool(raises=False, cost=0.0), {"asset_type": "image"})
    assert score.cost_efficiency < working.cost_efficiency
    # The failure must be logged, not swallowed silently.
    assert any("estimate_cost failed" in rec.message for rec in caplog.records)


def test_working_estimate_cost_still_scored_normally():
    tool = _StubTool(raises=False, cost=0.10)
    score = score_provider(tool, {"asset_type": "image", "budget_remaining_usd": 5.0})
    assert 0.0 < score.cost_efficiency <= 1.0
