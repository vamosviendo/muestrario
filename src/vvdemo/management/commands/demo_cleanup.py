from django.core.management import BaseCommand

from vvdemo.conf import get_slot_manager


class Command(BaseCommand):
    help = "help"

    def handle(self, *args, **options):
        eliminados = get_slot_manager().cleanup()
        self.stdout.write(f"Slots eliminados: {len(eliminados)}")
