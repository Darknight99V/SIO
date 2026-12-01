from datetime import datetime, time, timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from rehearsals.attendance import get_attendance_summary
from rehearsals.models import Rehearsal

from . import services
from .models import ChecklistItem
from .permissions import StaffOnly
from .serializers import (
    ChecklistItemCreateSerializer,
    ChecklistItemSerializer,
    ChecklistItemUpdateSerializer,
)


class ChecklistItemViewSet(viewsets.ModelViewSet):
    """
    GET    /items/?rehearsal=&status=&area=&mine=true     tareas de logística
    POST   /items/                 añadir una tarea propia ("otra tarea")
    PATCH  /items/{id}/            asignar, cambiar plazo/estado/cantidad/notas
    DELETE /items/{id}/            solo tareas propias; las estándar se marcan "no necesario"
    """

    serializer_class = ChecklistItemSerializer
    permission_classes = [StaffOnly]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = ChecklistItem.objects.select_related("area", "assignee", "rehearsal")
        params = self.request.query_params
        if params.get("rehearsal"):
            qs = qs.filter(rehearsal_id=params["rehearsal"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("area"):
            qs = qs.filter(area_id=params["area"])
        if params.get("mine") == "true":
            qs = qs.filter(assignee=self.request.user)
        return qs

    def create(self, request):
        serializer = ChecklistItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = services.create_custom_item(actor=request.user, **serializer.validated_data)
        return Response(ChecklistItemSerializer(item).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        item = self.get_object()
        serializer = ChecklistItemUpdateSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = services.update_item(
            actor=request.user, item=item, data=serializer.validated_data
        )
        return Response(ChecklistItemSerializer(item).data)

    def destroy(self, request, *args, **kwargs):
        services.delete_item(actor=request.user, item=self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)


class GenerateChecklistView(APIView):
    """POST /rehearsals/{id}/generate/ — crea los puntos que faltan y refresca cantidades."""

    permission_classes = [StaffOnly]

    def post(self, request, rehearsal_id):
        rehearsal = get_object_or_404(Rehearsal.objects.select_related("venue"), pk=rehearsal_id)
        created, updated = services.generate_checklist(actor=request.user, rehearsal=rehearsal)
        items = rehearsal.checklist_items.select_related("area", "assignee")
        return Response(
            {
                "created": len(created),
                "updated": len(updated),
                "items": ChecklistItemSerializer(items, many=True).data,
            }
        )


class WeeklyLogisticsView(APIView):
    """
    GET /weekly/?date=AAAA-MM-DD
    Semana (lunes a domingo) que contiene `date` (por defecto, la actual): por
    cada ensayo, su asistencia confirmada y su lista de logística con el
    avance, más el indicador de P2 «% de ensayos con la lista completa».
    """

    permission_classes = [StaffOnly]

    def get(self, request):
        raw = request.query_params.get("date")
        day = parse_date(raw) if raw else timezone.localdate()
        if day is None:
            raise ValidationError({"date": "Formato de fecha no válido (AAAA-MM-DD)."})
        monday = day - timedelta(days=day.weekday())
        start = timezone.make_aware(datetime.combine(monday, time.min))
        end = start + timedelta(days=7)

        rehearsals = (
            Rehearsal.objects.filter(starts_at__gte=start, starts_at__lt=end)
            .exclude(status=Rehearsal.Status.CANCELLED)
            .select_related("venue")
            .prefetch_related(
                "section_attendances", "checklist_items__area", "checklist_items__assignee"
            )
            .order_by("starts_at")
        )

        entries, complete = [], 0
        for rehearsal in rehearsals:
            items = list(rehearsal.checklist_items.all())
            resolved = sum(1 for i in items if i.is_resolved)
            is_complete = bool(items) and resolved == len(items)
            complete += is_complete
            entries.append(
                {
                    "rehearsal": {
                        "id": rehearsal.pk,
                        "kind": rehearsal.kind,
                        "kind_label": rehearsal.get_kind_display(),
                        "venue": rehearsal.venue.name,
                        "requires_material_transport": rehearsal.venue.requires_material_transport,
                        "starts_at": rehearsal.starts_at,
                        "ends_at": rehearsal.ends_at,
                    },
                    "attendance": get_attendance_summary(rehearsal).as_dict(),
                    "checklist": ChecklistItemSerializer(items, many=True).data,
                    "progress": {
                        "total": len(items),
                        "resolved": resolved,
                        "unassigned": sum(
                            1 for i in items if not i.is_resolved and i.assignee_id is None
                        ),
                        "overdue": sum(1 for i in items if i.is_overdue),
                        "has_checklist": bool(items),
                        "is_complete": is_complete,
                    },
                }
            )

        total = len(entries)
        return Response(
            {
                "week_start": monday,
                "week_end": monday + timedelta(days=6),
                "rehearsals": entries,
                "summary": {
                    "rehearsals": total,
                    "checklists_complete": complete,
                    "percentage_complete": round(100 * complete / total, 1) if total else None,
                },
            }
        )
