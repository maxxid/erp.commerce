<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toasts'
import api from '@/services/api'
import { formatCurrency as fc, formatDateTime, formatTimeShort, fechaLocalAR, esHoy } from '@/composables/useUtils'
import { useFiltrosUrl } from '@/composables/useFiltrosUrl'
import { confirmar } from '@/composables/useConfirmar'
import { MEDIOS_VENTA, etiquetaMedio } from '@/composables/mediosPago'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseTable from '@/components/ui/BaseTable.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'
import AnimatedNumber from '@/components/ui/AnimatedNumber.vue'
import PosSheet from '@/components/pos2/PosSheet.vue'
import VentaDetalle from '@/components/ventas/VentaDetalle.vue'
import TicketModal from '@/components/layout/TicketModal.vue'
import FacturaDetalleModal from '@/components/layout/FacturaDetalleModal.vue'

const auth = useAuthStore()
const toast = useToastStore()

const POR_PAGINA = 50
const ESTADOS = [
  { value: '', label: 'Todas' },
  { value: 'confirmada', label: 'Cobradas' },
  { value: 'pendiente', label: 'Sin cobrar' },
  { value: 'anulada', label: 'Anuladas' },
]
const FACTURAS = [
  { value: '', label: 'Factura: todas' },
  { value: 'sin_factura', label: 'Sin factura' },
  { value: 'pendiente', label: 'Con problemas' },
  { value: 'emitida', label: 'Emitida' },
]

// --- Filtros, en la dirección ---
const VACIOS = { desde: '', hasta: '', estado: '', medio: '', factura: '', q: '', pagina: '1' }
const { filtros, cambiar } = useFiltrosUrl({ ...VACIOS, venta: '' }, {
  estado: ESTADOS.map(e => e.value),
  medio: MEDIOS_VENTA.map(m => m.value),
  factura: FACTURAS.map(f => f.value),
})
const hayFiltros = computed(() => ['desde', 'hasta', 'estado', 'medio', 'factura', 'q'].some(k => filtros[k]))
const filtrar = cambios => cambiar({ ...cambios, pagina: '1' })
const clearFilters = () => { busqueda.value = ''; cambiar(VACIOS) }

function dia(corrido) {
  return fechaLocalAR(new Date(Date.now() - corrido * 86400000))
}
const periodos = computed(() => [
  { id: 'todo', label: 'Todo', desde: '', hasta: '' },
  { id: 'hoy', label: 'Hoy', desde: dia(0), hasta: dia(0) },
  { id: 'ayer', label: 'Ayer', desde: dia(1), hasta: dia(1) },
  { id: '7dias', label: '7 días', desde: dia(6), hasta: dia(0) },
  { id: 'mes', label: 'Este mes', desde: `${dia(0).slice(0, 8)}01`, hasta: dia(0) },
])
// El día 1 "Este mes" y "Hoy" son el mismo rango: se marca uno solo.
const periodoActual = computed(() => periodos.value.find(p => p.desde === filtros.desde && p.hasta === filtros.hasta)?.id)

// Se busca al dejar de escribir, no en cada tecla.
const busqueda = ref(filtros.q)
let esperaBusqueda = null
watch(busqueda, v => {
  clearTimeout(esperaBusqueda)
  const q = v.trim()
  if (q !== filtros.q) esperaBusqueda = setTimeout(() => filtrar({ q }), 300)
})
watch(() => filtros.q, q => { if (q !== busqueda.value.trim()) busqueda.value = q })

const parametros = computed(() => ({
  fecha_desde: filtros.desde,
  fecha_hasta: filtros.hasta,
  estado: filtros.estado,
  medio_pago: filtros.medio,
  factura: filtros.factura,
  buscar: filtros.q,
}))

// --- Lista ---
const sales = ref([])
const resumen = ref(null)
const loading = ref(true)
const errorCarga = ref('')
const pagina = computed(() => Math.max(1, parseInt(filtros.pagina) || 1))
const paginas = computed(() => Math.max(1, Math.ceil((resumen.value?.cantidad || 0) / POR_PAGINA)))
let pedido = 0

