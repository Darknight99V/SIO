"""
- Gestionar inventario (altas, cambios de estado/ubicación, baja): áreas
  Inventario y Mantenimiento (Logística), o el departamento de Logística.
- Gestionar préstamos: área Préstamo de instrumentos (Producción) o Inventario.
  Cualquier responsable de departamento de Logística/Producción también, y la
  coordinadora.
- Ver el inventario y todos los préstamos: quien gestiona + director/a (supervisa).
- Cada músico ve sus propios préstamos (`/loans/mine/`).
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from accounts.permissions import can_work_in_areas, is_director

INVENTORY_AREAS = ("inventario", "mantenimiento")
LOAN_AREAS = ("prestamo-de-instrumentos", "inventario")


def can_manage_inventory(user):
    return can_work_in_areas(user, *INVENTORY_AREAS)


def can_manage_loans(user):
    return can_work_in_areas(user, *LOAN_AREAS)


def can_view_inventory(user):
    return can_manage_inventory(user) or can_manage_loans(user) or is_director(user)


class ItemPermission(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return can_view_inventory(user)
        return can_manage_inventory(user)


class LoanPermission(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if view.action in ("mine", "retrieve"):
            return True  # `retrieve` se limita en has_object_permission
        if view.action == "list":
            return can_view_inventory(user)
        return can_manage_loans(user)

    def has_object_permission(self, request, view, obj):
        if view.action == "retrieve":
            return obj.borrower_id == request.user.pk or can_view_inventory(request.user)
        return True
