"""
Deploy a NeuroForge project.
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Optional

import requests
import typer
import yaml

from neuroforge_cli.utils.config import get_config, get_project_config
from neuroforge_cli.utils.output import (
    print_error,
    print_info,
    print_progress,
    print_success,
    print_table,
    print_warning,
)

app = typer.Typer(help="Deploy a NeuroForge project")


@app.callback(invoke_without_command=True)
def main(
    device_id: Optional[str] = typer.Option(
        None, "--device", "-d", help="Target device ID"
    ),
    build_dir: str = typer.Option(
        "build", "--build-dir", "-b", help="Build directory"
    ),
    skip_build: bool = typer.Option(
        False, "--skip-build", help="Skip building the project before deployment"
    ),
) -> None:
    """
    Deploy a NeuroForge project.
    """
    # Check if we're in a NeuroForge project
    if not os.path.exists("neuroforge.yaml"):
        print_error("Not a NeuroForge project directory. Run 'neuroforge init' first.")
        raise typer.Exit(1)

    # Get project config
    project_config = get_project_config()
    project_name = project_config.get("name", "unknown")
    project_version = project_config.get("version", "0.1.0")
    
    # Check if build directory exists
    build_path = Path(build_dir)
    if not build_path.exists() and not skip_build:
        print_info(f"Build directory not found. Building project...")
        try:
            subprocess.run(
                ["neuroforge", "build", "--output", build_dir],
                check=True,
            )
        except subprocess.CalledProcessError as e:
            print_error(f"Build failed: {e}")
            raise typer.Exit(1)
    elif not build_path.exists() and skip_build:
        print_error(f"Build directory not found: {build_dir}")
        print_info("Run 'neuroforge build' first or remove --skip-build option.")
        raise typer.Exit(1)
    
    # Get API configuration
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    # If device ID is provided, deploy to specific device
    if device_id:
        deploy_to_device(device_id, build_path, project_name, project_version, api_url, api_key)
    else:
        # List available devices and let user select
        try:
            response = requests.get(
                f"{api_url}/devices",
                params={"status": "online"},
                headers={"Authorization": f"Bearer {api_key}"}
            )
            
            if response.status_code != 200:
                print_error(f"Failed to list devices: {response.status_code} {response.reason}")
                raise typer.Exit(1)
            
            devices = response.json()
            
            if not devices:
                print_error("No online devices found for deployment.")
                print_info("Register devices using 'neuroforge device register' or ensure devices are online.")
                raise typer.Exit(1)
            
            print_table(
                devices,
                columns=["id", "name", "status", "device_type"],
                title="Available Devices"
            )
            
            selected_device = typer.prompt("Enter device ID to deploy to")
            
            # Check if selected device is in the list
            device_ids = [device["id"] for device in devices]
            if selected_device not in device_ids:
                print_error(f"Device {selected_device} not found in available devices.")
                raise typer.Exit(1)
            
            deploy_to_device(selected_device, build_path, project_name, project_version, api_url, api_key)
            
        except requests.RequestException as e:
            print_error(f"Error connecting to API: {e}")
            raise typer.Exit(1)


def deploy_to_device(
    device_id: str,
    build_path: Path,
    project_name: str,
    project_version: str,
    api_url: str,
    api_key: str,
) -> None:
    """
    Deploy to a specific device.
    """
    print_info(f"Deploying {project_name} v{project_version} to device {device_id}...")
    
    # Check if device exists and is online
    try:
        response = requests.get(
            f"{api_url}/devices/{device_id}",
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code != 200:
            print_error(f"Failed to get device info: {response.status_code} {response.reason}")
            raise typer.Exit(1)
        
        device = response.json()
        
        if device["status"] != "online":
            print_error(f"Device {device_id} is not online (status: {device['status']}).")
            raise typer.Exit(1)
        
        # Create deployment package
        package_path = Path(f"{project_name}-{project_version}.tar.gz")
        
        print_info("Creating deployment package...")
        try:
            import tarfile
            
            with tarfile.open(package_path, "w:gz") as tar:
                for item in build_path.glob("**/*"):
                    if item.is_file():
                        tar.add(item, arcname=item.relative_to(build_path))
        
        except Exception as e:
            print_error(f"Failed to create deployment package: {e}")
            raise typer.Exit(1)
        
        # Start deployment
        print_info(f"Starting deployment to device {device_id}...")
        
        try:
            # Create deployment
            deployment_data = {
                "device_id": device_id,
                "project_name": project_name,
                "project_version": project_version,
            }
            
            response = requests.post(
                f"{api_url}/deployments",
                json=deployment_data,
                headers={"Authorization": f"Bearer {api_key}"}
            )
            
            if response.status_code != 201:
                print_error(f"Failed to create deployment: {response.status_code} {response.reason}")
                raise typer.Exit(1)
            
            deployment = response.json()
            deployment_id = deployment["id"]
            
            # Upload package
            with open(package_path, "rb") as f:
                files = {"package": f}
                response = requests.post(
                    f"{api_url}/deployments/{deployment_id}/package",
                    files=files,
                    headers={"Authorization": f"Bearer {api_key}"}
                )
            
            if response.status_code != 200:
                print_error(f"Failed to upload package: {response.status_code} {response.reason}")
                raise typer.Exit(1)
            
            # Start deployment
            response = requests.post(
                f"{api_url}/deployments/{deployment_id}/start",
                headers={"Authorization": f"Bearer {api_key}"}
            )
            
            if response.status_code != 200:
                print_error(f"Failed to start deployment: {response.status_code} {response.reason}")
                raise typer.Exit(1)
            
            # Monitor deployment
            print_info(f"Deployment {deployment_id} started. Monitoring progress...")
            
            completed = False
            total_steps = 5  # Typical deployment steps
            current_step = 1
            
            while not completed:
                response = requests.get(
                    f"{api_url}/deployments/{deployment_id}",
                    headers={"Authorization": f"Bearer {api_key}"}
                )
                
                if response.status_code != 200:
                    print_error(f"Failed to get deployment status: {response.status_code} {response.reason}")
                    raise typer.Exit(1)
                
                deployment = response.json()
                status = deployment["status"]
                
                if status == "completed":
                    completed = True
                    current_step = total_steps
                    print_progress("Deployment progress", total_steps, current_step, "success")
                    print_success(f"Deployment completed successfully.")
                elif status == "failed":
                    print_progress("Deployment progress", total_steps, current_step, "error")
                    print_error(f"Deployment failed: {deployment.get('error_message', 'Unknown error')}")
                    raise typer.Exit(1)
                else:
                    # Update progress based on deployment stage
                    stage = deployment.get("stage", "preparing")
                    if stage == "preparing":
                        current_step = 1
                    elif stage == "transferring":
                        current_step = 2
                    elif stage == "installing":
                        current_step = 3
                    elif stage == "configuring":
                        current_step = 4
                    elif stage == "starting":
                        current_step = 5
                    
                    print_progress("Deployment progress", total_steps, current_step, "in_progress")
                    time.sleep(2)  # Wait before checking again
            
            # Clean up package
            os.remove(package_path)
            
        except requests.RequestException as e:
            print_error(f"Error connecting to API: {e}")
            raise typer.Exit(1)
        
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)


@app.command()
def status(
    deployment_id: Optional[str] = typer.Argument(
        None, help="Deployment ID to check status for"
    ),
) -> None:
    """
    Show deployment status.
    """
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    try:
        if deployment_id:
            # Get specific deployment
            response = requests.get(
                f"{api_url}/deployments/{deployment_id}",
                headers={"Authorization": f"Bearer {api_key}"}
            )
            
            if response.status_code != 200:
                print_error(f"Failed to get deployment: {response.status_code} {response.reason}")
                raise typer.Exit(1)
            
            deployment = response.json()
            
            print_table(
                [deployment],
                columns=["id", "device_id", "project_name", "project_version", "status", "stage", "created_at"],
                title=f"Deployment {deployment_id}"
            )
        else:
            # List recent deployments
            response = requests.get(
                f"{api_url}/deployments",
                params={"limit": 10},
                headers={"Authorization": f"Bearer {api_key}"}
            )
            
            if response.status_code != 200:
                print_error(f"Failed to list deployments: {response.status_code} {response.reason}")
                raise typer.Exit(1)
            
            deployments = response.json()
            
            if not deployments:
                print_info("No deployments found.")
                return
            
            print_table(
                deployments,
                columns=["id", "device_id", "project_name", "project_version", "status", "created_at"],
                title="Recent Deployments"
            )
    
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)


@app.command()
def rollback(
    device_id: str = typer.Argument(..., help="Device ID to rollback"),
) -> None:
    """
    Rollback to previous version.
    """
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    try:
        # Get deployment history for device
        response = requests.get(
            f"{api_url}/deployments",
            params={"device_id": device_id, "limit": 10},
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code != 200:
            print_error(f"Failed to get deployment history: {response.status_code} {response.reason}")
            raise typer.Exit(1)
        
        deployments = response.json()
        
        if not deployments or len(deployments) < 2:
            print_error(f"No previous deployments found for device {device_id}.")
            raise typer.Exit(1)
        
        # Find the latest successful deployment
        current_deployment = next((d for d in deployments if d["status"] == "completed"), None)
        
        if not current_deployment:
            print_error(f"No successful deployments found for device {device_id}.")
            raise typer.Exit(1)
        
        # Find the previous successful deployment
        previous_deployments = [d for d in deployments if d["status"] == "completed" and d["id"] != current_deployment["id"]]
        
        if not previous_deployments:
            print_error(f"No previous successful deployments found for device {device_id}.")
            raise typer.Exit(1)
        
        previous_deployment = previous_deployments[0]
        
        print_info(f"Current deployment: {current_deployment['project_name']} v{current_deployment['project_version']}")
        print_info(f"Previous deployment: {previous_deployment['project_name']} v{previous_deployment['project_version']}")
        
        confirm = typer.confirm(f"Are you sure you want to rollback to {previous_deployment['project_name']} v{previous_deployment['project_version']}?")
        if not confirm:
            print_info("Rollback cancelled.")
            return
        
        # Perform rollback
        response = requests.post(
            f"{api_url}/deployments/{previous_deployment['id']}/rollback",
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code != 200:
            print_error(f"Failed to rollback: {response.status_code} {response.reason}")
            raise typer.Exit(1)
        
        print_success(f"Rollback to {previous_deployment['project_name']} v{previous_deployment['project_version']} initiated.")
        print_info(f"Check status with 'neuroforge deploy status'")
    
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)