async function fetchVentas() {
  const este = ++pedido
  loading.value = true
  errorCarga.value = ''
  try {
    const [lista, totales] = await Promise.all([
      api.get('/api/ventas', { ...parametros.value, page: pagina.value, page_size: POR_PAGINA }),
      api.get('/api/ventas/resumen', parametros.value),
    ])
    if (este !== pedido) return // ya se pidió otra cosa: esta respuesta es vieja
    sales.value = lista || []
    resumen.value = totales
  } catch (e) {
    if (este !== pedido) return
    // Con otros filtros puestos, dejar las filas anteriores sería mostrar un resultado falso.
    sales.value = []
    resumen.value = null
    errorCarga.value = e?.status === 400 ? e.message : 'No se pudieron traer las ventas.'
  } finally {
    if (este === pedido) loading.value = false
  }
}

watch(() => [JSON.stringify(parametros.value), pagina.value], fetchVentas)
onMounted(fetchVentas)
onUnmounted(() => clearTimeout(esperaBusqueda))

const exportando = ref(false)
async function exportarExcel() {
  exportando.value = true
  try {
    const blob = await api.request('GET', '/api/ventas/exportar', null, parametros.value, { responseType: 'blob' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `ventas_${filtros.desde || 'todas'}_${filtros.hasta || ''}.xlsx`.replace(/_+(?=\.xlsx$)/, '')
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    toast.success('Exportación descargada')
  } catch (e) {
    toast.error(e?.message || 'No se pudo exportar')
  } finally {
    exportando.value = false
  }
}

// --- Detalle ---
// Al costado en escritorio, sin tapar la lista; desde abajo en pantallas chicas.
const consultaAncho = window.matchMedia('(min-width: 1200px)')
const ancho = ref(consultaAncho.matches)
const alCambiarAncho = e => { ancho.value = e.matches }
consultaAncho.addEventListener('change', alCambiarAncho)
onUnmounted(() => consultaAncho.removeEventListener('change', alCambiarAncho))

const elegidaId = computed(() => Number(filtros.venta) || null)
const elegida = ref(null)
watch([elegidaId, sales], async ([id]) => {
  if (!id) { elegida.value = null; return }
  const enLista = sales.value.find(v => v.id === id)
  if (enLista) { elegida.value = enLista; return }
  if (loading.value) return
  // Llegó por un enlace, o quedó fuera de los filtros.
  try {
    const v = await api.get(`/api/ventas/${id}`)
    if (elegidaId.value === id) elegida.value = v
  } catch {
    if (elegidaId.value !== id) return
    toast.error(`No se encontró la venta #${id}`)
    cerrarDetalle()
  }
}, { immediate: true })

function abrirDetalle(row) {
  if (elegidaId.value === row.id) return cerrarDetalle()
  // Solo la primera suma un paso atrás: si no, "atrás" recorrería todas las que se miraron.
  cambiar({ venta: String(row.id) }, { historial: !elegidaId.value })
}
function cerrarDetalle() {
  const id = elegidaId.value
  cambiar({ venta: '' })
  requestAnimationFrame(() => {
    if (document.activeElement === document.body) document.querySelector(`[data-venta="${id}"]`)?.focus({ preventScroll: true })
  })
}
// Las ventanas de arriba (ticket, factura, confirmaciones) se quedan con su propio Escape.
// En captura: si no, el ticket ya se cerró cuando llega acá y se cerrarían los dos.
function alTeclear(e) {
  if (e.key !== 'Escape' || !elegidaId.value || !ancho.value) return
  if (showTicket.value || showFacturaDetalle.value || correccionTarget.value || e.target.closest?.('[role="dialog"], [role="alertdialog"]')) return
  cerrarDetalle()
}
onMounted(() => window.addEventListener('keydown', alTeclear, true))
onUnmounted(() => window.removeEventListener('keydown', alTeclear, true))

const columnas = computed(() => {
  const panel = ancho.value && elegidaId.value
  return [
    { key: 'id', label: 'Ticket' },
    { key: 'fecha', label: 'Fecha' },
    ...(panel ? [] : [{ key: 'cliente_nombre', label: 'Cliente' }]),
    { key: 'medio_pago', label: 'Medio' },
    ...(ancho.value && !panel ? [{ key: 'factura', label: 'Factura' }] : []),
    ...(panel ? [] : [{ key: 'estado', label: 'Estado' }]),
    { key: 'total', label: 'Total', align: 'right' },
  ]
})
const claseFila = row => [
  'cursor-pointer',
  row.id === elegidaId.value ? '!bg-brand-50 dark:!bg-brand-900/20' : '',
  row.estado === 'anulada' ? 'opacity-60' : '',
]
const ESTADO = {
  confirmada: { variante: 'success', texto: 'Cobrada' },
  pendiente: { variante: 'warning', texto: 'Sin cobrar' },
  anulada: { variante: 'danger', texto: 'Anulada' },
}

// --- Ticket ---
const showTicket = ref(false)
const ticketData = ref({ items: [] })
function verTicket(row) {
  ticketData.value = {
    items: (row.items || []).map(i => ({ ...i, nombre: i.producto_nombre || 'Producto borrado' })),
    numero: row.numero || `#${row.id}`,
    fecha: formatDateTime(row.fecha),
    total: row.total || 0,
    descuento: row.descuento || 0,
    medio_pago: etiquetaMedio(row.medio_pago),
    cliente: row.cliente_nombre || '',
    sucursal: 'Sucursal Principal',
  }
  showTicket.value = true
}

// --- Factura ---
const ocupada = ref('')
const showFacturaDetalle = ref(false)
const detalleFactura = ref(null)
const detalleVenta = ref(null)

async function emitirFactura(venta) {
  if (!venta) return
  ocupada.value = 'facturar'
  try {
    const res = await api.post(`/api/facturacion/facturas/${venta.id}/emitir`, {})
    if (res?.estado === 'rechazada') toast.error(`Factura rechazada: ${res.error_message || 'verificar cert/key AFIP'}`)
    else toast.success(res?.cae ? `Factura emitida CAE: ${res.cae}` : 'Factura pendiente')
    await fetchVentas()
    await abrirDetalleFactura(venta)
  } catch (e) {
    toast.error(e?.message || 'Error al emitir factura')
  } finally {
    ocupada.value = ''
  }
}

const emisorConfig = ref({})
async function fetchEmisorConfig() {
  try {
    const data = await api.get('/api/config/ajustes')
    if (data) {
      emisorConfig.value = {
        nombre: data.empresa_nombre?.valor || '',
        domicilio: data.empresa_domicilio?.valor || '',
        condicion_iva: data.empresa_condicion_iva?.valor || 'responsable_inscripto',
        ingresos_brutos: data.empresa_ingresos_brutos?.valor || '',
        fecha_inicio: data.empresa_fecha_inicio?.valor || '',
        cuit: data.afip_cuit?.valor || ''
      }
    }
  } catch { /* ignore */ }
}

async function abrirDetalleFactura(venta) {
  try {
    const [factura] = await Promise.all([
      api.get(`/api/facturacion/facturas/${venta.id}`),
      emisorConfig.value.cuit ? null : fetchEmisorConfig(),
    ])
    detalleVenta.value = venta
    detalleFactura.value = factura
    showFacturaDetalle.value = true
  } catch (e) {
    toast.error(e?.message || 'No se pudo abrir la factura')
  }
}

// --- Anular y cobrar ---
async function confirmAnular(venta) {
  const si = await confirmar({
    titulo: `¿Anular la venta #${venta.id}?`,
    texto: 'La mercadería vuelve al stock y el dinero se descuenta de la caja. No se puede deshacer.',
    detalle: [{ etiqueta: etiquetaMedio(venta.medio_pago), valor: fc(venta.total) }],
    aceptar: 'Anular venta',
    peligro: true,
  })
  if (si) await executeAnular(venta)
}

async function executeAnular(venta) {
  ocupada.value = 'anular'
  try {
    await api.put(`/api/ventas/${venta.id}/anular`, {})
    toast.info(`Venta #${venta.id} anulada`)
    await refrescar(venta.id)
  } catch (e) {
    toast.error(e?.message || 'No se pudo anular la venta')
  } finally {
    ocupada.value = ''
  }
}

async function confirmPendiente(venta) {
  const si = await confirmar({
    titulo: `¿Cobrar la venta #${venta.id} en efectivo?`,
    texto: 'Se descuenta el stock y el importe entra a la caja como efectivo. Si pagaron de otra forma, después podés corregir el medio.',
    detalle: [{ etiqueta: 'Total', valor: fc(venta.total) }],
    aceptar: 'Cobrar en efectivo',
  })
  if (!si) return
  ocupada.value = 'confirmar'
  try {
    // El descuento va tal cual quedó en la venta: con 0 se perdería.
    await api.put(`/api/ventas/${venta.id}/confirmar`, { medio_pago: 'efectivo', efectivo_pagado: 0, descuento: venta.descuento || 0 })
    toast.success(`Venta #${venta.id} cobrada`)
    await refrescar(venta.id)
  } catch (e) {
    toast.error(e?.message || 'Error al cobrar la venta')
  } finally {
    ocupada.value = ''
  }
}

// Tras un cambio la venta puede dejar de cumplir los filtros: el panel la sigue mostrando al día.
async function refrescar(id) {
  await fetchVentas()
  if (elegidaId.value !== id || sales.value.some(v => v.id === id)) return
  const v = await api.get(`/api/ventas/${id}`).catch(() => null)
  if (v && elegidaId.value === id) elegida.value = v
}

// --- Corregir el medio ---
const correccionTarget = ref(null)
const medioPropuesto = ref('')
const corrigiendo = ref(false)

// Corregir el medio de pago de una venta que ya se cobró (la cliente dijo
// SmartPoint, no pudo y terminó en transferencia). El backend mueve los
// ingresos que esa venta dejó en caja al medio nuevo, marca la venta con
// `modificada_en` y deja el evento en pendientes de Auditoría.
function abrirCorreccion(row) {
  correccionTarget.value = row
  medioPropuesto.value = ''
}

async function ejecutarCorreccion() {
  const venta = correccionTarget.value
  if (!venta || !medioPropuesto.value) return
  corrigiendo.value = true
  try {
    await api.put(`/api/ventas/${venta.id}/medio-pago`, { medio_pago: medioPropuesto.value })
    toast.success(`Venta #${venta.id}: medio de pago corregido a ${etiquetaMedio(medioPropuesto.value)}`)
    correccionTarget.value = null
    await refrescar(venta.id)
  } catch (e) {
    toast.error(e?.message || 'No se pudo corregir el medio de pago')
  } finally {
    corrigiendo.value = false
  }
}

// Los mismos roles que exige el servidor. Anular y corregir quedan a la vista de todos:
// el dueño puede darle ese permiso a cualquiera y acá no se sabe quién lo tiene.
const puedeFacturar = computed(() => auth.isEncargado)
const puedeCobrar = computed(() => auth.isAdmin || auth.isCajero)
const accionesDetalle = {
  ticket: () => verTicket(elegida.value),
  factura: () => abrirDetalleFactura(elegida.value),
  facturar: () => emitirFactura(elegida.value),
  corregir: () => abrirCorreccion(elegida.value),
  anular: () => confirmAnular(elegida.value),
  confirmar: () => confirmPendiente(elegida.value),
}
</script>

<template>
  <div class="space-y-5">
    <!-- Totales de lo filtrado -->
    <div class="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <div role="status">
        <BaseSkeleton v-if="!resumen && loading" class="h-10 w-52" />
        <template v-else-if="resumen">
          <p class="text-3xl font-bold leading-none text-slate-900 dark:text-white">
            <AnimatedNumber :value="resumen.importe" prefix="$ " />
          </p>
          <p class="mt-2 text-sm text-slate-500 dark:text-slate-400">
            {{ resumen.cobradas.toLocaleString('es-AR') }} {{ resumen.cobradas === 1 ? 'venta cobrada' : 'ventas cobradas' }}<template v-if="resumen.pendientes">, {{ resumen.pendientes }} sin cobrar</template><template v-if="resumen.anuladas">, {{ resumen.anuladas }} {{ resumen.anuladas === 1 ? 'anulada' : 'anuladas' }}</template>
          </p>
        </template>
      </div>
      <div class="flex items-center gap-2">
        <BaseButton variant="secondary" size="sm" :loading="loading && !!resumen" @click="fetchVentas">
          <i class="fa-solid fa-arrows-rotate"></i> Actualizar
        </BaseButton>
        <BaseButton variant="secondary" size="sm" :loading="exportando" @click="exportarExcel">
          <i class="fa-solid fa-file-excel"></i> Exportar
        </BaseButton>
      </div>
    </div>

    <!-- Filtros -->
    <div class="space-y-3">
      <div class="flex flex-wrap items-center gap-3">
        <div class="flex flex-wrap items-center gap-1 p-1 bg-slate-100 dark:bg-slate-800 rounded-xl" role="group" aria-label="Período">
          <button
            v-for="p in periodos"
            :key="p.id"
            type="button"
            class="px-3 py-2 md:py-1.5 rounded-lg text-xs font-semibold transition-colors"
            :class="periodoActual === p.id ? 'bg-white dark:bg-slate-700 text-brand-700 dark:text-brand-300 shadow-sm' : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'"
            :aria-pressed="periodoActual === p.id"
            @click="filtrar({ desde: p.desde, hasta: p.hasta })"
          >{{ p.label }}</button>
        </div>
        <div class="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
          <input :value="filtros.desde" :max="filtros.hasta || undefined" type="date" aria-label="Desde" class="campo" @change="filtrar({ desde: $event.target.value })">
          <span>a</span>
          <input :value="filtros.hasta" :min="filtros.desde || undefined" type="date" aria-label="Hasta" class="campo" @change="filtrar({ hasta: $event.target.value })">
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <div class="relative w-full sm:w-64">
          <i class="fa-solid fa-search absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 text-xs"></i>
          <input v-model="busqueda" type="search" aria-label="Buscar venta" placeholder="Ticket, cliente, CUIT o importe" class="campo w-full !pl-8">
        </div>
        <select :value="filtros.estado" aria-label="Estado" class="campo flex-1 sm:flex-none" @change="filtrar({ estado: $event.target.value })">
          <option v-for="e in ESTADOS" :key="e.value" :value="e.value">{{ e.value ? e.label : 'Estado: todos' }}</option>
        </select>
        <select :value="filtros.medio" aria-label="Medio de pago" class="campo flex-1 sm:flex-none" @change="filtrar({ medio: $event.target.value })">
          <option value="">Medio: todos</option>
          <option v-for="m in MEDIOS_VENTA" :key="m.value" :value="m.value">{{ m.label }}</option>
        </select>
        <select :value="filtros.factura" aria-label="Factura" class="campo flex-1 sm:flex-none" @change="filtrar({ factura: $event.target.value })">
          <option v-for="f in FACTURAS" :key="f.value" :value="f.value">{{ f.label }}</option>
        </select>
        <button v-if="hayFiltros" type="button" class="px-3 py-2 text-xs font-semibold text-brand-700 dark:text-brand-300 hover:underline" @click="clearFilters">Limpiar filtros</button>
      </div>
    </div>

    <div class="flex items-start gap-5">
      <div class="flex-1 min-w-0">
        <BaseTable
          :columns="columnas"
          :rows="sales"
          :loading="loading"
          :error="errorCarga"
          :filtrado="hayFiltros"
          :row-class="claseFila"
          :skeleton-rows="8"
          empty-title="Todavía no hay ventas"
          empty-text="Las ventas que cobres en el POS aparecen acá."
          empty-icon="fa-receipt"
          @reintentar="fetchVentas"
          @limpiar-filtros="clearFilters"
          @row-click="abrirDetalle"
        >
          <template #id="{ row }">
            <button
              type="button"
              :data-venta="row.id"
              :aria-expanded="row.id === elegidaId"
              :aria-label="`Ver venta ${row.id}`"
              class="font-semibold text-slate-900 dark:text-white tabular-nums hover:text-brand-700 dark:hover:text-brand-300 py-1"
              @click.stop="abrirDetalle(row)"
            >#{{ row.id }}</button>
          </template>
          <template #fecha="{ row }">
            <span class="tabular-nums whitespace-nowrap">{{ esHoy(row.fecha) ? `Hoy ${formatTimeShort(row.fecha)}` : formatDateTime(row.fecha) }}</span>
          </template>
          <template #cliente_nombre="{ row }">{{ row.cliente_nombre || row.comprador_cuit || 'Consumidor final' }}</template>
          <template #medio_pago="{ row }">
            {{ row.estado === 'pendiente' ? 'Sin cobrar' : etiquetaMedio(row.medio_pago) }}
            <span
              v-if="row.modificada_en"
              class="ml-1 inline-flex px-1.5 py-0.5 rounded text-[11px] font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300"
              title="Medio de pago corregido después de cobrada. Quién lo hizo y cuándo: Auditoría."
            >corregida</span>
          </template>
          <template #factura="{ row }">
            <span v-if="row.factura?.estado === 'emitida'" class="text-emerald-700 dark:text-emerald-400"><i class="fa-solid fa-circle-check mr-1"></i>Emitida</span>
            <span v-else-if="row.factura" class="text-amber-700 dark:text-amber-300"><i class="fa-solid fa-triangle-exclamation mr-1"></i>{{ row.factura.estado }}</span>
            <span v-else class="text-slate-400 dark:text-slate-500">{{ row.estado === 'confirmada' ? 'Sin factura' : '—' }}</span>
          </template>
          <template #estado="{ row }">
            <BaseBadge :variant="ESTADO[row.estado]?.variante || 'default'" size="xs" class="whitespace-nowrap">{{ ESTADO[row.estado]?.texto || row.estado }}</BaseBadge>
          </template>
          <template #total="{ row }">
            <span class="font-semibold tabular-nums whitespace-nowrap text-slate-900 dark:text-white" :class="{ 'line-through': row.estado === 'anulada' }">{{ fc(row.total) }}</span>
          </template>
        </BaseTable>

        <nav v-if="resumen?.cantidad" class="mt-3 flex items-center justify-between gap-3 text-sm text-slate-500 dark:text-slate-400" aria-label="Páginas">
          <span v-if="sales.length">{{ (pagina - 1) * POR_PAGINA + 1 }} a {{ (pagina - 1) * POR_PAGINA + sales.length }} de {{ resumen.cantidad.toLocaleString('es-AR') }}</span>
          <span v-else>Esta página no existe</span>
          <div v-if="paginas > 1 || pagina > 1" class="flex gap-2">
            <BaseButton variant="secondary" size="sm" :disabled="pagina <= 1" @click="cambiar({ pagina: String(Math.min(pagina - 1, paginas)) })">Anterior</BaseButton>
            <BaseButton variant="secondary" size="sm" :disabled="pagina >= paginas" @click="cambiar({ pagina: String(pagina + 1) })">Siguiente</BaseButton>
          </div>
        </nav>
      </div>

      <Transition name="costado">
        <aside
          v-if="ancho && elegidaId"
          class="sticky top-20 w-[380px] shrink-0 max-h-[calc(100dvh-6rem)] flex flex-col rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-lg overflow-hidden"
          :aria-label="`Venta ${elegidaId}`"
        >
          <header class="shrink-0 flex items-center justify-between pl-5 pr-3 pt-3 pb-1">
            <h2 class="text-base font-semibold">Venta #{{ elegidaId }}</h2>
            <button type="button" aria-label="Cerrar detalle" class="w-9 h-9 rounded-lg flex items-center justify-center text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors" @click="cerrarDetalle">
              <i class="fa-solid fa-xmark"></i>
            </button>
          </header>
          <div class="overflow-y-auto min-h-0">
            <Transition name="cambio" mode="out-in">
              <VentaDetalle v-if="elegida" :key="elegida.id" :venta="elegida" :ocupada="ocupada" :puede-facturar="puedeFacturar" :puede-cobrar="puedeCobrar" v-on="accionesDetalle" />
              <div v-else class="p-5 space-y-3"><BaseSkeleton v-for="n in 5" :key="n" class="h-8" /></div>
            </Transition>
          </div>
        </aside>
      </Transition>
    </div>

    <PosSheet :model-value="!ancho && !!elegidaId" :titulo="`Venta #${elegidaId || ''}`" @update:model-value="cerrarDetalle">
      <VentaDetalle v-if="elegida" :venta="elegida" :ocupada="ocupada" :puede-facturar="puedeFacturar" :puede-cobrar="puedeCobrar" v-on="accionesDetalle" />
    </PosSheet>

    <BaseModal :model-value="!!correccionTarget" @update:model-value="correccionTarget = null" title="Corregir medio de pago" size="sm">
      <div v-if="correccionTarget">
        <div class="flex items-center gap-3 mb-5">
          <div class="w-10 h-10 rounded-xl bg-blue-50 dark:bg-blue-900/30 flex items-center justify-center text-blue-600 dark:text-blue-300 shrink-0">
            <i class="fa-solid fa-money-bill-transfer"></i>
          </div>
          <div class="text-xs text-slate-600 dark:text-slate-300 leading-5">
            Venta <strong class="text-slate-900 dark:text-white">#{{ correccionTarget.id }}</strong>
            · {{ fc(correccionTarget.total) }}<br />
            Pagó con <strong class="text-slate-900 dark:text-white">{{ etiquetaMedio(correccionTarget.medio_pago) }}</strong>
          </div>
        </div>

        <p class="text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase mb-2">Pasó a pagar con</p>
        <div class="grid grid-cols-3 gap-2 mb-4">
          <button
            v-for="medio in MEDIOS_VENTA.filter(m => m.value !== correccionTarget.medio_pago)"
            :key="medio.value"
            type="button"
            :aria-pressed="medioPropuesto === medio.value"
            class="px-2 py-2 min-h-[44px] rounded-lg text-xs font-semibold transition border"
            :class="medioPropuesto === medio.value
              ? 'bg-blue-600 border-blue-600 text-white'
              : 'bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:border-blue-400'"
            @click="medioPropuesto = medio.value"
          >
            {{ medio.label }}
          </button>
        </div>

        <p class="text-[11px] text-slate-500 dark:text-slate-400 mb-5">
          El dinero queda anotado en caja bajo ese medio y la venta se marca como
          corregida. El cambio queda en <strong>Auditoría</strong> como pendiente
          de revisión. No se toca la mercadería ni el stock.
        </p>

        <div class="flex gap-3">
          <BaseButton variant="secondary" class="flex-1" @click="correccionTarget = null">Cancelar</BaseButton>
          <BaseButton
            variant="primary"
            class="flex-1"
            :disabled="!medioPropuesto"
            :loading="corrigiendo"
            @click="ejecutarCorreccion"
          >
            <i class="fa-solid fa-check"></i> Corregir
          </BaseButton>
        </div>
      </div>
    </BaseModal>

    <TicketModal :show="showTicket" :ticket="ticketData" @close="showTicket = false" />

    <FacturaDetalleModal
      :show="showFacturaDetalle"
      :factura="detalleFactura"
      :venta="detalleVenta"
      :emisor="emisorConfig"
      @close="showFacturaDetalle = false"
      @reemitir="emitirFactura(detalleVenta)"
    />
  </div>
</template>

<style scoped>
.campo { @apply px-3 py-2 min-h-[40px] md:min-h-[36px] text-xs border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200; }
.costado-enter-active { transition: opacity 200ms ease-out, transform 320ms cubic-bezier(0.16, 1, 0.3, 1); }
.costado-leave-active { transition: opacity 120ms ease-in; }
.costado-enter-from { opacity: 0; transform: translateX(24px); }
.costado-leave-to { opacity: 0; }
.cambio-enter-active { transition: opacity 180ms ease-out, transform 220ms cubic-bezier(0.16, 1, 0.3, 1); }
.cambio-leave-active { transition: opacity 80ms ease-in; }
.cambio-enter-from { opacity: 0; transform: translateY(8px); }
.cambio-leave-to { opacity: 0; }
</style>
