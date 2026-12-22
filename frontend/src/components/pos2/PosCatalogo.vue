<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'

const props = defineProps({
  productos: { type: Array, required: true },
  categorias: { type: Array, default: () => [] },
  categoria: { type: [Number, String], default: null },
  soloKilo: { type: Boolean, default: false },
  cantidades: { type: Map, required: true },
  buscando: { type: String, default: '' },
})
const emit = defineEmits(['update:categoria', 'update:soloKilo', 'elegir', 'crear'])

const TANDA = 60
const limite = ref(TANDA)
const lista = ref(null)
const centinela = ref(null)
const visibles = computed(() => props.productos.slice(0, limite.value))
let observador = null

watch(() => [props.categoria, props.soloKilo, props.buscando], () => {
  limite.value = TANDA
  lista.value?.scrollTo({ top: 0 })
})

function filtrar(categoria, kilo = false) {
  emit('update:categoria', categoria)
  emit('update:soloKilo', kilo)
}

const claseFiltro = activo => activo
  ? 'bg-slate-900 text-white border-slate-900 dark:bg-white dark:text-slate-900 dark:border-white'
  : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'

onMounted(() => {
  observador = new IntersectionObserver(([e]) => {
    if (e.isIntersecting && limite.value < props.productos.length) limite.value += TANDA
  }, { root: lista.value, rootMargin: '400px' })
  observador.observe(centinela.value)
})
onUnmounted(() => observador?.disconnect())
</script>

<template>
  <div class="flex-1 min-h-0 flex flex-col">
    <div class="shrink-0 flex gap-2 overflow-x-auto no-scrollbar px-3 md:px-0 py-2" role="group" aria-label="Categorías">
      <button type="button" class="filtro" :class="claseFiltro(!categoria && !soloKilo)" :aria-pressed="!categoria && !soloKilo" @click="filtrar(null)">Todos</button>
      <button type="button" class="filtro" :class="claseFiltro(soloKilo)" :aria-pressed="soloKilo" @click="filtrar(null, !soloKilo)">Por kilo</button>
      <button
        v-for="c in categorias" :key="c.id" type="button" class="filtro"
        :class="claseFiltro(categoria === c.id)" :aria-pressed="categoria === c.id"
        @click="filtrar(categoria === c.id ? null : c.id)"
      >{{ c.nombre }}</button>
    </div>

    <div ref="lista" class="flex-1 min-h-0 overflow-y-auto overscroll-contain px-3 md:px-0 pb-3">
      <div class="grid gap-2 grid-cols-[repeat(auto-fill,minmax(150px,1fr))]">
        <button
          v-for="p in visibles" :key="p.id" type="button"
          class="relative min-h-[96px] p-3 text-left rounded-xl border bg-white dark:bg-slate-900 flex flex-col justify-between gap-2 transition-[transform,border-color] duration-150 active:scale-[0.96] md:hover:border-brand-400"
          :class="cantidades.get(p.id) ? 'border-brand-500' : 'border-slate-200 dark:border-slate-700'"
          @click="emit('elegir', p, $event.currentTarget)"
        >
          <span class="text-[13px] leading-snug font-semibold text-slate-800 dark:text-slate-100 line-clamp-2" :class="cantidades.get(p.id) ? 'pr-7' : ''">{{ p.nombre }}</span>
          <span class="flex flex-wrap items-baseline justify-between gap-x-2">
            <span class="text-[15px] font-bold font-mono-data text-slate-900 dark:text-white whitespace-nowrap">
              {{ fc(p.tipo_venta === 'kilo' ? p.precio_por_kilo : p.precio_venta) }}<small v-if="p.tipo_venta === 'kilo'" class="font-sans font-medium text-slate-500">/kg</small>
            </span>
            <span
              v-if="p.controla_stock !== false && p.stock_actual <= 5"
              class="text-[11px] font-semibold text-red-700 dark:text-red-300 whitespace-nowrap"
            >{{ p.stock_actual > 0 ? `Quedan ${p.stock_actual}` : 'Sin stock' }}</span>
          </span>
          <span
            v-if="cantidades.get(p.id)" :key="cantidades.get(p.id)"
            class="contador absolute top-2 right-2 min-w-[24px] h-6 px-1.5 rounded-full bg-brand-600 text-white text-xs font-bold font-mono-data flex items-center justify-center"
          >{{ cantidades.get(p.id) }}</span>
        </button>
      </div>

      <div v-if="!productos.length" class="py-10 text-center">
        <p class="text-sm font-semibold text-slate-700 dark:text-slate-200">
          {{ buscando ? `No hay productos para “${buscando}”` : 'No hay productos en este filtro' }}
        </p>
        <button type="button" class="mt-4 h-11 px-5 rounded-xl bg-brand-600 text-white text-sm font-semibold" @click="emit('crear')">
          <i class="fa-solid fa-plus mr-2"></i>Crear producto
        </button>
      </div>
      <div ref="centinela" class="h-px"></div>
    </div>
  </div>
</template>

<style scoped>
.filtro { @apply shrink-0 h-10 px-4 rounded-full border text-[13px] font-semibold whitespace-nowrap transition-colors duration-150; }
.contador { animation: contador 280ms cubic-bezier(0.16, 1, 0.3, 1); }
@keyframes contador { from { transform: scale(1.7); } to { transform: scale(1); } }
</style>
