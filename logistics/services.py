from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import Area
from accounts.permissions import can_work_in_areas
from rehearsals.attendance import get_attendance_summary
from rehearsals.models import Rehearsal

from .models import ChecklistItem
from .permissions import can_generate_checklists
from .rules import RULES


def _check_assignee(assignee, area):
    if assignee is None:
        return
    if not assignee.is_active:
        raise ValidationError({"assignee": "Esa cuenta está dada de baja."})
    if not can_work_in_areas(assignee, area.slug):
        raise ValidationError({"assignee": "Esa persona no pertenece al área responsable."})


def generate_checklist_for(rehearsal):
    """
    Crea los puntos estándar que faltan y refresca las cantidades de los
    pendientes con la asistencia más reciente. No borra ni toca puntos ya
    hechos, ni puntos que ya existen aunque hoy no apliquen. Idempotente.
    Devuelve (creados, actualizados).
    """
    if rehearsal.status == Rehearsal.Status.CANCELLED:
        raise ValidationError("El ensayo está cancelado.")

    summary = get_attendance_summary(rehearsal)
    areas = {a.slug: a for a in Area.objects.filter(slug__in=[r.area_slug for r in RULES])}
    missing = {r.area_slug for r in RULES} - set(areas)
    if missing:
        raise ValidationError(
            f"Faltan áreas en la base de datos ({', '.join(sorted(missing))}): "
            "ejecuta `seed_organization`."
        )

    created, updated = [], []
    with transaction.atomic():
        existing = {
            item.kind: item
            for item in rehearsal.checklist_items.exclude(kind=ChecklistItem.Kind.OTHER)
        }
        for rule in RULES:
            item = existing.get(rule.kind)
            quantity = rule.quantity(summary)
            if item is None:
                if rule.applies(rehearsal, summary):
                    created.append(
                        ChecklistItem.objects.create(
                            rehearsal=rehearsal,
                            kind=rule.kind,
                            title=ChecklistItem.Kind(rule.kind).label,
                            area=areas[rule.area_slug],
                            due_at=rule.due(rehearsal),
                            quantity=quantity,
                        )
                    )
            elif (
                item.status == ChecklistItem.Status.PENDING
                and quantity is not None
                and item.quantity != quantity
            ):
                item.quantity = quantity
                item.save(update_fields=["quantity"])
                updated.append(item)
    return created, updated


def generate_checklist(*, actor, rehearsal):
    if not can_generate_checklists(actor):
        raise PermissionDenied("No puedes generar la lista de logística.")
    return generate_checklist_for(rehearsal)


def update_item(*, actor, item, data):
    if not can_work_in_areas(actor, item.area.slug):
        raise PermissionDenied("Ese punto es responsabilidad de otra área.")
    if "assignee" in data:
        _check_assignee(data["assignee"], item.area)
    new_status = data.get("status", item.status)
    if new_status != item.status:
        if new_status == ChecklistItem.Status.DONE:
            item.completed_at = timezone.now()
            item.completed_by = actor
        else:
            item.completed_at = None
            item.completed_by = None
    for field, value in data.items():
        setattr(item, field, value)
    item.save()
    return item


def create_custom_item(*, actor, rehearsal, area, title, due_at, assignee=None, quantity=None, notes=""):
    if not can_work_in_areas(actor, area.slug):
        raise PermissionDenied("No puedes crear puntos para esa área.")
    if rehearsal.status == Rehearsal.Status.CANCELLED:
        raise ValidationError("El ensayo está cancelado.")
    _check_assignee(assignee, area)
    return ChecklistItem.objects.create(
        rehearsal=rehearsal,
        kind=ChecklistItem.Kind.OTHER,
        title=title,
        area=area,
        due_at=due_at,
        assignee=assignee,
        quantity=quantity,
        notes=notes,
    )


def delete_item(*, actor, item):
    if not can_work_in_areas(actor, item.area.slug):
        raise PermissionDenied("Ese punto es responsabilidad de otra área.")
    if item.kind != ChecklistItem.Kind.OTHER:
        raise ValidationError(
            "Los puntos estándar no se borran: márcalos como «No necesario»."
        )
    item.delete()
