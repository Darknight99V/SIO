from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("venues", views.VenueViewSet, basename="venue")
router.register("rehearsals", views.RehearsalViewSet, basename="rehearsal")

urlpatterns = router.urls
