"""Fast unit tests for the Remotion scene-type registry in video_compose.

Regression coverage for the bug where `_REMOTION_SCENE_TYPES` /
`_REMOTION_COMPONENTS` listed non-existent cut types ("progress", "chart")
and omitted real ones (progress_bar, the four chart types, terminal_scene,
anime_scene, screenshot_scene, hero_title).

The list of Remotion cut types is owned by the `SceneRenderer` dispatch in
`remotion-composer/src/Explainer.tsx`. These tests assert the Python copy
stays in sync with that source of truth so the agent-facing capability list
(`get_info()["remotion_components"]`) and the `_needs_remotion()` fast-path
never drift again.
"""

from __future__ import annotations

import re
from pathlib import Path

from tools.video.video_compose import VideoCompose

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EXPLAINER_TSX = REPO_ROOT / "remotion-composer" / "src" / "Explainer.tsx"


def _dispatched_cut_types() -> set[str]:
    """Parse the `cut.type === "..."` cases the Explainer actually dispatches on."""
    source = EXPLAINER_TSX.read_text(encoding="utf-8")
    return set(re.findall(r'cut\.type\s*===\s*"([^"]+)"', source))


def test_no_phantom_scene_types():
    # These two never existed as cut types — they were the original bug.
    assert "progress" not in VideoCompose._REMOTION_SCENE_TYPES
    assert "chart" not in VideoCompose._REMOTION_SCENE_TYPES
    assert "progress" not in VideoCompose._REMOTION_COMPONENTS
    assert "chart" not in VideoCompose._REMOTION_COMPONENTS


def test_real_scene_types_present():
    for cut_type in (
        "progress_bar",
        "bar_chart",
        "line_chart",
        "pie_chart",
        "kpi_grid",
        "terminal_scene",
        "anime_scene",
        "screenshot_scene",
        "hero_title",
    ):
        assert cut_type in VideoCompose._REMOTION_SCENE_TYPES
        assert cut_type in VideoCompose._REMOTION_COMPONENTS


def test_scene_types_and_components_agree():
    assert set(VideoCompose._REMOTION_COMPONENTS) == set(VideoCompose._REMOTION_SCENE_TYPES)


def test_get_info_advertises_real_components():
    info = VideoCompose().get_info()
    assert set(info["remotion_components"]) == set(VideoCompose._REMOTION_SCENE_TYPES)


def test_scene_types_match_explainer_dispatch():
    """The Python set must equal what Explainer.tsx's SceneRenderer dispatches on."""
    assert set(VideoCompose._REMOTION_SCENE_TYPES) == _dispatched_cut_types()
