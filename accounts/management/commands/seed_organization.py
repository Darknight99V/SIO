from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from accounts.models import Area, Department, Section

# Departamentos y áreas según la tabla de recursos de P1. (nombre, es_externa)
ORGANIZATION = {
    "Gestión del talento humano": [
        ("Admisión", False),
        ("Ingreso y base de datos", False),
        ("Certificación", False),
        ("Acceso a conciertos", False),
    ],
    "Finanzas": [
        ("Subvenciones", False),
        ("Contabilidad", True),
        ("Financiación", False),
        ("Traslado de músicos", False),
        ("Facturas", False),
        ("Asesoramiento jurídico", False),
    ],
    "Producción": [
        ("Producción de conciertos", False),
        ("Transporte de instrumentos", False),
        ("Préstamo de instrumentos", False),
        ("Necesidades de conciertos", False),
        ("Giras", False),
    ],
    "Logística": [
        ("Archivo", False),
        ("Desayuno y limpieza", False),
        ("Mantenimiento", False),
        ("Compras de instrumentos", False),
        ("Espacios de ensayos", False),
        ("Inventario", False),
    ],
    "Relaciones institucionales": [
        ("Protocolo y relaciones públicas", False),
        ("Relaciones externas", False),
        ("Promoción musical", False),
        ("Patrocinios", False),
        ("Prensa y comunicación", False),
    ],
    "Medios audiovisuales": [
        ("Redes sociales", False),
        ("Audiovisuales", False),
        ("Diseño gráfico", False),
        ("Página web", False),
        ("Postmaster", False),
        ("Marketing y publicidad", True),
    ],
}

# P1 solo menciona "Violines II"; el resto es una plantilla orientativa y se
# puede editar desde el admin de Django.
SECTIONS = {
    Section.Kind.ORCHESTRA: [
        "Violines I", "Violines II", "Violas", "Violonchelos", "Contrabajos",
        "Flautas", "Oboes", "Clarinetes", "Fagotes", "Trompas", "Trompetas",
        "Trombones", "Tuba", "Percusión",
    ],
    Section.Kind.CHOIR: ["Sopranos", "Contraltos", "Tenores", "Bajos"],
}


class Command(BaseCommand):
    help = "Carga (de forma idempotente) departamentos, áreas y secciones de la OCGC."

    @transaction.atomic
    def handle(self, *args, **options):
        for dept_name, areas in ORGANIZATION.items():
            dept, _ = Department.objects.update_or_create(
                slug=slugify(dept_name), defaults={"name": dept_name}
            )
            for area_name, external in areas:
                Area.objects.update_or_create(
                    slug=slugify(area_name),
                    defaults={"department": dept, "name": area_name, "is_external": external},
                )
        for kind, names in SECTIONS.items():
            for name in names:
                Section.objects.update_or_create(
                    slug=slugify(f"{kind}-{name}"), defaults={"name": name, "kind": kind}
                )
        self.stdout.write(
            self.style.SUCCESS(
                f"{Department.objects.count()} departamentos, "
                f"{Area.objects.count()} áreas, {Section.objects.count()} secciones."
            )
        )
