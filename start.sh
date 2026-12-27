#!/bin/sh
# Запуск на хостинге: таблицы, стили, данные для показа, веб-сервер
set -e
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py demo_data
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers 2
