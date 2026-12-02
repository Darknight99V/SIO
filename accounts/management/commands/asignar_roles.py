
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import (
    User,
    Membership,
    MembershipRole,
    Department,
    Section,
)


# Usuarios y roles que vamos a asignar.
ASIGNACIONES = [
    {
        "email": "director@sio.local",
        "role": MembershipRole.DIRECTOR,
    },
    {
        "email": "coordinador@sio.local",
        "role": MembershipRole.COORDINATOR,
    },
    {
        "email": "logistica@sio.local",
        "role": MembershipRole.DEPARTMENT_HEAD,
        "department": "logistica",
    },
    {
        "email": "musico1@sio.local",
        "role": MembershipRole.SECTION_MEMBER,
        "section": "orchestra-violines-i",
    },
    {
        "email": "musico2@sio.local",
        "role": MembershipRole.SECTION_MEMBER,
        "section": "orchestra-violines-ii",
    },
]


class Command(BaseCommand):
    help = "Asigna roles a los usuarios de prueba de SIO"

    @transaction.atomic
    def handle(self, *args, **options):
        asignados = 0
        existentes = 0

        for datos in ASIGNACIONES:
            email = datos["email"]
            role = datos["role"]

            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                raise CommandError(
                    f"No existe el usuario {email}. "
                    "Ejecuta primero poblar_usuarios."
                )

            # Resolver el ámbito correspondiente al rol.
            department = None
            section = None
            area = None

            if "department" in datos:
                try:
                    department = Department.objects.get(
                        slug=datos["department"]
                    )
                except Department.DoesNotExist:
                    raise CommandError(
                        f"No existe el departamento: {datos['department']}"
                    )

            if "section" in datos:
                try:
                    section = Section.objects.get(
                        slug=datos["section"]
                    )
                except Section.DoesNotExist:
                    raise CommandError(
                        f"No existe la sección: {datos['section']}"
                    )

            # Comprobar si ya existe una asignación activa idéntica.
            ya_existe = Membership.objects.filter(
                user=user,
                role=role,
                department=department,
                area=area,
                section=section,
                ended_at__isnull=True,
            ).exists()

            if ya_existe:
                self.stdout.write(
                    self.style.WARNING(
                        f"[EXISTE] {email} -> {role}"
                    )
                )
                existentes += 1
                continue

            # Crear y validar la asignación.
            membership = Membership(
                user=user,
                role=role,
                department=department,
                area=area,
                section=section,
            )

            membership.full_clean()
            membership.save()

            self.stdout.write(
                self.style.SUCCESS(
                    f"[ASIGNADO] {email} -> {role}"
                )
            )

            asignados += 1

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"Proceso terminado. Roles asignados: {asignados}"
            )
        )
        self.stdout.write(
            self.style.WARNING(
                f"Roles que ya existían: {existentes}"
            )
        )
