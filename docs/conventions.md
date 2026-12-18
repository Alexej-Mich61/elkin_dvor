# Договорённости кода

Обязательные правила для любых изменений в проекте.

- Комментарии в коде — на русском, так и продолжаем.
- Конфиг — через `.env` (`python-dotenv`, `load_dotenv()` в начале settings).
  Без `SECRET_KEY` в `.env` проект не стартует. `DEBUG=True` только из `.env`.
- Email настраивается через `MAILERS = {"default": {...}}` (новый интерфейс Django 6.1,
  не классический `EMAIL_BACKEND`). Параметры mailer'а собираются в settings из `.env`:
  задан `EMAIL_HOST` → SMTP-backend (`OPTIONS`: host/port/username/password/use_tls/
  use_ssl/timeout; `use_tls` и `use_ssl` несовместимы), иначе `console.EmailBackend` —
  письма в консоль, для локальной разработки этого достаточно. Для SMTP подключается
  `config.mail_backends.CertifiSMTPEmailBackend` — верификация TLS по набору certifi
  (или файлу `EMAIL_CA_FILE`): без этого на Windows падает `CERTIFICATE_VERIFY_FAILED`
  у серверов вроде smtp.mail.ru, чьи корни отсутствуют в системном хранилище.
- Почта уходит только через очередь: `create_order` лишь ставит две записи
  `OutgoingEmail` (покупателю — если указан email, менеджеру — на адрес из
  `ShopSettings` в админке); SMTP делает `manage.py send_order_emails`.
- Отправка почты логируется всегда (dev и prod) logger'ом `orders.mail` в
  консоль и `logs/mail.log`. В логе — получатель, номер заказа, результат;
  секретов и тел писем нет.
- Процесс заказа логируется всегда (dev и prod) logger'ом `orders.flow`
  (используют `cart/views.py`, `cart/services.py`, `orders/views.py`,
  `orders/services.py`) в консоль и `logs/order.log`: добавление/изменение
  корзины, промокод, оформление, создание заказа, заявки на звонок
  (попытка/отказ/создание с ID и источником), отказы и ошибки.
  Ротация ежесуточно в полночь: текущий день пишется в `order.log`,
  прошлые дни — в `order.log.ГГГГ-ММ-ДД` (30 копий), как у `mail.log`.
  В логе — события, суммы, номер заказа и ID заявки; персональных данных
  (имя, телефон, адрес, email) нет.
- Стили: править только `theme/static_src/src/styles.css`; сборку доводить до
  `theme/static/css/dist/` (команды в `AGENTS.md`). Классы Tailwind/daisyUI — в шаблонах.
  Фирменная палитра задана в `styles.css` поверх встроенной темы daisyUI:
  pine/pine-dark/cream/crimson/frost (фирменные) и палитра главной —
  `pine-deep` #0d2c1a (корневой контейнер, шапка), `moss` #1a472a (преимущества,
  подвал), `wine` #9d0709
  (hero-баннер, обводка кнопки «Каталог»); золотой `accent` #d9a441 — названия
  категорий в меню «Каталог».
  Светлый фон секций (каталог, дополнения на главной, меню «Каталог») —
  общий с сайтом `bg-base-100` #f6f2e9.
  Шрифты — self-hosted (`static/fonts/`, `@font-face` в styles.css): Montserrat
  (основной, `--font-sans`; один файл веса 400 — жирные начертания
  синтезируются, диапазон 400 700), Soyuz Grotesk (коммерческий, локальный .otf;
  заголовки, утилита `font-soyuz`), Marck Script (зарезервирован, не используется).
