<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import PosProducto from '@/components/pos2/PosProducto.vue'
import { colorDeCategoria } from '@/services/categorias'
import { usePosPreferencesStore } from '@/stores/posPreferences'

const props = defineProps({
  productos: { type: Array, required: true },
  categorias: { type: Array, default: () => [] },
  ofertas: { type: Array, default: () => [] },
  categoria: { type: [Number, String], default: null },
  soloKilo: { type: Boolean, default: false },
  cantidades: { type: Map, required: true },
  buscando: { type: String, default: '' },
  palabras: { type: Array, default: () => [] },
  conteos: { type: Object, required: true },
  estado: { type: String, default: 'listo' }, // cargando | error | listo
})
const emit = defineEmits(['update:categoria', 'update:soloKilo', 'elegir', 'restar', 'crear', 'reintentar', 'salir'])

const preferencias = usePosPreferencesStore()
const enLista = computed(() => preferencias.prefs.vistaPos2 === 'lista')
const clasesGrilla = computed(() => ({ lista: enLista.value, amplia: !enLista.value && props.palabras.length > 0 }))

const TANDA = 60
const limite = ref(TANDA)
const lista = ref(null)
const grilla = ref(null)
const filtros = ref(null)
const centinela = ref(null)
const visibles = computed(() => props.productos.slice(0, limite.value))
let observador = null

const colores = computed(() => new Map(props.categorias.map(c => [c.id, colorDeCategoria(c)])))
const ofertaDe = computed(() => {
  const mapa = new Map()
  for (const o of props.ofertas) if (o.activo && !mapa.has(o.producto_id)) mapa.set(o.producto_id, o)
  return mapa
})
// Una categoría vacía no lleva a ningún lado. Si quedó en cero por la búsqueda
// se la sigue mostrando (apagada), para que las demás no salten de lugar.
const conProductos = computed(() => props.categorias.filter(c => props.conteos.existe.has(c.id) || c.id === props.categoria))
const filtrado = computed(() => Boolean(props.categoria || props.soloKilo))

watch(() => [props.categoria, props.soloKilo, props.buscando], () => {
  limite.value = TANDA
  lista.value?.scrollTo({ top: 0 })
})

// Sólo al cambiar de filtro: mientras se escribe, la grilla responde sin animar.
watch(() => [props.categoria, props.soloKilo], async () => {
  await nextTick()
  filtros.value?.querySelector('[aria-pressed="true"]')?.scrollIntoView({ inline: 'center', block: 'nearest', behavior: sinMovimiento() ? 'auto' : 'smooth' })
  if (sinMovimiento()) return
  grilla.value?.animate(
    [{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }],
    { duration: 200, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' }
  )
})

function sinMovimiento() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function filtrar(categoria, kilo = false) {
  emit('update:categoria', categoria)
  emit('update:soloKilo', kilo)
}

function claseFiltro(activo, cantidad) {
  if (activo) return 'pos-chip-activo'
  return cantidad ? '' : 'opacity-50'
}

// Con mouse común, la rueda corre las categorías que no entran.
const bordes = ref({ izq: false, der: false })
function medirBordes() {
  const f = filtros.value
  if (f) bordes.value = { izq: f.scrollLeft > 4, der: f.scrollLeft + f.clientWidth < f.scrollWidth - 4 }
}
function rodar(e) {
  const f = filtros.value
  if (f.scrollWidth <= f.clientWidth || Math.abs(e.deltaX) >= Math.abs(e.deltaY)) return
  e.preventDefault()
  f.scrollLeft += e.deltaY
}
watch(() => [conProductos.value.length, props.conteos.total], () => nextTick(medirBordes))

function enfocarPrimero() {
  grilla.value?.querySelector('[data-producto]')?.focus()
}
function mover(e) {
  if (e.key === 'Escape') return emit('salir')
  const saltos = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: 0, ArrowDown: 0 }
  if (!(e.key in saltos)) return
  const tarjetas = [...grilla.value.querySelectorAll('[data-producto]')]
  const actual = tarjetas.indexOf(e.target.closest('.producto')?.querySelector('[data-producto]'))
  if (actual === -1) return
  e.preventDefault()
  const columnas = getComputedStyle(grilla.value).gridTemplateColumns.split(' ').length
  const salto = saltos[e.key] || (e.key === 'ArrowDown' ? columnas : -columnas)
  if (actual + salto < 0) return emit('salir')
  const destino = tarjetas[Math.min(actual + salto, tarjetas.length - 1)]
  destino.focus({ preventScroll: true })
  destino.scrollIntoView({ block: 'nearest' })
}
defineExpose({ enfocarPrimero })

