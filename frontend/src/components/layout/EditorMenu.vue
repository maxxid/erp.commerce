<script setup>
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { useToastStore } from '@/stores/toasts'
import api from '@/services/api'
import { LINK_META, DEFAULT_BLOCKS } from '@/services/menuLateral'

const props = defineProps({ blocks: { type: Array, required: true } })
const emit = defineEmits(['guardado', 'cancelar'])

const toast = useToastStore()
const guardando = ref(false)
const lista = ref(null)
const arrastrando = ref(null)
let proximoId = 0
let punteroY = 0
let cuadro = 0

const conId = b => ({ ...b, id: ++proximoId })
const conocido = b => b.type !== 'link' || LINK_META[b.to]
const filas = ref(props.blocks.filter(conocido).map(conId))

const ocultos = computed(() =>
  Object.keys(LINK_META).filter(to => !filas.value.some(f => f.to === to))
)

function mover(desde, hasta) {
  if (hasta < 0 || hasta >= filas.value.length || desde === hasta) return
  filas.value.splice(hasta, 0, filas.value.splice(desde, 1)[0])
}

async function moverConTeclado(e, i) {
  mover(i, i + (e.key === 'ArrowUp' ? -1 : 1))
  const boton = e.currentTarget
  await nextTick()
  boton.focus()
  boton.scrollIntoView({ block: 'nearest' })
}

// Se escucha en window: al reordenar, Vue mueve el nodo y perdería la captura del puntero.
function empezar(e, id) {
  if (e.button) return
  arrastrando.value = id
  punteroY = e.clientY
  window.addEventListener('pointermove', seguir)
  window.addEventListener('pointerup', soltar)
  window.addEventListener('pointercancel', soltar)
  cuadro = requestAnimationFrame(reubicar)
}

function seguir(e) {
  punteroY = e.clientY
}

function reubicar() {
  ubicar()
  cuadro = requestAnimationFrame(reubicar)
}

function ubicar() {
  const caja = lista.value.getBoundingClientRect()
  if (punteroY < caja.top + 40) lista.value.scrollTop -= 6
  else if (punteroY > caja.bottom - 40) lista.value.scrollTop += 6
  const y = Math.min(Math.max(punteroY, caja.top + 1), caja.bottom - 1)
  const fila = document.elementFromPoint(caja.left + caja.width / 2, y)?.closest('[data-fila]')
  if (fila) {
    const indice = id => filas.value.findIndex(f => f.id === id)
    mover(indice(arrastrando.value), indice(Number(fila.dataset.fila)))
  }
}

function soltar(e) {
  if (e?.type === 'pointerup') {
    seguir(e)
    ubicar()
  }
  cancelAnimationFrame(cuadro)
  arrastrando.value = null
  window.removeEventListener('pointermove', seguir)
  window.removeEventListener('pointerup', soltar)
  window.removeEventListener('pointercancel', soltar)
}

async function agregar(bloque) {
  filas.value.push(conId(bloque))
  await nextTick()
  lista.value.querySelector(`[data-fila="${proximoId}"]`)?.scrollIntoView({ block: 'nearest' })
}

async function guardar() {
  guardando.value = true
  try {
    const blocks = filas.value.map(({ id, ...b }) => b)
    const res = await api.put('/api/config/sidebar', { blocks, conocidos: Object.keys(LINK_META) })
    toast.success('Menú guardado')
    emit('guardado', res?.blocks || blocks)
  } catch (e) {
    toast.error(e.message || 'No se pudo guardar el menú')
  } finally {
    guardando.value = false
  }
}

function onTecla(e) {
  if (e.key === 'Escape') emit('cancelar')
}

onMounted(() => window.addEventListener('keydown', onTecla))
onUnmounted(() => {
  soltar()
  window.removeEventListener('keydown', onTecla)
})
</script>

