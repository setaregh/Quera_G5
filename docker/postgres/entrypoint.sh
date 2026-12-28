#!/bin/sh
# Check the passwords before PostgreSQL creates its data directory. The official image runs the
# first-start SQL only once, so a failure halfway would leave a database without its roles.
set -eu

problem=0
for name in POSTGRES_PASSWORD DB_PASSWORD DB_MIGRATOR_PASSWORD DB_READONLY_PASSWORD; do
    value=$(printenv "$name" || true)
    if [ "${#value}" -lt 16 ]; then
        echo "$name must have at least 16 characters. Check .env and .env.admin." >&2
        problem=1
    fi
done
[ "$problem" -eq 0 ] || exit 1

exec docker-entrypoint.sh "$@"
