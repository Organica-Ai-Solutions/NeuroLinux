# NeuroLinux AWS Build Environment

Build NeuroLinux images on AWS EC2 without local disk/CPU constraints.

## Recommended Instance

| Instance | vCPUs | RAM | Storage | Cost/hr | Build Time |
|----------|-------|-----|---------|---------|------------|
| **c5.4xlarge** | 16 | 32GB | 100GB EBS | ~$0.68 | ~2-3 hours |
| c5.2xlarge | 8 | 16GB | 100GB EBS | ~$0.34 | ~4-5 hours |
| c5.xlarge | 4 | 8GB | 100GB EBS | ~$0.17 | ~8-10 hours |

**Recommended**: `c5.4xlarge` with 100GB gp3 EBS (~$3-5 total for a build)

## Quick Start

### Option 1: One-Click Launch (CloudFormation)

```bash
# Deploy the build server
aws cloudformation create-stack \
  --stack-name neurolinux-build \
  --template-body file://cloudformation.yaml \
  --parameters ParameterKey=KeyName,ParameterValue=your-key-name
```

### Option 2: Manual Setup

```bash
# 1. Launch EC2 instance (Ubuntu 22.04, c5.4xlarge, 100GB EBS)
# 2. SSH into the instance
ssh -i your-key.pem ubuntu@<instance-ip>

# 3. Run the setup script
curl -sSL https://raw.githubusercontent.com/your-repo/neurolinux/main/aws-build/setup.sh | bash

# 4. Clone and build
git clone https://github.com/your-repo/neurolinux.git
cd neurolinux
./build-neurolinux.sh --machine raspberrypi5
```

## Cost Estimate

| Task | Instance | Time | Cost |
|------|----------|------|------|
| First build | c5.4xlarge | 3 hrs | ~$2.04 |
| Incremental build | c5.4xlarge | 30 min | ~$0.34 |
| Storage (100GB/month) | gp3 EBS | - | ~$8/month |

**Tip**: Use spot instances for 60-70% savings (~$0.20/hr for c5.4xlarge)

## Files

- `setup.sh` - EC2 instance setup script
- `cloudformation.yaml` - One-click AWS deployment
- `build-on-aws.sh` - Local script to trigger remote build
