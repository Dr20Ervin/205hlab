-- Create a random password for the crowdsec_app user: openssl rand -hex 24
CREATE USER crowdsec_app WITH PASSWORD 'your_secure_password';
CREATE DATABASE crowdsec OWNER crowdsec_app;
GRANT ALL PRIVILEGES ON DATABASE crowdsec TO crowdsec_app;
-- Note: `\c crowdsec` is psql-only. In Adminer, run the first 3 lines,
-- select the `crowdsec` database, then run `ALTER SCHEMA public OWNER TO crowdsec_app;`
\c crowdsec
ALTER SCHEMA public OWNER TO crowdsec_app;
