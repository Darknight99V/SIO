from django.db.models import F, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import services
from .models import InventoryItem, Loan
from .permissions import ItemPermission, LoanPermission
from .serializers import (
    InventoryItemSerializer,
    LoanCreateSerializer,
    LoanReturnSerializer,
    LoanSerializer,
)


class InventoryItemViewSet(viewsets.ModelViewSet):
    """
    GET   /items/?category=&condition=&available=true&search=
    POST  /items/            alta
    PATCH /items/{id}/       cambio de estado, ubicación, unidades... (baja: condition=retired)
    No existe borrado físico.
    """

    serializer_class = InventoryItemSerializer
    permission_classes = [ItemPermission]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = InventoryItem.objects.with_availability()
        params = self.request.query_params
        if params.get("category"):
            qs = qs.filter(category=params["category"])
        if params.get("condition"):
            qs = qs.filter(condition=params["condition"])
        if params.get("available") == "true":
            qs = qs.filter(quantity__gt=F("on_loan"), condition__in=["good", "fair"])
        if params.get("search"):
            s = params["search"]
            qs = qs.filter(
                Q(name__icontains=s)
                | Q(code__icontains=s)
                | Q(brand__icontains=s)
                | Q(location__icontains=s)
            )
        return qs

    def partial_update(self, request, *args, **kwargs):
        item = self.get_object()
        serializer = self.get_serializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = services.update_item(
            actor=request.user, item=item, data=serializer.validated_data
        )
        return Response(self.get_serializer(item).data)


class LoanViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET  /loans/?active=true&overdue=true&borrower=&item=
    POST /loans/                 nuevo préstamo
    POST /loans/{id}/return/     registrar devolución
    GET  /loans/mine/            mis préstamos
    """

    serializer_class = LoanSerializer
    permission_classes = [LoanPermission]

    def get_queryset(self):
        qs = Loan.objects.select_related("item", "borrower")
        params = self.request.query_params
        if params.get("active") == "true":
            qs = qs.active()
        if params.get("overdue") == "true":
            qs = qs.overdue()
        if params.get("borrower"):
            qs = qs.filter(borrower_id=params["borrower"])
        if params.get("item"):
            qs = qs.filter(item_id=params["item"])
        return qs

    def create(self, request):
        serializer = LoanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loan = services.create_loan(actor=request.user, **serializer.validated_data)
        return Response(LoanSerializer(loan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="return", url_name="return")
    def return_item(self, request, pk=None):
        serializer = LoanReturnSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loan = services.return_loan(
            actor=request.user, loan=self.get_object(), **serializer.validated_data
        )
        return Response(LoanSerializer(loan).data)

    @action(detail=False, methods=["get"], url_path="mine")
    def mine(self, request):
        loans = (
            Loan.objects.select_related("item", "borrower")
            .filter(borrower=request.user)
            .order_by(F("returned_at").asc(nulls_first=True), "due_date")
        )
        return Response(LoanSerializer(loans, many=True).data)
