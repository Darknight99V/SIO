"""
PR-03.2-T02. Inventario de instrumentos y material (instrumentos, atriles,
percusión, soportes de instrumentos, pantallas acústicas) y préstamos.

Un `InventoryItem` puede ser una pieza única (un oboe, con nº de serie) o un
lote (60 atriles, `quantity=60`). Un préstamo toma `quantity` unidades del
lote. No hay borrado físico: lo que sale del inventario pasa a "dado de baja".
"""
from django.conf import settings
from django.db import models
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone


class Condition(models.TextChoices):
    GOOD = "good", "Bueno"
    FAIR = "fair", "Aceptable"
    NEEDS_REPAIR = "needs_repair", "Necesita reparación"
    IN_REPAIR = "in_repair", "En reparación"
    RETIRED = "retired", "Dado de baja"


LENDABLE_CONDITIONS = (Condition.GOOD, Condition.FAIR)


class Category(models.TextChoices):
    INSTRUMENT = "instrument", "Instrumento"
    MUSIC_STAND = "music_stand", "Atril"
    PERCUSSION = "percussion", "Percusión"
    INSTRUMENT_SUPPORT = "instrument_support", "Soporte de instrumento"
    ACOUSTIC_SCREEN = "acoustic_screen", "Pantalla acústica"
    OTHER = "other", "Otro"


class ItemQuerySet(models.QuerySet):
    def with_availability(self):
        """Anota `on_loan`: unidades actualmente prestadas."""
        return self.annotate(
            on_loan=Coalesce(
                Sum("loans__quantity", filter=Q(loans__returned_at__isnull=True)), 0
            )
        )


class InventoryItem(models.Model):
    name = models.CharField("nombre", max_length=120)
    category = models.CharField(max_length=30, choices=Category.choices)
    code = models.CharField(
        "código de inventario", max_length=40, unique=True, null=True, blank=True
    )
    brand = models.CharField("marca/modelo", max_length=120, blank=True)
    serial_number = models.CharField("nº de serie", max_length=80, blank=True)
    quantity = models.PositiveIntegerField("unidades", default=1)
    condition = models.CharField(
        "estado", max_length=20, choices=Condition.choices, default=Condition.GOOD
    )
    location = models.CharField("ubicación", max_length=150, blank=True)
    notes = models.TextField(blank=True)
    acquired_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ItemQuerySet.as_manager()

    class Meta:
        ordering = ["category", "name"]
        constraints = [
            models.CheckConstraint(
                name="inventory_item_quantity_positive", condition=Q(quantity__gte=1)
            )
        ]

    @property
    def on_loan_quantity(self):
        if hasattr(self, "on_loan"):  # anotado por with_availability()
            return self.on_loan
        return self.loans.filter(returned_at__isnull=True).aggregate(
            total=Coalesce(Sum("quantity"), 0)
        )["total"]

    @property
    def available_quantity(self):
        return max(0, self.quantity - self.on_loan_quantity)

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name


class LoanQuerySet(models.QuerySet):
    def active(self):
        return self.filter(returned_at__isnull=True)

    def overdue(self):
        return self.filter(returned_at__isnull=True, due_date__lt=timezone.localdate())


class Loan(models.Model):
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="loans")
    borrower = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="loans"
    )
    quantity = models.PositiveIntegerField(default=1)
    loaned_at = models.DateField(default=timezone.localdate)
    due_date = models.DateField("fecha de devolución prevista")
    returned_at = models.DateField(null=True, blank=True)
    condition_on_return = models.CharField(
        max_length=20, choices=Condition.choices, blank=True
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    last_reminder_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = LoanQuerySet.as_manager()

    class Meta:
        ordering = ["-loaned_at", "-id"]
        constraints = [
            models.CheckConstraint(name="loan_quantity_positive", condition=Q(quantity__gte=1)),
            models.CheckConstraint(
                name="loan_due_not_before_start", condition=Q(due_date__gte=F("loaned_at"))
            ),
            models.CheckConstraint(
                name="loan_return_not_before_start",
                condition=Q(returned_at__isnull=True) | Q(returned_at__gte=F("loaned_at")),
            ),
        ]

    @property
    def is_active(self):
        return self.returned_at is None

    @property
    def is_overdue(self):
        return self.returned_at is None and self.due_date < timezone.localdate()

    def __str__(self):
        return f"{self.item} → {self.borrower}"
