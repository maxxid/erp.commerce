<script setup>
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toasts'
import { useCajaStore } from '@/stores/caja'
import { useNotificacionesStore } from '@/stores/notificaciones'
import { pageLoading } from '@/router'
import router from '@/router'
import api from '@/services/api'
import TheSidebar from '@/components/layout/TheSidebar.vue'
import TheHeader from '@/components/layout/TheHeader.vue'
import TheFooter from '@/components/layout/TheFooter.vue'
import TheBottomNav from '@/components/layout/TheBottomNav.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import ToastContainer from '@/components/layout/ToastContainer.vue'
import CommandPalette from '@/components/layout/CommandPalette.vue'
import OfflineIndicator from '@/components/layout/OfflineIndicator.vue'
import KeyboardShortcutsModal from '@/components/layout/KeyboardShortcutsModal.vue'
import BrandIcon from '@/components/ui/BrandIcon.vue'

const auth = useAuthStore()
const toast = useToastStore()
const cajaStore = useCajaStore()
const notificacionesStore = useNotificacionesStore()

const apiBaseUrl = ref('')
const apiLogs = ref([])
const currentTime = ref('')
const commandPaletteOpen = ref(false)
const networkActive = ref(false)
const shortcutsModalOpen = ref(false)
const menuAbierto = ref(false)
const transicionPagina = ref({})
const consultaAngosta = window.matchMedia('(max-width: 1023px)')
const esAngosto = ref(consultaAngosta.matches)
const actualizarAngosto = e => { esAngosto.value = e.matches }
const caparazonInerte = computed(() => Boolean(router.currentRoute.value.meta.pantallaCompleta) && esAngosto.value)
const rutasListas = ref(false)
let clockInterval = null
let networkTimeout = null
let lastTokenCheck = 0
let swRegistro = null
let swUpdateToastId = null
let swChequeoInterval = null
let swActualizando = false

const TOKEN_RECHECK_MS = 5 * 60 * 1000

const globalShortcuts = [
  { key: 'Ctrl+K', description: 'Abrir búsqueda global' },
  { key: 'F2', description: 'Ir al POS de Ventas' },
  { key: '?', description: 'Ver atajos de teclado' },
  { key: 'Esc', description: 'Cerrar modales / búsqueda' }
]

const TRANSICION_COMPLETA = {
  enterFromClass: 'opacity-0 translate-y-3 scale-[0.995]',
  enterToClass: 'opacity-100 translate-y-0 scale-100',
  leaveFromClass: 'opacity-100 translate-y-0 scale-100',
  leaveToClass: 'opacity-0 -translate-y-2 scale-[0.995]',
}
// Un transform en el contenedor desacomoda las vistas a pantalla completa (fixed).
const TRANSICION_OPACIDAD = {
  enterFromClass: 'opacity-0',
  enterToClass: 'opacity-100',
  leaveFromClass: 'opacity-100',
  leaveToClass: 'opacity-0',
}
watch(router.currentRoute, (actual, anterior) => {
  transicionPagina.value = actual.meta.pantallaCompleta || anterior?.meta.pantallaCompleta
    ? TRANSICION_OPACIDAD
    : TRANSICION_COMPLETA
}, { immediate: true, flush: 'sync' })

function handleNavigate() {}

function openCommandPalette() {
  commandPaletteOpen.value = true
}

function onKeydown(e) {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    commandPaletteOpen.value = true
  }
  if (e.key === 'F2' && auth.authenticated) {
    e.preventDefault()
    router.push('/pos')
  }
  if (e.key === '?' && auth.authenticated) {
    e.preventDefault()
    shortcutsModalOpen.value = true
  }
}

function bumpNetwork() {
  networkActive.value = true
  clearTimeout(networkTimeout)
  networkTimeout = setTimeout(() => { networkActive.value = false }, 400)
}

function syncCatalogoSilently() {
  const lastSync = localStorage.getItem('catalogo_last_sync')
  const hour = 60 * 60 * 1000
  if (lastSync && Date.now() - Number(lastSync) < hour) return
  api.post('/api/catalogo/descargar').then(() => {
    localStorage.setItem('catalogo_last_sync', String(Date.now()))
  }).catch(() => {})
}

// El token vence a las 20 h; sin esto la app seguía "logueada" en memoria
// y todas las llamadas fallaban 401 en silencio hasta un hard refresh.
function onSessionExpired() {
  if (!auth.authenticated) return
  auth.logout()
  toast.warning('Sesión expirada, volvé a iniciar sesión')
  const redirect = router.currentRoute.value.fullPath
  router.push({ path: '/login', query: redirect === '/login' ? {} : { redirect } })
}

