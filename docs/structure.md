# Структура проекта

Назначение файлов и каталогов (актуальное состояние). Поддерживать вместе с `AGENTS.md`:
при добавлении/переименовании файлов или каталогов обновлять этот список.

- `config/` — пакет проекта: `settings.py`, `urls.py`, `wsgi/asgi.py`. settings-модуль: `config.settings`.
- `shop/` — приложение магазина:
  - модели каталога (`models.py`), админка (`admin.py`), тесты моделей и публичного каталога (`tests.py`);
  - публичные views (`views.py`) и URL (`urls.py`): главная, категория, товар,
    HTMX-цена варианта, статические страницы (`privacy`, `personal_data`, `offline_points`);
  - `sitemaps.py` (главная/Category/Product для sitemap.xml), `context_processors.py` (контакты магазина
    на всех страницах: телефон, мессенджеры, адрес — править там; `catalog_menu` — активные
    категории с активными товарами для меню «Каталог» в шапке; `structured_data` — JSON-LD
    LocalBusiness с контактами для поисковиков), `templatetags/shop_extras.py`
    (формат цен, диапазон цен, размеры, основное изображение).
- `cart/` — сессионная корзина (этап 3) и промокод в корзине (этап 4):
  - `services.py` — класс `Cart` поверх сессии: хранятся только `{variant_id: quantity}`
    и нормализованный код промокода (`cart_promo`), цены/скидки/суммы каждый раз
    считаются по актуальному каталогу и промокодам через единый расчёт
    `orders.services.calculate_totals` (`Cart.contents()`);
    операции `add/set_quantity/remove/clear/apply_promo/clear_promo`; потолок позиции
    `MAX_LINE_QUANTITY = 100`, при `stock > 0` лимит = остаток (обрезание с заметкой
    в интерфейсе); `clear()` убирает и промокод;
  - `views.py` — тонкие views (страница корзины, add/update/remove/clear,
    apply_promo/remove_promo): HTMX-ответы через partials с OOB-обновлением
    счётчика в шапке (`#cart-link`), без HTMX — POST/Redirect/GET на страницу
    корзины с сообщением;
  - `forms.py` (`AddToCartForm` — валидация активности варианта; `PromoCodeForm` —
    формат кода: только цифры и буквы латиницы/кириллицы), `urls.py`,
    `context_processors.py` (`cart_count` для шапки, без запросов к БД),
    `tests.py` (операции корзины, промокод, HTTP-сценарии).
