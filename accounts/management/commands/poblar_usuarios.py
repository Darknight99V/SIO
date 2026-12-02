
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

User = get_user_model()

PASSWORD = "SioPruebas2026!"

USUARIOS = [
    {
        "email": "admin@sio.local",
        "first_name": "Administrador",
        "last_name": "SIO",
        "admin": True,
    },
    {
        "email": "director@sio.local",
        "first_name": "Carlos",
        "last_name": "Director",
    },
    {
        "email": "coordinador@sio.local",
        "first_name": "Maria",
        "last_name": "Coordinadora",
    },
    {
        "email": "logistica@sio.local",
        "first_name": "Pedro",
        "last_name": "Logistica",
    },
    {
        "email": "musico1@sio.local",
        "first_name": "Juan",
        "last_name": "Musico",
    },
    {
        "email": "musico2@sio.local",
        "first_name": "Laura",
        "last_name": "Musica",
    },
]


class Command(BaseCommand):
    help = "Genera usuarios de prueba para SIO"

    @transaction.atomic
    def handle(self, *args, **options):

        creados = 0

        for datos in USUARIOS:

            datos = datos.copy()
            es_admin = datos.pop("admin", False)

            email = datos["email"]

            if User.objects.filter(email=email).exists():
                self.stdout.write(f"[EXISTE] {email}")
                continue

            user = User.objects.create_user(
                password=PASSWORD,
                **datos
            )

            if es_admin:
                user.is_staff = True
                user.is_superuser = True
                user.save(update_fields=["is_staff", "is_superuser"])

            self.stdout.write(
                self.style.SUCCESS(f"[CREADO] {email}")
            )

            creados += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"\nProceso terminado. Usuarios creados: {creados}"
            )
        )
