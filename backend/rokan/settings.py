"""Loopback HTTP server. Data connections are configured by the server process."""

import os

from django.core.exceptions import ImproperlyConfigured

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is required for server startup.")

DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ROOT_URLCONF = "rokan.urls"
LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_TZ = True

INSTALLED_APPS = ["jobs", "vault", "accounts"]

# Local data and staging launchers opt in. No fallback delivery in other environments.
OTP_CHANNEL = os.getenv("ROKAN_OTP_CHANNEL", "disabled")
AUTH_SECRET = os.getenv("ROKAN_AUTH_SECRET") or SECRET_KEY
if OTP_CHANNEL not in {"disabled", "local"}:
    raise ImproperlyConfigured("Unknown ROKAN_OTP_CHANNEL.")

PRIVATE_FILE_ROOT = os.getenv("ROKAN_PRIVATE_FILE_ROOT")
PRIVATE_LINK_SECONDS = 300
RESTORE_GUARD = os.getenv("ROKAN_RESTORE_GUARD")


def port(name, default):
    value = os.getenv(name, str(default))
    if not value.isascii() or not value.isdecimal() or len(value) > 5 or not 1 <= int(value) <= 65535:
        raise ImproperlyConfigured(f"Invalid port: {name}")
    return int(value)


if os.getenv("ROKAN_DB_NAME"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["ROKAN_DB_NAME"],
            "USER": os.getenv("ROKAN_DB_USER", "rokan_app"),
            "PASSWORD": os.getenv("ROKAN_DB_PASSWORD", ""),
            "HOST": os.getenv("ROKAN_DB_HOST", "127.0.0.1"),
            "PORT": port("ROKAN_DB_PORT", 5432),
            "OPTIONS": {
                "connect_timeout": 5,
                "options": "-c statement_timeout=30000 -c lock_timeout=5000 -c idle_in_transaction_session_timeout=30000",
            },
        }
    }

REDIS_OPTIONS = {
    "host": os.getenv("ROKAN_REDIS_HOST", "127.0.0.1"),
    "port": port("ROKAN_REDIS_PORT", 6379),
    "password": os.getenv("ROKAN_REDIS_PASSWORD") or None,
    "socket_connect_timeout": 1,
    "socket_timeout": 3,
}
QUEUE_PREFIX = os.getenv("ROKAN_QUEUE_PREFIX", "rokan:local")

MIDDLEWARE = [
    "rokan.tracing.RequestTraceMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"safe": {"()": "rokan.tracing.SafeFormatter"}},
    "handlers": {
        "safe": {"class": "logging.StreamHandler", "formatter": "safe"},
        "silent": {"class": "logging.NullHandler"},
    },
    "root": {"handlers": ["safe"], "level": "WARNING"},
    "loggers": {
        "rokan": {"handlers": ["safe"], "level": "INFO", "propagate": False},
        "django": {"handlers": ["safe"], "level": "WARNING", "propagate": False},
        # The middleware already emits an access record without the raw request URL.
        "django.server": {"handlers": ["silent"], "propagate": False},
        "django.request": {"handlers": ["silent"], "propagate": False},
    },
}
