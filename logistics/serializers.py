from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.models import Area
from rehearsals.models import Rehearsal

from .models import ChecklistItem

User = get_user_model()


class ChecklistItemSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    area_name = serializers.CharField(source="area.name", read_only=True)
    assignee_name = serializers.CharField(
        source="assignee.get_full_name", read_only=True, default=None
    )
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = ChecklistItem
        fields = [
            "id",
            "rehearsal",
            "kind",
            "kind_label",
            "title",
            "area",
            "area_name",
            "assignee",
            "assignee_name",
            "due_at",
            "status",
            "status_label",
            "quantity",
            "notes",
            "completed_at",
            "is_overdue",
        ]
        read_only_fields = fields


class ChecklistItemUpdateSerializer(serializers.ModelSerializer):
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = ChecklistItem
        fields = ["assignee", "due_at", "status", "quantity", "notes"]


class ChecklistItemCreateSerializer(serializers.Serializer):
    rehearsal = serializers.PrimaryKeyRelatedField(queryset=Rehearsal.objects.all())
    area = serializers.PrimaryKeyRelatedField(queryset=Area.objects.all())
    title = serializers.CharField(max_length=150)
    due_at = serializers.DateTimeField()
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True, default=None
    )
    quantity = serializers.IntegerField(min_value=0, required=False, allow_null=True, default=None)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