- `orders/` — промокоды, покупатели, оформление заказа (этапы 4–5),
  почтовая очередь (этап 6) и заявки на обратный звонок (этап 9):
  - `models.py` — `PromoCode` (см. `PROMO_CODE_PATTERN`, `validate_for`);
    `Customer` (нормализованный телефон с индексом, email, служебная заметка;
    контакты НЕ уникальны), `Order` (публичный номер `ЁД-2026-000125`,
    статус `processing/completed/cancelled` = выполняется/выполнен/отменён,
    снимок контактов/адреса/примечания, подытог/скидка/итог, параметры
    промокода-снимок, auto created_at/updated_at), `OrderItem` (снимок
    названия/размера/цены, служебные FK на товар/вариант `SET_NULL`),
    `ShopSettings` (singleton, в админке: email менеджера для писем о заказах
    и заявках), `OutgoingEmail` (очередь: получатель/тема/текст/HTML, статус
    `pending/sending/sent/failed`, попытки, отложенная попытка, последняя
    ошибка, ключ идемпотентности `order:<id>:<kind>` или
    `callback:<id>:manager`, свойство `reference` — «заказ …»/«заявка #N»
    для логов и админки), `CallbackRequest` (этап 9: имя/телефон +
    нормализованный телефон, источник `home_contacts`/`product`, снимок
    товара `product_name`/`product_path` + FK `SET_NULL`, статус
    `pending/processing/completed`, примечание сотрудника,
    `status_changed_by`/`status_changed_at`; смена статуса — только
    `change_status()`, фиксирует сотрудника и время фактической смены);
  - `services.py` — единый расчёт `calculate_totals` (этап 4), `create_order`
    (этап 5): короткая транзакция — варианты перезагружаются и проверяются
    на активность, суммы и промокод пересчитываются заново, покупатель
    ищется осторожно по нормализованному телефону (только однозначное
    совпадение), создаются заказ, позиции, номер и две записи почтовой
    очереди (`queue_order_emails`); `create_callback_request` (этап 9) —
    заявка со снимком источника + одно письмо менеджеру
    (`queue_callback_email`) в одной транзакции;
  - `emails.py` (этап 6) — построение писем из шаблонов (заказ покупателю/
    менеджеру, заявка менеджеру — этап 9), постановка в очередь
    в транзакции заказа/заявки и обработка очереди: атомарный захват
    (безопасен при параллельных обработчиках), повторы (`MAX_ATTEMPTS=5`,
    пауза `RETRY_DELAY=5 мин`), постоянные SMTP-ошибки → `failed` сразу,
    лог logger'ом `orders.mail` (вместо номера заказа у callback-писем —
    ID заявки);
  - `management/commands/send_order_emails.py` — отправка партии готовых
    писем (`--batch`, по умолчанию 20); запуск — `send_emails.bat` или
    планировщик ОС;
  - `management/commands/backup_db.py` (этап 8) — резервная копия SQLite
    без остановки сайта: Online Backup API (`sqlite3.Connection.backup`),
    проверка `PRAGMA integrity_check`, сжатие gzip, ротация `--keep`
    (по умолчанию 30) в `backups/`; логика — в функции `backup_sqlite`,
    команда — тонкая обёртка; запуск — cron (пример в readme.md);
  - staff-страницы менеджера (этап 7) — `/orders/staff/orders/` и
    `/orders/staff/customers/`: списки с фильтрами/поиском/статистикой/
    пагинацией 50, модальные окна просмотра/редактирования/удаления, смена
    статуса прямо в списке, Excel-экспорт (openpyxl); страница «Звонки»
    (этап 9) — `/orders/staff/callbacks/`: список заявок от новых к старым
    (пагинация 50, без Excel), просмотр/редактирование (имя, телефон,
    статус, примечание; источник и даты — только чтение)/удаление
    с подтверждением, быстрый статус select'ом. Логика фильтров —
    `staff_services.py`, сборка .xlsx — `exports.py`, тонкие views —
    `staff_views.py`, шаблоны — `templates/orders/staff/`;
    права: авторизован + `is_staff` + разрешение модели (`orders.view_order`,
    `orders.view_callbackrequest` и т.д.); группа «Менеджер» — команда
    `ensure_manager_group`;
  - `forms.py` (`CheckoutForm` — имя/телефон/адрес обязательны, email и
    примечание необязательны, телефон: 10–15 цифр после нормализации;
    honeypot-поле `website` против спам-ботов (этап 8): в шаблоне вынесено
    за экран, заполненное — отказ в `clean()`;
    `CallbackRequestForm` (этап 9) — имя/телефон + скрытые `source`/`product`
    с серверной перекрёстной проверкой (для `home_contacts` товар запрещён,
    для `product` обязателен и существует), тот же honeypot;
    `CallbackEditForm` — staff-правка заявки (статус объявлен отдельным
    полем и сохраняется через `change_status`, а не ModelForm);
    `OrderFilterForm` и `OrderEditForm` — staff-фильтр и правка контактного
    снимка/статуса, деньги и позиции не редактируются),
    `views.py` (`checkout` — одноразовый токен в сессии против повторного
    submit, корзина чистится после commit, антиспам-лимит отправок с одного
    IP через локальный кэш — `CHECKOUT_RATE_LIMIT`/`CHECKOUT_RATE_WINDOW`;
    `order_confirmation` — доступ
    только к последнему заказу текущей сессии, URL без ID;
    `callback_request` (этап 9) — публичный POST заявки: HTMX-ошибки 422
    фрагментом формы, успех — свежая форма + `HX-Trigger: callback:success`,
    без HTMX — PRG с messages на исходную страницу (внутренний `next`),
    антиспам `CALLBACK_RATE_LIMIT`/`CALLBACK_RATE_WINDOW`), `urls.py`,
    `admin.py` (заказы: фильтры по статусу и дате, поиск по номеру/имени/
    телефону/email/адресу, позиции инлайном readonly, снимок readonly,
    статус редактируется, действие «Экспорт в Excel»; покупатели: поиск,
    число заказов, действие «Экспорт в Excel»; исходящие письма: readonly,
    колонка «Связь» — заказ/заявка, поиск в т.ч. по ID заявки, действие
    «Вернуть в очередь»), `tests.py`.
