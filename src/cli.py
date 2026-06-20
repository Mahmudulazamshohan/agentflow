"""Agentflow CLI — Typer application with Rich progress and LangGraph streaming."""

from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path

import typer
from loguru import logger
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from src.config import SwarmConfig

app = typer.Typer(
    name="agentflow",
    help="Local multi-agent knowledge-base generator powered by Ollama.",
    no_args_is_help=True,
)
console = Console()

_AGENT_LABELS: dict[str, str] = {
    "researcher": "[cyan]Researcher[/] — gathering facts & sources",
    "writer": "[green]Writer[/] — composing final knowledge base",
}

_EXIT_CONFIG = 1
_EXIT_OLLAMA = 2
_EXIT_CONFLICT = 3
_EXIT_SIGINT = 130


def _setup_logging(verbose: bool) -> None:
    logger.remove()
    level = "DEBUG" if verbose else "INFO"
    logger.add(
        sys.stderr,
        level=level,
        format="<green>{time:HH:mm:ss}</green> | <level>{level:<8}</level> | <cyan>{module}</cyan> — {message}",  # noqa: E501
        colorize=True,
    )


def _slug(topic: str) -> str:
    text = topic.lower()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    return re.sub(r"[\s-]+", "-", text).strip("-") or "topic"


def _print_dry_run(cfg: SwarmConfig, topics: list[str]) -> None:
    console.rule("[bold]Dry Run — Resolved Config[/]")
    console.print(f"  Provider : {cfg.provider}")
    console.print(f"  Model    : {cfg.model.name}")
    console.print(f"  Output   : {cfg.output.dir}")
    console.print()
    console.print("[bold]Planned output paths:[/]")
    out_dir = Path(cfg.output.dir)
    for topic in topics:
        console.print(f"  → {out_dir / _slug(topic)}.md")


@app.command()
def generate(
    topics: list[str] = typer.Argument(  # noqa: B008
        ..., help="One or more topics to generate knowledge bases for"
    ),
    model: str | None = typer.Option(
        None, "--model", "-m", help="Override model (e.g. llama3.2:3b)"
    ),
    output_dir: str | None = typer.Option(
        None, "--output-dir", "-o", help="Override output directory"
    ),
    config: str | None = typer.Option(None, "--config", "-c", help="Path to agentflow.yaml"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing output files"),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Print resolved config and planned paths; no HTTP calls"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
) -> None:
    """Generate markdown knowledge-base files for one or more TOPICS."""
    _setup_logging(verbose)

    try:
        from src.config import load_config

        cfg = load_config(config)
    except Exception as exc:
        console.print(f"[red]Config error:[/] {exc}")
        raise typer.Exit(_EXIT_CONFIG) from exc

    if model:
        cfg.model.name = model
    from src.ollama_utils import resolve_model_name
    cfg.model.name = resolve_model_name(cfg)
    if output_dir:
        cfg.output.dir = output_dir
    if force:
        cfg.output.force = True


    if dry_run:
        _print_dry_run(cfg, topics)
        raise typer.Exit(0)

    try:
        asyncio.run(_async_generate(cfg, topics, verbose))
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted.[/]")
        raise typer.Exit(_EXIT_SIGINT) from None
    except SystemExit as exc:
        raise typer.Exit(int(str(exc.code)) if exc.code is not None else 1) from exc
    except Exception as exc:
        console.print(f"[red]Error:[/] {exc}")
        raise typer.Exit(1) from exc


async def _async_generate(cfg: SwarmConfig, topics: list[str], verbose: bool) -> None:
    from contextlib import AsyncExitStack
    from src import container
    from src.database.checkpointer import get_checkpointer
    from src.memory.provider import lifespan_memory_store
    from src.orchestrator import FileConflictError

    async with AsyncExitStack() as stack:
        await stack.enter_async_context(get_checkpointer())
        await stack.enter_async_context(lifespan_memory_store(cfg))

        orch = container.build(config=cfg)
        try:
            for topic in topics:
                console.rule(f"[bold]{topic}[/]")
                output_path: str | None = None

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    TimeElapsedColumn(),
                    console=console,
                    transient=not verbose,
                ) as progress:
                    task_id = progress.add_task("Initialising pipeline…", total=None)

                    try:
                        async for node_name, partial in orch.stream_topic(topic):
                            if node_name == "__done__":
                                output_path = str(partial.get("output_path", ""))
                            else:
                                label = _AGENT_LABELS.get(node_name, node_name)
                                progress.update(task_id, description=label)

                    except FileConflictError as exc:
                        console.print(f"[red]File conflict:[/] {exc}  Use --force to overwrite.")
                        raise SystemExit(_EXIT_CONFLICT) from exc
                    except RuntimeError as exc:
                        console.print(f"[red]Pipeline error:[/] {exc}")
                        raise SystemExit(1) from exc

                if output_path:
                    console.print(f"[green]✓[/] {output_path}")
        finally:
            await orch.close()


@app.command("list-models")
def list_models(
    config: str | None = typer.Option(None, "--config", "-c", help="Path to config YAML"),
) -> None:
    """List models available on the configured backend."""
    try:
        from src.config import load_config

        cfg = load_config(config)
    except Exception as exc:
        console.print(f"[red]Config error:[/] {exc}")
        raise typer.Exit(_EXIT_CONFIG) from exc

    try:
        asyncio.run(_async_list_models(cfg))
    except SystemExit:
        raise
    except Exception as exc:
        console.print(f"[red]Error:[/] {exc}")
        raise typer.Exit(_EXIT_OLLAMA) from exc


