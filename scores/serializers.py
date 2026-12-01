from rest_framework import serializers

from accounts.models import Section
from accounts.permissions import section_ids_of

from .models import Piece, ScoreVersion
from .permissions import can_view_all_scores


class ScoreVersionSerializer(serializers.ModelSerializer):
    piece_title = serializers.CharField(source="piece.title", read_only=True)
    section_name = serializers.CharField(source="section.name", read_only=True, default=None)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    uploaded_by_name = serializers.CharField(
        source="uploaded_by.get_full_name", read_only=True, default=None
    )

    class Meta:
        model = ScoreVersion
        fields = [
            "id",
            "piece",
            "piece_title",
            "section",
            "section_name",
            "version_number",
            "kind",
            "kind_label",
            "arranger",
            "notes",
            "original_filename",
            "size_bytes",
            "sha256",
            "is_current",
            "uploaded_by_name",
            "uploaded_at",
        ]
        read_only_fields = fields


class ScoreVersionUploadSerializer(serializers.Serializer):
    piece = serializers.PrimaryKeyRelatedField(queryset=Piece.objects.all())
    section = serializers.PrimaryKeyRelatedField(
        queryset=Section.objects.all(), required=False, allow_null=True, default=None
    )
    file = serializers.FileField()
    kind = serializers.ChoiceField(choices=ScoreVersion.Kind.choices, default="original")
    arranger = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    make_current = serializers.BooleanField(default=True)


class PieceSerializer(serializers.ModelSerializer):
    ensemble_label = serializers.CharField(source="get_ensemble_display", read_only=True)
    current_versions = serializers.SerializerMethodField()

    class Meta:
        model = Piece
        fields = [
            "id",
            "title",
            "composer",
            "ensemble",
            "ensemble_label",
            "in_repertoire",
            "is_public_domain",
            "rights_notes",
            "notes",
            "current_versions",
        ]

    def get_current_versions(self, obj):
        """Versiones vigentes que este usuario puede descargar."""
        ctx = self.context
        if "_scope" not in ctx:
            user = ctx["request"].user
            ctx["_scope"] = (can_view_all_scores(user), section_ids_of(user))
        view_all, sections = ctx["_scope"]
        versions = [
            v
            for v in obj.versions.all()  # prefetched en la vista
            if v.is_current and (view_all or v.section_id is None or v.section_id in sections)
        ]
        if not view_all and not sections:
            versions = []
        return ScoreVersionSerializer(versions, many=True).data
