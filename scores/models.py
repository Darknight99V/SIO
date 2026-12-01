"""
PR-03.2-T03. Repositorio de partituras y arreglos con control de versiones.

Reglas de P2: una versión vigente por obra y sección; respetar los derechos de
autor. Por eso los archivos no se sirven como ficheros públicos: solo se
descargan a través de la API, comprobando el rol, y cada descarga queda
registrada. Un músico solo recibe la versión vigente de sus secciones; las
versiones antiguas las ve el área de Archivo y la dirección.
"""
import os

from django.conf import settings
from django.db import models
from django.db.models import Q

from accounts.models import Section


class Piece(models.Model):
    class Ensemble(models.TextChoices):
        ORCHESTRA = "orchestra", "Orquesta"
        CHOIR = "choir", "Coro"
        BOTH = "both", "Orquesta y coro"

    title = models.CharField("título", max_length=200)
    composer = models.CharField("compositor/a", max_length=200, blank=True)
    ensemble = models.CharField(max_length=20, choices=Ensemble.choices)
    in_repertoire = models.BooleanField(
        "en el repertorio actual",
        default=True,
        help_text="Las obras del repertorio actual son las que cuentan para el indicador de cobertura.",
    )
    is_public_domain = models.BooleanField("dominio público", default=False)
    rights_notes = models.TextField(
        "derechos de autor",
        blank=True,
        help_text="Licencia, editorial, permisos de uso y difusión (RDL 1/1996).",
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title", "composer"]
        constraints = [
            models.UniqueConstraint(fields=["title", "composer"], name="uniq_piece_title_composer")
        ]

    def __str__(self):
        return f"{self.title} ({self.composer})" if self.composer else self.title


def score_upload_path(instance, filename):
    # El nombre en disco lo decide el sistema (nunca el del usuario): sin colisiones
    # ni rutas manipuladas. El nombre original se conserva en `original_filename`.
    section = instance.section.slug if instance.section_id else "general"
    extension = os.path.splitext(filename)[1].lower()
    return f"scores/{instance.piece_id}/{section}/v{instance.version_number}{extension}"


class ScoreVersion(models.Model):
    class Kind(models.TextChoices):
        ORIGINAL = "original", "Original"
        ARRANGEMENT = "arrangement", "Arreglo"

    piece = models.ForeignKey(Piece, on_delete=models.PROTECT, related_name="versions")
    section = models.ForeignKey(
        Section,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="score_versions",
        help_text="Vacío = partitura general / material común a todas las secciones.",
    )
    version_number = models.PositiveIntegerField()
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.ORIGINAL)
    arranger = models.CharField("arreglista", max_length=200, blank=True)
    notes = models.TextField(blank=True)

    file = models.FileField(upload_to=score_upload_path, max_length=255)
    original_filename = models.CharField(max_length=255)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)

    is_current = models.BooleanField("versión vigente", default=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["piece__title", "section__name", "-version_number"]
        constraints = [
            # En PostgreSQL varios NULL no chocan entre sí, por eso hay un par de
            # restricciones para "con sección" y otro para "partitura general".
            models.UniqueConstraint(
                fields=["piece", "section", "version_number"],
                condition=Q(section__isnull=False),
                name="uniq_score_number_per_section",
            ),
            models.UniqueConstraint(
                fields=["piece", "version_number"],
                condition=Q(section__isnull=True),
                name="uniq_score_number_general",
            ),
            models.UniqueConstraint(
                fields=["piece", "section"],
                condition=Q(is_current=True, section__isnull=False),
                name="uniq_current_score_per_section",
            ),
            models.UniqueConstraint(
                fields=["piece"],
                condition=Q(is_current=True, section__isnull=True),
                name="uniq_current_score_general",
            ),
        ]

    def __str__(self):
        scope = self.section.name if self.section_id else "general"
        return f"{self.piece.title} · {scope} · v{self.version_number}"


class ScoreDownload(models.Model):
    """Registro de descargas (trazabilidad de uso de material con derechos)."""

    version = models.ForeignKey(ScoreVersion, on_delete=models.CASCADE, related_name="downloads")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    downloaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-downloaded_at"]
