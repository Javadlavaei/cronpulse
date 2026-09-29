from __future__ import annotations

import time

from django.core.management.base import BaseCommand

from monitors.services import evaluate_deadlines


class Command(BaseCommand):
    help = "Check monitor deadlines and open incidents for overdue jobs."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="run continuously")
        parser.add_argument("--interval", type=float, default=30.0)

    def handle(self, *args, **options):
        while True:
            tripped = evaluate_deadlines()
            if tripped:
                names = ", ".join(m.name for m in tripped)
                self.stdout.write(f"Marked {len(tripped)} monitor(s) DOWN: {names}")
            if not options["loop"]:
                return
            time.sleep(options["interval"])
