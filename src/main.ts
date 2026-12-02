import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { setSessionExpiredHandler } from './api/http'
import { useAuth } from './stores/auth'
import './style.css'

const app = createApp(App).use(createPinia()).use(router)
setSessionExpiredHandler(() => { useAuth().clear(); router.push({ name: 'login' }) })
app.mount('#app')
