from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


# ---------------------------------------------------------------------------
# Estructura de la organización (P1): departamentos -> áreas, y secciones
# ---------------------------------------------------------------------------
class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Area(models.Model):
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="areas"
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    is_external = models.BooleanField(
        default=False,
        help_text="Área gestionada por personas/empresas externas (p. ej. Contabilidad).",
    )

    class Meta:
        ordering = ["department__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["department", "name"], name="uniq_area_name_per_department"
            )
        ]

    def __str__(self):
        return f"{self.department.name} / {self.name}"


class Section(models.Model):
    """Sección de la orquesta o del coro (p. ej. Violines II, Sopranos)."""

    class Kind(models.TextChoices):
        ORCHESTRA = "orchestra", "Orquesta"
        CHOIR = "choir", "Coro"

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    kind = models.CharField(max_length=20, choices=Kind.choices)

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_kind_display()})"


# ---------------------------------------------------------------------------
# Usuario
# ---------------------------------------------------------------------------
class UserManager(BaseUserManager):
    use_in_migrations = True

    def get_by_natural_key(self, email):
        # El login por email no distingue mayúsculas/minúsculas.
        return self.get(email__iexact=email)

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("El email es obligatorio.")
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # alta por invitación: sin contraseña aún
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not password:
            raise ValueError("El superusuario necesita contraseña.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField("email", unique=True)
    phone = models.CharField("teléfono", max_length=30, blank=True)
    instrument = models.CharField("instrumento", max_length=80, blank=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        ordering = ["last_name", "first_name", "email"]

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.email

    def active_memberships(self):
        return self.memberships.filter(ended_at__isnull=True)


# ---------------------------------------------------------------------------
# Multirol: una persona puede tener varios roles a la vez, cada uno con su ámbito
# ---------------------------------------------------------------------------
class MembershipRole(models.TextChoices):
    SECTION_MEMBER = "section_member", "Músico de sección"
    SECTION_HEAD = "section_head", "Jefe/a de sección"
    AREA_MEMBER = "area_member", "Miembro de área"
    AREA_HEAD = "area_head", "Responsable de área"
    DEPARTMENT_MEMBER = "department_member", "Miembro de departamento"
    DEPARTMENT_HEAD = "department_head", "Responsable de departamento"
    COORDINATOR = "coordinator", "Coordinadora de departamentos"
    DIRECTOR = "director", "Director/a de la orquesta"
    CHOIR_DIRECTOR = "choir_director", "Director/a del coro"


SECTION_ROLES = (MembershipRole.SECTION_MEMBER.value, MembershipRole.SECTION_HEAD.value)
AREA_ROLES = (MembershipRole.AREA_MEMBER.value, MembershipRole.AREA_HEAD.value)
DEPARTMENT_ROLES = (
    MembershipRole.DEPARTMENT_MEMBER.value,
    MembershipRole.DEPARTMENT_HEAD.value,
)
GLOBAL_ROLES = (
    MembershipRole.COORDINATOR.value,
    MembershipRole.DIRECTOR.value,
    MembershipRole.CHOIR_DIRECTOR.value,
)


def validate_membership_scope(role, section, area, department=None):
    """El ámbito debe corresponder al rol: sección, área, departamento o ninguno (global)."""
    if role in SECTION_ROLES:
        if section is None or area is not None or department is not None:
            raise ValidationError("Un rol de sección requiere solo una sección.")
    elif role in AREA_ROLES:
        if area is None or section is not None or department is not None:
            raise ValidationError("Un rol de área requiere solo un área.")
    elif role in DEPARTMENT_ROLES:
        if department is None or section is not None or area is not None:
            raise ValidationError("Un rol de departamento requiere solo un departamento.")
    elif role in GLOBAL_ROLES:
        if section is not None or area is not None or department is not None:
            raise ValidationError("Los roles globales no llevan sección, área ni departamento.")
    else:
        raise ValidationError("Rol desconocido.")


class Membership(models.Model):
    """
    Asignación de un rol a un usuario en un ámbito.
    No se borra: al terminar se rellena `ended_at`, así se conserva el historial
    (los voluntarios rotan entre departamentos).
    """

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=30, choices=MembershipRole.choices)
    section = models.ForeignKey(
        Section, null=True, blank=True, on_delete=models.PROTECT, related_name="memberships"
    )
    area = models.ForeignKey(
        Area, null=True, blank=True, on_delete=models.PROTECT, related_name="memberships"
    )
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="memberships",
    )
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.CheckConstraint(
                name="membership_scope_matches_role",
                condition=(
                    Q(
                        role__in=SECTION_ROLES,
                        section__isnull=False,
                        area__isnull=True,
                        department__isnull=True,
                    )
                    | Q(
                        role__in=AREA_ROLES,
                        area__isnull=False,
                        section__isnull=True,
                        department__isnull=True,
                    )
                    | Q(
                        role__in=DEPARTMENT_ROLES,
                        department__isnull=False,
                        section__isnull=True,
                        area__isnull=True,
                    )
                    | Q(
                        role__in=GLOBAL_ROLES,
                        section__isnull=True,
                        area__isnull=True,
                        department__isnull=True,
                    )
                ),
            ),
            models.UniqueConstraint(
                fields=["user", "role", "department"],
                condition=Q(ended_at__isnull=True, department__isnull=False),
                name="uniq_active_department_membership",
            ),
            models.UniqueConstraint(
                fields=["user", "role", "section"],
                condition=Q(ended_at__isnull=True, section__isnull=False),
                name="uniq_active_section_membership",
            ),
            models.UniqueConstraint(
                fields=["user", "role", "area"],
                condition=Q(ended_at__isnull=True, area__isnull=False),
                name="uniq_active_area_membership",
            ),
            models.UniqueConstraint(
                fields=["user", "role"],
                condition=Q(
                    ended_at__isnull=True,
                    section__isnull=True,
                    area__isnull=True,
                    department__isnull=True,
                ),
                name="uniq_active_global_membership",
            ),
        ]

    @property
    def is_active(self):
        return self.ended_at is None

    def clean(self):
        validate_membership_scope(self.role, self.section, self.area, self.department)

    def __str__(self):
        scope = self.section or self.area or self.department or "global"
        return f"{self.user} · {self.get_role_display()} · {scope}"
