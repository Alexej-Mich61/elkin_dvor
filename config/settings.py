# config/settings.py
from pathlib import Path
import os
from dotenv import load_dotenv

# Загружаем переменные из .env файла
load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


SECRET_KEY = os.getenv('SECRET_KEY')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'False') == 'True'

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '').split(',')


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Для sitemap.xml (sites + sitemaps)
    "django.contrib.sites",
    "django.contrib.sitemaps",
    # Сторонние пакеты
    'tailwind',  # Утилиты Tailwind для Django
    # Наши приложения
    'theme',  # Стили Tailwind
    'shop', # <--- приложение магазина
    'cart', # <--- сессионная корзина
    'orders', # <--- промокоды и расчёт (заказы — этап 5)
]

# Dev-only приложения подключаем только при DEBUG, не попадают в production
if DEBUG:
    INSTALLED_APPS += ['django_browser_reload']  # Автообновление страницы в браузере при разработке

# Настройка Tailwind
TAILWIND_APP_NAME = 'theme'
# Путь к npm: из окружения; по умолчанию npm ищется в PATH.
# На Windows нужен именно npm.cmd: django-tailwind запускает его через subprocess без shell.
NPM_BIN_PATH = os.getenv('NPM_BIN_PATH', 'npm.cmd' if os.name == 'nt' else 'npm')

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise раздаёт статику в production (этап 8); в dev статику
    # обслуживает runserver, middleware просто пропускает запросы.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.middleware.PublicFrameOptionsMiddleware",
]

if DEBUG:
    MIDDLEWARE += ['django_browser_reload.middleware.BrowserReloadMiddleware']

ROOT_URLCONF = "config.urls"

# Для sitemap.xml: единственный сайт проекта (домен задаётся в админке).
SITE_ID = 1

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        'DIRS': [BASE_DIR / 'templates'], # <--- папка шаблонов
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # Контакты магазина (телефон, мессенджеры, адрес) для всех страниц
                "shop.context_processors.contacts",
                # Категории с товарами для меню «Каталог» в шапке
                "shop.context_processors.catalog_menu",
                # JSON-LD LocalBusiness (контакты для поисковиков)
                "shop.context_processors.structured_data",
                # Счётчик товаров в корзине для шапки
                "cart.context_processors.cart_counter",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


# Вход/выход сотрудников (этап 7): публичной регистрации и сброса пароля нет.
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "shop:home"
LOGOUT_REDIRECT_URL = "shop:home"

# Антиспам формы заказа (этап 8): не больше CHECKOUT_RATE_LIMIT отправок
# формы за CHECKOUT_RATE_WINDOW секунд с одного IP. Счётчик — в локальном
# кэше процесса (при нескольких worker'ах лимит умножается на их число).
CHECKOUT_RATE_LIMIT = int(os.getenv("CHECKOUT_RATE_LIMIT", "30"))
CHECKOUT_RATE_WINDOW = int(os.getenv("CHECKOUT_RATE_WINDOW", "3600"))

# Антиспам формы заявки на звонок (этап 9): тот же механизм, что у заказа,
# но со своим лимитом — заявка короче заказа, злоупотреблять проще.
CALLBACK_RATE_LIMIT = int(os.getenv("CALLBACK_RATE_LIMIT", "10"))
CALLBACK_RATE_WINDOW = int(os.getenv("CALLBACK_RATE_WINDOW", "3600"))

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


LANGUAGE_CODE = "ru-ru"

TIME_ZONE = "Europe/Moscow"

USE_I18N = True

USE_TZ = True


# Настройка статики
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static'] # Папка для наших JS и картинок
STATIC_ROOT = BASE_DIR / 'staticfiles' # Целевая папка collectstatic при развёртывании

# Медиа: загружаемые файлы (изображения товаров и т.п.)
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Статика в production раздаёт WhiteNoise (этап 8): сжатие и кэш-заголовки,
# отдельный веб-сервер только для статики не нужен. Manifest-хранилище
# требует collectstatic, поэтому в dev — обычный storage staticfiles.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

# Production-безопасность (этап 8): при DEBUG=False по умолчанию включаются
# HTTPS-редирект, secure-cookie и HSTS. Каждый флаг переопределяется через
# .env — например, для локальной проверки production-режима по HTTP.
# За reverse-proxy (nginx) Django доверяет заголовку X-Forwarded-Proto.
X_FRAME_OPTIONS = "DENY"

