"""Tests for lib/corpus.py row-alignment invariants.

The corpus promises that row N in ``index.jsonl`` aligns with row N in
both ``.npy`` embedding matrices, and that ``_id_to_row`` maps every
clip_id to that shared row. These tests guard that invariant — in
particular against blank lines in the JSONL, which used to corrupt the
mapping (issue #2).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from lib.corpus import Corpus, ClipRecord, EMBED_DIM


def _record(n: int) -> ClipRecord:
    return ClipRecord(
        clip_id=f"src_{n}",
        source="src",
        source_id=str(n),
        source_url=f"http://example.com/{n}",
        local_path=f"clips/src_{n}.mp4",
    )


def _embedding(n: int) -> np.ndarray:
    """A distinct, L2-normalised one-hot vector for clip n."""
    vec = np.zeros(EMBED_DIM, dtype=np.float32)
    vec[n % EMBED_DIM] = 1.0
    return vec


def _build_corpus(tmp_path: Path, count: int) -> Corpus:
    corp = Corpus(tmp_path / "corpus")
    for n in range(count):
        corp.add(_record(n), _embedding(n), _embedding(n))
    corp.save()
    return corp


def test_load_aligns_rows_despite_blank_lines(tmp_path: Path) -> None:
    """A blank/whitespace line in index.jsonl must not shift the mapping."""
    _build_corpus(tmp_path, 3)
    index_path = tmp_path / "corpus" / "index.jsonl"

    # Inject blank + whitespace-only lines around the records, mimicking a
    # hand-edited or partially-written index file.
    rows = index_path.read_text(encoding="utf-8").splitlines()
    assert len(rows) == 3
    scrambled = [rows[0], "", rows[1], "   ", rows[2], ""]
    index_path.write_text("\n".join(scrambled) + "\n", encoding="utf-8")

    corp = Corpus(tmp_path / "corpus")
    corp.load()

    assert len(corp.records) == 3
    # Every clip_id maps to the record position, and that row of the
    # embedding matrix matches the embedding originally stored for it.
    for n in range(3):
        clip_id = f"src_{n}"
        row = corp._id_to_row[clip_id]
        assert corp.records[row].clip_id == clip_id
        assert corp.get(clip_id).clip_id == clip_id
        np.testing.assert_array_equal(corp.clip_embeddings[row], _embedding(n))
        np.testing.assert_array_equal(corp.tag_embeddings[row], _embedding(n))


def test_id_to_row_matches_record_index_after_load(tmp_path: Path) -> None:
    """Without blank lines, _id_to_row must equal the record index too."""
    _build_corpus(tmp_path, 4)

    corp = Corpus(tmp_path / "corpus")
    corp.load()

    for i, rec in enumerate(corp.records):
        assert corp._id_to_row[rec.clip_id] == i
