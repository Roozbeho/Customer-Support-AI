#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    --set app_database="$APP_DATABASE" --set app_password="$APP_PASSWORD" \
    --set migration_password="$MIGRATION_PASSWORD" \
    --set idp_password="$IDP_PASSWORD" --set filer_password="$FILER_PASSWORD" <<'SQL'
CREATE ROLE support_app LOGIN PASSWORD :'app_password';
CREATE ROLE support_migrate LOGIN PASSWORD :'migration_password';
CREATE ROLE oidc LOGIN PASSWORD :'idp_password';
CREATE ROLE filer LOGIN PASSWORD :'filer_password';
CREATE DATABASE :"app_database" OWNER support_migrate;
CREATE DATABASE oidc OWNER oidc;
CREATE DATABASE filer OWNER filer;
REVOKE CONNECT ON DATABASE :"app_database" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"app_database" TO support_app;
REVOKE CONNECT ON DATABASE oidc FROM PUBLIC;
REVOKE CONNECT ON DATABASE filer FROM PUBLIC;
SQL
