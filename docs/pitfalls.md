# Особенности и грабли

Известные особенности окружения и инструментов. Перед отладкой «странного»
поведения проверить список — возможно, это уже известная особенность.

- `tailwind start` в django-tailwind 4.6 запускает ТОЛЬКО компилятор Tailwind (watch),
  Django-сервер не стартует — dev-режим требует двух терминалов (команды в `AGENTS.md`).
- Сборка Tailwind 4.3.3 с `NODE_ENV=development` в этом проекте НЕ сканирует шаблоны
  Django: классы, которые встречаются только в `templates/*.html`, молча пропадают
  из собранного `styles.css` (авто-детект и `@source` не помогают). Production-режим
  сканирует корректно, поэтому скрипт `dev` в `theme/static_src/package.json` переведён
  на `NODE_ENV=production` (`--watch` сохранён). Если класс «не применился» —
  проверить `grep -F 'класс{' theme/static/css/dist/styles.css`: класса нет — значит
  нужна пересборка, перезапуск `runserver` ни на что не влияет.
- `NPM_BIN_PATH` берётся из окружения, по умолчанию `npm.cmd` на Windows / `npm` иначе.
  django-tailwind запускает npm через subprocess без shell, поэтому на Windows нужен
  именно `npm.cmd`. Нестандартный путь к Node — задать `NPM_BIN_PATH` в `.env`.
- `requirements.txt` — UTF-8 без BOM (перекодирован из UTF-16); не пересохранять «вслепую».
- Два `base.html`: `templates/base.html` (каркас сайта) и `theme/templates/base.html`
  (демо django-tailwind) — не путать.
- `django_browser_reload` (приложение, middleware, URL) подключается только при `DEBUG=True`;
  в production его нет.
- Django кэширует скомпилированные шаблоны в памяти процесса; при `runserver --noreload`
  правки шаблонов НЕ подхватываются (stat-автоинвалидация не работает) — сервер
  нужно перезапускать вручную, иначе ручная проверка увидит старые partials.
- Локаль `ru-ru`, зона `Europe/Moscow`; `USE_TZ=True` — в БД время в UTC, показ по Москве.
- `100vw` включает ширину вертикальной полосы прокрутки (~15 px на Windows), а
  `position: fixed; right: ...` отсчитывается от области без неё — для отступов
  фиксированных панелей от центрированного `.container` использовать `100%`
  в `calc()`, а не `100vw` (пример — `.contacts-bar` в `styles.css`).
- В Tailwind 4 утилиты `translate-x-*` / `-translate-x-*` задают CSS-свойство
  `translate`, а не `transform`: при сбросе сдвига своим CSS сбрасывать `translate`.
- `ALLOWED_HOSTS` читается из `.env`; с `DEBUG=False` без него — ошибки.
- Линтер не настроен — минимальная проверка: `manage.py check` и `manage.py test`.
- Slug'и каталога создаются с `allow_unicode=True` (кириллица), поэтому стандартный
  конвертер `<slug:...>` Django (только ASCII) не подходит — в `shop/urls.py` зарегистрирован
  `UnicodeSlugConverter` (`uslug`). URL в sitemap отдаются в percent-encoding — это нормально.
- daisyUI 5.7 НЕ поддерживает объекты кастомных тем в `@plugin "daisyui" { themes: {...} }`
  (объект молча игнорируется). Палитра проекта переопределяется в `styles.css` через
  переменные в `:root` (специфичность выше, чем у `:where(:root)` из темы daisyUI);
  подключена только светлая тема (`themes: "light --default"`), автотёмная по
  `prefers-color-scheme` отключена.
- Демо-фото товаров в `media/products/images/` — сгенерированные заглушки (цветные квадраты
  с подписью), а не битые картинки.
- `manage.py shell -c "..."` через Git Bash портит кириллицу в аргументе
  (строки попадают в БД битые). Скрипты с кириллицей запускать из UTF-8-файла:
  `manage.py shell -c "exec(compile(open('scripts/x.py', encoding='utf-8').read(), 'x.py', 'exec'))"`.
