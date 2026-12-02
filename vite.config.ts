import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  // En desarrollo, /api se reenvía a Django (evita CORS mientras se prueba).
  server: { port: 5173, proxy: { '/api': 'http://localhost:8000' } },
  plugins: [
    vue(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'Orquesta Comunitaria de Gran Canaria',
        short_name: 'OCGC',
        lang: 'es',
        theme_color: '#6f809e',
        background_color: '#f4f6fa',
        display: 'standalone',
        icons: [
          { src: 'pwa-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'pwa-512.png', sizes: '512x512', type: 'image/png', purpose: 'any maskable' },
        ],
      },
      workbox: {
        navigateFallbackDenylist: [/^\/api\//, /^\/admin\//, /^\/static\//],
        runtimeCaching: [
          // Calendario y préstamos propios: datos frescos, con copia offline.
          {
            urlPattern: ({ url }) => /\/api\/(rehearsals\/rehearsals|inventory\/loans\/mine)/.test(url.pathname),
            handler: 'NetworkFirst',
            options: { cacheName: 'ocgc-datos', networkTimeoutSeconds: 4 },
          },
          // Partituras: el backend las marca no-store (derechos de autor); nunca se cachean.
        ],
      },
    }),
  ],
})
