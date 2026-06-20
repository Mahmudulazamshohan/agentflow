"""Unit tests for codebase analysis tools."""

from __future__ import annotations

from pathlib import Path

from src.tools.codebase_analysis import (
    glob_files,
    grep_code,
    list_dir_tree,
    view_file_content,
)


def test_list_dir_tree(tmp_path: Path) -> None:
    # Create a dummy structure
    dir1 = tmp_path / "subdir"
    dir1.mkdir()
    (dir1 / "file1.py").write_text("print('hello')", encoding="utf-8")
    (dir1 / "file2.txt").write_text("text content", encoding="utf-8")
    (tmp_path / "root_file.md").write_text("readme", encoding="utf-8")

    tree = list_dir_tree.invoke({"directory_path": str(tmp_path)})
    assert "subdir/" in tree
    assert "file1.py" in tree
    assert "file2.txt" in tree
    assert "root_file.md" in tree


def test_glob_files(tmp_path: Path, monkeypatch) -> None:
    # Set current working dir mock to tmp_path
    monkeypatch.chdir(tmp_path)

    (tmp_path / "file1.py").write_text("x = 1", encoding="utf-8")
    (tmp_path / "file2.txt").write_text("y = 2", encoding="utf-8")

    # Match .py files
    matched = glob_files.invoke({"pattern": "*.py"})
    assert "file1.py" in matched
    assert "file2.txt" not in matched


def test_grep_code(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)

    (tmp_path / "file1.py").write_text("def my_awesome_function(): pass", encoding="utf-8")
    (tmp_path / "file2.txt").write_text("another text here", encoding="utf-8")

    results = grep_code.invoke({"query": "my_awesome_function"})
    assert "file1.py:1: def my_awesome_function(): pass" in results
    assert "file2.txt" not in results


def test_view_file_content(tmp_path: Path) -> None:
    test_file = tmp_path / "sample.py"
    test_file.write_text("line one\nline two\nline three", encoding="utf-8")

    # Read lines 2 to 3
    content = view_file_content.invoke(
        {"file_path": str(test_file), "start_line": 2, "end_line": 3}
    )
    assert "   2: line two" in content
    assert "   3: line three" in content
    assert "   1: line one" not in content


def test_tools_resolve_base_dir_from_context(tmp_path: Path, monkeypatch) -> None:
    from src.context import SwarmContext, set_current_context, reset_context

    # Create dummy file inside a mocked target folder
    target_dir = tmp_path / "TVremote"
    target_dir.mkdir()
    (target_dir / "docs").mkdir()
    (target_dir / "docs" / "ARCHITECTURE.md").write_text("TVremote architecture overview", encoding="utf-8")

    # Set swarm context with target dir in topic
    ctx = SwarmContext(topic=f"{target_dir} analysis all features")
    token = set_current_context(ctx)

    try:
        # view_file_content should locate it relative to target_dir even if we pass relative path
        content = view_file_content.invoke({"file_path": "docs/ARCHITECTURE.md"})
        assert "TVremote architecture overview" in content
    finally:
        reset_context(token)

