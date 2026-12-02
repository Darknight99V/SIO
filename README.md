# OCGC · PWA (Vue 3 + TypeScript)

Parte del proyecto SIO (ver README.md de la raíz).

    npm install
    npm run dev        # http://localhost:5173, /api -> http://localhost:8000
    npm run build      # type-check + compilación a dist/ (Django la sirve desde ahí)
    npm run build:only # compilación sin type-check (lo usa Docker)

La PWA llama a `/api` en el mismo origen. Solo si la desplegaras en un dominio distinto al de la API
haría falta `django-cors-headers` y `VITE_API_URL` (ver `.env.example`).

## Estado
Hecho: fases 1, 2 y 3, gestión de ensayos y lugares, archivo de partituras.
Pendiente: pulido y pruebas con la API real.
