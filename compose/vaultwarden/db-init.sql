-- =============================================================================
-- Vaultwarden PostgreSQL 18 Initialization (ADR-001)
-- Execute on the server level (default database, e.g. postgres) before startup
-- =============================================================================
-- Generate a random password: openssl rand -hex 16
CREATE USER vaultwarden_app WITH PASSWORD 'your_secure_password';
CREATE DATABASE vaultwarden OWNER vaultwarden_app;
GRANT ALL PRIVILEGES ON DATABASE vaultwarden TO vaultwarden_app;
