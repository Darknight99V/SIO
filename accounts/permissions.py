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

from .models import (
    AREA_ROLES,
    DEPARTMENT_ROLES,
    GLOBAL_ROLES,
    SECTION_ROLES,
    MembershipRole,
)

HR_AREA_SLUG = "ingreso-y-base-de-datos"
HR_DEPARTMENT_SLUG = "gestion-del-talento-humano"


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
            | Q(role__in=DEPARTMENT_ROLES, department__slug=HR_DEPARTMENT_SLUG)
        )
        .exists()
    )


def can_view_users(user):
    if can_manage_users(user):
        return True
    return _usable(user) and _active(user).filter(role=MembershipRole.DIRECTOR).exists()


def holds_global_role(user):
    return _active(user).filter(role__in=GLOBAL_ROLES).exists()


# ---------------------------------------------------------------------------
# Helpers compartidos por los módulos de departamento (PR-03.2).
# Los permisos de cada módulo se expresan con estas funciones, de modo que
# las reglas de "quién puede qué" se cambian en un único sitio.
# ---------------------------------------------------------------------------
def has_role(user, *roles):
    """¿Tiene alguno de estos roles (activo, de cualquier ámbito)?"""
    return _usable(user) and _active(user).filter(role__in=roles).exists()


def is_director(user):
    return has_role(user, MembershipRole.DIRECTOR)


def is_choir_director(user):
    return has_role(user, MembershipRole.CHOIR_DIRECTOR)


def can_work_in_areas(user, *area_slugs):
    """
    Puede trabajar (leer y escribir) en las áreas indicadas: es miembro o
    responsable de alguna de ellas, o de su departamento (p. ej. el
    "Resp. de Logística" abarca todas las áreas de Logística). También la
    coordinadora, que coordina todos los departamentos, y el superusuario.
    """
    if not _usable(user):
        return False
    if user.is_superuser or is_coordinator(user):
        return True
    if not area_slugs:
        return False
    return (
        _active(user)
        .filter(
            Q(role__in=AREA_ROLES, area__slug__in=area_slugs)
            | Q(role__in=DEPARTMENT_ROLES, department__areas__slug__in=area_slugs)
        )
        .exists()
    )


def is_operational_staff(user):
    """
    Tiene alguna responsabilidad más allá de ser músico de una sección:
    área, departamento, jefatura de sección o rol global. Es quien puede ver
    la información operativa (calendario detallado, asistencia agregada...).
    """
    if not _usable(user):
        return False
    if user.is_superuser:
        return True
    return (
        _active(user)
        .exclude(role=MembershipRole.SECTION_MEMBER)
        .exists()
    )


def section_ids_of(user, roles=SECTION_ROLES):
    """Ids de las secciones en las que el usuario tiene un rol activo."""
    if not _usable(user):
        return set()
    return set(
        _active(user)
        .filter(role__in=roles, section__isnull=False)
        .values_list("section_id", flat=True)
    )


def is_section_head_of(user, section_id):
    return section_id in section_ids_of(user, roles=(MembershipRole.SECTION_HEAD.value,))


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
