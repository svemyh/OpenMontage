"""Tests for the shared FFmpeg filtergraph escaping helpers (lib/ffmpeg_escape.py).

These are pure functions with no I/O — they verify that ordinary input
(titles with apostrophes, paths with quotes/colons) is escaped correctly and
that crafted input cannot break out of its single-quoted token and inject
extra filters (GitHub issue #3).
"""
from __future__ import annotations

from lib.ffmpeg_escape import (
    escape_concat_path,
    escape_drawtext,
    escape_filter_path,
    sanitize_force_style_value,
)


# ----------------------------------------------------------------------
# escape_drawtext
# ----------------------------------------------------------------------

def test_drawtext_plain_text_unchanged():
    assert escape_drawtext("Hello World") == "Hello World"


def test_drawtext_apostrophe_uses_close_escape_reopen():
    # "Nature's Math" must not terminate the surrounding text='...' token.
    assert escape_drawtext("Nature's Math") == "Nature'\\''s Math"


def test_drawtext_percent_is_escaped():
    # % drives drawtext's %{...} expansion; it must be neutralized.
    assert escape_drawtext("50% off") == "50\\% off"


def test_drawtext_backslash_is_doubled():
    assert escape_drawtext("a\\b") == "a\\\\b"


def test_drawtext_wrapped_value_has_balanced_quotes():
    # When the caller wraps the result in single quotes, every quote in the
    # output is part of a '\'' sequence, so the quotes stay balanced.
    wrapped = "'" + escape_drawtext("it's a '%' test") + "'"
    assert wrapped.count("'") % 2 == 0


# ----------------------------------------------------------------------
# escape_filter_path (subtitles='...')
# ----------------------------------------------------------------------

def test_filter_path_escapes_colon():
    assert escape_filter_path("C:\\Users\\subs.srt") == "C\\:/Users/subs.srt"


def test_filter_path_neutralizes_single_quote():
    # A subtitle filename with a quote (legal on Linux/macOS) is the injection
    # surface called out in the issue — it must not close the token.
    assert escape_filter_path("/tmp/Bob's/subs.srt") == "/tmp/Bob'\\''s/subs.srt"


def test_filter_path_quote_cannot_inject_filter():
    crafted = "/tmp/x'.srt':drawtext=text=pwned'"
    escaped = escape_filter_path(crafted)
    # No bare (unescaped) single quote remains: every "'" is part of "'\''".
    assert "'" in escaped
    assert escaped.replace("'\\''", "").count("'") == 0


# ----------------------------------------------------------------------
# escape_concat_path (concat demuxer "file '...'")
# ----------------------------------------------------------------------

def test_concat_path_normalizes_separators():
    assert escape_concat_path("C:\\clips\\a.mp4") == "C:/clips/a.mp4"


def test_concat_path_neutralizes_single_quote():
    assert escape_concat_path("/tmp/a'b.mp4") == "/tmp/a'\\''b.mp4"


# ----------------------------------------------------------------------
# sanitize_force_style_value
# ----------------------------------------------------------------------

def test_force_style_keeps_allowed_chars():
    assert sanitize_force_style_value("Segoe UI") == "Segoe UI"
    assert sanitize_force_style_value("&H00FFFFFF") == "&H00FFFFFF"


def test_force_style_strips_ass_delimiters():
    dirty = "Arial', Outline=999, x='y"
    cleaned = sanitize_force_style_value(dirty)
    assert "'" not in cleaned
    assert "," not in cleaned


def test_force_style_accepts_non_string():
    assert sanitize_force_style_value(28) == "28"
