#!/bin/bash
set -euo pipefail

# Generate cryptographically strong root credentials for RustFS
RUSTFS_ACCESS_KEY=$(openssl rand -hex 16)
RUSTFS_SECRET_KEY=$(openssl rand -hex 32)

echo "============================================================"
echo "Generated RustFS Root Credentials"
echo "Inject these into Dockhand's encrypted vault (or local .env)"
echo "============================================================"
echo "RUSTFS_ACCESS_KEY=${RUSTFS_ACCESS_KEY}"
echo "RUSTFS_SECRET_KEY=${RUSTFS_SECRET_KEY}"
