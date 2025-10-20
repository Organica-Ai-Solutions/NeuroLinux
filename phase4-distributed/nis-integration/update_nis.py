#!/usr/bin/env python3
"""
NIS Protocol Update Script for NeuroLinux

This script updates the NIS Protocol integration in NeuroLinux by pulling the latest
version from the official GitHub repository.

Usage:
    python update_nis.py [--branch BRANCH] [--force] [--no-backup]

Options:
    --branch BRANCH    Specify the branch to pull from (default: main)
    --force            Force update even if there are local changes
    --no-backup        Skip creating a backup of the current integration

Author: NeuroLinux Team
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("update_nis.log"),
    ],
)
logger = logging.getLogger("update_nis")

# GitHub repository URL
NIS_REPO_URL = "https://github.com/Organica-Ai-Solutions/NIS_Protocol.git"
# Default branch to pull from
DEFAULT_BRANCH = "main"
# Directories to exclude when copying
EXCLUDE_DIRS = [".git", "__pycache__", ".pytest_cache", "target", "build", "dist"]


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Update NIS Protocol integration in NeuroLinux")
    parser.add_argument("--branch", default=DEFAULT_BRANCH, help=f"Branch to pull from (default: {DEFAULT_BRANCH})")
    parser.add_argument("--force", action="store_true", help="Force update even if there are local changes")
    parser.add_argument("--no-backup", action="store_true", help="Skip creating a backup of the current integration")
    return parser.parse_args()


def create_backup(src_dir, backup_dir=None):
    """Create a backup of the current NIS Protocol integration."""
    if backup_dir is None:
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        backup_dir = f"{src_dir}_backup_{timestamp}"
    
    logger.info(f"Creating backup of {src_dir} to {backup_dir}")
    
    try:
        if os.path.exists(backup_dir):
            shutil.rmtree(backup_dir)
        
        shutil.copytree(src_dir, backup_dir, ignore=shutil.ignore_patterns(*EXCLUDE_DIRS))
        logger.info(f"Backup created successfully at {backup_dir}")
        return True
    except Exception as e:
        logger.error(f"Failed to create backup: {e}")
        return False


def clone_repository(repo_url, branch, temp_dir):
    """Clone the NIS Protocol repository to a temporary directory."""
    logger.info(f"Cloning repository {repo_url} (branch: {branch}) to {temp_dir}")
    
    try:
        result = subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", branch, repo_url, temp_dir],
            check=True,
            capture_output=True,
            text=True,
        )
        logger.info(f"Repository cloned successfully to {temp_dir}")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to clone repository: {e}")
        logger.error(f"Git output: {e.stdout}\n{e.stderr}")
        return False


def copy_files(src_dir, dst_dir):
    """Copy files from source to destination directory."""
    logger.info(f"Copying files from {src_dir} to {dst_dir}")
    
    try:
        # Remove destination directory contents (except excluded directories)
        for item in os.listdir(dst_dir):
            item_path = os.path.join(dst_dir, item)
            if os.path.isdir(item_path) and item in EXCLUDE_DIRS:
                continue
            
            if os.path.isdir(item_path):
                shutil.rmtree(item_path)
            else:
                os.remove(item_path)
        
        # Copy new files
        for item in os.listdir(src_dir):
            src_item = os.path.join(src_dir, item)
            dst_item = os.path.join(dst_dir, item)
            
            if os.path.isdir(src_item) and item in EXCLUDE_DIRS:
                continue
            
            if os.path.isdir(src_item):
                shutil.copytree(src_item, dst_item)
            else:
                shutil.copy2(src_item, dst_item)
        
        logger.info("Files copied successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to copy files: {e}")
        return False


def update_config_files(integration_dir):
    """Update configuration files to work with NeuroLinux."""
    logger.info("Updating configuration files")
    
    # Ensure the config directory exists
    config_dir = os.path.join(integration_dir, "config")
    os.makedirs(config_dir, exist_ok=True)
    
    # Copy the integration.yaml file if it doesn't exist in the new version
    integration_yaml = os.path.join(config_dir, "integration.yaml")
    if not os.path.exists(integration_yaml):
        src_integration_yaml = os.path.join(os.path.dirname(integration_dir), "config", "integration.yaml")
        if os.path.exists(src_integration_yaml):
            shutil.copy2(src_integration_yaml, integration_yaml)
            logger.info(f"Copied integration.yaml to {integration_yaml}")
    
    # Update the .env file with NeuroLinux-specific settings
    env_file = os.path.join(integration_dir, ".env")
    if os.path.exists(env_file):
        with open(env_file, "r") as f:
            env_content = f.read()
        
        # Add NeuroLinux-specific environment variables
        if "NEUROLINUX_INTEGRATION" not in env_content:
            with open(env_file, "a") as f:
                f.write("\n# NeuroLinux Integration Settings\n")
                f.write("NEUROLINUX_INTEGRATION=true\n")
                f.write("NEUROLINUX_VERSION=0.4.0\n")
                f.write("NEUROGRID_API_URL=http://localhost:8001\n")
                f.write("NEUROHUB_API_URL=http://localhost:8000\n")
            
            logger.info("Updated .env file with NeuroLinux settings")
    
    return True


def update_nis_integration(args):
    """Update the NIS Protocol integration in NeuroLinux."""
    # Get the path to the NIS integration directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    integration_dir = script_dir
    
    logger.info(f"Updating NIS Protocol integration in {integration_dir}")
    
    # Create backup if requested
    if not args.no_backup:
        backup_dir = f"{integration_dir}_backup_{time.strftime('%Y%m%d-%H%M%S')}"
        if not create_backup(integration_dir, backup_dir):
            logger.error("Backup failed, aborting update")
            return False
    
    # Create temporary directory for cloning the repository
    with tempfile.TemporaryDirectory() as temp_dir:
        # Clone the repository
        if not clone_repository(NIS_REPO_URL, args.branch, temp_dir):
            logger.error("Failed to clone repository, aborting update")
            return False
        
        # Copy files from temporary directory to integration directory
        if not copy_files(temp_dir, integration_dir):
            logger.error("Failed to copy files, aborting update")
            return False
        
        # Update configuration files
        if not update_config_files(integration_dir):
            logger.warning("Failed to update configuration files")
    
    logger.info("NIS Protocol integration updated successfully")
    return True


def main():
    """Main entry point."""
    args = parse_args()
    
    logger.info("Starting NIS Protocol update")
    logger.info(f"Branch: {args.branch}")
    logger.info(f"Force update: {args.force}")
    logger.info(f"Skip backup: {args.no_backup}")
    
    success = update_nis_integration(args)
    
    if success:
        logger.info("Update completed successfully")
        print("\n✅ NIS Protocol integration updated successfully!")
        print(f"Branch: {args.branch}")
        if not args.no_backup:
            print(f"Backup created at: {os.path.abspath(os.path.dirname(__file__))}_backup_{time.strftime('%Y%m%d-%H%M%S')}")
        print("\nTo apply the changes, restart the NIS Bridge service:")
        print("  sudo systemctl restart nis-bridge.service")
    else:
        logger.error("Update failed")
        print("\n❌ Update failed. See update_nis.log for details.")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
