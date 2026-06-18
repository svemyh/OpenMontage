"""Shared helpers for safely escaping values embedded in FFmpeg filtergraphs.

FFmpeg filtergraph strings are parsed in multiple levels (filter/option
separators ``: , ; [ ]`` and single-quoted tokens), and some filters apply a
further round of expansion to their arguments (``drawtext`` expands ``%{...}``
and treats ``\\`` specially). Building these strings with naive
``str.replace`` calls escapes too few characters, which both breaks renders on
perfectly legal input (titles with apostrophes, paths with quotes) and lets a
crafted filename inject arbitrary filters.

These helpers centralize the escaping so every call site is consistent and
correct. See https://ffmpeg.org/ffmpeg-filters.html#Notes-on-filtergraph-escaping
"""

from __future__ import annotations

import re

# Characters allowed inside an ASS ``force_style`` value. Everything else is
# stripped so a style value can never carry the ASS field delimiters (``'`` and
# ``,``) or otherwise escape its token.
_FORCE_STYLE_ALLOWED = re.compile(r"[^A-Za-z0-9 &#.@=-]")


def escape_drawtext(text: str) -> str:
    """Escape ``text`` for use inside a single-quoted ``drawtext`` ``text=`` token.

    The caller is expected to wrap the result in single quotes, e.g.
    ``f"drawtext=text='{escape_drawtext(title)}'"``. Handles the ``drawtext``
    expansion characters (``\\`` and ``%``) as well as single quotes, which are
    emitted as the ``'\\''`` close-escape-reopen sequence so the surrounding
    quotes stay balanced.
    """
    text = str(text)
    # drawtext expansion level: literal backslash, then guard against %{...}.
    text = text.replace("\\", "\\\\")
    text = text.replace("%", "\\%")
    # Filtergraph level: a single quote must close the quoted token, emit a
    # literal quote, and reopen it.
    text = text.replace("'", "'\\''")
    return text


def escape_filter_path(path: str) -> str:
    """Escape a filesystem path for a single-quoted filter option value.

    Used for the ``subtitles='...'`` filter. The caller wraps the result in
    single quotes. Normalizes Windows separators, neutralizes single quotes via
    the ``'\\''`` sequence, and escapes the drive-letter/option-separator colon.
    """
    p = str(path).replace("\\", "/")
    p = p.replace("'", "'\\''")
    p = p.replace(":", "\\:")
    return p


def escape_concat_path(path: str) -> str:
    """Escape a path for a single-quoted line in an FFmpeg concat-demuxer list.

    Concat list lines look like ``file 'path'``; the caller supplies the
    surrounding ``file '...'``. Normalizes separators and neutralizes single
    quotes so a path containing ``'`` cannot break the list.
    """
    p = str(path).replace("\\", "/")
    p = p.replace("'", "'\\''")
    return p


def sanitize_force_style_value(value: object) -> str:
    """Strip characters from an ASS ``force_style`` value that could break out.

    Removes anything outside ``[A-Za-z0-9 &#.@=-]`` so a style value can never
    contain the ASS delimiters ``'`` or ``,`` (or other filtergraph-special
    characters) and inject into the surrounding ``force_style='...'`` token.
    """
    return _FORCE_STYLE_ALLOWED.sub("", str(value))
