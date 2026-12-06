#!/bin/bash
set -euo pipefail

# Generate cryptographically strong secrets for CrowdSec, Traefik bouncer, and Traefik Manager
POSTGRES_PASSWORD=$(openssl rand -hex 24)
CROWDSEC_BOUNCER_API_KEY=$(openssl rand -hex 32)
CROWDSEC_TM_API_KEY=$(openssl rand -hex 32)
CROWDSEC_MACHINE_PASSWORD=$(openssl rand -hex 24)

echo "============================================================"
echo "1. CrowdSec Stack (compose/crowdsec Dockhand vault)"
echo "============================================================"
echo "POSTGRES_PASSWORD=${POSTGRES_PASSWORD}"
echo "CROWDSEC_BOUNCER_API_KEY=${CROWDSEC_BOUNCER_API_KEY}"
echo "CROWDSEC_TM_API_KEY=${CROWDSEC_TM_API_KEY}"
echo ""
echo "============================================================"
echo "2. Traefik Stack (compose/traefik Dockhand vault)"
echo "============================================================"
echo "CROWDSEC_BOUNCER_API_KEY=${CROWDSEC_BOUNCER_API_KEY}"
echo ""
echo "============================================================"
echo "3. Traefik Manager Stack (compose/traefik-manager vault)"
echo "============================================================"
echo "CROWDSEC_API_KEY=${CROWDSEC_TM_API_KEY}"
echo "CROWDSEC_MACHINE_ID=traefik-manager"
echo "CROWDSEC_MACHINE_PASSWORD=${CROWDSEC_MACHINE_PASSWORD}"
echo ""
echo "============================================================"
echo "4. Run on Ubuntu Server AFTER CrowdSec starts (Step 5):"
echo "============================================================"
echo "docker exec crowdsec cscli machines add traefik-manager --password '${CROWDSEC_MACHINE_PASSWORD}' --force"