async def _async_list_models(cfg: SwarmConfig) -> None:
    from src.ollama_utils import ollama_health_check, ollama_list_models

    base_url: str = cfg.ollama.base_url
    alive = await ollama_health_check(base_url)
    if not alive:
        console.print(f"[red]Ollama unreachable at {base_url}[/]")
        console.print("Start it with:  [bold]ollama serve[/]")
        raise SystemExit(_EXIT_OLLAMA)

    models = await ollama_list_models(base_url)
    table = Table(title="Available Models", show_header=True, header_style="bold")
    table.add_column("Name", style="cyan")
    table.add_column("Size", justify="right")
    table.add_column("Modified", style="dim")
    for m in models:
        size_str = f"{m.size_bytes / 1e9:.1f} GB" if m.size_bytes else "—"
        table.add_row(m.name, size_str, str(m.modified_at or "—"))
    console.print(table)


# ── Skills subcommands ─────────────────────────────────────────────────────────

skills_app = typer.Typer(help="Manage and inspect skills.")
app.add_typer(skills_app, name="skills")


@skills_app.command("list")
def skills_list(
    config: str | None = typer.Option(None, "--config", "-c", help="Path to config YAML"),
) -> None:
    """List all available skills."""
    from src.skills import discover_skills, list_skills

    discover_skills()
    skills = list_skills()
    if not skills:
        console.print("[yellow]No skills found.[/]")
        raise typer.Exit(0)

    table = Table(title="Available Skills", show_header=True, header_style="bold")
    table.add_column("Name", style="cyan")
    table.add_column("Description")
    table.add_column("Tags", style="dim")
    table.add_column("Tools", style="green")
    for s in skills:
        table.add_row(
            s["name"],
            s["description"],
            ", ".join(s["tags"]),
            ", ".join(s["tools"]) if s["tools"] else "—",
        )
    console.print(table)


@skills_app.command("show")
def skills_show(
    name: str = typer.Argument(..., help="Skill name to display"),
) -> None:
    """Show full details and prompt for a specific skill."""
    from src.skills import discover_skills, get_skill

    discover_skills()
    skill = get_skill(name)
    if skill is None:
        from src.skills import list_skills

        available = [s["name"] for s in list_skills()]
        console.print(f"[red]Skill '{name}' not found.[/]  Available: {available}")
        raise typer.Exit(1)

    console.rule(f"[bold cyan]{skill.name}[/]")
    console.print(f"[bold]Description:[/] {skill.description}")
    console.print(f"[bold]Tags:[/] {', '.join(skill.tags)}")
    console.print(f"[bold]Tools:[/] {', '.join(skill.tools) or '—'}")
    if skill.sub_skills:
        console.print(f"[bold]Sub-skills:[/] {', '.join(skill.sub_skills)}")
    console.print()
    console.rule("[bold]Prompt[/]")
    console.print(skill.prompt)


@skills_app.command("create")
def skills_create(
    name: str = typer.Argument(..., help="Skill slug (snake_case)"),
) -> None:
    """Scaffold a new skill directory with template skill.yaml."""
    from src.skills.registry import _DEFAULT_SKILLS_DIR

    skill_dir = _DEFAULT_SKILLS_DIR / name
    if skill_dir.exists():
        console.print(f"[red]Skill directory already exists:[/] {skill_dir}")
        raise typer.Exit(1)

    skill_dir.mkdir(parents=True)
    template = (
        f"name: {name}\n"
        f"description: TODO — describe what this skill does\n"
        f"tags: []\n"
        f"tools: []\n"
        f"prompt: |\n"
        f"  You are now operating in {name.upper().replace('_', ' ')} mode.\n"
        f"\n"
        f"  ## Objective\n"
        f"  TODO — describe the objective.\n"
        f"\n"
        f"  ## Guidelines\n"
        f"  - TODO\n"
    )
    (skill_dir / "skill.yaml").write_text(template)
    console.print(f"[green]✓[/] Created skill scaffold: {skill_dir}/skill.yaml")
    console.print("  Edit the file to customize your skill.")


@app.command()
def configure(
    output: Path = typer.Option(  # noqa: B008
        Path.home() / ".config" / "agentflow" / "config.yaml",  # noqa: B008
        "--output",
        "-o",
        help="Where to write the generated config file",
    ),
) -> None:
    """Interactive setup — write a starter agentflow.yaml config file."""
    if output.exists():
        overwrite = typer.confirm(f"{output} already exists. Overwrite?", default=False)
        if not overwrite:
            console.print("[yellow]Aborted.[/]")
            raise typer.Exit(0)

    model = typer.prompt("Default model", default="qwen3:27b")
    base_url = typer.prompt("Ollama base URL", default="http://localhost:11434")
    out_dir = typer.prompt("Output directory", default="./kb")
    content = (
        f"provider: ollama\n"
        f"\n"
        f"ollama:\n"
        f"  base_url: {base_url}\n"
        f"\n"
        f"# provider: openai\n"
        f"# openai:\n"
        f"#   api_key: sk-...\n"
        f"#   base_url: https://api.openai.com/v1\n"
        f"\n"
        f"model:\n"
        f"  name: {model}\n"
        f"  temperature: 0.3\n"
        f"\n"
        f"output:\n"
        f"  dir: {out_dir}\n"
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    console.print(f"[green]✓[/] Config written to {output}")
