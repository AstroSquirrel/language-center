# Информационная система курсов иностранных языков

Веб-сервис курсов иностранных языков Университета Витте: запись слушателей, ведение учебных групп, расписания, посещаемости и оплат.

Автор: Куксгаузен Виктор Викторович

## Установка и запуск

1. Скопировать проект и создать виртуальное окружение:

   ```
   git clone https://github.com/AstroSquirrel/language-center.git
   cd language-center
   python -m venv .venv
   .venv\Scripts\activate          # Windows
   source .venv/bin/activate       # Linux, macOS
   pip install -r requirements.txt
   ```

2. Создать пользователя и базу данных в PostgreSQL (команды для `psql`):

   ```
   CREATE USER lingua WITH PASSWORD 'ваш_пароль' CREATEDB;
   CREATE DATABASE lingua OWNER lingua;
   ```

   Право `CREATEDB` нужно только для запуска тестов.

3. Скопировать `.env.example` в `.env` и заполнить: `SECRET_KEY`, `DB_PASSWORD` и пароль учётных записей для показа `DEMO_PASSWORD`. Для работы на своём компьютере указать `DEBUG=1`.
4. Создать таблицы и загрузить данные для показа:

   ```
   python manage.py migrate
   python manage.py demo_data
   ```

5. Запустить сервер командой `python manage.py runserver` и открыть http://127.0.0.1:8000/

## База данных

Структура таблиц и данные для показа лежат в файле `database/lingua.sql`. Его можно загрузить вместо команды `migrate`:

```
psql -U lingua -d lingua -f database/lingua.sql
```

Паролей в файле нет. Команда `python manage.py demo_data` задаёт их из `DEMO_PASSWORD` и создаёт файлы учебных материалов.

## Основные команды

- `python manage.py createsuperuser` – создать администратора
- `python manage.py demo_data` – загрузить данные для показа, повторный запуск безопасен
- `python manage.py test` – запустить тесты

## Роли

- **Слушатель** (`client`) – отправляет заявки, видит своё расписание, оценки, оплаты и учебные материалы
- **Менеджер** (`manager`) – рассматривает заявки, зачисляет в группы, ведёт журнал посещаемости, принимает оплаты, отвечает на вопросы с сайта
- **Администратор** (`admin`) – работает в панели `/admin/`: ведёт курсы, группы, преподавателей и новости, составляет расписание, управляет пользователями, смотрит статистику

Права зависят только от роли, её назначает администратор.

Пароль у записей для показа один, он берётся из `DEMO_PASSWORD`.

## Технологии

Python 3.12 и новее, Django 6.1, PostgreSQL 16. Шрифт Golos Text (лицензия OFL) хранится в проекте.
