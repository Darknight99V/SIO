from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("items", views.InventoryItemViewSet, basename="item")
router.register("loans", views.LoanViewSet, basename="loan")

urlpatterns = router.urls