- Нормализация промокода — только trim + верхний регистр: «Ё» и «Е» считаются
  разными символами, код «ЁЛКА10» не совпадёт с «ЕЛКА10».
- Контакты (телефон, Telegram/MAX, e-mail, адрес) живут в константе `SHOP_CONTACTS`
  в `shop/context_processors.py` (её же используют письма из `orders/emails.py`).
- `send_emails.bat` включает `chcp 65001` и `PYTHONUTF8=1`: без этого console
  backend может упасть с `[Errno 22] Invalid argument` при выводе кириллицы
  в чужую консоль/лог планировщика — письмо тогда уйдёт в повтор, а не в sent.
  Своими запусками `manage.py send_order_emails` учитывай то же самое.
- В Django 6.1 шаблонный комментарий `{# ... #}` НЕ пересекает переводы строк
  (многострочный выводится как текст) — многострочные комментарии только через
  `{% comment %}`.
- Липкая шапка: `sticky` повешен на обёртку `<div x-data>` в `header.html`,
  а не на сам `<header>` — родитель header'а это обёртка высотой самой шапки
  (drawer-шаблон инертен), «липнуть» внутри неё негде; у обёртки родитель —
  `body` на всю высоту страницы.
- gunicorn ставится на Windows, но НЕ запускается (`import fcntl` — Unix-only):
  это production-сервер для Linux, на Windows разработка идёт через runserver.
- Антиспам-лимит checkout (`CHECKOUT_RATE_LIMIT`, по умолчанию 30/час) считает
  отправки в локальном кэше процесса по IP. В тестах все клиенты ходят с
  127.0.0.1 и делят один счётчик — новые тесты оформления должны либо
  укладываться в лимит, либо передавать свой `HTTP_X_FORWARDED_FOR`
  (пример — `CheckoutSpamProtectionTests`) и чистить кэш (`cache.clear()`).
- `check --deploy` сознательно оставляет предупреждение W021: HSTS-preload
  не включён (заявка в браузерный preload-список необратима, включается
  отдельно через `SECURE_HSTS_PRELOAD=True` после обдумывания).
- SMTP-сервер (mail.ru) проверяет получателя: письмо на несуществующий/чужой
  домен (например, test@example.com) отклоняется 550 и уходит в `failed`
  без повторов — это штатная обработка постоянной ошибки, а не сбой очереди.
- Инструкция Яндекса с `add_header X-Frame-Options $frame_options;` в nginx
  НЕ работает сама по себе при Django `XFrameOptionsMiddleware`: `add_header`
  не удаляет заголовок апстрима, ответы получают сразу `X-Frame-Options: DENY`
  от gunicorn и ещё `SAMEORIGIN` от nginx. Если править заголовки в nginx —
  сначала `proxy_hide_header X-Frame-Options;`. У нас вместо этого
  `PublicFrameOptionsMiddleware` в Django заменяет `X-Frame-Options` на CSP
  `frame-ancestors` на публичных страницах. Два значения `X-Frame-Options` или
  `DENY`+CSP без удаления заголовка не допускать.
- `localStorage` в cross-site iframe разделён по сайту верхнего уровня
  (Chrome storage partitioning): `cookie_consent` посетителя внутри фрейма
  `metrika.yandex.ru` не виден. Поэтому cookie-баннер и Метрика внутри любого
  разрешённого CSP iframe запускаются сразу (ветка `window.self !== window.top`).
- При проверке фреймов в Chrome 159+ из публичного origin на `127.0.0.1` браузер
  блокирует запрос своим `net::ERR_BLOCKED_BY_LOCAL_NETWORK_ACCESS_CHECKS`
  (даже `localhost` → `127.0.0.1`) — это блокировка локальной сети браузера, а
  не нашего сайта. Для проверки с реальным origin `metrika.yandex.ru` на локальной
  машине подсовывать тестовый HTML через CDP `Fetch.fulfillRequest` на боевом
  HTTPS-сайте (`https://elkin-dvor.ru`), а cross-origin фреймы инспектировать
  через их отдельные target в `/json/list` (OOPIF).
