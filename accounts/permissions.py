"""
Reglas de permisos (RBAC por ámbito). Los permisos de una persona son la suma
de sus roles activos.

- Gestionar usuarios (altas, bajas, cambios, roles): superusuario, coordinadora
  de departamentos, o miembros del área "Ingreso y base de datos" (Talento humano).
- Ver todos los usuarios: lo anterior + director/a de la orquesta (supervisa).
- Conceder o retirar roles globales (coordinadora, director/a, director/a del
  coro) y tocar cuentas que los tengan: solo superusuario o coordinadora.
  Evita que un miembro de Talento humano se auto-escale.
"""
from django.db.models import Q
from rest_framework.permissions import BasePermission

from .models import AREA_ROLES, GLOBAL_ROLES, MembershipRole

HR_AREA_SLUG = "ingreso-y-base-de-datos"


def _active(user):
    return user.memberships.filter(ended_at__isnull=True)


def _usable(user):
    return bool(user and user.is_authenticated and user.is_active)


def is_coordinator(user):
    return _usable(user) and _active(user).filter(role=MembershipRole.COORDINATOR).exists()


def can_grant_global_roles(user):
    return _usable(user) and (user.is_superuser or is_coordinator(user))


def can_manage_users(user):
    if not _usable(user):
        return False
    if user.is_superuser:
        return True
    return (
        _active(user)
        .filter(
            Q(role=MembershipRole.COORDINATOR)
            | Q(role__in=AREA_ROLES, area__slug=HR_AREA_SLUG)
        )
        .exists()
    )


def can_view_users(user):
    if can_manage_users(user):
        return True
    return _usable(user) and _active(user).filter(role=MembershipRole.DIRECTOR).exists()


def holds_global_role(user):
    return _active(user).filter(role__in=GLOBAL_ROLES).exists()


class UserAdminPermission(BasePermission):
    """Permisos del endpoint /users/ según la acción."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if view.action == "list":
            return can_view_users(user)
        if view.action == "retrieve":
            return True  # el objeto se filtra en has_object_permission
        return can_manage_users(user)

    def has_object_permission(self, request, view, obj):
        if view.action == "retrieve":
            return obj.pk == request.user.pk or can_view_users(request.user)
        return True
