from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Condition, InventoryItem, Loan

User = get_user_model()


class InventoryItemSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    condition_label = serializers.CharField(source="get_condition_display", read_only=True)
    on_loan_quantity = serializers.IntegerField(read_only=True)
    available_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = InventoryItem
        fields = [
            "id",
            "name",
            "category",
            "category_label",
            "code",
            "brand",
            "serial_number",
            "quantity",
            "on_loan_quantity",
            "available_quantity",
            "condition",
            "condition_label",
            "location",
            "notes",
            "acquired_on",
        ]
        extra_kwargs = {"code": {"allow_blank": True}}

    def validate_code(self, value):
        # Varios '' chocarían con la restricción de unicidad: se guarda NULL.
        return (value or "").strip() or None


class LoanSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    borrower_name = serializers.CharField(source="borrower.get_full_name", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Loan
        fields = [
            "id",
            "item",
            "item_name",
            "borrower",
            "borrower_name",
            "quantity",
            "loaned_at",
            "due_date",
            "returned_at",
            "condition_on_return",
            "is_overdue",
            "notes",
        ]
        read_only_fields = fields


class LoanCreateSerializer(serializers.Serializer):
    item = serializers.PrimaryKeyRelatedField(queryset=InventoryItem.objects.all())
    borrower = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    quantity = serializers.IntegerField(min_value=1, default=1)
    due_date = serializers.DateField()
    loaned_at = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class LoanReturnSerializer(serializers.Serializer):
    returned_at = serializers.DateField(required=False)
    condition_on_return = serializers.ChoiceField(
        choices=Condition.choices, required=False, allow_blank=True, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
