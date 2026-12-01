from rest_framework import serializers

from accounts.permissions import is_operational_staff

from .attendance import get_attendance_summary
from .models import Rehearsal, Venue


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = [
            "id",
            "name",
            "address",
            "requires_material_transport",
            "notes",
            "is_active",
        ]


class RehearsalSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    venue_name = serializers.CharField(source="venue.name", read_only=True)
    attendance = serializers.SerializerMethodField()

    class Meta:
        model = Rehearsal
        fields = [
            "id",
            "kind",
            "kind_label",
            "venue",
            "venue_name",
            "starts_at",
            "ends_at",
            "status",
            "status_label",
            "notes",
            "attendance",
        ]
        read_only_fields = ["status"]

    def get_attendance(self, obj):
        # Resumen agregado solo para personal con responsabilidades.
        ctx = self.context
        if "_is_staff" not in ctx:
            ctx["_is_staff"] = is_operational_staff(ctx["request"].user)
        if not ctx["_is_staff"]:
            return None
        return get_attendance_summary(obj).as_dict()

    def validate_venue(self, venue):
        if not venue.is_active:
            raise serializers.ValidationError("Ese lugar está desactivado.")
        return venue

    def validate(self, attrs):
        starts = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts and ends and ends <= starts:
            raise serializers.ValidationError(
                {"ends_at": "El ensayo debe terminar después de empezar."}
            )
        return attrs


class AttendanceInputSerializer(serializers.Serializer):
    expected_count = serializers.IntegerField(min_value=0, max_value=500)
    from_tenerife = serializers.IntegerField(min_value=0, default=0)
    from_la_palma = serializers.IntegerField(min_value=0, default=0)

    def validate(self, attrs):
        if attrs["from_tenerife"] + attrs["from_la_palma"] > attrs["expected_count"]:
            raise serializers.ValidationError(
                "Los músicos de otras islas no pueden ser más que los asistentes."
            )
        return attrs
