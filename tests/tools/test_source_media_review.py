"""Tests for lib/source_media_review.py provenance contract.

The module's contract (and docstring) is explicit: "Never claim a file was
reviewed unless a real probe ran." These tests pin that behavior so a probe
failure can never again be reported as ``reviewed: True``. They avoid the
network and any real ffprobe/PIL dependency by injecting a fake tool registry
and pointing at tiny on-disk fixture files.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from lib.source_media_review import review_source_media
from schemas.artifacts import validate_artifact


class _NullRegistry:
    """A registry whose tools are all absent, forcing the probe fallbacks."""

    def get(self, _name: str) -> Any:
        return None


def _write(path: Path, data: bytes = b"not a real media file") -> Path:
    path.write_bytes(data)
    return path


def test_probe_failure_does_not_claim_reviewed(tmp_path: Path) -> None:
    # A .mp4 with garbage bytes: ffprobe (if present) returns non-zero / no
    # data, and no analysis tools are available, so the probe produces nothing.
    bad_video = _write(tmp_path / "broken.mp4")

    result = review_source_media([bad_video], context={}, tool_registry=_NullRegistry())

    assert len(result["files"]) == 1
    entry = result["files"][0]
    assert entry["technical_probe"] == {}, "no probe data should have been produced"
    assert entry["reviewed"] is False, "must not claim reviewed when the probe failed"
    assert entry["probe_failed"] is True, "probe_failed flag must be surfaced"

    # The artifact must still validate against the schema.
    validate_artifact("source_media_review", result)


def test_real_image_probe_marks_reviewed(tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    from PIL import Image

    img_path = tmp_path / "real.png"
    Image.new("RGB", (800, 600), "blue").save(img_path)

    result = review_source_media([img_path], context={}, tool_registry=_NullRegistry())

    entry = result["files"][0]
    assert entry["reviewed"] is True
    assert "probe_failed" not in entry
    assert entry["technical_probe"].get("resolution") == "800x600"
    validate_artifact("source_media_review", result)
