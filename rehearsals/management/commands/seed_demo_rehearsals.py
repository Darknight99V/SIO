"""
Datos de demostración (MOCK) para que Logística semanal tenga entrada mientras
no exista el módulo completo de asistencia. NO usar en producción.

Genera los próximos N ensayos según P1: orquesta los sábados 10:15-14:15 en el
Colegio Jaime Balmes (cada cuarto sábado, ensayo conjunto en el IES La Isleta)
y coro los martes por la tarde en el IES La Isleta. P1 no da hora del coro:
se asume 19:00-21:30. Rellena asistencia de ~80 % de las secciones con
números aleatorios (reproducibles con --seed).
"""
import random
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Section
from rehearsals.attendance import expected_sections
from rehearsals.models import Rehearsal, SectionAttendance, Venue

TZ = ZoneInfo("Atlantic/Canary")
DEMO_NOTE = "DATOS DE DEMOSTRACIÓN"

SIZE_RANGE = {"orchestra": (4, 14), "choir": (6, 14)}


def _aware(day, hour, minute):
    return datetime.combine(day, time(hour, minute), tzinfo=TZ)


class Command(BaseCommand):
    help = "Crea ensayos y asistencia de demostración (mock) para probar Logística semanal."

    def add_arguments(self, parser):
        parser.add_argument("--weeks", type=int, default=6, help="Semanas a generar.")
        parser.add_argument("--seed", type=int, default=42, help="Semilla aleatoria.")
        parser.add_argument(
            "--no-attendance", action="store_true", help="Crear solo los ensayos."
        )

    @transaction.atomic
    def handle(self, *args, **opts):
        if not Section.objects.exists():
            raise CommandError("No hay secciones: ejecuta antes `seed_organization`.")
        rng = random.Random(opts["seed"])

        balmes, _ = Venue.objects.update_or_create(
            name="Colegio Jaime Balmes",
            defaults={"requires_material_transport": False},
        )
        isleta, _ = Venue.objects.update_or_create(
            name="IES La Isleta",
            defaults={"requires_material_transport": True},
        )

        today = datetime.now(TZ).date()
        first_sat = today + timedelta(days=(5 - today.weekday()) % 7)
        first_tue = today + timedelta(days=(1 - today.weekday()) % 7)

        created = 0
        rehearsals = []
        for week in range(opts["weeks"]):
            sat = first_sat + timedelta(weeks=week)
            tue = first_tue + timedelta(weeks=week)
            joint = (week + 1) % 4 == 0
            plan = [
                (
                    Rehearsal.Kind.JOINT if joint else Rehearsal.Kind.ORCHESTRA,
                    isleta if joint else balmes,
                    _aware(sat, 10, 15),
                    _aware(sat, 14, 15),
                ),
                (Rehearsal.Kind.CHOIR, isleta, _aware(tue, 19, 0), _aware(tue, 21, 30)),
            ]
            for kind, venue, starts, ends in plan:
                obj, was_created = Rehearsal.objects.get_or_create(
                    kind=kind,
                    starts_at=starts,
                    defaults={"venue": venue, "ends_at": ends, "notes": DEMO_NOTE},
                )
                created += was_created
                rehearsals.append(obj)

        filled = 0
        if not opts["no_attendance"]:
            now = timezone.now()
            for rehearsal in rehearsals:
                for section in expected_sections(rehearsal):
                    if rng.random() > 0.8:
                        continue  # sección que aún no ha confirmado
                    low, high = SIZE_RANGE[section.kind]
                    count = rng.randint(low, high)
                    tenerife = rng.randint(0, min(2, count))
                    la_palma = rng.randint(0, min(1, count - tenerife))
                    _, was_created = SectionAttendance.objects.get_or_create(
                        rehearsal=rehearsal,
                        section=section,
                        defaults={
                            "expected_count": count,
                            "from_tenerife": tenerife,
                            "from_la_palma": la_palma,
                            "confirmed_at": now,
                        },
                    )
                    filled += was_created

        self.stdout.write(
            self.style.SUCCESS(
                f"{created} ensayos nuevos y {filled} confirmaciones de asistencia (demo)."
            )
        )
