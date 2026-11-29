# Ёлкин двор

Интернет-магазин живых новогодних ёлок с доставкой по Ростову-на-Дону.

Без онлайн-оплаты: покупатель оформляет заказ на сайте и получает письмо с номером
заказа, менеджер магазина — письмо с деталями заказа, оплата — наличными при доставке.
В планах — промокоды и акции.

Стек: Django 6, SQLite, Tailwind CSS + daisyUI, HTMX, Alpine.js.

## Подготовка (один раз)

1. Скопируйте `.env.example` в `.env` и задайте `SECRET_KEY`.
2. Установите зависимости:
   ```bash
   venv\Scripts\pip install -r requirements.txt
   ```
3. Примените миграции:
   ```bash
   venv\Scripts\python manage.py migrate
   ```

## Периодическая отправка писем (production, Linux)

Письма покупателю и менеджеру ставятся в очередь в БД при оформлении заказа.
Отправляет их команда `manage.py send_order_emails`; на сервере её запускает cron.

Добавьте задачу (`crontab -e`) с интервалом раз в 3 минуты:

```cron
*/3 * * * * cd /var/www/elki && /var/www/elki/venv/bin/python manage.py send_order_emails >> /var/www/elki/logs/mail_cron.log 2>&1
```

Пути замените на свои. Пересекающиеся запуски безопасны: каждое письмо
атомарно захватывается из очереди, временные ошибки SMTP повторяются
автоматически (до 5 попыток с паузой 5 минут). Для реальной отправки в `.env`
должен быть настроен SMTP (`EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`
и т.д.) — иначе письма уйдут в консольный лог, а не адресатам.

На Windows вместо cron используется задание Планировщика на `send_emails.bat`
(двойной клик по файлу — разовая отправка, окно остаётся открытым для проверки;
для задания Планировщика добавьте параметр `--no-pause`).

## Резервное копирование (production, Linux)

Команда `manage.py backup_db` снимает согласованную копию базы **без
остановки сайта** (Online Backup API SQLite), проверяет целостность,
сжимает gzip и складывает в `backups/` (хранятся последние 30 архивов).
Задание cron — два раза в день:

```cron
17 6,18 * * * cd /var/www/elki && /var/www/elki/venv/bin/python manage.py backup_db >> /var/www/elki/logs/backup_cron.log 2>&1
```

Копии лежат на том же сервере; выгрузка на S3 настраивается отдельно позже.
Восстановление из копии и работа с `media/` — в docs/admin-guide.md.

## Развёртывание на Linux (кратко)

1. Python 3.12+, `venv`, `pip install -r requirements.txt` (все пакеты
   кроссплатформенны; gunicorn — Unix-only, на Windows не запускается).
2. `.env`: сильный `SECRET_KEY`, `DEBUG=False`, боевые `ALLOWED_HOSTS`,
   SMTP. При `DEBUG=False` сами включаются HTTPS-редирект, secure-cookie
   и HSTS (отключаются переменными из `.env.example`).
3. `venv/bin/python manage.py migrate && venv/bin/python manage.py collectstatic`
   (собранный CSS уже в git — Node.js не нужен).
4. Запуск: `venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000`
   (юнит systemd). Статику раздаёт whitenoise; `media/` и TLS — nginx
   (`proxy_pass` на gunicorn + заголовок `X-Forwarded-Proto https`).
5. Cron — по разделам выше (письма, бэкап). Логи `logs/mail_cron.log` и
   `logs/backup_cron.log` ротируйте logrotate, например:
   ```
   /var/www/elki/logs/*_cron.log { weekly; rotate 8; missingok; notifempty }
   ```
6. Проверка: `DEBUG=False ALLOWED_HOSTS=ваш.домен venv/bin/python manage.py check --deploy`
   (допустимо одно предупреждение W021 — HSTS-preload сознательно не включён).

## Запуск сервера для ручной проверки (PyCharm)

**Способ 1 — терминал PyCharm (Alt+F12):**

```bash
venv\Scripts\python manage.py runserver
```

Если в PyCharm включено автоматическое активирование venv для терминала
(Settings → Tools → Terminal → Activate virtualenv), то venv уже активен и можно короче:

```bash
python manage.py runserver
```

**Способ 2 — конфигурация запуска (PyCharm Professional):**

Run → Edit Configurations → «+» → **Django Server** → задайте имя (например, `runserver`) → OK.
Дальше сервер запускается зелёной кнопкой Run.

Открыть в браузере: http://127.0.0.1:8000/

## Во время вёрстки

Во втором терминале держите включённым компилятор стилей — CSS пересобирается
при каждом изменении:

```bash
venv\Scripts\python manage.py tailwind start
```
