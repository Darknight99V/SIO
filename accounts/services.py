"""
Lógica de negocio de altas, bajas, cambios y roles. Las vistas solo validan
entrada/salida y delegan aquí; así las reglas de permisos viven en un único sitio.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from .models import GLOBAL_ROLES, Membership, validate_membership_scope
from .permissions import (
    can_grant_global_roles,
    can_manage_users,
    holds_global_role,
)

User = get_user_model()


# --------------------------------------------------------------------------
# Sesiones y correos
# --------------------------------------------------------------------------
def revoke_user_sessions(user):
    """Invalida todos los refresh tokens vigentes del usuario."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


def send_account_email(user, *, invitation):
    """Envía el enlace para fijar/restablecer la contraseña."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = (
        f"{settings.FRONTEND_URL.rstrip('/')}/restablecer-contrasena"
        f"?uid={uid}&token={token}"
    )
    if invitation:
        subject = "Bienvenido/a a la plataforma de la OCGC"
        body = (
            f"Hola {user.first_name},\n\n"
            "Se ha creado tu cuenta en la plataforma de la Orquesta Comunitaria de "
            "Gran Canaria. Para activarla, elige tu contraseña en este enlace:\n\n"
            f"{link}\n\nSi no esperabas este mensaje, puedes ignorarlo."
        )
    else:
        subject = "Restablecer tu contraseña - OCGC"
        body = (
            f"Hola {user.first_name},\n\n"
            "Has pedido restablecer tu contraseña. Puedes hacerlo en este enlace:\n\n"
            f"{link}\n\nSi no has sido tú, ignora este mensaje."
        )
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email])


def change_password(user, new_password):
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_user_sessions(user)


# --------------------------------------------------------------------------
# Comprobaciones de permisos
# --------------------------------------------------------------------------
def require_manage(actor):
    if not can_manage_users(actor):
        raise PermissionDenied("No tienes permiso para gestionar usuarios.")


def ensure_can_manage_target(actor, target):
    """Las cuentas con privilegios solo las toca quien tenga privilegios equivalentes."""
    if target.pk == actor.pk:
        return
    if target.is_superuser and not actor.is_superuser:
        raise PermissionDenied("No puedes modificar a un superusuario.")
    if holds_global_role(target) and not can_grant_global_roles(actor):
        raise PermissionDenied(
            "Solo la coordinación puede modificar a quien tiene un rol global."
        )


def _check_scope(role, section, area, department=None):
    try:
        validate_membership_scope(role, section, area, department)
    except DjangoValidationError as exc:
        raise ValidationError(exc.messages)


# --------------------------------------------------------------------------
# Roles
# --------------------------------------------------------------------------
def add_membership(*, actor, user, role, section=None, area=None, department=None):
    require_manage(actor)
    if role in GLOBAL_ROLES and not can_grant_global_roles(actor):
        raise PermissionDenied("Solo la coordinación puede conceder roles globales.")
    ensure_can_manage_target(actor, user)
    _check_scope(role, section, area, department)
    if not user.is_active:
        raise ValidationError("No se pueden asignar roles a una cuenta dada de baja.")
    if Membership.objects.filter(
        user=user,
        role=role,
        section=section,
        area=area,
        department=department,
        ended_at__isnull=True,
    ).exists():
        raise ValidationError("El usuario ya tiene ese rol activo en ese ámbito.")
    return Membership.objects.create(
        user=user, role=role, section=section, area=area, department=department
    )


def end_membership(*, actor, membership):
    require_manage(actor)
    if membership.role in GLOBAL_ROLES and not can_grant_global_roles(actor):
        raise PermissionDenied("Solo la coordinación puede retirar roles globales.")
    ensure_can_manage_target(actor, membership.user)
    if membership.ended_at is not None:
        raise ValidationError("Ese rol ya estaba finalizado.")
    membership.ended_at = timezone.now()
    membership.save(update_fields=["ended_at"])
    return membership


# --------------------------------------------------------------------------
# Altas, cambios y bajas
# --------------------------------------------------------------------------
def create_user(*, actor, memberships=(), **fields):
    """Alta: crea la cuenta sin contraseña, asigna roles y envía la invitación."""
    require_manage(actor)
    with transaction.atomic():
        user = User.objects.create_user(password=None, **fields)
        for item in memberships:
            add_membership(
                actor=actor,
                user=user,
                role=item["role"],
                section=item.get("section"),
                area=item.get("area"),
                department=item.get("department"),
            )
    send_account_email(user, invitation=True)
    return user


def update_user(*, actor, user, data):
    require_manage(actor)
    ensure_can_manage_target(actor, user)
    email_changed = "email" in data and data["email"].lower() != user.email
    for field, value in data.items():
        setattr(user, field, value)
    user.save()
    if email_changed:
        revoke_user_sessions(user)
    return user


def resend_invitation(*, actor, user):
    require_manage(actor)
    ensure_can_manage_target(actor, user)
    if not user.is_active:
        raise ValidationError("La cuenta está dada de baja.")
    if user.has_usable_password():
        raise ValidationError("Esta persona ya activó su cuenta.")
    send_account_email(user, invitation=True)


def deactivate_user(*, actor, user):
    """Baja: desactiva la cuenta, cierra sus roles y revoca sesiones. No borra nada."""
    require_manage(actor)
    if user.pk == actor.pk:
        raise ValidationError("No puedes darte de baja a ti mismo.")
    ensure_can_manage_target(actor, user)
    if not user.is_active:
        raise ValidationError("La cuenta ya está dada de baja.")
    now = timezone.now()
    with transaction.atomic():
        user.is_active = False
        user.deactivated_at = now
        user.save(update_fields=["is_active", "deactivated_at"])
        user.memberships.filter(ended_at__isnull=True).update(ended_at=now)
        revoke_user_sessions(user)
    return user


def reactivate_user(*, actor, user):
    """Reingreso: reactiva la cuenta. Los roles hay que volver a asignarlos."""
    require_manage(actor)
    ensure_can_manage_target(actor, user)
    if user.is_active:
        raise ValidationError("La cuenta ya está activa.")
    user.is_active = True
    user.deactivated_at = None
    user.save(update_fields=["is_active", "deactivated_at"])
    return user
