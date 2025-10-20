# NIS Protocol Update Guide for NeuroLinux

This guide explains how to update the NIS Protocol integration in NeuroLinux to the latest version from the official GitHub repository.

## Overview

The NIS Protocol integration in NeuroLinux can be updated using the provided update scripts:

- `update_nis.sh`: Shell script wrapper for easy usage
- `update_nis.py`: Python script that performs the actual update

These scripts will:

1. Create a backup of your current NIS Protocol integration (unless `--no-backup` is specified)
2. Clone the latest version from the official GitHub repository
3. Copy the files to your NeuroLinux installation
4. Update configuration files to work with NeuroLinux
5. Provide instructions for applying the changes

## Requirements

- Python 3.6 or higher
- Git
- Internet connection to access the GitHub repository

## Usage

### Basic Update

To update to the latest version on the main branch:

```bash
cd ~/Desktop/NeuroLinux/phase4-distributed/nis-integration
./update_nis.sh
```

### Advanced Options

```bash
./update_nis.sh [--branch BRANCH] [--force] [--no-backup]
```

Options:
- `--branch BRANCH`: Specify the branch to pull from (default: main)
- `--force`: Force update even if there are local changes
- `--no-backup`: Skip creating a backup of the current integration

### Examples

Update to the latest stable version:
```bash
./update_nis.sh --branch stable
```

Update without creating a backup:
```bash
./update_nis.sh --no-backup
```

Force update (overwrite local changes):
```bash
./update_nis.sh --force
```

## Applying Changes

After updating the NIS Protocol integration, you need to restart the NIS Bridge service:

```bash
sudo systemctl restart nis-bridge.service
```

## Reverting to Previous Version

If you encounter issues after updating, you can revert to the previous version using the backup created during the update process:

1. Find the backup directory:
   ```bash
   ls -la ~/Desktop/NeuroLinux/phase4-distributed/
   ```
   Look for a directory named `nis-integration_backup_YYYYMMDD-HHMMSS`

2. Replace the current integration with the backup:
   ```bash
   rm -rf ~/Desktop/NeuroLinux/phase4-distributed/nis-integration
   cp -r ~/Desktop/NeuroLinux/phase4-distributed/nis-integration_backup_YYYYMMDD-HHMMSS ~/Desktop/NeuroLinux/phase4-distributed/nis-integration
   ```

3. Restart the NIS Bridge service:
   ```bash
   sudo systemctl restart nis-bridge.service
   ```

## Troubleshooting

### Update Fails with Git Error

If the update fails with a Git error, make sure:
- You have Git installed
- You have internet access
- The GitHub repository is accessible

### Configuration Files Not Updated

If your configuration files are not updated correctly:
1. Check the `update_nis.log` file for error messages
2. Manually copy the configuration files from the backup directory

### NIS Bridge Service Fails to Start

If the NIS Bridge service fails to start after updating:
1. Check the service logs:
   ```bash
   journalctl -u nis-bridge.service
   ```
2. Verify that all dependencies are installed
3. Check the configuration files for errors
4. Revert to the previous version if necessary

## Official Repository

The official NIS Protocol repository is located at:
[https://github.com/Organica-Ai-Solutions/NIS_Protocol](https://github.com/Organica-Ai-Solutions/NIS_Protocol)

## Support

For support with the NIS Protocol integration in NeuroLinux, please contact:
- Email: support@neurolinux.org
- GitHub: [https://github.com/Organica-Ai-Solutions/NeuroLinux/issues](https://github.com/Organica-Ai-Solutions/NeuroLinux/issues)
