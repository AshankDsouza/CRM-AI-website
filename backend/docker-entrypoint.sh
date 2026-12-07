#!/bin/sh
set -e

# Create demo users and load the sample CSVs into any empty tables (idempotent) unless disabled.
if [ "${SEED_DEMO_USERS:-false}" = "true" ]; then
  python -m app.seed
fi

exec "$@"
