#!/bin/bash
# Build NeuroLinux on AWS from your local machine
# This script launches an EC2 instance, builds, and downloads the image

set -e

# Configuration
INSTANCE_TYPE="${INSTANCE_TYPE:-c5.4xlarge}"
KEY_NAME="${KEY_NAME:-neurolinux-build}"
REGION="${AWS_REGION:-us-east-1}"
MACHINE="${MACHINE:-raspberrypi5}"
USE_SPOT="${USE_SPOT:-true}"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}=== NeuroLinux AWS Build ===${NC}"
echo "Instance: $INSTANCE_TYPE"
echo "Region: $REGION"
echo "Target: $MACHINE"
echo "Spot: $USE_SPOT"
echo ""

# Check AWS CLI
if ! command -v aws &> /dev/null; then
    echo -e "${RED}Error: AWS CLI not installed${NC}"
    echo "Install: brew install awscli"
    exit 1
fi

# Check credentials
if ! aws sts get-caller-identity &> /dev/null; then
    echo -e "${RED}Error: AWS credentials not configured${NC}"
    echo "Run: aws configure"
    exit 1
fi

echo -e "${GREEN}AWS credentials OK${NC}"

# Check for SSH key
if ! aws ec2 describe-key-pairs --key-names "$KEY_NAME" --region "$REGION" &> /dev/null; then
    echo -e "${YELLOW}Creating SSH key pair: $KEY_NAME${NC}"
    aws ec2 create-key-pair \
        --key-name "$KEY_NAME" \
        --region "$REGION" \
        --query 'KeyMaterial' \
        --output text > ~/.ssh/${KEY_NAME}.pem
    chmod 600 ~/.ssh/${KEY_NAME}.pem
    echo "Key saved to ~/.ssh/${KEY_NAME}.pem"
fi

# Deploy CloudFormation stack
echo -e "${GREEN}Deploying build server...${NC}"
STACK_NAME="neurolinux-build-$(date +%Y%m%d-%H%M%S)"

aws cloudformation create-stack \
    --stack-name "$STACK_NAME" \
    --template-body file://$(dirname "$0")/cloudformation.yaml \
    --parameters \
        ParameterKey=KeyName,ParameterValue="$KEY_NAME" \
        ParameterKey=InstanceType,ParameterValue="$INSTANCE_TYPE" \
        ParameterKey=UseSpotInstance,ParameterValue="$USE_SPOT" \
    --region "$REGION"

echo "Waiting for stack creation..."
aws cloudformation wait stack-create-complete \
    --stack-name "$STACK_NAME" \
    --region "$REGION"

# Get instance IP
INSTANCE_IP=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`PublicIP`].OutputValue' \
    --output text)

echo -e "${GREEN}Build server ready: $INSTANCE_IP${NC}"

# Wait for SSH
echo "Waiting for SSH..."
sleep 30
until ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 -i ~/.ssh/${KEY_NAME}.pem ubuntu@$INSTANCE_IP echo "SSH OK" 2>/dev/null; do
    sleep 10
done

# Wait for setup to complete
echo "Waiting for setup to complete (this takes ~10 minutes)..."
ssh -i ~/.ssh/${KEY_NAME}.pem ubuntu@$INSTANCE_IP \
    "tail -f /var/log/neurolinux-setup.log | grep -m1 'Setup Complete'"

# Upload NeuroLinux source
echo -e "${GREEN}Uploading NeuroLinux source...${NC}"
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
rsync -avz --exclude='.git' --exclude='node_modules' --exclude='__pycache__' \
    -e "ssh -i ~/.ssh/${KEY_NAME}.pem" \
    "$SCRIPT_DIR/" ubuntu@$INSTANCE_IP:~/neurolinux/

# Start build
echo -e "${GREEN}Starting build (this takes 2-3 hours)...${NC}"
ssh -i ~/.ssh/${KEY_NAME}.pem ubuntu@$INSTANCE_IP << EOF
cd ~/neurolinux-build
ln -sf ~/neurolinux/phase1-runtime/meta-neurolinux .

source poky/oe-init-build-env build

# Configure layers
cat >> conf/bblayers.conf << 'LAYERS'
BBLAYERS += "\${TOPDIR}/../meta-raspberrypi"
BBLAYERS += "\${TOPDIR}/../meta-openembedded/meta-oe"
BBLAYERS += "\${TOPDIR}/../meta-openembedded/meta-python"
BBLAYERS += "\${TOPDIR}/../meta-neurolinux"
LAYERS

# Configure build
cat >> conf/local.conf << 'LOCAL'
MACHINE = "$MACHINE"
DISTRO_FEATURES:append = " systemd"
VIRTUAL-RUNTIME_init_manager = "systemd"
LOCAL

# Build
bitbake neurolinux-image
EOF

# Download image
echo -e "${GREEN}Downloading image...${NC}"
mkdir -p build/images
scp -i ~/.ssh/${KEY_NAME}.pem \
    "ubuntu@$INSTANCE_IP:~/neurolinux-build/build/tmp/deploy/images/$MACHINE/neurolinux-image-$MACHINE.wic.gz" \
    build/images/

echo -e "${GREEN}=== Build Complete ===${NC}"
echo "Image: build/images/neurolinux-image-$MACHINE.wic.gz"
echo ""
echo "To flash to SD card:"
echo "  gunzip -c build/images/neurolinux-image-$MACHINE.wic.gz | sudo dd of=/dev/sdX bs=4M status=progress"
echo ""

# Cleanup prompt
read -p "Delete AWS resources? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Deleting stack..."
    aws cloudformation delete-stack --stack-name "$STACK_NAME" --region "$REGION"
    echo "Stack deletion initiated"
fi
