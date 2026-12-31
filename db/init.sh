#!/bin/sh
# Corre una sola vez, cuando el volumen está vacío. Crea roles y las dos bases.
# Ningún rol de Argos es superusuario ni saltea RLS.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" \
  -v owner_pw="$ARGOS_OWNER_PASSWORD" \
  -v api_pw="$ARGOS_API_PASSWORD" \
  -v sync_pw="$ARGOS_SYNC_PASSWORD" <<'SQL'
CREATE ROLE argos_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'owner_pw';
CREATE ROLE argos_api   LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'api_pw';
CREATE ROLE argos_sync  LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'sync_pw';

CREATE DATABASE argos_vulnerabilidades OWNER argos_owner;
CREATE DATABASE argos_usuarios OWNER argos_owner;

REVOKE ALL ON DATABASE argos_vulnerabilidades FROM PUBLIC;
REVOKE ALL ON DATABASE argos_usuarios FROM PUBLIC;
GRANT CONNECT ON DATABASE argos_vulnerabilidades TO argos_api, argos_sync;
GRANT CONNECT ON DATABASE argos_usuarios TO argos_api, argos_sync;
SQL