let tamano = null
onMounted(() => {
  observador = new IntersectionObserver(([e]) => {
    if (e.isIntersecting && limite.value < props.productos.length) limite.value += TANDA
  }, { root: lista.value, rootMargin: '400px' })
  observador.observe(centinela.value)
  tamano = new ResizeObserver(medirBordes)
  tamano.observe(filtros.value)
})
onUnmounted(() => {
  observador?.disconnect()
  tamano?.disconnect()
})
</script>

<template>
  <div class="flex-1 min-h-0 flex flex-col" data-catalogo>
    <div class="shrink-0 flex items-center gap-2 pr-3 md:pr-1">
      <div
        ref="filtros" class="filtros flex-1 min-w-0 flex gap-2 overflow-x-auto no-scrollbar pl-3 md:pl-0 py-2" :class="{ izq: bordes.izq, der: bordes.der }"
        role="group" aria-label="Filtrar productos" @scroll.passive="medirBordes" @wheel="rodar"
      >
        <button type="button" class="filtro pos-chip" :class="claseFiltro(!filtrado, conteos.total)" :aria-pressed="!filtrado" @click="filtrar(null)">
          Todos<span class="cuenta">{{ conteos.total }}</span>
        </button>
        <button v-if="conteos.hayKilo" type="button" class="filtro pos-chip" :class="claseFiltro(soloKilo, conteos.kilo)" :aria-pressed="soloKilo" @click="filtrar(null, !soloKilo)">
          Por kilo<span class="cuenta">{{ conteos.kilo }}</span>
        </button>
        <button
          v-for="c in conProductos" :key="c.id" type="button" class="filtro pos-chip"
          :class="claseFiltro(categoria === c.id, conteos.porCategoria.get(c.id))" :aria-pressed="categoria === c.id"
          @click="filtrar(categoria === c.id ? null : c.id)"
        ><span class="h-2.5 w-2.5 shrink-0 rounded-full ring-2 ring-white/10" :style="{ backgroundColor: colores.get(c.id) }"></span>{{ c.nombre }}<span class="cuenta">{{ conteos.porCategoria.get(c.id) || 0 }}</span></button>
      </div>
      <button
        type="button" class="vista" :aria-label="enLista ? 'Ver en grilla' : 'Ver en lista'" :title="enLista ? 'Ver en grilla' : 'Ver en lista'"
        @click="preferencias.setVistaPos2(enLista ? 'grilla' : 'lista')"
      ><i :class="enLista ? 'fa-solid fa-table-cells' : 'fa-solid fa-list'"></i><span class="hidden md:inline">{{ enLista ? 'Grilla' : 'Lista' }}</span></button>
    </div>
    <p class="sr-only" role="status">{{ estado === 'listo' ? `${productos.length} ${productos.length === 1 ? 'producto' : 'productos'}` : '' }}</p>

    <div ref="lista" class="flex-1 min-h-0 overflow-y-auto overscroll-contain px-3 md:pl-0.5 md:pr-1 pt-0.5 pb-3">
      <div v-if="estado === 'cargando'" class="grilla" :class="clasesGrilla" aria-busy="true" aria-label="Cargando productos">
        <div v-for="n in 15" :key="n" class="rounded-2xl border border-white/10 bg-white/[0.04] overflow-hidden flex flex-col animate-pulse" :class="enLista ? 'h-[54px]' : 'h-[108px]'">
          <span class="mt-3.5 mx-3 h-3 w-3/4 rounded bg-white/10"></span>
          <span v-if="!enLista" class="mt-auto h-10 bg-white/[0.06]"></span>
        </div>
      </div>
      <div v-else ref="grilla" class="grilla" :class="clasesGrilla" @keydown="mover">
        <PosProducto
          v-for="p in visibles" :key="p.id"
          :producto="p" :cantidad="cantidades.get(p.id) || 0" :palabras="palabras"
          :oferta="ofertaDe.get(p.id)" :lista="enLista" :completo="palabras.length > 0"
          @elegir="(producto, origen) => emit('elegir', producto, origen)" @restar="emit('restar', $event)"
        />
      </div>

      <div v-if="estado === 'error'" class="vacio">
        <p>No se pudo cargar el catálogo</p>
        <span>Revisá la conexión. Mientras tanto podés cobrar con *Nombre*Precio en el buscador.</span>
        <button type="button" class="principal pos-btn-primary" @click="emit('reintentar')">Reintentar</button>
      </div>
      <div v-else-if="estado === 'listo' && !productos.length" class="vacio">
        <template v-if="filtrado && conteos.total">
          <p>{{ buscando ? `No hay “${buscando}” en este filtro` : 'No hay productos en este filtro' }}</p>
          <span>{{ conteos.total === 1 ? 'Hay 1 producto' : `Hay ${conteos.total} productos` }} en el resto del catálogo.</span>
          <button type="button" class="principal pos-btn-primary" @click="filtrar(null)">Ver en todos</button>
        </template>
        <template v-else-if="buscando">
          <p>No hay productos para “{{ buscando }}”</p>
          <span>Probá con otra palabra o cargalo ahora para venderlo.</span>
          <button type="button" class="principal pos-btn-primary" @click="emit('crear')">Crear producto</button>
        </template>
        <template v-else>
          <p>Todavía no hay productos en el catálogo</p>
          <span>Los que cargues van a aparecer acá para venderlos con un toque.</span>
          <button type="button" class="principal pos-btn-primary" @click="emit('crear')">Crear producto</button>
        </template>
      </div>
      <div ref="centinela" class="h-px"></div>
    </div>
  </div>
