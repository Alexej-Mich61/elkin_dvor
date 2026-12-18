# AGENTS.md — инструкции и контекст для ИИ-агентов

## Что это
Интернет-магазин живых новогодних ёлок с доставкой (Ростов-на-Дону). Без онлайн-оплаты:
посетитель оформляет заказ → клиент и менеджер получают письмо с номером заказа →
оплата наличными при доставке. В планах: промокоды и акции.
Стадия: выполнены этапы 0 (основа), 1 (модели каталога и админка),
2 (публичная главная, страницы категорий/товаров, SEO-основа),
3 (сессионная корзина), 4 (промокоды и единый расчёт),
5 (покупатели, оформление заказа, подтверждение, админка заказов),
6 (почтовая очередь в БД, команда `send_order_emails`, логи отправки),
7 (работа менеджеров: staff-страницы «Заказы» и «Клиентская база», права
группы «Менеджер», Excel-экспорт, вход сотрудников),
8 (итоговая проверка и эксплуатация: полный сценарий, антиспам формы
заказа, production-настройки, резервное копирование `backup_db`,
инструкция администратора) и 9 (заявки на обратный звонок: кнопки в
контактах главной и карточке товара, модальная форма с HTMX, staff-страница
«Звонки», письмо менеджеру через общую очередь), 10 (страница офлайн-точек
продаж `/offline-points/` с картой Яндекса и секция со ссылкой на главной)
и 11 (викторина «Секретный промокод» на главной: модальное окно на Alpine.js
с копированием кода, открывается по клику на парящую подарочную коробку в hero
у правого нижнего угла красного баннера, промокод «КОЗА» 20% создаётся
миграцией `orders.0005_quiz_promo_code`).
Проект готов к публикации
на Linux-сервере (gunicorn + whitenoise + nginx; развёртывание — readme.md).

## Документация
Перед началом этапа читать `ROADMAP.md` и `docs/architecture.md`. Не считать описанную там целевую функциональность уже реализованной.

- [ROADMAP.md](ROADMAP.md) — порядок этапов, задачи, критерии готовности и текущие отметки выполнения.
- [docs/architecture.md](docs/architecture.md) — целевая архитектура и принятые решения: модели, корзина, оформление заказа, почтовая очередь, права, безопасность.
- [docs/structure.md](docs/structure.md) — структура проекта и назначение файлов и каталогов.
- [docs/models.md](docs/models.md) — реализованные модели и связи (актуальное состояние, кратко).
- [docs/routes.md](docs/routes.md) — URL-маршруты сайта.
- [docs/conventions.md](docs/conventions.md) — договорённости кода: стили и палитра, почта, HTMX/Alpine, staff-страницы, именование.
- [docs/pitfalls.md](docs/pitfalls.md) — особенности и грабли окружения и инструментов.
- [docs/admin-guide.md](docs/admin-guide.md) — инструкция администратора: каталог, промокоды, заказы, пользователи, почта, резервные копии, логи.

Правила поддержания документов: план изменился → `ROADMAP.md`; архитектурные
решения → `docs/architecture.md`; структура, маршруты, модели, договорённости →
соответствующий файл `docs/`; команды, стек, окружение → этот файл.
Этот файл — точка входа: рабочий контекст, команды и ссылки, не история сессий.

## Стек
Python 3.14 · Django 6.1.2 · SQLite · django-tailwind 4.6 (Tailwind CSS 4 + daisyUI 5) ·
python-dotenv · Pillow (обязателен для `ImageField`) · openpyxl 3.1 (Excel-экспорт,
этап 7) · Alpine.js и HTMX (CDN, подключены в `templates/base.html`).
django-browser-reload — только при `DEBUG=True`.
Production (Linux): gunicorn (WSGI) + whitenoise (статика из `STATIC_ROOT`,
manifest-хранилище при `DEBUG=False`); TLS и раздача `media/` — на nginx.

