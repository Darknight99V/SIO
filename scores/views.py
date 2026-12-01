import mimetypes

from django.db.models import Prefetch, Q
from django.http import FileResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import services
from .models import Piece, ScoreVersion
from .permissions import (
    PiecePermission,
    can_manage_scores,
    can_view_all_scores,
    visible_versions,
)
from .serializers import (
    PieceSerializer,
    ScoreVersionSerializer,
    ScoreVersionUploadSerializer,
)


class PieceViewSet(viewsets.ModelViewSet):
    """
    GET   /pieces/?in_repertoire=true&ensemble=&search=
    POST  /pieces/            alta de obra (Archivo)
    PATCH /pieces/{id}/
    GET   /pieces/stats/      % de obras del repertorio con versión vigente
    """

    serializer_class = PieceSerializer
    permission_classes = [PiecePermission]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = Piece.objects.prefetch_related(
            Prefetch(
                "versions",
                queryset=ScoreVersion.objects.select_related("section", "piece", "uploaded_by"),
            )
        )
        params = self.request.query_params
        if params.get("in_repertoire") in ("true", "false"):
            qs = qs.filter(in_repertoire=params["in_repertoire"] == "true")
        if params.get("ensemble"):
            qs = qs.filter(ensemble=params["ensemble"])
        if params.get("search"):
            s = params["search"]
            qs = qs.filter(Q(title__icontains=s) | Q(composer__icontains=s))
        return qs

    @action(detail=False, methods=["get"], url_path="stats")
    def stats(self, request):
        if not can_view_all_scores(request.user):
            raise PermissionDenied("No tienes acceso a las estadísticas del archivo.")
        return Response(services.repertoire_coverage())


class ScoreVersionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    GET  /versions/?piece=&section=&current=true
    POST /versions/                      subir versión (multipart; Archivo)
    GET  /versions/{id}/download/        descargar (según rol; queda registrado)
    POST /versions/{id}/make-current/    marcar como vigente
    """

    serializer_class = ScoreVersionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = ScoreVersion.objects.select_related("piece", "section", "uploaded_by")
        qs = visible_versions(self.request.user, qs)
        params = self.request.query_params
        if params.get("piece"):
            qs = qs.filter(piece_id=params["piece"])
        if params.get("section"):
            qs = qs.filter(section_id=params["section"])
        if params.get("current") == "true":
            qs = qs.filter(is_current=True)
        return qs

    def create(self, request):
        if not can_manage_scores(request.user):
            raise PermissionDenied("No puedes subir partituras.")
        serializer = ScoreVersionUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        version = services.upload_version(actor=request.user, **serializer.validated_data)
        return Response(ScoreVersionSerializer(version).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="make-current")
    def make_current(self, request, pk=None):
        version = services.make_current(actor=request.user, version=self.get_object())
        return Response(ScoreVersionSerializer(version).data)

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        version = self.get_object()  # el queryset ya filtra por rol: 404 si no puede verla
        services.record_download(user=request.user, version=version)
        content_type = (
            mimetypes.guess_type(version.original_filename)[0] or "application/octet-stream"
        )
        response = FileResponse(
            version.file.open("rb"),
            as_attachment=True,
            filename=version.original_filename,
            content_type=content_type,
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