</template>

<style scoped>
.grilla { @apply grid gap-2.5 grid-cols-[repeat(auto-fill,minmax(150px,1fr))]; }
.grilla.amplia { grid-template-columns: repeat(auto-fill, minmax(min(200px, calc(50% - 5px)), 1fr)); }
.grilla.lista { @apply gap-1.5 grid-cols-1; }
.vista { @apply h-11 min-w-[44px] shrink-0 px-3 flex items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] text-[13px] font-semibold text-slate-200 transition-colors hover:bg-white/[0.08] hover:text-white; }
.filtro { @apply h-11 px-4 text-[13px] font-semibold; }
.cuenta { @apply text-xs font-medium tabular-nums opacity-70; }

.filtros { --i: 0px; --d: 0px; -webkit-mask-image: linear-gradient(to right, transparent, #000 var(--i), #000 calc(100% - var(--d)), transparent); mask-image: linear-gradient(to right, transparent, #000 var(--i), #000 calc(100% - var(--d)), transparent); }
.filtros.izq { --i: 40px; }
.filtros.der { --d: 40px; }

.vacio { @apply px-6 py-12 flex flex-col items-center text-center; }
.vacio > p { @apply text-base font-semibold text-slate-100; }
.vacio > span { @apply mt-1 max-w-sm text-sm text-slate-400; }
.principal { @apply mt-5 h-11 px-5 text-sm; }
</style>