## Команды (Windows, venv в ./venv)
```bash
# установка зависимостей
venv/Scripts/pip.exe install -r requirements.txt

# однократная сборка Tailwind (production-режим, сканирует шаблоны корректно)
npm --prefix theme/static_src run build

# dev-режим: два терминала
# терминал 1 — компилятор Tailwind в режиме watch
venv/Scripts/python.exe manage.py tailwind start
# терминал 2 — Django-сервер
venv/Scripts/python.exe manage.py runserver                     # http://127.0.0.1:8000/

# миграции
venv/Scripts/python.exe manage.py makemigrations
venv/Scripts/python.exe manage.py migrate

# тесты
venv/Scripts/python.exe manage.py test                  # тесты shop, cart и orders

# права менеджера (этап 7): создание/синхронизация группы «Менеджер».
# Идемпотентна; запускать после migrate и при изменении состава прав.
# Флаг is_staff на самом пользователе включается вручную (в админке).
venv/Scripts/python.exe manage.py ensure_manager_group

# почтовая очередь (этап 6): однократная отправка готовых писем
venv/Scripts/python.exe manage.py send_order_emails     # до 20 писем; --batch N
send_emails.bat                                          # то же для Windows (двойной клик)
# регулярный запуск — через Планировщик заданий Windows (задание на send_emails.bat
# с параметром --no-pause, чтобы окно не ждало нажатия клавиши, например раз в минуту)
# или cron на Linux; параллельные запуски безопасны.

# резервная копия SQLite (этап 8): онлайн-снимок без остановки сайта,
# integrity_check, gzip, ротация (--keep, по умолчанию 30) в backups/
venv/Scripts/python.exe manage.py backup_db
# регулярный запуск — cron на сервере (пример в readme.md); восстановление —
# по docs/admin-guide.md.

# проверки; отдельного линтера НЕТ, используем системные чеки Django
venv/Scripts/python.exe manage.py check
# production-проверки (этап 8): с боевыми env (DEBUG=False, ALLOWED_HOSTS, сильный
# SECRET_KEY); остаётся сознательное предупреждение W021 (HSTS-preload не включён)
DEBUG=False ALLOWED_HOSTS=example.com venv/Scripts/python.exe manage.py check --deploy
```
Завершение `tailwind start` — Ctrl+C. Нужен Node.js.

## Ключевые правила (кратко)
Полный список — [docs/conventions.md](docs/conventions.md), грабли — [docs/pitfalls.md](docs/pitfalls.md).

- Комментарии в коде — на русском.
- Цены, скидки и итоги считаются только на сервере (`orders.services.calculate_totals`); суммы из браузера не доверенные.
- Почта уходит только через очередь `OutgoingEmail`; SMTP делает `manage.py send_order_emails`.
- Корзина сессионная: в сессии только `{variant_id: quantity}` и код промокода; логика — в `cart/services.py`, views тонкие.
- Стили править только в `theme/static_src/src/styles.css`; собранный `theme/static/css/dist/styles.css` не править вручную — пересобирать командой `npm --prefix theme/static_src run build`.
- Кастомного user model нет (`auth_user`); новые зависимости и приложения — только с отдельным обоснованием.
- На публичных страницах не должен стоять `X-Frame-Options` (иначе ломаются Вебвизор, карты и аналитика форм Метрики): показ в iframe разрешён через CSP `frame-ancestors` в `config/middleware.py`, `X-Frame-Options: DENY` сохранён только на служебных разделах и не-200/POST/не-HTML ответах.
- Работа — по одному этапу ROADMAP, без незапрошенного крупного рефакторинга.

## Завершение итерации
- Запустить `manage.py check` и относящиеся к изменениям тесты.
- Вручную проверить реализованный сценарий, если он имеет пользовательский интерфейс.
- Просмотреть diff: в нём не должно быть секретов, сгенерированного мусора и незапрошенных изменений.
- Отметить только действительно проверенные задачи в `ROADMAP.md`.
- Обновить `AGENTS.md` и соответствующие файлы `docs/` при изменении команд, структуры, окружения или договорённостей.
- Завершать этап отдельным Git-коммитом.
