from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import LENDABLE_CONDITIONS, Condition, InventoryItem, Loan
from .permissions import can_manage_inventory, can_manage_loans


def update_item(*, actor, item, data):
    if not can_manage_inventory(actor):
        raise PermissionDenied("No puedes modificar el inventario.")
    with transaction.atomic():
        item = InventoryItem.objects.select_for_update().get(pk=item.pk)
        on_loan = item.on_loan_quantity
        if data.get("quantity", item.quantity) < on_loan:
            raise ValidationError(
                {"quantity": f"Hay {on_loan} unidades prestadas: no se puede bajar de ahí."}
            )
        if data.get("condition") == Condition.RETIRED and on_loan > 0:
            raise ValidationError("No se puede dar de baja material que está prestado.")
        for field, value in data.items():
            setattr(item, field, value)
        item.save()
    return item


def create_loan(*, actor, item, borrower, quantity, due_date, loaned_at=None, notes=""):
    if not can_manage_loans(actor):
        raise PermissionDenied("No puedes gestionar préstamos.")
    loaned_at = loaned_at or timezone.localdate()
    if due_date < loaned_at:
        raise ValidationError({"due_date": "La devolución no puede ser anterior al préstamo."})
    if not borrower.is_active:
        raise ValidationError({"borrower": "Esa cuenta está dada de baja."})
    with transaction.atomic():
        # Se bloquea la fila para que dos préstamos simultáneos no superen el stock.
        item = InventoryItem.objects.select_for_update().get(pk=item.pk)
        if item.condition not in LENDABLE_CONDITIONS:
            raise ValidationError(
                f"No se puede prestar material en estado «{item.get_condition_display()}»."
            )
        available = item.available_quantity
        if quantity > available:
            raise ValidationError(
                {"quantity": f"Solo hay {available} unidades disponibles."}
            )
        return Loan.objects.create(
            item=item,
            borrower=borrower,
            quantity=quantity,
            loaned_at=loaned_at,
            due_date=due_date,
            notes=notes,
            created_by=actor,
        )


def return_loan(*, actor, loan, returned_at=None, condition_on_return="", notes=""):
    if not can_manage_loans(actor):
        raise PermissionDenied("No puedes gestionar préstamos.")
    with transaction.atomic():
        loan = Loan.objects.select_for_update(of=("self",)).select_related("item").get(pk=loan.pk)
        if loan.returned_at is not None:
            raise ValidationError("Este préstamo ya está devuelto.")
        returned_at = returned_at or timezone.localdate()
        if returned_at < loan.loaned_at:
            raise ValidationError(
                {"returned_at": "La devolución no puede ser anterior al préstamo."}
            )
        loan.returned_at = returned_at
        loan.condition_on_return = condition_on_return
        if notes:
            loan.notes = f"{loan.notes}\n{notes}".strip()
        loan.save()
        # En una pieza única, un daño al devolverla cambia el estado del material.
        # En un lote (atriles...) no se sabe qué unidad es: queda solo en el préstamo.
        item = loan.item
        if item.quantity == 1 and condition_on_return in (
            Condition.NEEDS_REPAIR,
            Condition.IN_REPAIR,
        ):
            item.condition = condition_on_return
            item.save(update_fields=["condition", "updated_at"])
    return loan
