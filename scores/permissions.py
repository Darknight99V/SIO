"""
- Gestionar el archivo (subir, vigencia, obras): área Archivo (Logística), su
  departamento, coordinadora.
- Ver todas las versiones, incluidas las antiguas: Archivo + director/a +
  director/a del coro.
- Un músico (de sección) ve y descarga solo la versión vigente de las partes
  de sus secciones, y la vigente del material general.
"""
from django.db.models import Q
from rest_framework.permissions import SAFE_METHODS, BasePermission

from accounts.permissions import (
    can_work_in_areas,
    is_choir_director,
    is_director,
    section_ids_of,
)

ARCHIVE_AREA = "archivo"


def can_manage_scores(user):
    return can_work_in_areas(user, ARCHIVE_AREA)


def can_view_all_scores(user):
    return can_manage_scores(user) or is_director(user) or is_choir_director(user)


def visible_versions(user, queryset):
    """Restringe un queryset de ScoreVersion a lo que el usuario puede ver."""
    if can_view_all_scores(user):
        return queryset
    sections = section_ids_of(user)
    if not sections:
        return queryset.none()
    return queryset.filter(is_current=True).filter(
        Q(section_id__in=sections) | Q(section__isnull=True)
    )


class PiecePermission(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return can_manage_scores(user)
