#!/bin/bash
#
# Restore the r2lab database from a pgdump file.
#
# Usage:
#   /root/r2lab-api/deploy/restore-db.sh /path/to/r2lab.pgdump

set -euo pipefail

if systemctl is-active --quiet r2lab-api 2>/dev/null; then
  echo "ERROR: r2lab-api service is running — stop it first:"
  echo "  systemctl stop r2lab-api"
  exit 1
fi

DUMP=${1:?Usage: $0 <pgdump-file>}
DB_NAME=r2lab
# resolve now, as we change directory further down
DUMP=$(realpath "${DUMP}" 2>/dev/null || echo "${DUMP}")

# check this before we drop anything
if [[ ! -r "${DUMP}" ]]; then
  echo "ERROR: cannot read ${DUMP}"
  exit 1
fi

# a fresh initdb has no root role, and a database dump does not carry roles
echo "=== Ensuring the root role exists ==="
if [[ -z $(sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='root'") ]]; then
  sudo -u postgres createuser --superuser root
fi

echo "=== Dropping and recreating database ==="
sudo -u postgres dropdb --if-exists "${DB_NAME}"
sudo -u postgres createdb --owner=root "${DB_NAME}"

echo "=== Restoring from ${DUMP} ==="
# postgres cannot read in /root: let the calling shell (root)
# open the dump file, and feed it to pg_restore on stdin
sudo -u postgres pg_restore \
  --no-owner --no-privileges --role=root \
  --dbname="${DB_NAME}" \
  < "${DUMP}"

echo "=== Rebuilding indexes and refreshing collation version ==="
# harmless right after a restore, and silences the 'collation version
# mismatch' warning after an OS upgrade; both commands are idempotent
sudo -u postgres psql -d "${DB_NAME}" -c "REINDEX DATABASE ${DB_NAME};"
sudo -u postgres psql -d "${DB_NAME}" -c "ALTER DATABASE ${DB_NAME} REFRESH COLLATION VERSION;"

echo "=== Configuring pg_hba.conf ==="
PG_DATA=$(sudo -u postgres psql -tc "SHOW data_directory" | xargs)
cat > "${PG_DATA}/pg_hba.conf" <<'HBA'
# single-purpose VM — trust all local connections
local   all   all                     trust
host    all   all   127.0.0.1/32      trust
host    all   all   ::1/128           trust
HBA
systemctl reload postgresql

echo "=== Stamping alembic to head ==="
# alembic reads alembic.ini and .env from the current directory
cd "$(dirname "$0")/.."
.venv/bin/alembic stamp head

echo "=== Done ==="
