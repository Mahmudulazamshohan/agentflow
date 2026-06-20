"""Manually exercise every registered tool and report PASS/FAIL.

Run: python scripts/manual_tool_check.py
"""

from __future__ import annotations

import asyncio
import json
import sys

from src.context import SwarmContext, set_current_context
from src.memory.provider import get_memory_store
from src.tools.registry import TOOL_REGISTRY, discover_tools

REPO = "/Users/mahmudulazamshohan/Shohan/agentflow"

# tool name -> kwargs to invoke it with. Network tools use small, stable targets.
CASES: dict[str, dict] = {
    # codebase analysis (resolve base dir from context topic = REPO)
    "list_dir_tree": {"directory_path": "src/tools", "depth": 1},
    "glob_files": {"pattern": "src/tools/*.py"},
    "grep_code": {"query": "register_tool", "glob_pattern": "*.py"},
    "view_file_content": {"file_path": "src/tools/cache.py", "start_line": 1, "end_line": 15},
    # writer validators (pure)
    "format_markdown_reference": {"title": "LangGraph", "url": "https://x.com", "description": "docs"},
    "check_section_depth": {"section_title": "References", "content": "https://a.com https://b.com https://c.com"},
    "verify_knowledge_base_json": {"json_str": json.dumps({"title": "t", "sections": []})},
    "check_feature_depth": {"feature_name": "f", "feature_json": json.dumps({"description": "x"})},
    # critic
    "list_tools": {},
    "compare_knowledge_bases": {
        "current_kb_json": json.dumps({"title": "a", "sections": [{"title": "Overview", "content": "hi"}]}),
        "reference_kb_json": json.dumps({"title": "b", "sections": [{"title": "Overview", "content": "yo yo"}]}),
    },
    # skill
    "load_skill": {"skill_name": "list"},
    # memory (needs store in context)
    "save_memory": {"key": "stack", "content": "agentflow uses pgvector"},
    "recall_memory": {"query": "pgvector", "limit": 3},
    # network — web
    "web_search": {"query": "python asyncio gather"},
    "fetch_url": {"url": "https://example.com"},
    "fetch_url_batch": {"urls": ["https://example.com"]},
    "fetch_url_page": {"url": "https://example.com", "page": 0},
    "extract_structured_data": {"url": "https://example.com", "extract": ["headers", "links", "metadata"]},
}


async def main() -> int:
    discover_tools(mcp_servers=None, memory_enabled=True)

    ctx = SwarmContext(
        run_id="manual-check",
        topic=REPO,
        agent_name="manual",
        user_id="tester",
        store=get_memory_store(),
        metadata={},
    )
    set_current_context(ctx)

    names = sorted(TOOL_REGISTRY)
    print(f"Registered tools: {len(names)}\n")

    passed, failed, skipped = 0, 0, 0
    for name in names:
        tool = TOOL_REGISTRY[name]
        if name not in CASES:
            print(f"  SKIP  {name}  (no test case)")
            skipped += 1
            continue
        try:
            result = await tool.ainvoke(CASES[name])
            text = str(result).replace("\n", " ").strip()
            ok = not text.lower().lstrip().startswith(("error", "search error", "fetch error", "invalid"))
            tag = "PASS " if ok else "WARN "
            passed += ok
            failed += not ok
            print(f"  {tag} {name}  ->  {text[:110]}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL  {name}  ->  {type(exc).__name__}: {exc}")

    print(f"\nPASS={passed}  FAIL/WARN={failed}  SKIP={skipped}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
