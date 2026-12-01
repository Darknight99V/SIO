from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.permissions import is_section_head_of

from .attendance import expected_sections
from .models import Rehearsal, SectionAttendance
from .permissions import can_manage_rehearsal


def cancel_rehearsal(*, actor, rehearsal):
    if not can_manage_rehearsal(actor, rehearsal.kind):
        raise PermissionDenied("No puedes cancelar este ensayo.")
    if rehearsal.status == Rehearsal.Status.CANCELLED:
        raise ValidationError("El ensayo ya estaba cancelado.")
    rehearsal.status = Rehearsal.Status.CANCELLED
    rehearsal.save(update_fields=["status"])
    return rehearsal


def confirm_section_attendance(
    *, actor, rehearsal, section, expected_count, from_tenerife=0, from_la_palma=0
):
    """Registra (o corrige) la asistencia confirmada de una sección."""
    is_manager = can_manage_rehearsal(actor, rehearsal.kind)
    if not (is_manager or is_section_head_of(actor, section.pk)):
        raise PermissionDenied(
            "Solo el jefe/a de la sección o quien gestiona los ensayos puede confirmar."
        )
    if rehearsal.status != Rehearsal.Status.SCHEDULED:
        raise ValidationError("El ensayo está cancelado.")
    if not expected_sections(rehearsal).filter(pk=section.pk).exists():
        raise ValidationError("Esa sección no participa en este tipo de ensayo.")
    now = timezone.now()
    if not is_manager and rehearsal.starts_at <= now:
        raise ValidationError("La confirmación se cierra cuando empieza el ensayo.")
    if from_tenerife + from_la_palma > expected_count:
        raise ValidationError(
            "Los músicos de otras islas no pueden ser más que los asistentes."
        )
    record, _ = SectionAttendance.objects.update_or_create(
        rehearsal=rehearsal,
        section=section,
        defaults={
            "expected_count": expected_count,
            "from_tenerife": from_tenerife,
            "from_la_palma": from_la_palma,
            "confirmed_by": actor,
            "confirmed_at": now,
        },
    )
    return record
