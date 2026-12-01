from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import Section
from accounts.permissions import is_operational_staff

from . import services
from .attendance import get_attendance_summary
from .models import Rehearsal, Venue
from .permissions import can_manage_rehearsal, can_manage_venues
from .serializers import AttendanceInputSerializer, RehearsalSerializer, VenueSerializer


class VenueViewSet(viewsets.ModelViewSet):
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]  # sin borrado físico

    def _require_manage(self):
        if not can_manage_venues(self.request.user):
            raise PermissionDenied("No puedes gestionar los lugares de ensayo.")

    def perform_create(self, serializer):
        self._require_manage()
        serializer.save()

    def perform_update(self, serializer):
        self._require_manage()
        serializer.save()


def _date_param(request, name):
    raw = request.query_params.get(name)
    if not raw:
        return None
    value = parse_date(raw)
    if value is None:
        raise ValidationError({name: "Formato de fecha no válido (AAAA-MM-DD)."})
    return value


class RehearsalViewSet(viewsets.ModelViewSet):
    """
    GET   /rehearsals/?from=&to=&kind=&status=&upcoming=true
    POST  /rehearsals/                      crear (gestión de ensayos)
    PATCH /rehearsals/{id}/                 cambiar
    POST  /rehearsals/{id}/cancel/          cancelar
    GET   /rehearsals/{id}/attendance/      resumen de asistencia (personal)
    PUT   /rehearsals/{id}/attendance/{section_id}/   confirmar asistencia de una sección
    """

    serializer_class = RehearsalSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "put", "head", "options"]

    def get_queryset(self):
        qs = Rehearsal.objects.select_related("venue").prefetch_related(
            "section_attendances"
        )
        params = self.request.query_params
        date_from = _date_param(self.request, "from")
        date_to = _date_param(self.request, "to")
        if date_from:
            qs = qs.filter(starts_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(starts_at__date__lte=date_to)
        if params.get("kind"):
            qs = qs.filter(kind=params["kind"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("upcoming") == "true":
            qs = qs.filter(starts_at__gte=timezone.now())
        return qs

    def _require_manage(self, kind):
        if not can_manage_rehearsal(self.request.user, kind):
            raise PermissionDenied("No puedes gestionar este tipo de ensayo.")

    def perform_create(self, serializer):
        self._require_manage(serializer.validated_data["kind"])
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        self._require_manage(serializer.instance.kind)
        if "kind" in serializer.validated_data:
            self._require_manage(serializer.validated_data["kind"])
        serializer.save()

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        rehearsal = services.cancel_rehearsal(actor=request.user, rehearsal=self.get_object())
        return Response(self.get_serializer(rehearsal).data)

    @action(detail=True, methods=["get"], url_path="attendance")
    def attendance(self, request, pk=None):
        if not is_operational_staff(request.user):
            raise PermissionDenied("No tienes acceso a la asistencia agregada.")
        return Response(get_attendance_summary(self.get_object()).as_dict())

    @action(
        detail=True,
        methods=["put"],
        url_path=r"attendance/(?P<section_id>[0-9]+)",
        url_name="confirm-attendance",
    )
    def confirm_attendance(self, request, pk=None, section_id=None):
        rehearsal = self.get_object()
        section = get_object_or_404(Section, pk=section_id)
        serializer = AttendanceInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.confirm_section_attendance(
            actor=request.user,
            rehearsal=rehearsal,
            section=section,
            **serializer.validated_data,
        )
        # Se vuelve a leer para devolver el resumen actualizado.
        rehearsal = self.get_queryset().get(pk=rehearsal.pk)
        return Response(get_attendance_summary(rehearsal).as_dict())
