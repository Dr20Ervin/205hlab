#!/bin/bash

# Generate secure random secrets
DB_PASSWORD=$(openssl rand -hex 16)

SQL_FILE="create_postgres_exporter_user.sql"

# Create and populate the SQL file with the generated password
cat <<EOF > "$SQL_FILE"
CREATE ROLE postgres_exporter LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION CONNECTION LIMIT 5 PASSWORD '$DB_PASSWORD';
GRANT pg_monitor TO postgres_exporter;
GRANT CONNECT ON DATABASE postgres TO postgres_exporter;
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
EOF

# Output the results to the terminal
echo "Successfully created: $SQL_FILE"
echo "Your generated POSTGRES_EXPORTER_PASSWORD is: $DB_PASSWORD"
