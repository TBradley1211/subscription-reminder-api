#!/bin/sh
set -eu

python -m flask --app 'subscription_reminder:create_app("production")' db upgrade

exec gunicorn --bind "0.0.0.0:${PORT:-8000}" 'subscription_reminder:create_app("production")'
