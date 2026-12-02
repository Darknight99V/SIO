from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.views.decorators.http import require_safe


@require_safe
def spa(request):
    """Devuelve index.html de la PWA para cualquier ruta de la app (Vue Router resuelve el resto)."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        return HttpResponse(
            "La PWA no está compilada. Ejecuta `npm install && npm run build` en frontend/ "
            "(o `docker compose --profile app up --build`).",
            status=404, content_type="text/plain; charset=utf-8",
        )
    response = FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"  # que cada despliegue se vea al recargar
    return response
