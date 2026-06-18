"""Tests that all `.env` entry points share one parser (issue #10).

Historically there were three independent `.env` implementations:
`tools.base_tool._load_dotenv`, `ToolRegistry._load_dotenv`, and
`lib.env_loader.load_env`. They handled inline comments and quotes
differently, so a value like ``KEY=abc  # note`` parsed to ``abc`` via one
loader but ``abc  # note`` via another. Because the parsers all write into
``os.environ`` with first-writer-wins semantics, a tool's *availability* could
depend on which loader ran first.

These tests pin the fix: the two registry/tool wrappers now delegate to the
single shared ``lib.env_loader.load_env`` (python-dotenv), so parsing is
identical regardless of entry point.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

import lib.env_loader as env_loader
from lib.env_loader import load_env
from tools import base_tool
from tools.tool_registry import ToolRegistry


@pytest.fixture
def env_file(tmp_path: Path) -> Path:
    """Write a representative .env with inline-comment and quoted values."""
    content = (
        "OM_TEST_INLINE=abc  # trailing note\n"
        'OM_TEST_QUOTED="hello world"\n'
        "OM_TEST_PLAIN=plain\n"
    )
    (tmp_path / ".env").write_text(content, encoding="utf-8")
    return tmp_path


def _clear_test_vars() -> None:
    for key in ("OM_TEST_INLINE", "OM_TEST_QUOTED", "OM_TEST_PLAIN"):
        os.environ.pop(key, None)


def test_load_env_strips_inline_comments_and_quotes(env_file: Path) -> None:
    _clear_test_vars()
    try:
        load_env(project_root=env_file)
        # Inline comment after whitespace is stripped (python-dotenv policy).
        assert os.environ["OM_TEST_INLINE"] == "abc"
        # Surrounding quotes are removed.
        assert os.environ["OM_TEST_QUOTED"] == "hello world"
        assert os.environ["OM_TEST_PLAIN"] == "plain"
    finally:
        _clear_test_vars()


def test_wrappers_delegate_to_shared_loader(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both hand-rolled wrappers must route through lib.env_loader.load_env."""
    calls: list[str] = []

    def fake_load_env(project_root=None):  # noqa: ANN001 - test stub
        calls.append("called")

    monkeypatch.setattr(env_loader, "load_env", fake_load_env)

    base_tool._load_dotenv()
    ToolRegistry._load_dotenv()

    assert calls == ["called", "called"]


def test_all_entry_points_agree(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The two wrappers and load_env must produce identical os.environ values."""
    # Point the shared loader at our temp .env regardless of caller.
    real_load_env = env_loader.load_env
    monkeypatch.setattr(
        env_loader, "load_env", lambda project_root=None: real_load_env(env_file)
    )

    for invoke in (env_loader.load_env, base_tool._load_dotenv, ToolRegistry._load_dotenv):
        _clear_test_vars()
        invoke()
        assert os.environ["OM_TEST_INLINE"] == "abc"
        assert os.environ["OM_TEST_QUOTED"] == "hello world"
        assert os.environ["OM_TEST_PLAIN"] == "plain"

    _clear_test_vars()
