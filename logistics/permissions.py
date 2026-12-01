"""
- Ver la logística semanal: personal con responsabilidades (áreas, jefes de
  sección, dirección, coordinación...). Los músicos rasos no.
- Actualizar un punto: quien trabaja en el área responsable de ese punto (o su
  departamento), la coordinadora.
- Generar/actualizar la lista de un ensayo: quien trabaja en alguna de las áreas
  de logística semanal.
"""
from rest_framework.permissions import BasePermission

from accounts.permissions import can_work_in_areas, is_operational_staff

LOGISTICS_AREAS = (
    "espacios-de-ensayos",
    "desayuno-y-limpieza",
    "transporte-de-instrumentos",
    "traslado-de-musicos",
)


def can_generate_checklists(user):
    return can_work_in_areas(user, *LOGISTICS_AREAS)


class StaffOnly(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and is_operational_staff(user))