# Источники, которым разрешено открывать публичные страницы во фрейме
# (Content-Security-Policy: frame-ancestors в PublicFrameOptionsMiddleware).
# Нужны для Вебвизора, карт кликов/ссылок/скроллинга и аналитики форм Метрики.
METRIKA_FRAME_ANCESTORS = (
    "'self'",
    "https://elkin-dvor.ru",
    "https://www.elkin-dvor.ru",
    # Официальный список «Адреса для frame-ancestors» документации Метрики.
    "https://metrika.yandex.ru",
    "https://analytics.yandex.by",
    "https://analytics.yandex.com",
    "https://analytics.yandex.com.tr",
    "https://analytics.yandex.kz",
    "https://analytics.yandex.ru",
    "https://metr.yandex.by",
    "https://metr.yandex.com",
    "https://metr.yandex.com.tr",
    "https://metr.yandex.kz",
    "https://metr.yandex.ru",
    "https://metrica.ya.ru",
    "https://metrica.yandex",
    "https://metrica.yandex.by",
    "https://metrica.yandex.com",
    "https://metrica.yandex.com.tr",
    "https://metrica.yandex.kz",
    "https://metrica.yandex.ru",
    "https://metrika.ya.ru",
    "https://metrika.yandex",
    "https://metrika.yandex.by",
    "https://metrika.yandex.com",
    "https://metrika.yandex.com.tr",
    "https://metrika.yandex.kz",
    "https://metrika.yandex.uz",
    # webvisor.com и поддомены из раздела «Показ данных в iframe» карт и форм.
    "https://webvisor.com",
    "https://*.webvisor.com",
    "http://webvisor.com",
    "http://*.webvisor.com",
    "https://mc.yandex.ru",
)

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "True") == "True"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "True") == "True"
    CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "True") == "True"
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", str(60 * 60 * 24 * 365)))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = (
        os.getenv("SECURE_HSTS_INCLUDE_SUBDOMAINS", "True") == "True"
    )
    SECURE_HSTS_PRELOAD = os.getenv("SECURE_HSTS_PRELOAD", "False") == "True"


# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration
# Новый интерфейс Django 6.1: MAILERS вместо классических EMAIL_* настроек.
# SMTP-параметры читаем из .env; если EMAIL_HOST не задан — console backend:
# письма выводятся в консоль, этого достаточно для локальной разработки.
if os.getenv("EMAIL_HOST"):
    # Верификацию TLS ведём по набору certifi: корни ряда SMTP-серверов
    # (например, smtp.mail.ru) отсутствуют в системном хранилище Windows.
    # Свой файл можно задать через EMAIL_CA_FILE.
    try:
        import certifi

        _smtp_backend = "config.mail_backends.CertifiSMTPEmailBackend"
        _ca_file = os.getenv("EMAIL_CA_FILE") or certifi.where()
    except ImportError:
        _smtp_backend = "django.core.mail.backends.smtp.EmailBackend"
        _ca_file = os.getenv("EMAIL_CA_FILE")  # None — поведение по умолчанию
    _default_mailer = {
        "BACKEND": _smtp_backend,
        "OPTIONS": {
            "host": os.getenv("EMAIL_HOST"),
            "port": int(os.getenv("EMAIL_PORT", "465")),
            "username": os.getenv("EMAIL_HOST_USER", ""),
            "password": os.getenv("EMAIL_HOST_PASSWORD", ""),
            "use_tls": os.getenv("EMAIL_USE_TLS", "False") == "True",
            "use_ssl": os.getenv("EMAIL_USE_SSL", "True") == "True",
            "timeout": int(os.getenv("EMAIL_TIMEOUT", "15")),
        },
    }
    if _ca_file:
        _default_mailer["OPTIONS"]["cafile"] = _ca_file
else:
    _default_mailer = {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    }

MAILERS = {"default": _default_mailer}
# Отправитель исходящих писем (по умолчанию — адрес, реальный задаётся в .env).
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "no-reply@elkin-dvor.ru")

# Логи в файлы + консоль, и в dev, и в prod: отправка почты (mail.log) и
# процесс заказа — корзина, оформление, создание заказа (order.log).
# Ротация ежесуточно в полночь: прошлые дни получают суффикс .ГГГГ-ММ-ДД,
# текущий день пишется в файл без суффикса. Обработчик писем крутит
# планировщик ОС (например, send_emails.bat).
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "mail": {
            "format": "[{asctime}] {levelname}: {message}",
            "style": "{",
        },
        "flow": {
            "format": "[{asctime}] {levelname}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "mail_console": {
            "class": "logging.StreamHandler",
            "formatter": "mail",
        },
        "mail_file": {
            "class": "logging.handlers.TimedRotatingFileHandler",
            "filename": LOGS_DIR / "mail.log",
            "when": "midnight",
            "backupCount": 14,
            "encoding": "utf-8",
            "formatter": "mail",
        },
        "flow_console": {
            "class": "logging.StreamHandler",
            "formatter": "flow",
        },
        "flow_file": {
            "class": "logging.handlers.TimedRotatingFileHandler",
            "filename": LOGS_DIR / "order.log",
            "when": "midnight",
            "backupCount": 30,
            "encoding": "utf-8",
            "formatter": "flow",
        },
    },
    "loggers": {
        # Logger почтовой очереди (orders/emails.py): результат постановки
        # в очередь и отправки писем. Без секретов и тел писем.
        "orders.mail": {
            "handlers": ["mail_console", "mail_file"],
            "level": "INFO",
            "propagate": False,
        },
        # Logger процесса заказа (cart/views.py, orders/views.py): добавление
        # и изменение корзины, оформление, создание заказа, отказы и ошибки.
        # Без персональных данных: имя/телефон/адрес/email в лог не пишем.
        "orders.flow": {
            "handlers": ["flow_console", "flow_file"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
