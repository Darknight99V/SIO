"""
- Ver el calendario: cualquier persona autenticada (los músicos ven el planning).
- Ver la asistencia agregada: personal con responsabilidades (no músicos rasos).
- Crear/editar/cancelar ensayos y lugares: área "Espacios de ensayos" (y su
  departamento), coordinadora, y la dirección para su propio tipo de ensayo
  (director/a: orquesta y conjuntos; director/a del coro: coro y conjuntos).
- Confirmar la asistencia de una sección: su jefe/a de sección, hasta que
  empiece el ensayo, o quien gestiona ensayos.
"""
from accounts.permissions import can_work_in_areas, is_choir_director, is_director

from .models import Rehearsal

ROOM_AREA_SLUG = "espacios-de-ensayos"


def can_manage_venues(user):
    return can_work_in_areas(user, ROOM_AREA_SLUG)


def can_manage_rehearsal(user, kind=None):
    if can_work_in_areas(user, ROOM_AREA_SLUG):
        return True
    if kind in (Rehearsal.Kind.ORCHESTRA, Rehearsal.Kind.JOINT) and is_director(user):
        return True
    if kind in (Rehearsal.Kind.CHOIR, Rehearsal.Kind.JOINT) and is_choir_director(user):
        return True
    return False
