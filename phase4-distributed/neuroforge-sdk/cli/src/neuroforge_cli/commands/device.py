"""
Manage NeuroLinux devices.
"""

import json
import os
from typing import Dict, List, Optional

import requests
import typer
from rich.console import Console
from rich.table import Table

from neuroforge_cli.utils.config import get_config
from neuroforge_cli.utils.output import print_error, print_info, print_success, print_table, print_warning

app = typer.Typer(help="Manage NeuroLinux devices")
console = Console()


@app.command()
def list(
    limit: int = typer.Option(10, "--limit", "-l", help="Maximum number of devices to list"),
    status: Optional[str] = typer.Option(
        None, "--status", "-s", help="Filter by device status (online, offline, error)"
    ),
) -> None:
    """
    List registered devices.
    """
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    try:
        params = {"limit": limit}
        if status:
            params["status"] = status
            
        response = requests.get(
            f"{api_url}/devices",
            params=params,
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code != 200:
            print_error(f"Failed to list devices: {response.status_code} {response.reason}")
            raise typer.Exit(1)
        
        devices = response.json()
        
        if not devices:
            print_info("No devices found.")
            return
        
        print_table(
            devices,
            columns=["id", "name", "status", "device_type", "last_seen"],
            title="Registered Devices"
        )
    
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)


@app.command()
def register(
    device_id: str = typer.Argument(..., help="Device ID"),
    name: str = typer.Option(..., "--name", "-n", help="Device name"),
    device_type: str = typer.Option(
        "generic", "--type", "-t", help="Device type (generic, raspberry_pi, jetson, etc.)"
    ),
    location: Optional[str] = typer.Option(
        None, "--location", "-l", help="Device location"
    ),
    ip_address: Optional[str] = typer.Option(
        None, "--ip", "-i", help="Device IP address"
    ),
) -> None:
    """
    Register a new device.
    """
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    try:
        device_data = {
            "id": device_id,
            "name": name,
            "device_type": device_type,
        }
        
        if location:
            device_data["location"] = location
        
        if ip_address:
            device_data["ip_address"] = ip_address
        
        response = requests.post(
            f"{api_url}/devices",
            json=device_data,
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code == 201:
            print_success(f"Device {device_id} registered successfully.")
        elif response.status_code == 409:
            print_warning(f"Device {device_id} already exists.")
        else:
            print_error(f"Failed to register device: {response.status_code} {response.reason}")
            raise typer.Exit(1)
    
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)


@app.command()
def info(
    device_id: str = typer.Argument(..., help="Device ID"),
) -> None:
    """
    Show device information.
    """
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    try:
        response = requests.get(
            f"{api_url}/devices/{device_id}",
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code != 200:
            print_error(f"Failed to get device info: {response.status_code} {response.reason}")
            raise typer.Exit(1)
        
        device = response.json()
        
        table = Table(title=f"Device: {device['name']}")
        
        table.add_column("Property", style="cyan")
        table.add_column("Value", style="green")
        
        for key, value in device.items():
            table.add_row(key, str(value))
        
        console.print(table)
    
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)


@app.command()
def logs(
    device_id: str = typer.Argument(..., help="Device ID"),
    limit: int = typer.Option(20, "--limit", "-l", help="Maximum number of log entries"),
    level: Optional[str] = typer.Option(
        None, "--level", help="Filter by log level (info, warning, error)"
    ),
) -> None:
    """
    Show device logs.
    """
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    try:
        params = {"limit": limit}
        if level:
            params["level"] = level
            
        response = requests.get(
            f"{api_url}/devices/{device_id}/logs",
            params=params,
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code != 200:
            print_error(f"Failed to get device logs: {response.status_code} {response.reason}")
            raise typer.Exit(1)
        
        logs = response.json()
        
        if not logs:
            print_info("No logs found for this device.")
            return
        
        print_table(
            logs,
            columns=["timestamp", "level", "message"],
            title=f"Logs for Device: {device_id}"
        )
    
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)


@app.command()
def delete(
    device_id: str = typer.Argument(..., help="Device ID"),
    force: bool = typer.Option(
        False, "--force", "-f", help="Force deletion without confirmation"
    ),
) -> None:
    """
    Delete a device.
    """
    api_url = get_config("api.url")
    api_key = get_config("api.key")
    
    if not api_url or not api_key:
        print_error("API configuration not found. Run 'neuroforge config set api.url <url>' and 'neuroforge config set api.key <key>' first.")
        raise typer.Exit(1)
    
    if not force:
        confirm = typer.confirm(f"Are you sure you want to delete device {device_id}?")
        if not confirm:
            print_info("Device deletion cancelled.")
            return
    
    try:
        response = requests.delete(
            f"{api_url}/devices/{device_id}",
            headers={"Authorization": f"Bearer {api_key}"}
        )
        
        if response.status_code == 204:
            print_success(f"Device {device_id} deleted successfully.")
        elif response.status_code == 404:
            print_error(f"Device {device_id} not found.")
            raise typer.Exit(1)
        else:
            print_error(f"Failed to delete device: {response.status_code} {response.reason}")
            raise typer.Exit(1)
    
    except requests.RequestException as e:
        print_error(f"Error connecting to API: {e}")
        raise typer.Exit(1)
