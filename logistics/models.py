"""
PR-03.2-T04. Logística semanal: una lista (checklist) por ensayo, con
responsable (área) y plazo en cada punto.

Los puntos estándar salen del flujo de P1 (pasos 8, 9 y 11 del ciclo semanal)
y se generan a partir de la asistencia y el lugar del ensayo (ver `rules.py`).
"""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from accounts.models import Area
from rehearsals.models import Rehearsal


class ChecklistItem(models.Model):
    class Kind(models.TextChoices):
        ROOM_BOOKING = "room_booking", "Reserva del espacio"
        CATERING_ORDER = "catering_order", "Pedido de comida al Hotel Santa Catalina"
        CATERING_PICKUP = "catering_pickup", "Recogida de la comida"
        TRAY_RETURN = "tray_return", "Devolución de bandejas"
        MATERIAL_TRANSPORT = "material_transport", "Traslado del material de ensayo"
        MUSICIAN_TRAVEL = "musician_travel", "Traslado de músicos de otras islas"
        OTHER = "other", "Otra tarea"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        DONE = "done", "Hecho"
        NOT_NEEDED = "not_needed", "No necesario"

    rehearsal = models.ForeignKey(
        Rehearsal, on_delete=models.CASCADE, related_name="checklist_items"
    )
    kind = models.CharField(max_length=30, choices=Kind.choices)
    title = models.CharField(max_length=150)
    area = models.ForeignKey(
        Area,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Área responsable del punto.",
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    due_at = models.DateTimeField("plazo")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    quantity = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Raciones, personas a trasladar... según el punto.",
    )
    notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_at", "id"]
        constraints = [
            # Un punto estándar por ensayo; de "otra tarea" puede haber las que haga falta.
            models.UniqueConstraint(
                fields=["rehearsal", "kind"],
                condition=~Q(kind="other"),
                name="uniq_standard_checklist_item",
            )
        ]

    @property
    def is_resolved(self):
        return self.status in (self.Status.DONE, self.Status.NOT_NEEDED)

    @property
    def is_overdue(self):
        return self.status == self.Status.PENDING and self.due_at < timezone.now()

    def __str__(self):
        return f"{self.rehearsal} · {self.title}"