- В `base.html` CSS подключается тегом `{% tailwind_css %}`, скрипты — Alpine.js и HTMX (CDN).
- Уведомление о cookies (ФЗ-152/420) — `templates/includes/cookie_banner.html`, подключено
  в `base.html`. Согласие хранится в localStorage (ключ `cookie_consent`), баннер не
  повторяется после выбора; кнопки «Принять»/«Отказаться» одинакового размера и заметности;
  аналитика — Яндекс Метрика (счётчик 114602242) — на обычной вкладке подключается
  только после согласия (`loadAnalytics` в include; часть `<noscript>` счётчика
  намеренно не переносится). Исключение — открытие страницы внутри iframe
  (`window.self !== window.top`): там баннер сразу скрыт и `loadAnalytics()` вызывается
  без ожидания localStorage, иначе карты Метрики не видят счётчик в iframe (показ во
  фрейме разрешён CSP только для самого сайта и доменов Метрики).
  Ссылка на политику ведёт на `/privacy/` (`shop/privacy.html`).
- Корзина сессионная: в сессии только `{variant_id: quantity}`; вся логика — в
  `cart/services.py`, views не содержат логики изменения сессии. Подробности — §8 `docs/architecture.md`.
- HTMX 2.x по умолчанию НЕ свопает ответы 4xx/5xx. В `base.html` через
  `<meta name="htmx-config">` для статуса 422 разрешён swap — views корзины
  возвращают фрагменты с ошибками валидации (показываются в цели запроса).
  Счётчик в шапке обновляется out-of-band (`hx-swap-oob` на `#cart-link`).
- Кнопки «−»/«+» в корзине — submit-кнопки с `name="quantity"` и value=новое
  количество: работают и без JavaScript, и с HTMX (htmx шлёт value нажатой кнопки).
- Разделение ответственности: HTMX — серверные действия (размер/цена, корзина, счётчик,
  промокод, checkout, staff-мутации); Alpine.js — только локальное UI-состояние (мобильное
  меню, меню «Каталог», модалки, боковая панель меню, галерея, автопрокрутка каруселей
  главной — `static/js/product_carousel.js`, викторина «Секретный промокод» на главной
  — `templates/includes/promo_quiz.html`). Alpine не дублирует состояние корзины и цен.
  Подробности — `docs/architecture.md` §11.
- Staff-страницы (этап 7): фильтры/поиск/статистика/пагинация — в `orders/staff_services.py`,
  Excel — в `orders/exports.py`, views — тонкие (`orders/staff_views.py`). Поиск по тексту —
  в Python (`str.casefold()`): SQLite LIKE сворачивает регистр только ASCII. Потолок
  «последних 100 без фильтров» снимается любым фильтром/поиском. Успешные HTMX-мутации
  staff-страниц возвращают 204 + `HX-Trigger: staff:reload` — страница перезагружает
  список, чтобы фильтры/статистика/строки остались актуальными; CSRF HTMX-запросов вне
  форм обеспечивает `hx-headers` в `base.html`.
- Стиль именования — стандартный Django: `snake_case` для файлов/полей, `PascalCase` для классов.
- После правок моделей: `makemigrations` → `migrate`. Пустые миграции не коммитить без нужды.
- Новые URL приложений — подключать через `include()` в `config/urls.py`.
- Цены, скидки и итоги заказа рассчитывать только на сервере; не доверять суммам из браузера.
- Оформление заказа требует согласия на обработку персональных данных: обязательный
  `BooleanField consent` в `CheckoutForm` (без галочки заказ не создаётся), ссылка на
  политику ведёт на `/personal-data/`. Согласие — подтверждение формы, в `create_order`
  не передаётся (явный белый список полей в `orders/views.py`).
- Антиспам формы заказа (этап 8): honeypot-поле `website` (в шаблоне за экраном,
  не `display:none`; заполненное — отказ) + лимит отправок с одного IP
  (`CHECKOUT_RATE_LIMIT`/`CHECKOUT_RATE_WINDOW` в settings, счётчик в локальном
  кэше процесса; за proxy IP — из X-Forwarded-For). Реальным покупателям оба
  барьера не видны.
