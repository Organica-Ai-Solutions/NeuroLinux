"""
Configuration utilities for NeuroForge CLI.
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

CONFIG_DIR = os.path.expanduser("~/.neuroforge")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.yaml")

# Global configuration
_config: Dict[str, Any] = {}


def ensure_config_dir() -> None:
    """
    Ensure the configuration directory exists.
    """
    os.makedirs(CONFIG_DIR, exist_ok=True)


def load_config() -> Dict[str, Any]:
    """
    Load configuration from file.
    """
    global _config

    ensure_config_dir()

    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            _config = yaml.safe_load(f) or {}
    else:
        _config = {}
        save_config()

    return _config


def save_config() -> None:
    """
    Save configuration to file.
    """
    ensure_config_dir()

    with open(CONFIG_FILE, "w") as f:
        yaml.dump(_config, f)


def get_config(key: str, default: Any = None) -> Any:
    """
    Get configuration value.
    """
    if not _config:
        load_config()

    keys = key.split(".")
    current = _config

    for k in keys:
        if isinstance(current, dict) and k in current:
            current = current[k]
        else:
            return default

    return current


def set_config(key: str, value: Any) -> None:
    """
    Set configuration value.
    """
    if not _config:
        load_config()

    keys = key.split(".")
    current = _config

    for i, k in enumerate(keys[:-1]):
        if k not in current:
            current[k] = {}
        current = current[k]

    current[keys[-1]] = value
    save_config()


def get_project_config() -> Dict[str, Any]:
    """
    Get project configuration from the current directory.
    """
    if os.path.exists("neuroforge.yaml"):
        with open("neuroforge.yaml", "r") as f:
            return yaml.safe_load(f) or {}
    return {}
