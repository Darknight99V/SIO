"""
PR-03.2-T01 (versión reducida). Calendario de ensayos y asistencia por sección.

Alcance deliberadamente mínimo: lo justo para que Logística semanal tenga
datos de entrada. La asistencia se guarda como un recuento por sección que
confirma el jefe/a de sección (paso 7 de P1), sin asistencia individual. El
resto de logística consume solo `rehearsals.attendance.get_attendance_summary`,
así que el módulo completo (asistencia por músico, asistencia real, avisos) se
podrá construir sin tocar a sus consumidores.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from accounts.models import Section


class Venue(models.Model):
    """Lugar de ensayo (Colegio Jaime Balmes, IES La Isleta...)."""

    name = models.CharField(max_length=120, unique=True)
    address = models.CharField(max_length=200, blank=True)
    requires_material_transport = models.BooleanField(
        default=False,
        help_text=(
            "Si es True hay que trasladar el material de ensayo hasta aquí "
            "(atriles, percusión, soportes, pantallas acústicas...)."
        ),
    )
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Rehearsal(models.Model):
    class Kind(models.TextChoices):
        ORCHESTRA = "orchestra", "Orquesta"
        CHOIR = "choir", "Coro"
        JOINT = "joint", "Conjunto (orquesta y coro)"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Programado"
        CANCELLED = "cancelled", "Cancelado"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT, related_name="rehearsals")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.SCHEDULED
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.CheckConstraint(
                name="rehearsal_ends_after_start",
                condition=Q(ends_at__gt=F("starts_at")),
            ),
            models.UniqueConstraint(
                fields=["kind", "starts_at"], name="uniq_rehearsal_kind_start"
            ),
        ]

    def clean(self):
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError("El ensayo debe terminar después de empezar.")

    def __str__(self):
        return f"{self.get_kind_display()} · {self.starts_at:%Y-%m-%d %H:%M}"


class SectionAttendance(models.Model):
    """
    Confirmación de asistencia de una sección a un ensayo (la hace el jefe/a de
    sección). `from_tenerife` y `from_la_palma` son cuántos de los que vienen
    se desplazan desde otra isla: es el dato que necesita Traslado de músicos.
    """

    rehearsal = models.ForeignKey(
        Rehearsal, on_delete=models.CASCADE, related_name="section_attendances"
    )
    section = models.ForeignKey(
        Section, on_delete=models.PROTECT, related_name="attendances"
    )
    expected_count = models.PositiveSmallIntegerField()
    from_tenerife = models.PositiveSmallIntegerField(default=0)
    from_la_palma = models.PositiveSmallIntegerField(default=0)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    confirmed_at = models.DateTimeField()

    class Meta:
        ordering = ["section__kind", "section__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["rehearsal", "section"], name="uniq_attendance_per_section"
            ),
            models.CheckConstraint(
                name="attendance_travelers_within_total",
                condition=Q(expected_count__gte=F("from_tenerife") + F("from_la_palma")),
            ),
        ]

    def __str__(self):
        return f"{self.rehearsal} · {self.section.name}: {self.expected_count}"
