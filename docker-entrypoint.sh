#!/bin/sh
set -eu

if [ -z "${APP_KEY:-}" ] && [ ! -s .env ]; then
    key=$(runuser -u www-data -- php artisan key:generate --show --no-interaction)
    (umask 077; printf 'APP_KEY=%s\n' "$key" > storage/app/.env.tmp)
    chown www-data:www-data storage/app/.env.tmp
    mv storage/app/.env.tmp storage/app/.env
fi

if [ ! -f "$DB_DATABASE" ]; then
    runuser -u www-data -- touch "$DB_DATABASE"
fi
runuser -u www-data -- php artisan migrate --force --no-interaction

seed_marker=storage/app/.demo-seeded
if [ ! -f "$seed_marker" ]; then
    runuser -u www-data -- php artisan db:seed --force --no-interaction
    runuser -u www-data -- touch "$seed_marker"
fi

exec docker-php-entrypoint "$@"
