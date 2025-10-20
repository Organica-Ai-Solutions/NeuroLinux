"""
Create components for a NeuroForge project.
"""

import os
from pathlib import Path
from typing import Optional

import typer
import yaml

from neuroforge_cli.utils.config import get_project_config
from neuroforge_cli.utils.output import print_error, print_info, print_success

app = typer.Typer(help="Create components for a NeuroForge project")


@app.callback(invoke_without_command=True)
def main(
    component_type: str = typer.Argument(
        ..., help="Type of component to create (component, agent, service, etc.)"
    ),
    name: str = typer.Argument(..., help="Name of the component"),
    description: Optional[str] = typer.Option(
        None, "--description", "-d", help="Description of the component"
    ),
) -> None:
    """
    Create a new component for a NeuroForge project.
    """
    # Check if we're in a NeuroForge project
    if not os.path.exists("neuroforge.yaml"):
        print_error("Not a NeuroForge project directory. Run 'neuroforge init' first.")
        raise typer.Exit(1)

    # Get project config
    project_config = get_project_config()
    
    # Create component directory
    component_dir = Path(f"src/{component_type}s")
    component_dir.mkdir(exist_ok=True, parents=True)
    
    # Create component file
    component_file = component_dir / f"{name}.py"
    
    if component_file.exists():
        if not typer.confirm(f"Component {name} already exists. Overwrite?"):
            print_info("Component creation cancelled.")
            return
    
    # Create component template based on type
    if component_type == "component":
        component_content = f"""from typing import Dict, Any

class {name.capitalize()}:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    def initialize(self) -> bool:
        print("Initializing {name} component")
        return True
    
    def run(self) -> None:
        print("Running {name} component")
    
    def shutdown(self) -> None:
        print("Shutting down {name} component")
"""
    elif component_type == "agent":
        component_content = f"""from typing import Dict, Any, List

class {name.capitalize()}Agent:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.running = False
    
    def initialize(self) -> bool:
        print("Initializing {name} agent")
        return True
    
    def process_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        print(f"Processing message: {{message}}")
        return {{"status": "processed", "result": "success"}}
    
    def get_capabilities(self) -> List[str]:
        return ["capability1", "capability2"]
    
    def start(self) -> None:
        self.running = True
        print("{name} agent started")
    
    def stop(self) -> None:
        self.running = False
        print("{name} agent stopped")
"""
    elif component_type == "service":
        component_content = f"""from typing import Dict, Any, Optional

class {name.capitalize()}Service:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.status = "stopped"
    
    def start(self) -> bool:
        print("Starting {name} service")
        self.status = "running"
        return True
    
    def stop(self) -> bool:
        print("Stopping {name} service")
        self.status = "stopped"
        return True
    
    def get_status(self) -> str:
        return self.status
    
    def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        print(f"Handling request: {{request}}")
        return {{"status": "success", "data": {{"message": "Request processed"}}}}
"""
    else:
        component_content = f"""from typing import Dict, Any

class {name.capitalize()}:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    def initialize(self) -> bool:
        print("Initializing {name}")
        return True
    
    def run(self) -> None:
        print("Running {name}")
    
    def shutdown(self) -> None:
        print("Shutting down {name}")
"""
    
    # Write component file
    with open(component_file, "w") as f:
        f.write(component_content)
    
    # Create component test file
    test_dir = Path("tests") / component_type
    test_dir.mkdir(exist_ok=True, parents=True)
    
    test_file = test_dir / f"test_{name}.py"
    test_content = f"""import unittest

from src.{component_type}s.{name} import {name.capitalize()}{"Agent" if component_type == "agent" else "Service" if component_type == "service" else ""}

class Test{name.capitalize()}(unittest.TestCase):
    def setUp(self):
        self.config = {{"param1": "value1", "param2": "value2"}}
        self.{name} = {name.capitalize()}{"Agent" if component_type == "agent" else "Service" if component_type == "service" else ""}(self.config)
    
    def test_initialize(self):
        {"result = self.{name}.initialize()" if component_type in ["component", "agent"] else "result = self.{name}.start()"}
        self.assertTrue(result)
    
    def test_shutdown(self):
        {"self.{name}.shutdown()" if component_type in ["component", "agent"] else "result = self.{name}.stop()\\n        self.assertTrue(result)"}
        {"" if component_type in ["component", "agent"] else "self.assertEqual(self.{name}.get_status(), \\"stopped\\")"}

if __name__ == "__main__":
    unittest.main()
"""
    
    with open(test_file, "w") as f:
        f.write(test_content)
    
    # Update project config
    component_config = {
        "name": name,
        "type": component_type,
        "description": description or f"{name} {component_type}",
        "path": f"src/{component_type}s/{name}.py",
    }
    
    project_config.setdefault("components", []).append(component_config)
    
    with open("neuroforge.yaml", "w") as f:
        yaml.dump(project_config, f)
    
    print_success(f"{component_type.capitalize()} {name} created successfully.")
    print_info(f"Component file: src/{component_type}s/{name}.py")
    print_info(f"Test file: tests/{component_type}/test_{name}.py")