- Заявки на звонок (этап 9): публичный POST — только `/orders/callback/`;
  форма `CallbackRequestForm` (honeypot + лимит `CALLBACK_RATE_LIMIT`/
  `CALLBACK_RATE_WINDOW`, по умолчанию 10/час с IP — тот же механизм, что у
  заказа). Источник серверно проверяемый: только `home_contacts` (без товара)
  или `product` (товар обязан существовать); название и путь товара
  сохраняются снимком. Статусы строго `pending` «Ожидание» / `processing`
  «На обработке» / `completed` «Завершен»; смена статуса — только через
  `CallbackRequest.change_status()` (и быстрый select, и форма редактирования):
  он фиксирует `status_changed_by`/`status_changed_at` при фактической смене,
  save без смены статуса метаданные не трогает. Письмо менеджеру — одно, через
  общую очередь `OutgoingEmail` (тип `callback`, ключ `callback:<id>:manager`,
  пустой `order_number`); в логах вместо номера заказа — ID заявки
  (`OutgoingEmail.reference`), имена/телефоны/тела писем не логируются.
  Кнопка и модалки — общий include `includes/callback_widget.html` (Alpine —
  только окна и блокировка повторного click, HTMX — отправка; успех — свежая
  форма + `HX-Trigger: callback:success`). Виджет ровно один на странице
  (id `#callback-form-slot`). Модалкам на тёмных секциях обязателен явный
  `text-base-content` на `.modal-box` — daisyUI `.modal` наследует цвет
  текста секции, и светлый `text-cream` делает текст окна невидимым.
- Production-настройки безопасности (этап 8) живут в settings под `if not DEBUG`
  и переопределяются через `.env`: `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`,
  `CSRF_COOKIE_SECURE`, `SECURE_HSTS_*`, `SECURE_PROXY_SSL_HEADER`. Для проверки
  production-режима локально по HTTP флаги secure-cookie/redirect выключают
  через `.env`, а не правкой settings.
- Защита от кликджекинга и показ в Метрике: штатный `XFrameOptionsMiddleware`
  остаётся в `MIDDLEWARE` (`X_FRAME_OPTIONS = "DENY"`, `check --deploy` без
  предупреждений W002/W019). Следом за ним `config.middleware.PublicFrameOptionsMiddleware`
  заменяет на публичных ответах (GET/HEAD, статус 200, `text/html`) `X-Frame-Options`
  на один заголовок `Content-Security-Policy: frame-ancestors 'self' ...`
  (`METRIKA_FRAME_ANCESTORS` в settings) и ставит `response.xframe_options_exempt = True`,
  чтобы штатный middleware не вернул `DENY`. В `PROTECTED_PREFIXES` (`/admin`,
  `/accounts`, `/orders/staff`, `/orders/success`) и на не-200/POST/не-HTML остаётся
  `X-Frame-Options: DENY` без CSP. Другие директивы CSP в заголовке не указываются —
  скрипты/стили/запросы сайта не ограничиваются. Не вставлять обратно `X-Frame-Options`
  на публичные страницы и не добавлять `add_header X-Frame-Options` в nginx без
  `proxy_hide_header` (иначе задвоение или возврат запрета и поломка Метрики).
- Основной контент и критичные формы строить на серверных шаблонах; HTMX использовать как улучшение, не как обязательное условие SEO.
- SEO-разметка: `<title>`/meta description — блоки `title`/`meta_description`
  в шаблонах (переопределения из SEO-полей категории/товара, иначе шаблонные
  fallback с городом и ценами); canonical и `og:url` — без query string;
  Open Graph — блоки `og_type`/`og_title`/`og_description`/`og_image` в
  `base.html` (карточка товара отдаёт фото и `og:type=product`). JSON-LD:
  `LocalBusiness` с контактами на всех страницах (context processor
  `structured_data`, значения из `SHOP_CONTACTS` — по нему Яндекс берёт
  телефон для блока контактов в выдаче), `Product` + `BreadcrumbList`
  на карточке товара, `BreadcrumbList` на странице категории (собираются
  в `shop/views.py`). Sitemap: главная + категории + товары; в robots.txt —
  `Clean-param` для меток.
- Не добавлять Redis, Celery, отдельный API, приложение `users` и другие новые зависимости без отдельного обоснования.
- Выполнять работу по одному этапу roadmap; не смешивать её с незапрошенным крупным рефакторингом.
