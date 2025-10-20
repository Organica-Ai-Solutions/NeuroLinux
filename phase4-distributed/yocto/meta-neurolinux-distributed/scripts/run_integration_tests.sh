#!/bin/bash
#
# NeuroLinux Integration Test Runner
#
# This script runs the integration tests for NeuroLinux distributed components
# on a target device using the Yocto Project's test framework.
#
# Usage:
#   ./run_integration_tests.sh <target_ip> [<ssh_port>] [<ssh_user>] [<ssh_password>]
#
# Example:
#   ./run_integration_tests.sh 192.168.1.100 22 root neurolinux
#

set -e

# Default values
SSH_PORT=${2:-22}
SSH_USER=${3:-root}
SSH_PASSWORD=${4:-}

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print usage
usage() {
    echo "Usage: $0 <target_ip> [<ssh_port>] [<ssh_user>] [<ssh_password>]"
    echo
    echo "Arguments:"
    echo "  target_ip     : IP address of the target device"
    echo "  ssh_port      : SSH port (default: 22)"
    echo "  ssh_user      : SSH username (default: root)"
    echo "  ssh_password  : SSH password (default: none, uses SSH key)"
    echo
    echo "Example:"
    echo "  $0 192.168.1.100 22 root neurolinux"
    exit 1
}

# Check arguments
if [ $# -lt 1 ]; then
    echo -e "${RED}Error: Missing target IP address${NC}"
    usage
fi

TARGET_IP=$1

# Get the directory of this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Get the meta-neurolinux-distributed layer directory
LAYER_DIR="$(dirname "$SCRIPT_DIR")"

# Get the build directory
BUILD_DIR="$(dirname "$(dirname "$LAYER_DIR")")/build"

# Check if the build directory exists
if [ ! -d "$BUILD_DIR" ]; then
    echo -e "${RED}Error: Build directory not found at $BUILD_DIR${NC}"
    echo "Please run this script from within a Yocto build environment."
    exit 1
fi

# Check if the oeqa directory exists
OEQA_DIR="$LAYER_DIR/lib/oeqa"
if [ ! -d "$OEQA_DIR" ]; then
    echo -e "${RED}Error: oeqa directory not found at $OEQA_DIR${NC}"
    echo "Please make sure the meta-neurolinux-distributed layer is properly set up."
    exit 1
fi

# Print header
echo -e "${BLUE}=======================================${NC}"
echo -e "${BLUE}  NeuroLinux Integration Test Runner  ${NC}"
echo -e "${BLUE}=======================================${NC}"
echo

# Print test configuration
echo -e "${BLUE}Test Configuration:${NC}"
echo -e "  Target IP: ${YELLOW}$TARGET_IP${NC}"
echo -e "  SSH Port: ${YELLOW}$SSH_PORT${NC}"
echo -e "  SSH User: ${YELLOW}$SSH_USER${NC}"
echo -e "  Layer Dir: ${YELLOW}$LAYER_DIR${NC}"
echo

# Create a temporary test manifest
MANIFEST_FILE=$(mktemp)
cat > "$MANIFEST_FILE" << EOF
{
    "test_manifest": {
        "name": "neurolinux-integration-tests",
        "description": "Integration tests for NeuroLinux distributed components",
        "test_cases": [
            "neurolinux_integration.NeuroGridTest.test_neurogrid_installed",
            "neurolinux_integration.NeuroGridTest.test_neurogrid_service_running",
            "neurolinux_integration.NeuroGridTest.test_neurogrid_mesh_network",
            "neurolinux_integration.NeuroGridTest.test_neurogrid_consensus",
            "neurolinux_integration.NeuroGridTest.test_neurogrid_dht",
            "neurolinux_integration.NeuroHubTest.test_neurohub_installed",
            "neurolinux_integration.NeuroHubTest.test_neurohub_service_running",
            "neurolinux_integration.NeuroHubTest.test_neurohub_api_accessible",
            "neurolinux_integration.NeuroHubTest.test_neurohub_device_registration",
            "neurolinux_integration.NeuroForgeTest.test_neuroforge_installed",
            "neurolinux_integration.NeuroForgeTest.test_neuroforge_cli",
            "neurolinux_integration.NeuroForgeTest.test_neuroforge_project_init",
            "neurolinux_integration.NeuroStoreTest.test_neurostore_installed",
            "neurolinux_integration.NeuroStoreTest.test_neurostore_service_running",
            "neurolinux_integration.NeuroStoreTest.test_neurostore_api_accessible",
            "neurolinux_integration.NISIntegrationTest.test_nis_bridge_installed",
            "neurolinux_integration.NISIntegrationTest.test_nis_bridge_service_running",
            "neurolinux_integration.NISIntegrationTest.test_nis_bridge_connected_to_neurogrid",
            "neurolinux_integration.NISIntegrationTest.test_nis_bridge_connected_to_neurohub",
            "neurolinux_integration.SystemIntegrationTest.test_all_services_running",
            "neurolinux_integration.SystemIntegrationTest.test_end_to_end_workflow"
        ]
    }
}
EOF

# Set up SSH options
SSH_OPTS="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
if [ -n "$SSH_PASSWORD" ]; then
    # Use sshpass if a password is provided
    if ! command -v sshpass &> /dev/null; then
        echo -e "${RED}Error: sshpass is not installed but is required for password authentication${NC}"
        echo "Please install sshpass or use SSH key authentication."
        rm "$MANIFEST_FILE"
        exit 1
    fi
    SSH_CMD="sshpass -p $SSH_PASSWORD ssh $SSH_OPTS"
else
    SSH_CMD="ssh $SSH_OPTS"
fi

# Check if the target is reachable
echo -e "${BLUE}Checking connection to target...${NC}"
if ! $SSH_CMD -p "$SSH_PORT" "$SSH_USER@$TARGET_IP" "echo 'Connection successful'"; then
    echo -e "${RED}Error: Could not connect to target at $TARGET_IP:$SSH_PORT${NC}"
    rm "$MANIFEST_FILE"
    exit 1
fi

# Run the tests
echo -e "${BLUE}Running integration tests...${NC}"
echo

# Source the build environment if needed
if [ -f "$BUILD_DIR/oe-init-build-env" ]; then
    source "$BUILD_DIR/oe-init-build-env"
fi

# Run the tests using the oe-test-runner
oe-test-runner \
    --target-ip "$TARGET_IP" \
    --target-port "$SSH_PORT" \
    --target-user "$SSH_USER" \
    ${SSH_PASSWORD:+--target-pass "$SSH_PASSWORD"} \
    --test-manifest "$MANIFEST_FILE" \
    --export-results "neurolinux_integration_results.json"

# Check the test results
if [ $? -eq 0 ]; then
    echo -e "${GREEN}All integration tests passed!${NC}"
else
    echo -e "${RED}Some integration tests failed. See the test results for details.${NC}"
    echo -e "Results saved to: ${YELLOW}neurolinux_integration_results.json${NC}"
fi

# Clean up
rm "$MANIFEST_FILE"

echo -e "${BLUE}=======================================${NC}"
