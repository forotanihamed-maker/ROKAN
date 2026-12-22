"""Inspect one test message from an interactive development terminal only."""

import sys
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from accounts.delivery import Unavailable, take_local_code


class Command(BaseCommand):
    help = "Read and remove a single simulated SMS on the local development machine."

    def add_arguments(self, parser):
        parser.add_argument("challenge_id", type=UUID)

    def handle(self, *args, **options):
        if not sys.stdout.isatty() or not self.stdout.isatty():
            raise CommandError("Use an interactive terminal without redirection.")
        try:
            code = take_local_code(options["challenge_id"])
        except Unavailable:
            raise CommandError("The local test inbox is unavailable.") from None
        if not code:
            raise CommandError("Test message is missing, already read or expired.")
        self.stdout.write(code)
