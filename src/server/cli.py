"""CLI command to start the Socket.IO server."""

from __future__ import annotations

import typer

server_app = typer.Typer(help="Visualization server commands")


@server_app.command("start")
def start(
    host: str = typer.Option("0.0.0.0", help="Bind host"),
    port: int = typer.Option(4000, help="Bind port"),
    reload: bool = typer.Option(False, help="Enable auto-reload for development"),
) -> None:
    """Start the Socket.IO visualization server."""
    import uvicorn

    uvicorn.run(
        "src.server.server:app",
        host=host,
        port=port,
        reload=reload,
        reload_excludes=[".venv", "*.pyc", "__pycache__"],
        log_level="info",
    )


if __name__ == "__main__":
    server_app()
