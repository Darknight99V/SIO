import hashlib
import os

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Piece, ScoreDownload, ScoreVersion
from .permissions import can_manage_scores

# Extensión -> inicios de fichero válidos (None = sin comprobación de contenido)
ALLOWED_FILES = {
    ".pdf": (b"%PDF-",),
    ".mxl": (b"PK",),
    ".musicxml": None,
    ".mid": (b"MThd",),
    ".midi": (b"MThd",),
    ".mp3": (b"ID3", b"\xff"),
}


def max_upload_bytes():
    return getattr(settings, "SCORES_MAX_UPLOAD_MB", 50) * 1024 * 1024


def validate_upload(file):
    """Valida tamaño, extensión y que el contenido coincida con la extensión."""
    extension = os.path.splitext(file.name)[1].lower()
    if extension not in ALLOWED_FILES:
        allowed = ", ".join(sorted(ALLOWED_FILES))
        raise ValidationError({"file": f"Formato no permitido. Admitidos: {allowed}."})
    if file.size > max_upload_bytes():
        raise ValidationError({"file": "El archivo supera el tamaño máximo permitido."})
    magic = ALLOWED_FILES[extension]
    if magic is not None:
        head = file.read(8)
        file.seek(0)
        if not head.startswith(magic):
            raise ValidationError({"file": "El contenido no corresponde a la extensión."})


def _section_fits_piece(piece, section):
    if section is None or piece.ensemble == Piece.Ensemble.BOTH:
        return True
    return section.kind == piece.ensemble


def _set_current(version):
    ScoreVersion.objects.filter(
        piece=version.piece, section=version.section, is_current=True
    ).exclude(pk=version.pk).update(is_current=False)
    version.is_current = True
    version.save(update_fields=["is_current"])


def upload_version(
    *, actor, piece, section, file, kind, arranger="", notes="", make_current=True
):
    if not can_manage_scores(actor):
        raise PermissionDenied("No puedes gestionar el archivo de partituras.")
    validate_upload(file)
    if not _section_fits_piece(piece, section):
        raise ValidationError({"section": "Esa sección no participa en esta obra."})

    sha = hashlib.sha256()
    for chunk in file.chunks():
        sha.update(chunk)
    file.seek(0)

    with transaction.atomic():
        # Bloquear la obra evita dos subidas simultáneas con el mismo nº de versión.
        piece = Piece.objects.select_for_update().get(pk=piece.pk)
        same_scope = ScoreVersion.objects.filter(piece=piece, section=section)
        duplicate = same_scope.filter(sha256=sha.hexdigest()).first()
        if duplicate:
            raise ValidationError(
                {"file": f"Este archivo ya está subido como versión {duplicate.version_number}."}
            )
        last = same_scope.aggregate(last=Max("version_number"))["last"] or 0
        version = ScoreVersion(
            piece=piece,
            section=section,
            version_number=last + 1,
            kind=kind,
            arranger=arranger,
            notes=notes,
            original_filename=os.path.basename(file.name)[:255],
            size_bytes=file.size,
            sha256=sha.hexdigest(),
            uploaded_by=actor,
        )
        version.file = file
        version.save()
        if make_current:
            _set_current(version)
    return version


def make_current(*, actor, version):
    if not can_manage_scores(actor):
        raise PermissionDenied("No puedes gestionar el archivo de partituras.")
    with transaction.atomic():
        Piece.objects.select_for_update().get(pk=version.piece_id)
        version = ScoreVersion.objects.select_related("piece", "section").get(pk=version.pk)
        if not version.is_current:
            _set_current(version)
    return version


def record_download(*, user, version):
    ScoreDownload.objects.create(version=version, user=user)


def repertoire_coverage():
    """Indicador de P2: % de obras del repertorio con versión vigente asignada."""
    pieces = Piece.objects.filter(in_repertoire=True)
    total = pieces.count()
    without = pieces.exclude(versions__is_current=True)
    missing = list(without.values("id", "title", "composer"))
    covered = total - len(missing)
    return {
        "pieces_in_repertoire": total,
        "with_current_version": covered,
        "percentage": round(100 * covered / total, 1) if total else None,
        "missing": missing,
    }