- `theme/` — Tailwind-приложение (django-tailwind):
  - `static_src/` — источники: `src/styles.css`, `package.json`; там же `node_modules`;
  - `static/css/dist/styles.css` — собранный CSS (генерируется, вручную не править).
- `templates/` — глобальные шаблоны (прописано в `settings.TEMPLATES.DIRS`):
  - `base.html` — каркас (head, SEO-блоки title/meta_description и Open Graph, canonical,
    JSON-LD LocalBusiness, шапка/подвал через includes, Alpine+HTMX CDN);
  - `home.html` — главная: все секции внутри корневого контейнера
    `bg-pine-deep` (на всю ширину и высоту, фон растягивается на весь экран);
    hero — видео (`static/video/`, источник выбирается media-запросом:
    десктоп/мобильный; прежнее фото закомментировано в шаблоне как запасной
    вариант) и баннер `bg-wine`; преимущества (`bg-moss`, иконки —
    PNG `static/img/advantages/*.png`, единый размер h-28 / 2xl:h-48),
    каталог, «популярные дополнения» (`bg-base-100`, общий светлый фон сайта),
    секция офлайн-точек (фоновое фото `img/offline-840x420.webp` с затемнением
    `bg-pine-deep/75`, текст и кнопка «Адреса» на `/offline-points/`) и контакты
    (`bg-moss`; от `lg` две колонки: слева контакты, справа блок «Заказать
    звонок» — на мобильном порядок тот же, контакты первыми) —
    `container mx-auto px-4`, как staff-страницы (максимум
    1536px на 2xl+, не растягиваются на весь экран); заголовки — `font-soyuz`;
    карточки товаров в каруселях — w-52 sm:w-56;
  - `shop/category.html`, `shop/product.html` — страницы категории и товара (галерея Alpine, выбор размера с HTMX-ценой, JSON-LD);
  - `shop/privacy.html` — политика конфиденциальности (страница из уведомления о cookies, `/privacy/`);
  - `shop/personal_data.html` — политика обработки персональных данных (ссылка из формы заказа, `/personal-data/`);
  - `shop/offline_points.html` — карта офлайн-точек продаж (`/offline-points/`):
    стили как у staff-страниц «Заказы»/«Звонки» (`container px-4 py-8`, белая
    карточка `rounded-2xl border-base-300`), скрипт конструктора Яндекс Карт;
  - `orders/checkout.html` — форма оформления (звёздочки обязательных полей,
    текст-помощники, сводка заказа); `orders/order_success.html` — подтверждение
    с номером, составом, итогами, кнопкой «Скачать» (JSON заказа для canvas);
  - `orders/partials/callback_form.html` (этап 9) — форма заявки на звонок:
    содержимое модалки и HTMX-фрагмент (ошибки 422/свежая форма), точные
    тексты и placeholder'ы без видимых label (aria-label);
  - `orders/emails/` — шаблоны писем очереди (этап 6): текст + HTML + subject
    для покупателя (`order_customer*`) и менеджера (`order_manager*`);
    письмо менеджеру о заявке (этап 9) — `callback_manager*`;
  - `orders/staff/` — staff-страницы менеджера (этап 7): `orders_list.html`
    (фильтры, статистика, таблица, модальные окна просмотра/редактирования/
    удаления), `customers_list.html`, `callbacks_list.html` (этап 9 —
    «Звонки»), `partials/` (HTMX-контент модалок `order_detail.html`,
    `order_form.html`, `callback_detail.html`, `callback_form.html`);
  - `registration/login.html` — страница входа сотрудников (этап 7,
    стандартный `LoginView`; публичной регистрации и сброса пароля нет);
  - `includes/` — повторяющиеся фрагменты (`header.html` — липкая шапка
    (sticky на обёртке `<div x-data>`, z-40): меню «Каталог» рядом с логотипом
    (Alpine-дропдаун вплотную под шапкой, ширина контента — container, как у
    секций главной; категории с товарами из `catalog_menu`), контакты десктопа
    и кнопки входа/меню/админки/выхода/корзины на залитых solid-иконках,
    боковое меню справа для staff (Alpine, z-50), `footer.html`,
    `icon.html` — контурные SVG-иконки + варианты с суффиксом `-solid`
    (залитые, в стилистике иконок плавающей панели, для шапки),
    `mobile_contacts_bar.html` — плавающая панель связи на мобильных,
    `callback_widget.html` (этап 9) — кнопка «Заказать звонок» с иконкой
    телефона + модалки формы и «Заявка отправлена!» (параметры: `source`,
    `product`, `button_class`; ровно один виджет на странице),
    `cookie_banner.html` — уведомление о cookies (ФЗ-152/420; Alpine,
    согласие в localStorage, счётчики аналитики — только после согласия));
  - `partials/` — HTMX-фрагменты и карточка товара (`product_card.html`, `variant_price.html`);
  - `404.html`, `403.html` — страницы ошибок на базе `base.html`; `500.html` —
    автономный (без `base.html` и контекст-процессоров, чтобы собираться при
    реальном сбое); подхватываются стандартными обработчиками при `DEBUG=False`;
  - `robots.txt` — отдаётся через TemplateView с `text/plain`.
