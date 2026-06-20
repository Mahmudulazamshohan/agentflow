"""Codebase analysis tools — directory tree, file globbing, pattern grepping, and file viewing."""

from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path

from langchain_core.tools import tool
from loguru import logger

from src.tools.registry import register_tool

# Folders to ignore globally in all operations
DEFAULT_EXCLUDES = {
    "node_modules",
    "__pycache__",
    ".git",
    ".venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".codex",
    ".agent",
    "agentflow.egg-info",
    "logs",
    "ui/node_modules",
}


def _get_base_dir() -> Path:
    """Resolve the active codebase root directory from the swarm context topic."""
    from src.context import get_current_context
    ctx = get_current_context()
    topic = ctx.topic.strip()

    if not topic:
        return Path(".").resolve()

    # Check if the whole topic is a valid path
    path = Path(topic)
    if path.exists() and path.is_dir():
        return path.resolve()

    # Split by whitespace to see if any segment is a directory (e.g. "/Users/shohan/TVremote/ analysis features")
    # First check prefix sequence of words
    parts = topic.split()
    for i in range(len(parts), 0, -1):
        candidate_str = " ".join(parts[:i])
        candidate_str = candidate_str.strip("'\"`,;")
        candidate = Path(candidate_str)
        if candidate.exists() and candidate.is_dir():
            return candidate.resolve()

    # Search anywhere in the topic for a word that is a directory
    for part in parts:
        candidate_str = part.strip("'\"`,;")
        candidate = Path(candidate_str)
        if candidate.exists() and candidate.is_dir():
            return candidate.resolve()

    return Path(".").resolve()


def _should_exclude(path: Path, root_dir: Path) -> bool:
    """Check if the path should be excluded based on DEFAULT_EXCLUDES."""
    try:
        rel_path = path.relative_to(root_dir)
    except ValueError:
        rel_path = path

    parts = rel_path.parts
    for exc in DEFAULT_EXCLUDES:
        if exc in parts or (len(parts) > 0 and parts[0] == exc):
            return True
    return False


@tool("list_dir_tree")
def list_dir_tree(directory_path: str = ".", depth: int = 3) -> str:
    """List the contents of a directory in a tree-like structure.

    Args:
        directory_path: The directory path to list (defaults to ".").
        depth: The maximum depth to recurse (default is 3).

    Returns:
        A formatted tree string showing the directory structure.
    """
    logger.info("[list_dir_tree] directory_path: {!r}, depth: {}", directory_path, depth)

    base_dir = _get_base_dir()
    path = Path(directory_path)
    if not path.is_absolute():
        path = base_dir / path

    root = path.resolve()
    if not root.exists() or not root.is_dir():
        return f"Directory '{directory_path}' (resolved to '{root}') does not exist or is not a directory."

    lines = [f"{root.name}/"]

    def _build_tree(dir_path: Path, current_depth: int, prefix: str = "") -> None:
        if current_depth > depth:
            return

        try:
            items = sorted(list(dir_path.iterdir()), key=lambda x: (not x.is_dir(), x.name.lower()))
        except PermissionError:
            lines.append(f"{prefix}└── [Permission Denied]")
            return

        filtered_items = [item for item in items if not _should_exclude(item, root)]

        for i, item in enumerate(filtered_items):
            is_last = i == len(filtered_items) - 1
            connector = "└── " if is_last else "├── "

            if item.is_dir():
                lines.append(f"{prefix}{connector}{item.name}/")
                new_prefix = prefix + ("    " if is_last else "│   ")
                _build_tree(item, current_depth + 1, new_prefix)
            else:
                lines.append(f"{prefix}{connector}{item.name}")

    _build_tree(root, 1)
    return "\n".join(lines)


@tool("glob_files")
def glob_files(pattern: str) -> str:
    """Find files in the workspace matching a glob pattern (e.g. 'src/**/*.py' or '**/*.json').

    Args:
        pattern: The glob pattern to match against file paths.

    Returns:
        A list of relative file paths matching the pattern, separated by newlines.
    """
    logger.info("[glob_files] pattern: {!r}", pattern)
    root = _get_base_dir()
    matches = []

    for dirpath, dirnames, filenames in os.walk(root):
        dir_path = Path(dirpath)
        if _should_exclude(dir_path, root):
            dirnames[:] = []
            continue

        for filename in filenames:
            file_path = dir_path / filename
            if _should_exclude(file_path, root):
                continue

            try:
                rel_path = file_path.relative_to(root)
            except ValueError:
                rel_path = file_path

            rel_str = str(rel_path)
            if fnmatch.fnmatch(rel_str, pattern) or fnmatch.fnmatch(filename, pattern):
                matches.append(rel_str)

    if not matches:
        return f"No files matched pattern: {pattern}"

    return "\n".join(sorted(matches))


