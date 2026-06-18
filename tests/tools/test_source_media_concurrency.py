"""Concurrency tests for the source-media probing fan-out and the CLIP
model lazy-load singleton (GitHub issue #12).

Two behaviours are pinned here:

1. ``lib.source_media_review.review_source_media`` probes files across a
   bounded thread pool but reassembles results in **input order**, so the
   artifact is deterministic regardless of probe completion order.
2. ``lib.clip_embedder._load`` is guarded by a lock with double-checked
   locking, so concurrent callers load the 350 MB weights exactly once.

Neither test requires torch, transformers, ffprobe, or PIL — the heavy
dependencies are faked so the tests run anywhere.
"""
from __future__ import annotations

import sys
import threading
import types
from pathlib import Path

import lib.source_media_review as smr


# ----------------------------------------------------------------------
# 1. Order-preserving parallel probe
# ----------------------------------------------------------------------


def test_review_source_media_preserves_input_order(tmp_path, monkeypatch):
    """Even when per-file probes finish out of order, the reviewed_files
    list must follow the input order."""
    # Create image files i00..i09 — distinct names so we can check order.
    files = []
    for i in range(10):
        p = tmp_path / f"img_{i:02d}.png"
        p.write_bytes(b"not-a-real-png")
        files.append(p)

    # Make the probe sleep an amount that is *inversely* proportional to
    # the index, so later files finish first if ordering were by
    # completion. The implementation must re-sort by input index.
    import time

    def fake_probe_image(path: Path) -> dict:
        idx = int(path.stem.split("_")[1])
        time.sleep((10 - idx) * 0.005)
        return {"technical_probe": {"resolution": f"{idx}x{idx}"}, "quality_risks": []}

    monkeypatch.setattr(smr, "_probe_image", fake_probe_image)

    result = smr.review_source_media(files, context={}, tool_registry=None)

    got_order = [Path(f["path"]).name for f in result["files"]]
    assert got_order == [f.name for f in files]
    # Spot-check the per-file payload survived the fan-out.
    assert result["files"][3]["technical_probe"]["resolution"] == "3x3"


def test_review_source_media_skips_missing_and_unknown(tmp_path, monkeypatch):
    """Skipped files (missing / unrecognized) drop out without shifting
    the order of the survivors."""
    good_a = tmp_path / "a.png"
    good_a.write_bytes(b"x")
    missing = tmp_path / "gone.png"  # never created
    unknown = tmp_path / "notes.txt"
    unknown.write_bytes(b"x")
    good_b = tmp_path / "b.png"
    good_b.write_bytes(b"x")

    monkeypatch.setattr(
        smr,
        "_probe_image",
        lambda path: {"technical_probe": {}, "quality_risks": []},
    )

    result = smr.review_source_media(
        [good_a, missing, unknown, good_b], context={}, tool_registry=None
    )
    names = [Path(f["path"]).name for f in result["files"]]
    assert names == ["a.png", "b.png"]


def test_review_source_media_empty_input(monkeypatch):
    result = smr.review_source_media([], context={}, tool_registry=None)
    assert result["files"] == []
    assert "No user-supplied media files" in result["summary"]


# ----------------------------------------------------------------------
# 2. Thread-safe CLIP lazy load
# ----------------------------------------------------------------------


def test_clip_load_is_single_flight_under_concurrency(monkeypatch):
    """Many threads hitting a cold ``_load`` must trigger exactly one
    weight load thanks to the lock + double-checked guard."""
    import lib.clip_embedder as ce

    load_calls = {"count": 0}
    call_lock = threading.Lock()

    class _FakeModel:
        def to(self, _device):
            return self

        def eval(self):
            return self

    class _FakeCLIPModel:
        @staticmethod
        def from_pretrained(_model_id):
            with call_lock:
                load_calls["count"] += 1
            # Simulate the slow 350 MB load so threads genuinely overlap.
            import time

            time.sleep(0.02)
            return _FakeModel()

    class _FakeProcessor:
        @staticmethod
        def from_pretrained(_model_id):
            return object()

    fake_torch = types.ModuleType("torch")
    fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)

    fake_transformers = types.ModuleType("transformers")
    fake_transformers.CLIPModel = _FakeCLIPModel
    fake_transformers.CLIPProcessor = _FakeProcessor

    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)

    # Force a cold start.
    monkeypatch.setattr(ce, "_MODEL", None)
    monkeypatch.setattr(ce, "_PROCESSOR", None)

    barrier = threading.Barrier(8)

    def worker():
        # Line all threads up so they race on the cold guard together.
        barrier.wait()
        ce._load()

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert load_calls["count"] == 1
    assert ce._MODEL is not None

    # Reset so we don't leak the fake model into other tests.
    ce._MODEL = None
    ce._PROCESSOR = None
