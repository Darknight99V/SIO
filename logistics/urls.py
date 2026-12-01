from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("items", views.ChecklistItemViewSet, basename="checklistitem")

urlpatterns = [
    path("weekly/", views.WeeklyLogisticsView.as_view(), name="weekly"),
    path(
        "rehearsals/<int:rehearsal_id>/generate/",
        views.GenerateChecklistView.as_view(),
        name="generate-checklist",
    ),
] + router.urls
