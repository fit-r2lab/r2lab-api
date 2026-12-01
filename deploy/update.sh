#!/bin/bash
#
# Apply the current checkout to the running service: sync the venv and restart.
#
# Called by r2lab-embedded/services/run-updates.sh after it has moved this
# repo to the latest origin commit; can also be run by hand to force a redeploy.
# Note that the git update itself is NOT done here, since resetting a repo
# under a running script is unsafe.
#
# Migrations are applied by ExecStartPre in r2lab-api.service.
#
# If the python that uv would pick for a fresh venv (e.g. after an OS upgrade)
# differs from the one the existing .venv was built with, or if the venv is
# broken, the venv is deleted and rebuilt.
#

set -euo pipefail

cd "$(dirname "$0")/.."

export PATH="/root/.local/bin:$PATH"

pyver='import sys; print("%d.%d" % sys.version_info[:2])'
# the python uv would use for a new venv (ignoring the existing .venv)
want_python=$(uv python find --no-project --system 2>/dev/null || true)
want=$([[ -n "${want_python}" ]] && "${want_python}" -c "${pyver}" 2>/dev/null || true)
# the one the current venv is using ('none' if absent or broken)
have=$(.venv/bin/python -c "${pyver}" 2>/dev/null || echo none)
if [[ -n "${want}" && "${want}" != "${have}" && "${have}" != none ]] \
   || [[ "${have}" == none && -e .venv ]]; then
  echo "python changed (venv: ${have}, system: ${want:-?}) - recreating .venv"
  rm -rf .venv
fi

uv sync --frozen
systemctl daemon-reload
systemctl restart r2lab-api
