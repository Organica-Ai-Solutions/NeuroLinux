# Deployment Requirements

## AWS Domain Requirement
For the NIS Protocol to function correctly in a production environment with proper SSL/TLS security, a valid domain name managed via AWS Route53 is required.

**Why?**
- Secure WebSocket connections (WSS) require valid SSL certificates.
- NIS Protocol uses subdomains for different services (e.g., `hub.neurolinux.ai`, `device.neurolinux.ai`).
- AWS Certificate Manager (ACM) provides free SSL certificates but requires DNS validation via Route53.

**Action Required:**
1. Purchase a domain name (e.g., `neurolinux.ai`) or transfer an existing one to AWS Route53.
2. Create a public hosted zone in Route53.
3. Configure the `infrastructure/aws/variables.tf` with your domain name.

## Infrastructure
...