// Al volver a la pestaña (p. ej. después de un rato en otra), revalidamos
// el token contra el backend. Throttle de 5 min para no llamar en cada
// ida y vuelta chica.
async function revalidarTokenSilencioso() {
  if (!auth.authenticated) return
  const ahora = Date.now()
  if (ahora - lastTokenCheck < TOKEN_RECHECK_MS) return
  lastTokenCheck = ahora
  try {
    await api.get('/api/auth/me')
  } catch { /* el 401 ya dispara onSessionExpired vía api.js */ }
}

// Volvió la internet: se vuelve a preguntar licencia y token al servidor, así
// sale el modo offline y se ve si algo cambió mientras estuvimos caídos.
function onOnline() {
  auth.revalidar()
}

function onVisibilityChange() {
  if (document.visibilityState === 'visible') revalidarTokenSilencioso()
}

// Service worker actualizado: no recargamos solos. Mostramos un aviso
// persistente con "Actualizar" para no interrumpir una venta o un arqueo.
function avisoNuevaVersion() {
  if (swUpdateToastId !== null && toast.toasts.some(t => t.id === swUpdateToastId)) return
  swUpdateToastId = toast.info('Nueva versión disponible', {
    persistent: true,
    action: {
      label: 'Actualizar',
      icon: 'fa-solid fa-arrows-rotate',
      onClick: aplicarActualizacion
    }
  })
}

function aplicarActualizacion() {
  if (swActualizando) return
  swActualizando = true
  const esperando = swRegistro?.waiting
  if (!esperando) {
    window.location.reload()
    return
  }
  esperando.postMessage('SKIP_WAITING')
  setTimeout(() => { window.location.reload() }, 1500)
}

function onControllerChange() {
  if (swActualizando) {
    window.location.reload()
    return
  }
  avisoNuevaVersion()
}

function vigilarServiceWorker(reg) {
  if (!reg) return
  if (swRegistro !== reg) {
    swRegistro = reg
    const seguir = worker => {
      if (!worker) return
      if (worker.state === 'installed' && navigator.serviceWorker.controller) avisoNuevaVersion()
      worker.addEventListener('statechange', () => {
        if (worker.state === 'installed' && navigator.serviceWorker.controller) avisoNuevaVersion()
      })
    }
    if (reg.installing) seguir(reg.installing)
    reg.addEventListener('updatefound', () => seguir(reg.installing))
  }
  if (reg.waiting) avisoNuevaVersion()
}

watch(() => router.currentRoute.value.fullPath, () => { menuAbierto.value = false })

watch(() => auth.authenticated, (val) => {
  if (val) {
    cajaStore.fetchEstado()
    notificacionesStore.fetch()
    syncCatalogoSilently()
  }
})

onMounted(async () => {
  clockInterval = setInterval(() => {
    currentTime.value = new Date().toLocaleTimeString()
  }, 1000)
  window.addEventListener('keydown', onKeydown)
  consultaAngosta.addEventListener('change', actualizarAngosto)
  // Hook global de red
  const origFetch = window.fetch
  window.fetch = async function (...args) {
    bumpNetwork()
    return origFetch.apply(this, args)
  }
  window.addEventListener('apex:session-expired', onSessionExpired)
  window.addEventListener('online', onOnline)
  document.addEventListener('visibilitychange', onVisibilityChange)
  // Un SW nuevo queda en espera hasta que el usuario toque "Actualizar".
  // En la primera instalación (sin controller previo) no se avisa.
  if ('serviceWorker' in navigator) {
    const yaHabiaController = !!navigator.serviceWorker.controller
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (yaHabiaController || swActualizando) onControllerChange()
    })
    navigator.serviceWorker.ready
      .then(reg => {
        vigilarServiceWorker(reg)
        swChequeoInterval = setInterval(() => { reg.update().catch(() => {}) }, 15 * 60 * 1000)
      })
      .catch(() => {})
  }
  await auth.ensureInitialized()
  await router.isReady()
  rutasListas.value = true
  if (auth.authenticated) {
    cajaStore.fetchEstado()
    notificacionesStore.fetch()
    syncCatalogoSilently()
  }
})

onUnmounted(() => {
  if (clockInterval) clearInterval(clockInterval)
  if (swChequeoInterval) clearInterval(swChequeoInterval)
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('apex:session-expired', onSessionExpired)
  window.removeEventListener('online', onOnline)
  document.removeEventListener('visibilitychange', onVisibilityChange)
  consultaAngosta.removeEventListener('change', actualizarAngosto)
  clearTimeout(networkTimeout)
})
</script>

