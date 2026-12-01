from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("pieces", views.PieceViewSet, basename="piece")
router.register("versions", views.ScoreVersionViewSet, basename="scoreversion")

urlpatterns = router.urls
