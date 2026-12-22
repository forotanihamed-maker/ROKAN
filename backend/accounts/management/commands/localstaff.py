"""Interactive provisioning only. Secrets do not pass through argv or console output."""

from getpass import getpass
import sys

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError

from accounts.policy import mobile_number
from accounts.staff import provision
from accounts.staff_policy import ROLES, SPORTS


class Command(BaseCommand):
    help = "Create a local staff identity or reset its password after restore."

    def add_arguments(self, parser):
        parser.add_argument("--role", choices=ROLES)
        parser.add_argument("--scope", choices=("all", *SPORTS), default="all")
        parser.add_argument("--reset", action="store_true")

    def handle(self, *args, **options):
        if (settings.OTP_CHANNEL != "local" or not sys.stdin.isatty() or not sys.stdout.isatty()
                or bool(options["role"]) == options["reset"]):
            raise CommandError("Use a local interactive terminal with either --role or --reset.")
        try:
            phone = mobile_number(input("Local test phone: "))
            name = "" if options["reset"] else input("Display name: ")
            password = getpass("Password (12-128 characters): ")
            if password != getpass("Repeat password: "):
                raise ValueError
            provision(phone, password, name, options["role"], options["scope"], reset=options["reset"])
        except (ValueError, IntegrityError):
            raise CommandError("Invalid input, duplicate account or invalid role/scope.") from None
        self.stdout.write("Local staff access updated.")