- `static/` — глобальная статика:
  - `img/` — фирменные изображения (логотип `logo_elkin_dvor.png`, хиро-ёлки `hero-tree*.webp` —
    запасной вариант hero, сейчас закомментирован в `home.html`; фото ёлочного рынка
    `offline-840x420.webp` — фон секции офлайн-точек на главной);
  - `video/` — видео hero-секции главной (`01-...` — мобильное панорамное,
    `02-...` — десктопное портретное);
  - `favicon.ico` — фавикон (подключается в `base.html`);
  - `js/order_card.js` — карточка заказа: кнопка «Скачать» рисует PNG через
    canvas из JSON на странице подтверждения (без запроса к серверу);
  - `js/product_carousel.js` — Alpine-компонент `productCarousel`: автопрокрутка
    каруселей товаров на главной (ping-pong по одной карточке раз в 4 с, пауза
    при касании/колесе/наведении, отключена при prefers-reduced-motion);
    подключается обычным script в конце `home.html` — до старта Alpine.
- `scripts/demo_catalog.py` — ручной дозапуск демо-товаров (идемпотентный; не часть бизнес-логики).
- `scripts/demo_promos.py` — ручной дозапуск демо-промокодов (идемпотентный, `get_or_create`).
- `ROADMAP.md` — план разработки и статусы этапов.
- `docs/architecture.md` — целевые архитектурные договорённости.
- `docs/admin-guide.md` — инструкция администратора (этап 8): каталог,
  промокоды, заказы, покупатели, пользователи, диагностика писем,
  резервные копии и логи.
- `.env` — `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, параметры SMTP (`EMAIL_HOST`,
  `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`,
  `EMAIL_USE_SSL`, `EMAIL_TIMEOUT`, `DEFAULT_FROM_EMAIL`; шаблон — `.env.example`);
  в git не коммитится.
- `db.sqlite3` — локальная БД, в git не коммитится.
- `backups/` — резервные копии БД (`db-ГГГГММДД-ЧЧММСС.sqlite3.gz`, команда
  `backup_db`, ротация 30); создаётся автоматически, в git не коммитится.
- `send_emails.bat` — отправка очереди писем одним двойным кликом (этап 6);
  для регулярной отправки добавить в Планировщик заданий Windows.
- `logs/mail.log` — лог отправки почты (UTF-8, ротация ежедневно, 14 копий);
  `logs/order.log` — лог процесса заказа: корзина, оформление, создание
  заказа (UTF-8, ротация ежедневно, 30 копий; прошлые дни — суффикс
  `.ГГГГ-ММ-ДД`); оба создаются автоматически, в git не коммитятся (`*.log`).
