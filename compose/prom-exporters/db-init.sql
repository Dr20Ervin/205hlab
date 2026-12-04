-- Provision least-privilege monitoring role for nbari/pg_exporter
CREATE ROLE postgres_exporter LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION CONNECTION LIMIT 5 PASSWORD 'your_secure_password';
GRANT pg_monitor TO postgres_exporter;
GRANT CONNECT ON DATABASE postgres TO postgres_exporter;

-- Enable query performance statistics (requires shared_preload_libraries='pg_stat_statements')
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
