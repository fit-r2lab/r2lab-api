#!/bin/bash
#
# Initial setup on a fresh Fedora VM.
#
# Usage:
#   ssh root@r2lab.inria.fr
#   git clone <repo-url> /root/r2lab-api
#   cd /root/r2lab-api
#   /root/r2lab-api/deploy/setup.sh /path/to/r2lab.pgdump
#

set -euo pipefail

DUMP=${1:?Usage: $0 <pgdump-file>}
# resolve now, as we change directory further down
DUMP=$(realpath "${DUMP}")

echo "=== Installing system packages ==="
dnf install -y postgresql-server postgresql-contrib python3 python3-pip tar curl sudo

echo "=== Initializing PostgreSQL ==="
postgresql-setup --initdb 2>/dev/null || true
systemctl enable --now postgresql

if ! command -v uv &>/dev/null; then
  echo "=== Installing uv ==="
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"

echo "=== Setting up Python venv and dependencies ==="
# uv works on the project in the current directory
cd "$(dirname "$0")/.."
# absolute path of the repo, needed for the symlinks below
ROOT=$PWD
[[ -d .venv ]] || uv venv .venv
uv sync

echo "=== Creating .env ==="
if [[ ! -f .env ]]; then
  cp deploy/.env.example .env
  # generate a random JWT secret
  JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
  sed -i "s/change-me-to-a-random-string/${JWT_SECRET}/" .env
  echo "Created .env — review and adjust settings in ${ROOT}/.env"
fi

# no longer needed: postgres does not access anything in /root
# echo "=== Tweaking access rights for postgres in /root ==="
# chmod o+r,o+x /root

echo "=== Restoring database ==="
deploy/restore-db.sh "${DUMP}"

echo "=== Installing backups-rotate ==="
pip install backups-rotate
ln -sf "${ROOT}/deploy/backups-rotate.yaml" /etc/backups-rotate.yaml

echo "=== Installing systemd services ==="
ln -sf "${ROOT}/deploy/r2lab-api.service" /etc/systemd/system/
ln -sf "${ROOT}/deploy/r2lab-backup.service" /etc/systemd/system/
ln -sf "${ROOT}/deploy/r2lab-backup.timer" /etc/systemd/system/
ln -sf "${ROOT}/deploy/backups-rotate.service" /etc/systemd/system/
ln -sf "${ROOT}/deploy/backups-rotate.timer" /etc/systemd/system/
ln -sf "${ROOT}/deploy/r2lab-slice-warning.service" /etc/systemd/system/
ln -sf "${ROOT}/deploy/r2lab-slice-warning.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now r2lab-api
systemctl enable --now r2lab-backup.timer
systemctl enable --now backups-rotate.timer
systemctl enable --now r2lab-slice-warning.timer

echo
echo "=== Setup complete ==="
echo "  Service status:  systemctl status r2lab-api"
echo "  Logs:            journalctl -u r2lab-api -f"
echo "  Config:          ${ROOT}/.env"
