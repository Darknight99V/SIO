from django.contrib import admin

from .models import InventoryItem, Loan


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "code", "quantity", "condition", "location")
    list_filter = ("category", "condition")
    search_fields = ("name", "code", "brand", "serial_number", "location")


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("item", "borrower", "quantity", "loaned_at", "due_date", "returned_at")
    list_filter = ("returned_at",)
    search_fields = ("item__name", "borrower__email", "borrower__last_name")
