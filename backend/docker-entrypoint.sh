#!/bin/sh
set -e

# Create demo users (idempotent) unless disabled.
if [ "${SEED_DEMO_USERS:-false}" = "true" ]; then
  python -m app.seed
fi

exec "$@"
