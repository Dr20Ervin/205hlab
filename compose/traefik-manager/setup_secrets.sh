#!/bin/bash
set -euo pipefail

# Generate cryptographically strong secrets for Traefik Manager and Traefik's internal :8081 API
SECRET_KEY=$(openssl rand -hex 32)
OTP_ENCRYPTION_KEY=$(openssl rand 32 | base64 | tr -d '\n' | tr '+/' '-_')
TRAEFIK_API_USER="traefik-manager"
TRAEFIK_API_PASSWORD=$(openssl rand -hex 24)

echo "============================================================"
echo "Generated Traefik Manager Secrets"
echo "Inject these into Dockhand's encrypted vault (or local .env)"
echo "============================================================"
echo "SECRET_KEY=${SECRET_KEY}"
echo "OTP_ENCRYPTION_KEY=${OTP_ENCRYPTION_KEY}"
echo "TRAEFIK_API_USER=${TRAEFIK_API_USER}"
echo "TRAEFIK_API_PASSWORD=${TRAEFIK_API_PASSWORD}"
echo ""
echo "============================================================"
echo "Generated Traefik Internal API BasicAuth (compose/traefik)"
echo "Inject TRAEFIK_API_BASICAUTH into compose/traefik's vault"
echo "============================================================"
if command -v htpasswd >/dev/null 2>&1; then
  TRAEFIK_API_BASICAUTH=$(htpasswd -nbB "$TRAEFIK_API_USER" "$TRAEFIK_API_PASSWORD")
  echo "TRAEFIK_API_BASICAUTH=${TRAEFIK_API_BASICAUTH}"
elif command -v docker >/dev/null 2>&1; then
  TRAEFIK_API_BASICAUTH=$(docker run --rm httpd:2-alpine htpasswd -nbB "$TRAEFIK_API_USER" "$TRAEFIK_API_PASSWORD")
  echo "TRAEFIK_API_BASICAUTH=${TRAEFIK_API_BASICAUTH}"
else
  echo "htpasswd and docker not found. Generate the bcrypt pair on your server with:"
  echo "  htpasswd -nbB '${TRAEFIK_API_USER}' '${TRAEFIK_API_PASSWORD}'"
fi