<template>
  <div class="min-h-screen flex flex-col bg-slate-50 dark:bg-slate-950 transition-colors duration-300">
    <ToastContainer />
    <OfflineIndicator />
    <ConfirmDialog />
    <CommandPalette v-model="commandPaletteOpen" @help="shortcutsModalOpen = true" />
    <KeyboardShortcutsModal v-model="shortcutsModalOpen" :global-shortcuts="globalShortcuts" />

    <Transition
      enter-active-class="transition duration-300 ease-out-expo"
      enter-from-class="opacity-0 -translate-y-1"
      enter-to-class="opacity-100 translate-y-0"
      leave-active-class="transition duration-200 ease-in"
      leave-from-class="opacity-100 translate-y-0"
      leave-to-class="opacity-0 -translate-y-1"
    >
      <div v-if="pageLoading" class="fixed top-0 left-0 right-0 z-[100] h-0.5 bg-brand-100 dark:bg-brand-900/30 overflow-hidden">
        <div class="h-full bg-brand-600 animate-loading-bar rounded-full"></div>
      </div>
    </Transition>

    <Transition
      enter-active-class="transition duration-300 ease-out-expo"
      enter-from-class="opacity-0 scale-[0.98]"
      enter-to-class="opacity-100 scale-100"
      leave-active-class="transition duration-200 ease-in"
      leave-from-class="opacity-100 scale-100"
      leave-to-class="opacity-0 scale-[0.98]"
      mode="out-in"
    >
      <!-- Loading inicial mientras verifica licencia -->
      <div v-if="auth.initializing || !rutasListas" key="loading" class="fixed inset-0 bg-slate-950 z-50 flex items-center justify-center">
        <div class="flex flex-col items-center gap-4">
          <BrandIcon class="h-14 w-14 rounded-2xl animate-pulse" />
          <span class="text-slate-400 text-sm">Verificando...</span>
        </div>
      </div>

      <div v-else-if="!auth.authenticated" key="login" class="fixed inset-0 bg-slate-950 z-50 overflow-y-auto">
        <div class="min-h-full flex items-center justify-center p-4 py-8">
          <router-view v-slot="{ Component }">
            <component :is="Component" />
          </router-view>
        </div>
      </div>

      <!-- <Transition> admite un solo hijo. Con `contents` el div no genera caja: no
           altera el layout ni pasa a ser el contenedor de lo que es `fixed`. -->
      <div v-else key="app" class="contents">
        <router-view v-if="$route.meta.bare" />
        <div v-else class="flex-1 flex w-full min-h-screen">
          <div class="contents" :inert="caparazonInerte">
            <TheSidebar
              :mobile-open="menuAbierto"
              @navigate="handleNavigate"
              @close-mobile="menuAbierto = false"
            />
          </div>
          <!-- `barraFija`: estos contenedores no scrollean (scrollea la página) pero igual
               anulan `sticky` adentro. Con clip/visible la barra de guardar queda a la vista. -->
          <main class="flex-1 flex flex-col min-w-0" :class="$route.meta.barraFija ? 'overflow-clip' : 'overflow-hidden'">
            <TheHeader
              :inert="caparazonInerte"
              :time="currentTime"
              :network-active="networkActive"
              @open-command-palette="openCommandPalette"
              @toggle-menu="menuAbierto = !menuAbierto"
            />
            <div class="flex-1 relative scroll-smooth scroll-pb-24 md:scroll-pb-0" :class="{ 'overflow-y-auto': !$route.meta.barraFija }">
              <div class="p-4 md:p-6 lg:p-8 pt-2 pb-24 md:pb-8">
              <router-view v-slot="{ Component, route }">
                <Transition
                  name="page"
                  mode="out-in"
                  v-bind="transicionPagina"
                  enter-active-class="transition duration-250 ease-out-expo"
                  leave-active-class="transition duration-150 ease-in"
                >
                  <div :key="route.meta.conservarVista ? route.path : route.fullPath">
                    <component :is="Component" />
                  </div>
                </Transition>
              </router-view>
              </div>
            </div>
            <div class="hidden md:block" :inert="caparazonInerte">
              <TheFooter api-mode="real" :api-base-url="apiBaseUrl" :logs="apiLogs" />
            </div>
          </main>
        </div>

        <!-- `barraPropia`: la pantalla pone abajo la suya (los POS, con el total y Cobrar). -->
        <TheBottomNav v-if="!$route.meta.bare && !$route.meta.barraPropia" :inert="caparazonInerte" />
      </div>
    </Transition>
  </div>
</template>
