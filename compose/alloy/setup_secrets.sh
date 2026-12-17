#!/bin/bash
set -euo pipefail

# Generate cryptographically strong BasicAuth credentials for Cloudflare OTLP log ingestion
CF_OTLP_USER="cf-otlp"
CF_OTLP_PASSWORD=$(openssl rand -hex 32)
CF_OTLP_AUTH_HEADER="Basic $(printf '%s:%s' "$CF_OTLP_USER" "$CF_OTLP_PASSWORD" | base64 | tr -d '\n')"

CF_OTLP_BASICAUTH=""
if command -v htpasswd >/dev/null 2>&1; then
  CF_OTLP_BASICAUTH=$(htpasswd -nbB "$CF_OTLP_USER" "$CF_OTLP_PASSWORD")
elif command -v python3 >/dev/null 2>&1; then
  BCRYPT_HASH=$(python3 -c 'import bcrypt, sys; print(bcrypt.hashpw(sys.argv[1].encode(), bcrypt.gensalt(rounds=5)).decode())' "$CF_OTLP_PASSWORD" 2>/dev/null || true)
  if [ -n "$BCRYPT_HASH" ]; then
    CF_OTLP_BASICAUTH="${CF_OTLP_USER}:${BCRYPT_HASH}"
  fi
fi

if [ -z "$CF_OTLP_BASICAUTH" ] && command -v docker >/dev/null 2>&1; then
  CF_OTLP_BASICAUTH=$(docker run --rm httpd:2-alpine htpasswd -nbB "$CF_OTLP_USER" "$CF_OTLP_PASSWORD")
fi

echo "1. Alloy Stack (compose/alloy Dockhand vault)"
if [ -n "$CF_OTLP_BASICAUTH" ]; then
  echo "Paste verbatim with single \$ signs in Dockhand (or single-quoted in local .env):"
  echo "CF_OTLP_BASICAUTH=${CF_OTLP_BASICAUTH}"
else
  echo "htpasswd, python3-bcrypt, and docker were not found. Generate the bcrypt pair on your server with:"
  echo "  htpasswd -nbB '${CF_OTLP_USER}' '${CF_OTLP_PASSWORD}'"
  echo "Then paste CF_OTLP_BASICAUTH=<user>:<hash> verbatim with single \$ signs in Dockhand."
fi
echo "2. Cloudflare OTLP Destination Custom Header"
echo "Endpoint URL: https://otlp-cf.205hlab.com/v1/logs"
echo "Header Name:  Authorization"
echo "Header Value: ${CF_OTLP_AUTH_HEADER}"
echo "3. Reference Credentials (save in password manager if needed)"
echo "CF_OTLP_USER=${CF_OTLP_USER}"
echo "CF_OTLP_PASSWORD=${CF_OTLP_PASSWORD}"
