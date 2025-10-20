"""
Initialize a new NeuroForge project.
"""

import os
import shutil
from pathlib import Path
from typing import Optional

import typer
import yaml

from neuroforge_cli.utils.output import print_error, print_info, print_success

app = typer.Typer(help="Initialize a new NeuroForge project")


@app.callback(invoke_without_command=True)
def main(
    project_name: str = typer.Argument(..., help="Name of the project"),
    template: str = typer.Option(
        "default", "--template", "-t", help="Template to use for the project"
    ),
    description: Optional[str] = typer.Option(
        None, "--description", "-d", help="Description of the project"
    ),
    version: str = typer.Option("0.1.0", "--version", "-v", help="Version of the project"),
    author: Optional[str] = typer.Option(
        None, "--author", "-a", help="Author of the project"
    ),
) -> None:
    """
    Initialize a new NeuroForge project.
    """
    # Create project directory
    project_dir = Path(project_name)
    if project_dir.exists():
        if not typer.confirm(f"Directory {project_name} already exists. Overwrite?"):
            print_info("Project initialization cancelled.")
            return
        
    project_dir.mkdir(exist_ok=True)
    
    # Create project structure
    (project_dir / "src").mkdir(exist_ok=True)
    (project_dir / "tests").mkdir(exist_ok=True)
    (project_dir / "docs").mkdir(exist_ok=True)
    (project_dir / "config").mkdir(exist_ok=True)
    
    # Create project configuration
    project_config = {
        "name": project_name,
        "version": version,
        "description": description or f"{project_name} - A NeuroForge project",
        "author": author,
        "template": template,
        "components": [],
        "dependencies": [],
    }
    
    with open(project_dir / "neuroforge.yaml", "w") as f:
        yaml.dump(project_config, f)
    
    # Create README.md
    readme_content = f"""# {project_name}

{description or f"{project_name} - A NeuroForge project"}

## Getting Started

### Prerequisites

- NeuroForge SDK
- Python 3.8 or higher

### Installation

```bash
pip install -r requirements.txt
```

### Build

```bash
neuroforge build
```

### Deploy

```bash
neuroforge deploy
```

## License

This project is licensed under the MIT License - see the LICENSE file for details.
"""
    
    with open(project_dir / "README.md", "w") as f:
        f.write(readme_content)
    
    # Create requirements.txt
    requirements_content = """# NeuroForge SDK
neuroforge-sdk>=0.1.0

# Project dependencies
pydantic>=1.10.0
"""
    
    with open(project_dir / "requirements.txt", "w") as f:
        f.write(requirements_content)
    
    # Create .gitignore
    gitignore_content = """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# NeuroForge
.neuroforge/
"""
    
    with open(project_dir / ".gitignore", "w") as f:
        f.write(gitignore_content)
    
    # Create sample component
    sample_component_dir = project_dir / "src" / "components"
    sample_component_dir.mkdir(exist_ok=True)
    
    sample_component_content = """from typing import Dict, Any

class SampleComponent:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    def initialize(self) -> bool:
        print("Initializing sample component")
        return True
    
    def run(self) -> None:
        print("Running sample component")
    
    def shutdown(self) -> None:
        print("Shutting down sample component")
"""
    
    with open(sample_component_dir / "sample_component.py", "w") as f:
        f.write(sample_component_content)
    
    # Create sample config
    sample_config_content = """# Sample configuration
component:
  name: sample
  enabled: true
  parameters:
    param1: value1
    param2: value2
"""
    
    with open(project_dir / "config" / "config.yaml", "w") as f:
        f.write(sample_config_content)
    
    print_success(f"Project {project_name} initialized successfully.")
    print_info(f"To get started, run:")
    print_info(f"  cd {project_name}")
    print_info(f"  neuroforge build")
