#!/bin/sh
# Запуск на хостинге: таблицы, стили, данные для показа, веб-сервер
set -e
# Если ключ не задан, он создаётся при запуске
export SECRET_KEY="${SECRET_KEY:-$(python -c 'import secrets; print(secrets.token_urlsafe(50))')}"
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py demo_data
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers 2
