from django.contrib import admin

from .models import Rehearsal, SectionAttendance, Venue


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "requires_material_transport", "is_active")


class SectionAttendanceInline(admin.TabularInline):
    model = SectionAttendance
    extra = 0


@admin.register(Rehearsal)
class RehearsalAdmin(admin.ModelAdmin):
    list_display = ("kind", "venue", "starts_at", "ends_at", "status")
    list_filter = ("kind", "status", "venue")
    date_hierarchy = "starts_at"
    inlines = [SectionAttendanceInline]
