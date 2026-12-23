# EASY GAME — веб-приложение для компьютерного клуба

Курсовой проект по дисциплине «Проектная деятельность 3» (СибГИУ, гр. ИП-23).
Веб-приложение дополняет систему управления клубом Gizmo: онлайн-бронирование мест,
схема зала, оплата, турниры и аналитика.

> Статус: **v0.4.0 — бронирование.** Функции добавляются по этапам, см. [CHANGELOG.md](CHANGELOG.md).

## Стек

- Python 3.12, Django 5
- PostgreSQL 16
- Шаблоны Django + JavaScript

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (на Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # Linux/macOS: cp .env.example .env
docker compose up -d            # PostgreSQL 16 в Docker (или установите PostgreSQL локально)
python manage.py migrate
python manage.py seed_club        # зоны, 20 мест, тарифы, правила
python manage.py createsuperuser  # учётная запись для /admin/
python manage.py runserver
```

Сайт: http://127.0.0.1:8000

## Регистрация

Код подтверждения из SMS в режиме разработки (`SMS_EMULATION=1`) показывается на странице
и пишется в консоль сервера.

## PostgreSQL без Docker

Если PostgreSQL установлен локально, создайте базу и пользователя под суперпользователем `postgres`:

```sql
CREATE USER easygame PASSWORD 'easygame' CREATEDB;
CREATE DATABASE easygame OWNER easygame;
\c easygame
CREATE EXTENSION IF NOT EXISTS btree_gist;
```

Расширение `btree_gist` нужно ограничению, которое запрещает две брони одного места на одно время.
