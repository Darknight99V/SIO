# OCGC · SIO

Sistema de gestión de la Orquesta Comunitaria de Gran Canaria: API (Django REST) + PWA (Vue 3, TypeScript).

    accounts/ rehearsals/ inventory/ scores/ logistics/   API (Django)
    config/                                               ajustes, rutas, vista que sirve la PWA
    frontend/                                             PWA (Vue 3 + TS + Vite)
    docker/ docker-compose.yml Dockerfile                 base de datos, tareas programadas, copias

La PWA y la API comparten origen (la PWA llama a `/api`), así que **no hace falta CORS**.

## Desarrollo habitual (PyCharm + Vite)
    docker compose up -d                     # solo PostgreSQL
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py seed_organization       # departamentos, áreas y secciones
    python manage.py runserver               # API en :8000
    cd frontend && npm install && npm run dev   # PWA en :5173 (reenvía /api a :8000)

En este modo los enlaces de los correos apuntan a `http://localhost:5173` (valor por defecto de `FRONTEND_URL`).

## Todo en contenedores (PWA servida por Django)
    docker compose --profile app up -d --build        # PWA + API en http://localhost:8000
    docker compose --profile app --profile backup up -d --build   # y copias diarias

Compila la PWA (`frontend-build`), aplica migraciones y arranca Django y el planificador.
Para actualizar la PWA tras cambios: `docker compose --profile app run --rm frontend-build`.
Primera vez: `docker compose exec web python manage.py seed_organization` y `createsuperuser`.

## Sin Docker, PWA servida por Django
    cd frontend && npm install && npm run build && cd ..
    python manage.py runserver               # http://localhost:8000 sirve la PWA y la API
Con `FRONTEND_URL=http://localhost:8000` si quieres que los correos enlacen a esa dirección.

## Variables de entorno (opcionales; por defecto, el modo de desarrollo)
`DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT` · `MEDIA_ROOT` · `FRONTEND_URL` ·
`DJANGO_SECRET_KEY DJANGO_DEBUG DJANGO_ALLOWED_HOSTS` (**obligatorias de cambiar en producción**).

## Producción
`runserver` y `DEBUG=1` son solo para desarrollo. Para producción: `DJANGO_DEBUG=0`, clave secreta propia,
`DJANGO_ALLOWED_HOSTS`, gunicorn detrás de un proxy con HTTPS (la PWA exige HTTPS para instalarse) y
`python manage.py collectstatic` para el admin.
