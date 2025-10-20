"""
Build a NeuroForge project.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

import typer
import yaml

from neuroforge_cli.utils.config import get_project_config
from neuroforge_cli.utils.output import print_error, print_info, print_success, print_warning

app = typer.Typer(help="Build a NeuroForge project")


@app.callback(invoke_without_command=True)
def main(
    output_dir: str = typer.Option(
        "build", "--output", "-o", help="Output directory for build artifacts"
    ),
    clean: bool = typer.Option(
        False, "--clean", "-c", help="Clean output directory before building"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose output"
    ),
) -> None:
    """
    Build a NeuroForge project.
    """
    # Check if we're in a NeuroForge project
    if not os.path.exists("neuroforge.yaml"):
        print_error("Not a NeuroForge project directory. Run 'neuroforge init' first.")
        raise typer.Exit(1)

    # Get project config
    project_config = get_project_config()
    project_name = project_config.get("name", "unknown")
    project_version = project_config.get("version", "0.1.0")
    
    print_info(f"Building {project_name} v{project_version}...")
    
    # Create output directory
    output_path = Path(output_dir)
    if clean and output_path.exists():
        print_info(f"Cleaning output directory: {output_dir}")
        shutil.rmtree(output_path)
    
    output_path.mkdir(exist_ok=True, parents=True)
    
    # Collect components
    components = project_config.get("components", [])
    if not components:
        print_warning("No components found in project configuration.")
    
    # Copy source files
    src_path = Path("src")
    if src_path.exists():
        print_info("Copying source files...")
        dest_src_path = output_path / "src"
        dest_src_path.mkdir(exist_ok=True, parents=True)
        
        for item in src_path.glob("**/*"):
            if item.is_file() and not item.name.endswith(".pyc") and "__pycache__" not in str(item):
                rel_path = item.relative_to(src_path)
                dest_file = dest_src_path / rel_path
                dest_file.parent.mkdir(exist_ok=True, parents=True)
                shutil.copy2(item, dest_file)
                if verbose:
                    print_info(f"Copied: {item} -> {dest_file}")
    
    # Copy configuration files
    config_path = Path("config")
    if config_path.exists():
        print_info("Copying configuration files...")
        dest_config_path = output_path / "config"
        dest_config_path.mkdir(exist_ok=True, parents=True)
        
        for item in config_path.glob("**/*"):
            if item.is_file():
                rel_path = item.relative_to(config_path)
                dest_file = dest_config_path / rel_path
                dest_file.parent.mkdir(exist_ok=True, parents=True)
                shutil.copy2(item, dest_file)
                if verbose:
                    print_info(f"Copied: {item} -> {dest_file}")
    
    # Copy project configuration
    print_info("Creating build configuration...")
    build_config = {
        "name": project_name,
        "version": project_version,
        "description": project_config.get("description", ""),
        "components": components,
        "build_timestamp": str(os.path.getmtime("neuroforge.yaml")),
    }
    
    with open(output_path / "neuroforge.build.yaml", "w") as f:
        yaml.dump(build_config, f)
    
    # Create main.py if it doesn't exist
    main_py_path = output_path / "main.py"
    if not os.path.exists("main.py"):
        print_info("Creating main.py...")
        main_py_content = f"""#!/usr/bin/env python3
import os
import sys
import yaml
import importlib
from typing import Dict, Any, List

def load_config() -> Dict[str, Any]:
    config_path = os.path.join(os.path.dirname(__file__), "config", "config.yaml")
    if not os.path.exists(config_path):
        print(f"Error: Configuration file not found: {{config_path}}")
        sys.exit(1)
    
    with open(config_path, "r") as f:
        return yaml.safe_load(f)

def load_components(config: Dict[str, Any]) -> List[Any]:
    build_config_path = os.path.join(os.path.dirname(__file__), "neuroforge.build.yaml")
    if not os.path.exists(build_config_path):
        print(f"Error: Build configuration file not found: {{build_config_path}}")
        sys.exit(1)
    
    with open(build_config_path, "r") as f:
        build_config = yaml.safe_load(f)
    
    components = []
    for component_config in build_config.get("components", []):
        component_name = component_config.get("name")
        component_type = component_config.get("type")
        component_path = component_config.get("path")
        
        if not component_name or not component_path:
            continue
        
        try:
            module_path = component_path.replace("/", ".").replace(".py", "")
            module = importlib.import_module(module_path)
            
            class_name = component_name.capitalize()
            if component_type == "agent":
                class_name += "Agent"
            elif component_type == "service":
                class_name += "Service"
            
            component_class = getattr(module, class_name)
            component_instance = component_class(config.get(component_name, {{}}))
            components.append(component_instance)
            print(f"Loaded component: {{component_name}}")
        except Exception as e:
            print(f"Error loading component {{component_name}}: {{e}}")
    
    return components

def main():
    print("Starting {project_name} v{project_version}...")
    
    # Load configuration
    config = load_config()
    
    # Load components
    components = load_components(config)
    
    # Initialize components
    for component in components:
        if hasattr(component, "initialize"):
            component.initialize()
        elif hasattr(component, "start"):
            component.start()
    
    print("{project_name} started successfully.")
    
    try:
        # Keep the application running
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        print("Shutting down...")
        
        # Shutdown components
        for component in components:
            if hasattr(component, "shutdown"):
                component.shutdown()
            elif hasattr(component, "stop"):
                component.stop()
        
        print("{project_name} shut down successfully.")

if __name__ == "__main__":
    main()
"""
        
        with open(main_py_path, "w") as f:
            f.write(main_py_content)
    else:
        shutil.copy2("main.py", main_py_path)
    
    # Create requirements.txt if it doesn't exist in the build directory
    if os.path.exists("requirements.txt"):
        shutil.copy2("requirements.txt", output_path / "requirements.txt")
    
    # Create README.md if it doesn't exist in the build directory
    if os.path.exists("README.md"):
        shutil.copy2("README.md", output_path / "README.md")
    
    print_success(f"Build completed successfully: {output_dir}")
    print_info(f"To run the application, execute:")
    print_info(f"  cd {output_dir}")
    print_info(f"  python main.py")