<template>
  <div class="flex-1 flex flex-col min-h-0">
    <div class="p-4 border-b border-slate-800">
      <h2 class="text-white font-bold text-base leading-tight">Ordenar menú</h2>
      <p class="text-xs text-slate-400 mt-1">Arrastrá desde <i class="fa-solid fa-grip-vertical"></i>. Cambia para todos los usuarios.</p>
    </div>

    <div ref="lista" class="flex-1 min-h-0 overflow-y-auto p-2">
      <div
        v-for="(f, i) in filas"
        :key="f.id"
        :data-fila="f.id"
        class="h-11 flex items-center rounded-lg text-sm text-slate-300"
        :class="arrastrando === f.id ? 'bg-brand-600 text-white' : ''"
      >
        <button
          type="button"
          class="w-9 h-11 shrink-0 touch-none cursor-grab active:cursor-grabbing text-slate-500 hover:text-white rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
          :aria-label="`Mover ${LINK_META[f.to]?.label || f.text || 'separador'}. Usá las flechas arriba y abajo`"
          @pointerdown.prevent="empezar($event, f.id)"
          @keydown.up.prevent="moverConTeclado($event, i)"
          @keydown.down.prevent="moverConTeclado($event, i)"
        >
          <i class="fa-solid fa-grip-vertical"></i>
        </button>

        <template v-if="f.type === 'link'">
          <i :class="['fa-solid w-5 text-center mr-2', LINK_META[f.to].icon]"></i>
          <span class="flex-1 min-w-0 truncate">{{ LINK_META[f.to].label }}</span>
        </template>
        <input
          v-else-if="f.type === 'subtitle'"
          v-model="f.text"
          type="text"
          maxlength="60"
          aria-label="Título de la sección"
          placeholder="Título"
          class="flex-1 min-w-0 px-2 py-1 rounded bg-slate-800 border border-slate-700 text-[16px] md:text-xs text-slate-200 outline-none focus:border-brand-500"
        />
        <hr v-else class="flex-1 border-slate-600" />

        <button
          type="button"
          class="w-9 h-11 shrink-0 text-slate-500 hover:text-rose-400 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
          :aria-label="`Quitar ${LINK_META[f.to]?.label || f.text || 'separador'}`"
          @click="filas.splice(i, 1)"
        >
          <i class="fa-solid fa-xmark"></i>
        </button>
      </div>

      <div class="grid grid-cols-2 gap-2 mt-2">
        <button type="button" class="h-10 rounded-lg border border-slate-700 text-xs text-slate-300 hover:bg-slate-800" @click="agregar({ type: 'subtitle', text: 'Sección' })">
          <i class="fa-solid fa-plus mr-1"></i>Título
        </button>
        <button type="button" class="h-10 rounded-lg border border-slate-700 text-xs text-slate-300 hover:bg-slate-800" @click="agregar({ type: 'separator' })">
          <i class="fa-solid fa-plus mr-1"></i>Línea
        </button>
      </div>

      <div v-if="ocultos.length" class="mt-4">
        <p class="px-2 text-xs text-slate-400">Fuera del menú</p>
        <button
          v-for="to in ocultos"
          :key="to"
          type="button"
          class="w-full h-11 flex items-center px-2 rounded-lg text-sm text-slate-400 hover:bg-slate-800 hover:text-white"
          :aria-label="`Agregar ${LINK_META[to].label}`"
          @click="agregar({ type: 'link', to })"
        >
          <i :class="['fa-solid w-5 text-center mr-2', LINK_META[to].icon]"></i>
          <span class="flex-1 min-w-0 truncate text-left">{{ LINK_META[to].label }}</span>
          <i class="fa-solid fa-plus text-xs"></i>
        </button>
      </div>
    </div>

    <div class="p-3 border-t border-slate-800 space-y-2">
      <div class="grid grid-cols-2 gap-2">
        <button type="button" class="h-11 rounded-lg text-sm font-semibold text-slate-300 bg-slate-800 hover:bg-slate-700" @click="emit('cancelar')">Cancelar</button>
        <button type="button" class="h-11 rounded-lg text-sm font-semibold text-white bg-brand-600 hover:bg-brand-500 disabled:opacity-60" :disabled="guardando" @click="guardar">
          {{ guardando ? 'Guardando…' : 'Guardar' }}
        </button>
      </div>
      <button type="button" class="w-full h-9 text-xs text-slate-400 hover:text-white" @click="filas = DEFAULT_BLOCKS.map(conId)">
        Volver al orden original
      </button>
    </div>
  </div>
</template>
