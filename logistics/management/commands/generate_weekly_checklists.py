"""
Genera (y refresca con la asistencia más reciente) la lista de logística de los
ensayos de los próximos días. Pensado para ejecutarse una vez al día o a la
semana (cron). Sin riesgo de duplicar: es idempotente.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from logistics.services import generate_checklist_for
from rehearsals.models import Rehearsal


class Command(BaseCommand):
    help = "Genera la lista de logística de los ensayos de los próximos N días."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14)

    def handle(self, *args, **opts):
        now = timezone.now()
        rehearsals = (
            Rehearsal.objects.filter(
                status=Rehearsal.Status.SCHEDULED,
                starts_at__gte=now,
                starts_at__lt=now + timedelta(days=opts["days"]),
            )
            .select_related("venue")
            .order_by("starts_at")
        )
        created = updated = 0
        for rehearsal in rehearsals:
            try:
                new, refreshed = generate_checklist_for(rehearsal)
            except ValidationError as exc:
                self.stderr.write(f"{rehearsal}: {exc.detail}")
                continue
            created += len(new)
            updated += len(refreshed)
        self.stdout.write(
            self.style.SUCCESS(f"{created} puntos creados, {updated} cantidades actualizadas.")
        )
