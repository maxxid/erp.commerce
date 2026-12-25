<script setup>
import { ref, onMounted, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { formatCurrency as fc, formatCurrencyShort as fcCorto, formatTimeShort, fechaLocalAR } from '@/composables/useUtils'
import { useFiltrosUrl } from '@/composables/useFiltrosUrl'
import { etiquetaMedio } from '@/composables/mediosPago'
import api from '@/services/api'
import AnimatedNumber from '@/components/ui/AnimatedNumber.vue'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

const auth = useAuthStore()
const router = useRouter()
// "Vista simple" deja lo de hoy y lo que hay que atender. Se recuerda en este equipo.
const CLAVE_SIMPLE = 'apex-inicio-simple'
const simple = ref(localStorage.getItem(CLAVE_SIMPLE) === '1')
watch(simple, v => { localStorage.setItem(CLAVE_SIMPLE, v ? '1' : '0') })

const loading = ref(true)
const data = ref(null)
const alertasLotes = ref(null)
const errorCarga = ref(false)
const actualizado = ref('')

const { filtros, cambiar } = useFiltrosUrl({
  ventas: '7dias', horas: 'hoy', categorias: 'mes', medida: 'importe', ritmo: '30', datos: 'mes',
}, {
  ventas: ['7dias', 'semana', 'semana_anterior', 'mes', 'mes_anterior', 'mes_por_dia', 'mes_anterior_por_dia'],
  horas: ['hoy', '7dias', 'semana', 'semana_anterior', 'mes', 'mes_anterior'],
  categorias: ['hoy', 'semana', 'mes', 'trimestre'],
  medida: ['importe', 'ganancia', 'cantidad', 'margen_pct'],
  ritmo: ['7', '30', '90'],
  datos: ['hoy', 'semana', 'mes', 'trimestre'],
})

// --- Hoy ---
const mediosHoy = computed(() => data.value?.medios_hoy || [])
const ayer = computed(() => data.value?.vs_hoy?.ventas?.anterior || 0)
// Se compara contra el día entero de ayer. Como flecha, a la mañana daría siempre
// una caída enorme: se muestra cuánto se lleva hecho.
const pctDeAyer = computed(() => (ayer.value ? Math.round((data.value.ventas_hoy / ayer.value) * 100) : 0))

function verVentasDeHoy(medio) {
  const hoy = fechaLocalAR(new Date())
  router.push({ name: 'ventas', query: { desde: hoy, hasta: hoy, ...(medio ? { medio } : {}) } })
}

// --- El mes ---
const cifrasMes = computed(() => {
  const d = data.value
  if (!d) return []
  return [
    { etiqueta: 'Vendido en el mes', valor: d.ventas_mes, pct: d.vs_mes?.ventas?.pct, nota: plural(d.cant_ventas_mes, 'venta') },
    { etiqueta: 'Ganancia del mes', valor: d.margen_bruto_mes, pct: d.vs_mes?.margen?.pct, nota: `${num(d.margen_pct_mes)}% de margen` },
    { etiqueta: 'Ganancia de la semana', valor: d.margen_bruto_semana, nota: `${num(d.margen_pct_semana)}% de margen` },
    { etiqueta: 'Ganancia del trimestre', valor: d.margen_bruto_trimestre, nota: `${num(d.margen_pct_trimestre)}% de margen` },
    { etiqueta: 'Mercadería a precio de venta', valor: d.valor_stock, nota: plural(d.total_productos, 'producto') },
  ]
})
// El servidor compara contra la misma cantidad de días justo antes, no contra el
// mes calendario anterior.
const diasDelMes = computed(() => Number(fechaLocalAR(new Date()).slice(8)))

const num = n => Number(n || 0).toLocaleString('es-AR')

function plural(n, uno, varios = `${uno}s`) {
  return `${Number(n || 0).toLocaleString('es-AR')} ${Number(n) === 1 ? uno : varios}`
}

// --- Para atender ---
const pendientes = computed(() => {
  const lotes = alertasLotes.value?.totales || {}
  const d = data.value || {}
  const lista = []
  if (lotes.vencidos) lista.push({ id: 'vencidos', grave: true, icono: 'fa-calendar-xmark', titulo: `${plural(lotes.vencidos, 'lote vencido', 'lotes vencidos')} con stock`, texto: 'Retiralos antes de seguir vendiendo', query: { vencen: '1' } })
  if (lotes.por_vencer_7d) lista.push({ id: 'vencen', grave: true, icono: 'fa-hourglass-half', titulo: `${plural(lotes.por_vencer_7d, 'lote vence', 'lotes vencen')} en los próximos 7 días`, texto: 'Ponelos en oferta o adelante', query: { vencen: '1' } })
  else if (lotes.por_vencer_15d) lista.push({ id: 'vencen', icono: 'fa-hourglass-half', titulo: `${plural(lotes.por_vencer_15d, 'lote vence', 'lotes vencen')} en los próximos 15 días`, texto: 'Ponelos en oferta o adelante', query: { vencen: '1' } })
  if (d.cant_sin_stock) lista.push({ id: 'agotados', grave: true, icono: 'fa-box-open', titulo: `${plural(d.cant_sin_stock, 'producto')} sin stock`, texto: 'Ver cuáles hay que reponer', query: { stock: 'agotado' } })
  if (d.stock_bajo) lista.push({ id: 'bajo', icono: 'fa-arrow-down-short-wide', titulo: `${plural(d.stock_bajo, 'producto')} en el mínimo o por debajo`, texto: 'Ver cuáles conviene pedir', query: { stock: 'bajo' } })
  if (sucioData.value?.sin_costo?.length) lista.push({ id: 'costo', icono: 'fa-tag', titulo: 'Hay productos vendidos sin costo cargado', texto: 'La ganancia que ves es mayor que la real', ancla: true })
  return lista
})

const seccionDatos = ref(null)
function atender(p) {
  if (!p.ancla) {
    router.push({ name: 'products', query: p.query })
    return
  }
  simple.value = false
  suciosAbiertos.value = true
  requestAnimationFrame(() => seccionDatos.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
}

const maxBar = computed(() => {
  const vals = tendVals.value
  return Math.max(...vals, 1)
})
const tendSinDatos = computed(() => tendVals.value.length > 0 && tendVals.value.every((v) => !v))

// --- Gráfico de ventas por período ---
// Antes el backend clavaba "últimos 7 días" y el front no tenía por dónde
// mirar la semana ni el mes anterior.
const tendPeriodo = computed(() => filtros.ventas)
const tendData = ref(null)
const tendLoading = ref(false)
const RANGOS = [
  { value: '7dias', label: '7 días' },
  { value: 'semana', label: 'Esta semana' },
  { value: 'semana_anterior', label: 'Semana pasada' },
  { value: 'mes', label: 'Este mes' },
  { value: 'mes_anterior', label: 'Mes pasado' },
  // Los mismos dos meses pero agrupados por día de la semana: 7 barras que
  // dicen qué día se mueve más, que con 4 semanas promediadas no se ve.
  { value: 'mes_por_dia', label: 'Este mes · por día' },
  { value: 'mes_anterior_por_dia', label: 'Mes pasado · por día' },
]
const tendLabels = computed(() => tendData.value?.labels || [])
const tendVals = computed(() => tendData.value?.valores || [])

// Para los textos de estado vacío: nombrar el rango elegido en vez de decir
// "sin datos" a secas, que no dice si hay que cambiar el filtro o no.
function rangoActual(cual) {
  const lista = cual === 'hora' ? RANGOS_HORA : RANGOS
  const valor = cual === 'hora' ? horaPeriodo.value : tendPeriodo.value
  return lista.find((r) => r.value === valor) || lista[0]
}

async function loadTendencia() {
  const pedido = filtros.ventas
  tendLoading.value = true
  try {
    // Ojo: api.get(path, params) recibe los params sueltos, no un { params: {...} }.
    // Envueltos salían como ?params[periodo]=7dias y el backend los ignoraba.
    const resp = await api.get('/api/dashboard/ventas-periodo', {
      periodo: tendPeriodo.value,
    })
    if (pedido === filtros.ventas) tendData.value = resp
  } catch {
    if (pedido === filtros.ventas) tendData.value = null
  } finally {
    if (pedido === filtros.ventas) tendLoading.value = false
  }
}

// Sólo las horas con venta: el backend manda 24 y casi todas valen 0, así que
// mostrar las 24 deja las barras finísimas y los rótulos ilegibles.
const horasConVenta = computed(() => {
  const labels = horaData.value?.labels || []
  const valores = horaData.value?.valores || []
  return labels
    .map((l, i) => ({ label: l, valor: valores[i] || 0 }))
    .filter((h) => h.valor > 0)
})

const maxHour = computed(() => {
  const vals = horasConVenta.value.map((h) => h.valor)
  return Math.max(...vals, 1)
})

// --- Ventas por hora ---
// Estaba clavado en "hoy" dentro de /resumen. Mirar un solo día esconde el
// patrón del local: si siempre se vende de 9 a 13, la hora promedio cacarea y
// el resto del día parece que no vende nada.
const horaPeriodo = computed(() => filtros.horas)
const horaData = ref(null)
const horaLoading = ref(false)
const RANGOS_HORA = [
  { value: 'hoy', label: 'Hoy' },
  { value: '7dias', label: '7 días' },
  { value: 'semana', label: 'Esta semana' },
  { value: 'semana_anterior', label: 'Semana pasada' },
  { value: 'mes', label: 'Este mes' },
  { value: 'mes_anterior', label: 'Mes pasado' },
]

async function loadHoras() {
  const pedido = filtros.horas
  horaLoading.value = true
  try {
    const resp = await api.get('/api/dashboard/por-hora', { periodo: horaPeriodo.value })
    if (pedido === filtros.horas) horaData.value = resp
  } catch {
    if (pedido === filtros.horas) horaData.value = null
  } finally {
    if (pedido === filtros.horas) horaLoading.value = false
  }
}

// --- Ventas por categoría ---
const catMetrica = computed(() => filtros.medida)
const catPeriodo = computed(() => filtros.categorias)
const catLoading = ref(false)
const catData = ref(null)

const METRICAS = [
  { value: 'importe', label: 'Importe', money: true },
  { value: 'ganancia', label: 'Ganancia', money: true },
  { value: 'cantidad', label: 'Cantidad', money: false },
  { value: 'margen_pct', label: 'Margen %', money: false },
]
const PERIODOS = [
  { value: 'hoy', label: 'Hoy' },
  { value: 'semana', label: 'Semana' },
  { value: 'mes', label: 'Mes' },
  { value: 'trimestre', label: 'Trim.' },
]

const metricaActual = computed(() => METRICAS.find((m) => m.value === catMetrica.value) || METRICAS[0])
const catFilas = computed(() => catData.value?.categorias || [])
const maxCat = computed(() => Math.max(...catFilas.value.map((r) => r[catMetrica.value] || 0), 1))

function pctCat(v) {
  return ((v || 0) / maxCat.value) * 100
}

// Formatea el valor de la métrica elegida. Sirve para categorías y productos:
// la respuesta trae siempre las cuatro columnas.
function fmtMetrica(r) {
  const m = metricaActual.value
  if (m.money) return fc(r[m.value] || 0)
  if (m.value === 'cantidad') return (r.cantidad || 0) + ' u'
  return num(r.margen_pct) + '%'
}

function catAbierta(clave) {
  return catAbiertas.value[clave] === 'listo' || catAbiertas.value[clave] === 'cargando'
}

async function loadCategorias() {
  const pedido = filtros.categorias + filtros.medida
  catLoading.value = true
  try {
    const resp = await api.get('/api/dashboard/por-categoria', {
      metrica: catMetrica.value,
      periodo: catPeriodo.value,
      limite: 10,
    })
    if (pedido === filtros.categorias + filtros.medida) catData.value = resp
  } catch {
    if (pedido === filtros.categorias + filtros.medida) catData.value = null
  } finally {
    if (pedido === filtros.categorias + filtros.medida) catLoading.value = false
  }
}

// Al cambiar de métrica o período, lo que quedó desplegado pasa a ser de otro
// corte: cerrarlo siempre es más simple que invalidarlo en cada fila.
function resetDesplegado() {
  catAbiertas.value = {}
  catProductos.value = {}
}

watch([catPeriodo, catMetrica], () => {
  resetDesplegado()
  loadCategorias()
})

// --- Drill-down de categorías ---
// Por cada clave: 'cargando' | 'listo' | 'error'
const catAbiertas = ref({})
const catProductos = ref({})

async function toggleCategoria(fila) {
  // "Otras" es un agrupamiento del gráfico, no una categoría real: no tiene
  // productos que mirar.
  if (fila.clave === 'otras') return
  if (catAbiertas.value[fila.clave] === 'listo') {
    delete catAbiertas.value[fila.clave]
    return
  }
  catAbiertas.value[fila.clave] = 'cargando'
  try {
    const resp = await api.get('/api/dashboard/por-categoria/productos', {
      categoria: fila.clave,
      periodo: catPeriodo.value,
      metrica: catMetrica.value,
      limite: 15,
    })
    catProductos.value[fila.clave] = resp.productos || []
    catAbiertas.value[fila.clave] = 'listo'
  } catch {
    catProductos.value[fila.clave] = []
    catAbiertas.value[fila.clave] = 'error'
  }
}

function irAProducto(p) {
  router.push({ name: 'products', query: { editar: p.id } })
}

// --- Stock por velocidad de venta ---
// El "stock crítico" clásico compara contra un mínimo estático que alguien cargó
// a mano, y ese mínimo no sabe si un producto sale 2 o 50 por día. Acá se cruza
// con el ritmo real de venta, que es lo que dice qué comprar hoy.
const velDias = computed(() => Number(filtros.ritmo))
const velData = ref(null)
const velLoading = ref(false)
const velTodos = ref(false)

async function loadVelocidad() {
  const pedido = filtros.ritmo + velTodos.value
  velLoading.value = true
  try {
    const resp = await api.get('/api/dashboard/stock-por-velocidad', {
      dias: velDias.value,
      solo_criticos: !velTodos.value,
      limite: 12,
    })
    if (pedido === filtros.ritmo + velTodos.value) velData.value = resp
  } catch {
    if (pedido === filtros.ritmo + velTodos.value) velData.value = null
  } finally {
    if (pedido === filtros.ritmo + velTodos.value) velLoading.value = false
  }
}

// "4 hs", "2 días", "1,5 meses". El número crudo en días no sirve para 45.
function diasLegibles(d) {
  if (d == null) return '—'
  if (d < 1) return `${Math.max(1, Math.round(d * 24))} hs`
  if (d < 2) return '1 día'
  if (d < 60) return `${Math.round(d)} días`
  return `${(d / 30).toFixed(1).replace('.', ',')} meses`
}

// --- Datos sucios ---
// Falta de costo infla el margen; falta de categoría saca el producto del
// gráfico. Con el importe afectado se ve si vale la pena ir a corregirlo.
const sucioPeriodo = computed(() => filtros.datos)
const sucioData = ref(null)
const sucioLoading = ref(false)
const suciosAbiertos = ref(false)

async function loadSucios() {
  const pedido = filtros.datos
  sucioLoading.value = true
  try {
    const resp = await api.get('/api/dashboard/datos-sucios', {
      periodo: sucioPeriodo.value,
    })
    if (pedido === filtros.datos) sucioData.value = resp
  } catch {
    if (pedido === filtros.datos) sucioData.value = null
  } finally {
    if (pedido === filtros.datos) sucioLoading.value = false
  }
}

watch(tendPeriodo, () => loadTendencia())
watch(horaPeriodo, () => loadHoras())
watch(velDias, () => loadVelocidad())
watch(sucioPeriodo, () => loadSucios())

onMounted(() => load())

async function load() {
  loading.value = true
  const [resp, lotes] = await Promise.all([
    api.get('/api/dashboard/resumen').catch(() => null),
    api.get('/api/dashboard/alertas-lotes').catch(() => null),
  ])
  // Si falla se conserva lo último que se trajo, avisando la hora. Nunca se
  // rellena con números de ejemplo: parecían ventas reales.
  errorCarga.value = !resp
  if (resp) {
    data.value = resp
    actualizado.value = formatTimeShort(new Date())
  }
  if (lotes) alertasLotes.value = lotes
  loading.value = false
  // Son independientes: si uno falla, el resto de la pantalla sigue igual.
  loadCategorias()
  loadTendencia()
  loadHoras()
  loadVelocidad()
  loadSucios()
}

// Alturas de skeleton estables: Math.random() en el template se re-evalúa en
// cada render y las barras dan saltos.
function skeletonHeight(n, base = 60) {
  return `${20 + ((n * 37) % base)}%`
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex items-center justify-between gap-3">
      <p class="text-sm text-slate-500 dark:text-slate-400" role="status">
        {{ actualizado ? `Actualizado ${actualizado}` : loading ? 'Trayendo los números…' : '' }}
      </p>
      <div class="flex items-center gap-2">
        <button
          v-if="auth.isAdmin || auth.isEncargado"
          type="button"
          class="text-xs font-semibold text-slate-600 dark:text-slate-300 px-3 py-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          @click="simple = !simple"
        >
          {{ simple ? 'Ver todo' : 'Ver solo lo de hoy' }}
        </button>
        <BaseButton variant="secondary" size="sm" :loading="loading" @click="load">
          <i class="fa-solid fa-arrows-rotate"></i>
          Actualizar
        </BaseButton>
      </div>
    </div>

    <div
      v-if="errorCarga && data"
      role="alert"
      class="px-4 py-3 rounded-xl text-sm flex items-center gap-2.5 bg-amber-50 dark:bg-amber-900/20 text-amber-800 dark:text-amber-200"
    >
      <i class="fa-solid fa-triangle-exclamation"></i>
      No se pudo actualizar. Estos son los números de las {{ actualizado }}.
    </div>

    <BaseCard v-if="errorCarga && !data && !loading" padding="lg" role="alert">
      <EmptyState
        icon="fa-triangle-exclamation"
        title="No se pudieron traer los números"
        text="Revisá la conexión con el servidor."
        action-text="Reintentar"
        @action="load"
      />
    </BaseCard>

    <!-- Hoy y lo que hay que atender -->
    <div v-else class="grid grid-cols-1 lg:grid-cols-5 gap-6">
      <section class="tarjeta lg:col-span-3" aria-labelledby="t-hoy">
        <div v-if="!data" class="space-y-4">
          <BaseSkeleton class="h-4 w-28" />
          <BaseSkeleton class="h-12 w-60" />
          <BaseSkeleton class="h-2 w-full" />
          <BaseSkeleton v-for="n in 3" :key="n" class="h-9 w-full" />
        </div>
        <div v-else class="datos-listos">
          <div class="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
            <div>
              <h2 id="t-hoy" class="text-sm text-slate-500 dark:text-slate-400">Vendido hoy</h2>
              <p class="mt-1 text-4xl sm:text-5xl font-bold text-slate-900 dark:text-white leading-none">
                <AnimatedNumber :value="data.ventas_hoy" prefix="$ " />
              </p>
            </div>
            <dl class="flex gap-6 sm:gap-8">
              <div>
                <dt class="text-xs text-slate-500 dark:text-slate-400">Ventas</dt>
                <dd class="mt-0.5 text-lg font-semibold"><AnimatedNumber :value="data.cant_ventas_hoy" /></dd>
              </div>
              <div>
                <dt class="text-xs text-slate-500 dark:text-slate-400">Promedio</dt>
                <dd class="mt-0.5 text-lg font-semibold"><AnimatedNumber :value="data.ticket_promedio" prefix="$ " /></dd>
              </div>
              <div>
                <dt class="text-xs text-slate-500 dark:text-slate-400">Ganancia</dt>
                <dd class="mt-0.5 text-lg font-semibold text-emerald-700 dark:text-emerald-400"><AnimatedNumber :value="data.margen_bruto_hoy" prefix="$ " /></dd>
              </div>
            </dl>
          </div>

          <div v-if="ayer" class="mt-5">
            <div class="h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden" aria-hidden="true">
              <div class="barra-x h-full rounded-full" :class="pctDeAyer >= 100 ? 'bg-emerald-500' : 'bg-brand-500'" :style="{ width: `${Math.min(pctDeAyer, 100)}%` }"></div>
            </div>
            <p class="mt-2 text-xs text-slate-500 dark:text-slate-400">
              {{ pctDeAyer >= 100 ? 'Ya superaste lo de ayer en todo el día' : `${pctDeAyer}% de lo vendido ayer en todo el día` }} ({{ fc(ayer) }})
            </p>
          </div>

          <div class="mt-5 pt-4 border-t border-slate-100 dark:border-slate-800">
            <p v-if="!mediosHoy.length" class="text-sm text-slate-500 dark:text-slate-400">
              Todavía no hay ventas cobradas hoy.
            </p>
            <template v-else>
              <button
                v-for="m in mediosHoy"
                :key="m.medio"
                type="button"
                class="fila-link"
                :aria-label="`Ver ventas de hoy con ${etiquetaMedio(m.medio)}, ${fc(m.total)}`"
                @click="verVentasDeHoy(m.medio)"
              >
                <span class="w-32 sm:w-40 shrink-0 truncate text-sm text-slate-700 dark:text-slate-200">{{ etiquetaMedio(m.medio) }}</span>
                <span class="flex-1 h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden hidden sm:block">
                  <span class="barra-x block h-full rounded-full bg-brand-500" :style="{ width: `${data.ventas_hoy ? (m.total / data.ventas_hoy) * 100 : 0}%` }"></span>
                </span>
                <span class="ml-auto shrink-0 text-sm font-semibold tabular-nums text-slate-900 dark:text-white">{{ fc(m.total) }}</span>
                <i class="fa-solid fa-chevron-right text-[10px] text-slate-400" aria-hidden="true"></i>
              </button>
            </template>
            <p v-if="data.recargas_hoy?.recargas" class="mt-3 text-xs text-slate-500 dark:text-slate-400">
              Incluye {{ plural(data.recargas_hoy.recargas, 'recarga') }} por {{ fc(data.recargas_hoy.monto_cargado) }}, con {{ fc(data.recargas_hoy.ganancia) }} de ganancia.
            </p>
          </div>
        </div>
      </section>

      <section class="tarjeta lg:col-span-2" aria-labelledby="t-atender">
        <h2 id="t-atender" class="titulo">Para atender</h2>
        <div v-if="!data" class="mt-4 space-y-3">
          <BaseSkeleton v-for="n in 3" :key="n" class="h-12 w-full" />
        </div>
        <TransitionGroup v-else-if="pendientes.length" name="fila" tag="ul" class="relative mt-2 -mx-2">
          <li v-for="p in pendientes" :key="p.id">
            <button type="button" class="fila-link !py-3" @click="atender(p)">
              <span
                class="w-9 h-9 shrink-0 rounded-lg flex items-center justify-center"
                :class="p.grave ? 'bg-red-50 text-red-600 dark:bg-red-900/30 dark:text-red-300' : 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300'"
              ><i class="fa-solid" :class="p.icono" aria-hidden="true"></i></span>
              <span class="min-w-0 flex-1">
                <span class="block text-sm font-semibold text-slate-800 dark:text-slate-100">{{ p.titulo }}</span>
                <span class="block text-xs text-slate-500 dark:text-slate-400">{{ p.texto }}</span>
              </span>
              <i class="fa-solid fa-chevron-right text-[10px] text-slate-400" aria-hidden="true"></i>
            </button>
          </li>
        </TransitionGroup>
        <EmptyState v-else icon="fa-circle-check" title="Nada pendiente" text="No hay vencimientos ni faltantes de stock." compact />
      </section>
    </div>

    <Transition name="ventana">
    <div v-if="!simple && !(errorCarga && !data)" class="space-y-6">
    <!-- El mes -->
    <section class="tarjeta" aria-label="Este mes">
      <div v-if="!data" class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-6">
        <BaseSkeleton v-for="n in 5" :key="n" class="h-14" />
      </div>
      <dl v-else class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-x-6 gap-y-5">
        <div v-for="c in cifrasMes" :key="c.etiqueta" class="min-w-0">
          <dt class="text-xs text-slate-500 dark:text-slate-400">{{ c.etiqueta }}</dt>
          <dd class="mt-1 text-lg sm:text-xl whitespace-nowrap font-bold text-slate-900 dark:text-white"><AnimatedNumber :value="c.valor || 0" prefix="$ " /></dd>
          <dd class="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            <span
              v-if="c.pct != null"
              class="font-semibold"
              :class="c.pct >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'"
              :title="`Comparado con los ${diasDelMes} días anteriores`"
            >{{ c.pct >= 0 ? '+' : '−' }}{{ num(Math.abs(c.pct)) }}%</span>
            {{ c.nota }}
          </dd>
        </div>
      </dl>
      <p v-if="data && cifrasMes.some(c => c.pct != null)" class="mt-4 text-xs text-slate-500 dark:text-slate-400">
        Los porcentajes comparan con los {{ diasDelMes }} días anteriores al mes.
      </p>
    </section>

    <!-- Charts -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <BaseCard padding="lg">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
          <h2 class="titulo">Ventas</h2>
          <div class="flex items-center gap-2">
            <BaseBadge variant="brand" size="xs">{{ fc(tendData?.total || 0) }} total</BaseBadge>
            <select
              :value="tendPeriodo"
              aria-label="Período de ventas"
              class="selector"
              @change="cambiar({ ventas: $event.target.value })"
            >
              <option v-for="r in RANGOS" :key="r.value" :value="r.value">{{ r.label }}</option>
            </select>
          </div>
        </div>
        <!-- Las fechas del rango: al 1º del mes "Semana" arranca el lunes
             anterior y puede dar más que "Mes". Mostrarlas evita que el número
             parezca un error de cálculo. -->
        <p v-if="tendData?.desde" class="text-xs text-slate-500 dark:text-slate-400 -mt-3 mb-3">
          {{ tendData.desde }} &ndash; {{ tendData.hasta }}
        </p>
        <div v-if="tendLoading && !tendData" class="h-40 flex items-end gap-3">
          <BaseSkeleton v-for="n in 7" :key="n" class="flex-1 rounded-t-lg" :style="{ height: skeletonHeight(n, 60) }" />
        </div>
        <EmptyState
          v-else-if="!tendLabels.length"
          icon="fa-triangle-exclamation"
          title="No se pudo cargar"
          text="El resto de la pantalla está al día."
          action-text="Reintentar"
          compact
          @action="loadTendencia"
        />
        <EmptyState
          v-else-if="tendSinDatos"
          icon="fa-calendar-xmark"
        title="Sin ventas en el período"
        :text="`No hay ventas confirmadas para ${rangoActual('venta').label.toLowerCase()}. Probá con un rango más amplio.`"
          compact
        />
        <div v-else class="h-40 flex items-stretch gap-3 max-sm:!gap-1 transition-opacity" :class="{ 'opacity-60': tendLoading }">
          <div
            v-for="(v, i) in tendVals"
            :key="i"
            class="flex-1 flex flex-col items-center gap-1 group min-w-0 h-full"
          >
            <span
              class="text-[10px] font-semibold text-slate-500 dark:text-slate-400 tabular-nums truncate w-full text-center leading-none"
              :title="fc(v)"
            >{{ fcCorto(v).replace('$ ', '') }}</span>
            <div class="w-full flex-1 min-h-0 bg-slate-100 dark:bg-slate-800 rounded-t-lg relative overflow-hidden">
              <div
                class="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-brand-600 to-brand-400 rounded-t-lg transition-all duration-500 ease-out-expo group-hover:from-brand-500 group-hover:to-brand-300"
                :style="{ height: `${(v / maxBar) * 100}%` }"
              ></div>
            </div>
            <span class="text-[10px] font-medium text-slate-500 dark:text-slate-400 truncate w-full text-center">{{ tendLabels[i] }}</span>
          </div>
        </div>
      </BaseCard>

    <BaseCard padding="lg">
      <div class="flex items-center justify-between mb-5">
        <h2 class="titulo">A qué hora se vende</h2>
        <BaseBadge variant="success" size="xs">{{ horasConVenta.length || 0 }} hs</BaseBadge>
      </div>
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
        <span class="text-xs text-slate-500 dark:text-slate-400">
          Horario local<template v-if="horaData?.desde"> &middot; {{ horaData.desde }} &ndash; {{ horaData.hasta }}</template>
        </span>
        <select
          :value="horaPeriodo"
          aria-label="Período de los horarios"
          class="selector"
          @change="cambiar({ horas: $event.target.value })"
        >
          <option v-for="r in RANGOS_HORA" :key="r.value" :value="r.value">{{ r.label }}</option>
        </select>
      </div>
      <div v-if="horaLoading && !horaData" class="h-40 flex items-end gap-1">
        <BaseSkeleton v-for="n in 12" :key="n" class="flex-1 rounded-t-sm" :style="{ height: skeletonHeight(n, 50) }" />
      </div>
      <EmptyState
        v-else-if="!horaData"
        icon="fa-triangle-exclamation"
        title="No se pudo cargar"
        text="El resto de la pantalla está al día."
        action-text="Reintentar"
        compact
        @action="loadHoras"
      />
      <EmptyState
        v-else-if="!horasConVenta.length"
        icon="fa-clock"
        title="Sin ventas en el período"
        :text="`No hay ventas registradas para ${rangoActual('hora').label.toLowerCase()}. Probá con un rango más amplio.`"
        compact
      />
      <div v-else class="h-40 flex items-stretch gap-1 transition-opacity" :class="{ 'opacity-60': horaLoading }">
        <div
          v-for="h in horasConVenta"
          :key="h.label"
          class="flex-1 flex flex-col items-center gap-1 group min-w-0 h-full"
        >
          <span
            class="text-[10px] font-semibold text-slate-500 dark:text-slate-400 tabular-nums truncate w-full text-center leading-none"
            :title="fc(h.valor)"
          >{{ fcCorto(h.valor).replace('$ ', '') }}</span>
          <div class="w-full flex-1 min-h-0 bg-slate-100 dark:bg-slate-800 rounded-t-sm relative overflow-hidden">
            <div
              class="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-emerald-500 to-emerald-300 rounded-t-sm transition-all duration-500 ease-out-expo group-hover:from-emerald-400 group-hover:to-emerald-200"
              :style="{ height: `${(h.valor / maxHour) * 100}%` }"
            ></div>
            </div>
            <span class="text-[10px] font-medium text-slate-500 dark:text-slate-400">{{ h.label.replace(':00', '') }}</span>
          </div>
        </div>
      </BaseCard>
    </div>

    <!-- Ventas por categoría -->
    <BaseCard padding="lg">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <h2 class="titulo flex items-center gap-2">
          Ventas por categoría
        </h2>
        <div class="flex items-center gap-2 flex-wrap">
          <div class="flex items-center gap-1 p-0.5 bg-slate-100 dark:bg-slate-800 rounded-lg">
            <button
              v-for="p in PERIODOS"
              :key="p.value"
              type="button"
              class="px-2.5 py-1 text-[11px] font-semibold rounded-md transition"
              :class="catPeriodo === p.value
                ? 'bg-white dark:bg-slate-700 text-brand-600 dark:text-brand-400 shadow-sm'
                : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200'"
              :aria-pressed="catPeriodo === p.value"
              @click="cambiar({ categorias: p.value })"
            >
              {{ p.label }}
            </button>
          </div>
          <select
            :value="catMetrica"
            aria-label="Medida"
            class="selector"
            @change="cambiar({ medida: $event.target.value })"
          >
            <option v-for="m in METRICAS" :key="m.value" :value="m.value">{{ m.label }}</option>
          </select>
        </div>
      </div>
      <p v-if="catData?.desde" class="text-xs text-slate-500 dark:text-slate-400 -mt-3 mb-3">
        {{ catData.desde }} &ndash; {{ catData.hasta }}
      </p>

      <div v-if="catLoading && !catData" class="space-y-3">
        <BaseSkeleton v-for="n in 5" :key="n" class="h-8 rounded-lg" />
      </div>
      <EmptyState
        v-else-if="!catData"
        icon="fa-triangle-exclamation"
        title="No se pudo cargar"
        text="El resto de la pantalla está al día."
        action-text="Reintentar"
        compact
        @action="loadCategorias"
      />
      <EmptyState
        v-else-if="!catFilas.length"
        icon="fa-layer-group"
        title="Sin ventas por categoría"
        text="No hay ventas confirmadas en el período seleccionado."
        compact
      />
      <div v-else class="space-y-2">
        <div
          v-for="r in catFilas"
          :key="r.clave"
          class="rounded-xl border border-transparent hover:border-slate-200 dark:hover:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors"
        >
          <button
            type="button"
            class="w-full text-left px-3 py-2.5"
            :class="r.clave === 'otras' ? 'cursor-default' : 'cursor-pointer'"
            :aria-expanded="r.clave === 'otras' ? undefined : catAbierta(r.clave)"
            @click="toggleCategoria(r)"
          >
            <div class="flex items-center justify-between gap-3 mb-1.5">
              <span class="text-xs font-medium text-slate-700 dark:text-slate-200 truncate flex items-center gap-1.5">
                <i
                  v-if="r.clave !== 'otras'"
                  class="fa-solid fa-chevron-right text-[9px] text-slate-400 dark:text-slate-500 transition-transform"
                  :class="catAbierta(r.clave) ? 'rotate-90' : ''"
                ></i>
                <i v-else class="fa-solid fa-ellipsis text-[9px] text-slate-400 dark:text-slate-500"></i>
                {{ r.categoria }}
                <i
                  v-if="r.items_sin_costo > 0"
                  class="fa-solid fa-circle-exclamation text-amber-500 text-[10px] shrink-0"
                  :title="`${r.items_sin_costo} producto(s) sin costo cargado: la ganancia de esta categoría no es exacta`"
                ></i>
              </span>
              <span class="text-xs font-semibold text-slate-800 dark:text-slate-100 shrink-0">
                {{ fmtMetrica(r) }}
              </span>
            </div>
            <div class="h-2.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
              <div
                class="h-full rounded-full transition-all duration-500 ease-out-expo"
                :class="catMetrica === 'ganancia' ? 'bg-gradient-to-r from-emerald-500 to-emerald-300'
                  : catMetrica === 'margen_pct' ? 'bg-gradient-to-r from-amber-500 to-amber-300'
                  : catMetrica === 'cantidad' ? 'bg-gradient-to-r from-sky-500 to-sky-300'
                  : 'bg-gradient-to-r from-brand-600 to-brand-400'"
                :style="{ width: pctCat(r[catMetrica]) + '%' }"
              ></div>
            </div>
          </button>

          <!-- Productos de la categoría: para ver cuáles son los que venden y
               de qué subcategoría viene cada uno (ojo si no corresponde) -->
          <div v-if="catAbierta(r.clave)" class="px-3 pb-2.5">
            <div class="border-t border-slate-100 dark:border-slate-800 pt-2 space-y-0.5">
              <div v-if="catAbiertas[r.clave] === 'cargando'" class="space-y-2 pt-1">
                <BaseSkeleton v-for="n in 3" :key="n" class="h-9 rounded-lg" />
              </div>
              <template v-else>
                <p v-if="catAbiertas[r.clave] === 'error'" class="text-[11px] text-red-500 py-2">
                  No se pudieron cargar los productos.
                </p>
                <p v-else-if="!(catProductos[r.clave] || []).length" class="text-xs text-slate-500 dark:text-slate-400 py-2">
                  Sin productos para mostrar.
                </p>
                <button
                  v-for="p in (catProductos[r.clave] || [])"
                  :key="p.id"
                  type="button"
                  class="w-full flex items-center gap-3 px-2 py-1.5 rounded-lg text-left hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors group"
                  @click="irAProducto(p)"
                >
                  <span class="flex-1 min-w-0">
                    <span class="block text-xs font-medium text-slate-700 dark:text-slate-200 truncate">
                      {{ p.nombre }}
                    </span>
                    <span class="block text-xs text-slate-500 dark:text-slate-400 truncate">
                      {{ p.categoria }}
                      <i
                        v-if="p.items_sin_costo > 0"
                        class="fa-solid fa-circle-exclamation text-amber-500 ml-1"
                        :title="`${p.items_sin_costo} venta(s) sin costo cargado`"
                      ></i>
                    </span>
                  </span>
                  <span class="text-[10px] text-slate-500 dark:text-slate-400 shrink-0">
                    {{ p.cantidad }} u
                  </span>
                  <span class="text-xs font-semibold text-slate-800 dark:text-slate-100 shrink-0 w-20 text-right">
                    {{ fmtMetrica(p) }}
                  </span>
                  <i class="fa-solid fa-pen text-[9px] text-slate-300 dark:text-slate-600 group-hover:text-brand-500 transition-colors shrink-0"></i>
                </button>
              </template>
            </div>
          </div>
        </div>
        <p v-if="catData?.categorias?.some((r) => r.clave === 'otras')" class="text-xs text-slate-500 dark:text-slate-400 pt-1 px-3">
          {{ catData.cantidad_categorias }} categorías con ventas; las últimas están agrupadas en "Otras".
        </p>
      </div>
    </BaseCard>

    <!-- Lists -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <BaseCard padding="lg">
        <div class="flex items-center justify-between mb-4">
          <h2 class="titulo flex items-center gap-2">
            Más vendidos del mes
          </h2>
        </div>
        <div v-if="!data" class="space-y-3">
          <BaseSkeleton v-for="n in 3" :key="n" class="h-10 rounded-lg" />
        </div>
        <div v-else-if="(data?.top_productos_mes || []).length" class="space-y-2">
          <div
            v-for="(p, idx) in (data?.top_productos_mes || [])"
            :key="p.id"
            class="flex items-center gap-3 p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl text-sm transition-colors hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <span class="w-6 h-6 flex items-center justify-center rounded-lg bg-white dark:bg-slate-700 text-xs font-bold text-slate-500 dark:text-slate-300 shadow-sm">{{ idx + 1 }}</span>
            <span class="flex-1 font-medium text-slate-800 dark:text-slate-100 truncate">{{ p.nombre }}</span>
            <span class="text-xs text-slate-500 dark:text-slate-400">{{ p.cantidad_vendida }} u</span>
            <span class="font-semibold text-emerald-600 dark:text-emerald-400">{{ fc(p.total_vendido) }}</span>
          </div>
        </div>
        <EmptyState v-else icon="fa-cart-arrow-down" title="Sin ventas este mes" text="Aún no hay productos destacados." compact />
      </BaseCard>

      <BaseCard padding="lg">
        <div class="flex items-center justify-between mb-4">
          <h2 class="titulo flex items-center gap-2">
            Falta de stock
          </h2>
        </div>
        <div v-if="!data" class="space-y-3">
          <BaseSkeleton v-for="n in 3" :key="n" class="h-10 rounded-lg" />
        </div>
        <div v-else-if="(data?.stock_critico || []).length || (data?.sin_stock || []).length" class="space-y-4">
          <div v-if="(data?.stock_critico || []).length">
            <p class="text-xs font-semibold text-red-500 mb-2">Críticos (bajo mínimo)</p>
            <button v-for="p in data?.stock_critico" :key="'c'+p.id" type="button" class="w-full text-left gap-3 hover:brightness-95 dark:hover:brightness-125 transition flex justify-between text-sm p-3 bg-red-50 dark:bg-red-900/20 rounded-xl mb-2" @click="irAProducto(p)">
              <span class="font-medium truncate flex-1 text-slate-800 dark:text-slate-100">{{ p.nombre }}</span>
              <span class="font-semibold text-red-600 dark:text-red-300">{{ p.stock_actual }} / {{ p.stock_minimo }}</span>
            </button>
          </div>
          <div v-if="(data?.sin_stock || []).length">
            <p class="text-xs font-semibold text-slate-500 dark:text-slate-400 mb-2">Sin stock</p>
            <button v-for="p in data?.sin_stock" :key="'s'+p.id" type="button" class="w-full text-left gap-3 hover:brightness-95 dark:hover:brightness-125 transition flex justify-between text-sm p-3 bg-slate-100 dark:bg-slate-800 rounded-xl mb-2" @click="irAProducto(p)">
              <span class="font-medium truncate flex-1 text-slate-800 dark:text-slate-100">{{ p.nombre }}</span>
              <span class="text-slate-500 dark:text-slate-400">{{ p.codigo_barras }}</span>
            </button>
          </div>
        </div>
        <EmptyState v-else icon="fa-check-circle" title="Todo en orden" text="No hay alertas de stock activas." compact />
      </BaseCard>
    </div>

    <!-- Qué comprar: stock real cruzado con el ritmo de venta -->
    <BaseCard padding="lg">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <h2 class="titulo flex items-center gap-2">
          Se agota pronto
          <span v-if="velData?.total_criticos" class="text-[10px] font-bold text-red-500 bg-red-50 dark:bg-red-900/30 px-1.5 py-0.5 rounded-full">
            {{ velData.total_criticos }}
          </span>
        </h2>
        <div class="flex items-center gap-2">
          <label class="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
            <input v-model="velTodos" type="checkbox" class="rounded border-slate-300" @change="loadVelocidad" />
            ver todos
          </label>
          <select
            :value="velDias"
            aria-label="Ritmo de venta"
            class="selector"
            @change="cambiar({ ritmo: $event.target.value })"
          >
            <option :value="7">Ritmo 7 días</option>
            <option :value="30">Ritmo 30 días</option>
            <option :value="90">Ritmo 90 días</option>
          </select>
        </div>
      </div>

      <div v-if="velLoading && !velData" class="space-y-2">
        <BaseSkeleton v-for="n in 4" :key="n" class="h-11 rounded-lg" />
      </div>
      <template v-else-if="velData?.productos?.length">
        <div class="space-y-2">
          <div
            v-for="p in velData.productos"
            :key="p.id"
            class="flex items-center justify-between gap-3 p-3 rounded-xl border"
            :class="p.urgente
              ? 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800/50'
              : 'bg-slate-50 dark:bg-slate-800/50 border-slate-100 dark:border-slate-700'"
          >
            <div class="min-w-0 flex-1">
              <p class="text-sm font-semibold text-slate-800 dark:text-slate-100 truncate">{{ p.nombre }}</p>
              <p class="text-[11px] text-slate-500 dark:text-slate-400">
                quedan {{ p.stock_actual }} &middot; vende {{ p.por_dia }}/día
                <span v-if="p.stock_minimo > 0"> &middot; mínimo {{ p.stock_minimo }}</span>
              </p>
            </div>
            <span
              class="text-xs font-bold shrink-0"
              :class="p.urgente ? 'text-red-600 dark:text-red-300' : 'text-amber-600 dark:text-amber-300'"
            >
              {{ diasLegibles(p.dias_stock) }}
            </span>
            <BaseButton size="xs" variant="ghost" :aria-label="`Editar ${p.nombre}`" @click="irAProducto(p)">
              <i class="fa-solid fa-pen"></i>
            </BaseButton>
          </div>
        </div>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-3">
          Calculado con las ventas de los últimos {{ velData.dias }} días.
        </p>
      </template>
      <EmptyState
        v-else-if="!velData"
        icon="fa-triangle-exclamation"
        title="No se pudo cargar"
        text="El resto de la pantalla está al día."
        action-text="Reintentar"
        compact
        @action="loadVelocidad"
      />
      <EmptyState
        v-else
        icon="fa-check-circle"
        title="Nada se está agotando"
        :text="velTodos
          ? 'No hay productos activos en el catálogo.'
          : `Ningún producto baja de 7 días de stock con el ritmo de los últimos ${velData?.dias || velDias} días.`"
        compact
      />
    </BaseCard>

    <!-- Calidad de datos: lo que hace que los números de arriba mientan -->
    <div ref="seccionDatos" class="scroll-mt-20">
    <BaseCard padding="lg">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <h2 class="titulo flex items-center gap-2">
          Datos a corregir
        </h2>
        <select
          :value="sucioPeriodo"
          aria-label="Período de los datos a corregir"
          class="selector"
          @change="cambiar({ datos: $event.target.value })"
        >
          <option value="hoy">Hoy</option>
          <option value="semana">Semana</option>
          <option value="mes">Mes</option>
          <option value="trimestre">Trimestre</option>
        </select>
      </div>

      <div v-if="sucioLoading && !sucioData" class="space-y-2">
        <BaseSkeleton v-for="n in 3" :key="n" class="h-10 rounded-lg" />
      </div>
      <template v-else-if="sucioData?.cantidad">
        <div class="flex items-center gap-3 p-3 mb-3 rounded-xl bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800/50">
          <i class="fa-solid fa-circle-info text-amber-500"></i>
          <p class="text-xs text-amber-800 dark:text-amber-200">
            <strong>{{ sucioData.cantidad }}</strong> producto{{ sucioData.cantidad === 1 ? '' : 's' }}
            con datos incompletos representa{{ sucioData.cantidad === 1 ? '' : 'n' }}
            <strong>{{ fc(sucioData.importe_afectado) }}</strong>
            ({{ num(sucioData.pct_afectado) }}% de lo vendido en el período).
          </p>
        </div>

        <button
          type="button"
          class="text-[11px] font-semibold text-brand-600 dark:text-brand-400 hover:underline mb-2"
          @click="suciosAbiertos = !suciosAbiertos"
        >
          {{ suciosAbiertos ? 'Ocultar' : 'Ver' }} el detalle
        </button>

        <div v-if="suciosAbiertos" class="space-y-3">
          <div v-if="sucioData.sin_costo.length">
            <p class="text-xs font-semibold text-red-500 mb-1.5">
              Sin costo cargado (margen inflado)
            </p>
            <div
              v-for="p in sucioData.sin_costo"
              :key="'c'+p.id"
              class="flex items-center justify-between gap-2 text-sm p-2.5 bg-red-50 dark:bg-red-900/20 rounded-lg mb-1.5"
            >
              <span class="font-medium truncate flex-1 text-slate-800 dark:text-slate-100">{{ p.nombre }}</span>
              <span class="text-xs text-red-600 dark:text-red-300 shrink-0">{{ fc(p.importe) }}</span>
              <BaseButton size="xs" variant="ghost" :aria-label="`Editar ${p.nombre}`" @click="irAProducto(p)"><i class="fa-solid fa-pen"></i></BaseButton>
            </div>
          </div>
          <div v-if="sucioData.sin_categoria.length">
            <p class="text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1.5">
              Sin categoría (no aparece en el gráfico)
            </p>
            <div
              v-for="p in sucioData.sin_categoria"
              :key="'s'+p.id"
              class="flex items-center justify-between gap-2 text-sm p-2.5 bg-slate-100 dark:bg-slate-800 rounded-lg mb-1.5"
            >
              <span class="font-medium truncate flex-1 text-slate-800 dark:text-slate-100">{{ p.nombre }}</span>
              <span class="text-xs text-slate-500 dark:text-slate-400 shrink-0">{{ fc(p.importe) }}</span>
              <BaseButton size="xs" variant="ghost" :aria-label="`Editar ${p.nombre}`" @click="irAProducto(p)"><i class="fa-solid fa-pen"></i></BaseButton>
            </div>
          </div>
        </div>
      </template>
      <EmptyState
        v-else-if="!sucioData"
        icon="fa-triangle-exclamation"
        title="No se pudo cargar"
        text="El resto de la pantalla está al día."
        action-text="Reintentar"
        compact
        @action="loadSucios"
      />
      <EmptyState
        v-else
        icon="fa-check-circle"
        title="Datos completos"
        text="Todos los productos vendidos en el período tienen costo y categoría."
        compact
      />
    </BaseCard>
    </div>
    </div>
    </Transition>
  </div>
</template>

<style scoped>
.tarjeta { @apply bg-white dark:bg-slate-900 rounded-xl border border-slate-200/70 dark:border-slate-700/70 p-5 sm:p-6; }
.titulo { @apply text-base font-semibold text-slate-900 dark:text-white; }
.fila-link { @apply w-full flex items-center gap-3 px-2 py-2 rounded-lg text-left hover:bg-slate-50 dark:hover:bg-slate-800/60 transition-colors; }
.selector { @apply text-xs font-semibold rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 px-2.5 py-2 max-w-[170px]; }
.barra-x { transition: width 600ms cubic-bezier(0.16, 1, 0.3, 1); }
</style>