@tool("grep_code")
def grep_code(query: str, glob_pattern: str = "*", files_only: bool = False) -> str:
    """Search for a text query/substring or regex inside files.

    Args:
        query: The string or pattern to search for in files.
        glob_pattern: The glob pattern to filter which files to search (e.g. '*.py').
        files_only: If True, return only file paths that contain the match (no line details).

    Returns:
        Matching lines with line numbers and file paths, or just file paths if files_only=True.
    """
    logger.info("[grep_code] query: {!r}, glob_pattern: {!r}, files_only: {}", query, glob_pattern, files_only)
    root = _get_base_dir()
    matches: list[str] = []
    matched_files: list[str] = []
    _MAX_GREP_RESULTS = 200

    try:
        search_regex = re.compile(query, re.IGNORECASE)
    except re.error:
        search_regex = None

    for dirpath, dirnames, filenames in os.walk(root):
        dir_path = Path(dirpath)
        if _should_exclude(dir_path, root):
            dirnames[:] = []
            continue

        for filename in filenames:
            file_path = dir_path / filename
            if _should_exclude(file_path, root):
                continue

            if not fnmatch.fnmatch(filename, glob_pattern):
                continue

            try:
                rel_path = file_path.relative_to(root)
            except ValueError:
                rel_path = file_path

            file_has_match = False
            try:
                with open(file_path, encoding="utf-8", errors="ignore") as f:
                    for line_num, line in enumerate(f, 1):
                        matched = False
                        if search_regex:
                            if search_regex.search(line):
                                matched = True
                        else:
                            if query.lower() in line.lower():
                                matched = True

                        if matched:
                            file_has_match = True
                            if not files_only:
                                clean_line = line.strip()
                                matches.append(f"{rel_path}:{line_num}: {clean_line}")
                                if len(matches) >= _MAX_GREP_RESULTS:
                                    break
            except Exception as e:
                logger.warning("Failed to search file {}: {}", file_path, e)

            if file_has_match and files_only:
                matched_files.append(str(rel_path))
                if len(matched_files) >= _MAX_GREP_RESULTS:
                    break

            if not files_only and len(matches) >= _MAX_GREP_RESULTS:
                break

        if files_only and len(matched_files) >= _MAX_GREP_RESULTS:
            break
        if not files_only and len(matches) >= _MAX_GREP_RESULTS:
            break

    if files_only:
        if not matched_files:
            return f"No files containing '{query}' matched pattern '{glob_pattern}'."
        result_str = "\n".join(sorted(matched_files))
        if len(matched_files) >= _MAX_GREP_RESULTS:
            result_str += f"\n\n... (capped at {_MAX_GREP_RESULTS} files)"
        return result_str

    if not matches:
        return f"No occurrences of '{query}' found matching pattern '{glob_pattern}'."

    result_str = "\n".join(matches)
    if len(matches) >= _MAX_GREP_RESULTS:
        result_str += f"\n\n... (capped at {_MAX_GREP_RESULTS} results)"
    return result_str


@tool("view_file_content")
def view_file_content(file_path: str, start_line: int = 1, end_line: int = 200) -> str:
    """View contents of a file with line numbers (capped at 200 lines).

    Args:
        file_path: Relative or absolute path to the file.
        start_line: First line to read (1-indexed, default: 1).
        end_line: Last line to read (inclusive, default: 200).

    Returns:
        The file contents with line numbers, or an error message.
    """
    logger.info("[view_file_content] file_path: {!r}, range: {}-{}", file_path, start_line, end_line)

    base_dir = _get_base_dir()
    path = Path(file_path)
    if not path.is_absolute():
        path = base_dir / path

    path = path.resolve()
    if not path.exists():
        return f"File '{file_path}' (resolved to '{path}') does not exist."
    if path.is_dir():
        return f"'{file_path}' is a directory, not a file."

    if end_line - start_line > 200:
        end_line = start_line + 200

    lines = []
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for idx, line in enumerate(f, 1):
                if idx >= start_line and idx <= end_line:
                    lines.append(f"{idx:4d}: {line.rstrip()}")
                elif idx > end_line:
                    break
    except Exception as exc:
        return f"Error reading file '{file_path}': {exc}"

    if not lines:
        return f"File '{file_path}' is empty or has no lines in range {start_line}-{end_line}."

    return "\n".join(lines)


# Register all tools
register_tool(list_dir_tree)
register_tool(glob_files)
register_tool(grep_code)
register_tool(view_file_content)
