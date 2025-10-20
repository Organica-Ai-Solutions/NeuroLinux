"""
Output utilities for NeuroForge CLI.
"""

from typing import Any, Dict, List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()


def print_info(message: str) -> None:
    """
    Print information message.
    """
    console.print(f"[blue]INFO:[/blue] {message}")


def print_success(message: str) -> None:
    """
    Print success message.
    """
    console.print(f"[green]SUCCESS:[/green] {message}")


def print_warning(message: str) -> None:
    """
    Print warning message.
    """
    console.print(f"[yellow]WARNING:[/yellow] {message}")


def print_error(message: str) -> None:
    """
    Print error message.
    """
    console.print(f"[red]ERROR:[/red] {message}")


def print_table(
    data: List[Dict[str, Any]],
    columns: Optional[List[str]] = None,
    title: Optional[str] = None,
) -> None:
    """
    Print data as a table.
    """
    if not data:
        console.print("[italic]No data to display[/italic]")
        return

    if columns is None:
        columns = list(data[0].keys())

    table = Table(title=title)

    for column in columns:
        table.add_column(column)

    for row in data:
        table.add_row(*[str(row.get(column, "")) for column in columns])

    console.print(table)


def print_panel(
    content: str,
    title: Optional[str] = None,
    border_style: str = "blue",
) -> None:
    """
    Print content in a panel.
    """
    panel = Panel(content, title=title, border_style=border_style)
    console.print(panel)


def print_progress(
    message: str,
    total: int,
    completed: int,
    status: str = "in_progress",
) -> None:
    """
    Print progress message.
    """
    percentage = int(completed / total * 100) if total > 0 else 0
    status_color = {
        "in_progress": "blue",
        "success": "green",
        "error": "red",
    }.get(status, "blue")

    progress_bar = f"[{status_color}]"
    progress_bar += "=" * (percentage // 5)
    progress_bar += " " * (20 - (percentage // 5))
    progress_bar += f"[/{status_color}]"

    console.print(
        f"{message}: {progress_bar} {percentage}% ({completed}/{total})"
    )
