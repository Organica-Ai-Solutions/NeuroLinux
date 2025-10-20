#!/usr/bin/env python3
"""
Main entry point for the NeuroForge CLI.
"""

import os
import sys
from typing import List, Optional

import typer
from rich.console import Console

from neuroforge_cli import __version__
from neuroforge_cli.commands import (
    build,
    config,
    create,
    device,
    deploy,
    generate,
    init,
    lint,
    test,
)
from neuroforge_cli.utils.config import load_config
from neuroforge_cli.utils.output import print_error, print_info, print_success

app = typer.Typer(
    help="NeuroForge CLI - Command-line interface for NeuroForge SDK",
    add_completion=True,
)

# Register command groups
app.add_typer(init.app, name="init")
app.add_typer(create.app, name="create")
app.add_typer(build.app, name="build")
app.add_typer(deploy.app, name="deploy")
app.add_typer(device.app, name="device")
app.add_typer(generate.app, name="generate")
app.add_typer(config.app, name="config")
app.add_typer(lint.app, name="lint")
app.add_typer(test.app, name="test")

console = Console()


@app.callback()
def callback() -> None:
    """
    NeuroForge CLI - Command-line interface for NeuroForge SDK
    """
    # Load configuration
    try:
        load_config()
    except Exception as e:
        print_error(f"Error loading configuration: {e}")
        sys.exit(1)


@app.command()
def version() -> None:
    """
    Show the version of NeuroForge CLI.
    """
    print_info(f"NeuroForge CLI version: {__version__}")


@app.command()
def clean(
    force: bool = typer.Option(
        False, "--force", "-f", help="Force clean without confirmation"
    )
) -> None:
    """
    Clean build artifacts.
    """
    if not os.path.exists("build"):
        print_info("No build artifacts found.")
        return

    if not force:
        confirm = typer.confirm("Are you sure you want to clean build artifacts?")
        if not confirm:
            print_info("Operation cancelled.")
            return

    try:
        import shutil

        shutil.rmtree("build")
        print_success("Build artifacts cleaned successfully.")
    except Exception as e:
        print_error(f"Error cleaning build artifacts: {e}")
        sys.exit(1)


@app.command()
def status(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed status")
) -> None:
    """
    Show the status of the current project.
    """
    if not os.path.exists("neuroforge.yaml"):
        print_error("Not a NeuroForge project directory.")
        sys.exit(1)

    try:
        import yaml

        with open("neuroforge.yaml", "r") as f:
            project_config = yaml.safe_load(f)

        print_info("Project Status:")
        print_info(f"  Name: {project_config.get('name', 'Unknown')}")
        print_info(f"  Version: {project_config.get('version', 'Unknown')}")

        if verbose:
            console.print("\n[bold]Components:[/bold]")
            components = project_config.get("components", [])
            if components:
                for component in components:
                    console.print(f"  - {component.get('name', 'Unknown')}")
            else:
                console.print("  No components found.")

            console.print("\n[bold]Dependencies:[/bold]")
            dependencies = project_config.get("dependencies", [])
            if dependencies:
                for dependency in dependencies:
                    console.print(f"  - {dependency}")
            else:
                console.print("  No dependencies found.")

    except Exception as e:
        print_error(f"Error reading project configuration: {e}")
        sys.exit(1)


if __name__ == "__main__":
    app()
