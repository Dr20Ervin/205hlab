#!/bin/bash
set -euo pipefail

# Generate a cryptographically strong PostgreSQL password for Vaultwarden
POSTGRES_PASSWORD=$(openssl rand -hex 16)

echo "============================================================"
echo "Generated Vaultwarden PostgreSQL Password"
echo "Inject these into Dockhand's encrypted vault (or local .env)"
echo "============================================================"
echo "POSTGRES_PASSWORD=${POSTGRES_PASSWORD}"
echo ""
echo "============================================================"
echo "Generate Argon2id PHC Hash for VW_ADMIN_TOKEN"
echo "============================================================"
echo "Run the following command interactively to generate an Argon2id"
echo "hash for the /admin panel (never store a plaintext admin token):"
echo ""
echo "  docker run --rm -it ghcr.io/dani-garcia/vaultwarden:1.37.5 /vaultwarden hash"
echo ""
echo "Note: When pasting the \$argon2id\$... hash into Dockhand's"
echo "encrypted secret UI, paste it as-is (no \$\$ escaping needed)."
echo "If using a local .env file with docker compose, wrap it in"
echo "single quotes: VW_ADMIN_TOKEN='\$argon2id\$...'"
