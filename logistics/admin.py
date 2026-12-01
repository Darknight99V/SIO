from django.contrib import admin

from .models import ChecklistItem


@admin.register(ChecklistItem)
class ChecklistItemAdmin(admin.ModelAdmin):
    list_display = ("title", "rehearsal", "area", "assignee", "due_at", "status")
    list_filter = ("status", "kind", "area")
    search_fields = ("title",)
