"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, re_path, include

from .spa import spa

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/", include("accounts.urls")),
    path("api/rehearsals/", include("rehearsals.urls")),
    path("api/inventory/", include("inventory.urls")),
    path("api/scores/", include("scores.urls")),
    path("api/logistics/", include("logistics.urls")),
    # Rutas de la PWA (/calendario, /restablecer-contrasena...). Se excluyen /api, /admin, /static
    # y cualquier ruta con extensión (un .js o .png que no existe debe dar 404, no index.html).
    re_path(
        r"^(?!api/|admin/|static/)(?!.*\.[A-Za-z0-9]+$).*$",
        spa
    ),
]


