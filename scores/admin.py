from django.contrib import admin

from .models import Piece, ScoreDownload, ScoreVersion


@admin.register(Piece)
class PieceAdmin(admin.ModelAdmin):
    list_display = ("title", "composer", "ensemble", "in_repertoire", "is_public_domain")
    list_filter = ("ensemble", "in_repertoire", "is_public_domain")
    search_fields = ("title", "composer")


@admin.register(ScoreVersion)
class ScoreVersionAdmin(admin.ModelAdmin):
    list_display = ("piece", "section", "version_number", "kind", "is_current", "uploaded_at")
    list_filter = ("kind", "is_current")
    readonly_fields = ("sha256", "size_bytes", "original_filename", "uploaded_by", "uploaded_at")


@admin.register(ScoreDownload)
class ScoreDownloadAdmin(admin.ModelAdmin):
    list_display = ("version", "user", "downloaded_at")
    # El registro es de solo lectura: es una traza.

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
