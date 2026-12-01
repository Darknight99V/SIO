"""Utilidades para crear usuarios con roles en los tests de todos los módulos."""
from .models import Area, Department, Membership, Section, User

DEFAULT_PASSWORD = "Contraseña-segura-123"


def make_user(email, *, roles=(), password=DEFAULT_PASSWORD, **extra):
    """
    roles: iterable de (rol, ámbito); el ámbito es una Section, un Area, un
    Department o None (roles globales). Ej.: [("section_head", violines_ii)].
    """
    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=extra.pop("first_name", "Nombre"),
        last_name=extra.pop("last_name", "Apellido"),
        **extra,
    )
    for role, scope in roles:
        kwargs = {}
        if isinstance(scope, Section):
            kwargs["section"] = scope
        elif isinstance(scope, Area):
            kwargs["area"] = scope
        elif isinstance(scope, Department):
            kwargs["department"] = scope
        Membership.objects.create(user=user, role=role, **kwargs)
    return user
