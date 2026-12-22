"""Local command entry point. Production servers load ASGI or WSGI directly."""

import os
import sys

from django.core.management import execute_from_command_line
from django.core.management.utils import get_random_secret_key


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rokan.settings")
    os.environ.setdefault("DJANGO_SECRET_KEY", get_random_secret_key())
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
