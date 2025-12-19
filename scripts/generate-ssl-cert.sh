#!/bin/bash
# Generate self-signed SSL certificate for NeuroLinux
# Usage: ./generate-ssl-cert.sh [hostname]

HOSTNAME="${1:-NeuroLinux.local}"
SSL_DIR="/etc/neurolinux/ssl"
DAYS=365

echo "🔐 Generating SSL certificate for: $HOSTNAME"

# Create directory
sudo mkdir -p "$SSL_DIR"

# Generate private key and certificate
sudo openssl req -x509 -nodes -days $DAYS -newkey rsa:2048 \
    -keyout "$SSL_DIR/key.pem" \
    -out "$SSL_DIR/cert.pem" \
    -subj "/CN=$HOSTNAME/O=NeuroLinux/C=US" \
    -addext "subjectAltName=DNS:$HOSTNAME,DNS:localhost,IP:127.0.0.1"

# Set permissions
sudo chmod 600 "$SSL_DIR/key.pem"
sudo chmod 644 "$SSL_DIR/cert.pem"

echo "✅ SSL certificate generated:"
echo "   Certificate: $SSL_DIR/cert.pem"
echo "   Private Key: $SSL_DIR/key.pem"
echo ""
echo "To enable HTTPS, set environment variables:"
echo "   export NEUROLINUX_SSL_CERT=$SSL_DIR/cert.pem"
echo "   export NEUROLINUX_SSL_KEY=$SSL_DIR/key.pem"
echo ""
echo "Or add to /etc/neurolinux/neurolinux.env"
