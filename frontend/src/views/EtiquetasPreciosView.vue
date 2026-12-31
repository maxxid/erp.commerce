<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { useToastStore } from '@/stores/toasts'
import { confirmar } from '@/composables/useConfirmar'
import { formatCurrency as fc, formatDateShort, formatDateTime } from '@/composables/useUtils'
import api from '@/services/api'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseTable from '@/components/ui/BaseTable.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseSelect from '@/components/ui/BaseSelect.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PendientesImpresion from '@/components/etiquetas/PendientesImpresion.vue'
import TarjetaImpresion from '@/components/etiquetas/TarjetaImpresion.vue'

const toast = useToastStore()

const hoy = new Date()
const hace30 = new Date()
hace30.setDate(hoy.getDate() - 30)

function fechaISO(d) {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

const vista = ref('pendientes')

const filtros = reactive({
  desde: fechaISO(hace30),
  hasta: fechaISO(hoy),
  incluir_cambios_precio: true,
  incluir_nuevos: true,
  solo_con_stock: false,
  categoria_id: null,
  sector_id: null,
  orden: 'fecha_desc',
  agrupar: true,
})

const presetActivo = ref('30d')
const presets = [
  { key: 'hoy', label: 'Hoy', dias: 0 },
  { key: '7d', label: '7 días', dias: 6 },
  { key: '30d', label: '30 días', dias: 29 },
  { key: '90d', label: '90 días', dias: 89 },
]

function aplicarPreset(key) {
  presetActivo.value = key
  const p = presets.find(x => x.key === key)
  if (!p) return
  const d = new Date()
  filtros.hasta = fechaISO(d)
  d.setDate(d.getDate() - p.dias)
  filtros.desde = fechaISO(d)
  cargarPreview()
}

function onFechaChange() {
  presetActivo.value = null
}

const ordenOptions = [
  { value: 'fecha_desc', label: 'Más recientes' },
  { value: 'fecha_asc', label: 'Más antiguos' },
  { value: 'nombre', label: 'Nombre (A-Z)' },
  { value: 'precio_asc', label: 'Precio (menor a mayor)' },
  { value: 'precio_desc', label: 'Precio (mayor a menor)' },
  { value: 'categoria', label: 'Categoría' },
  { value: 'sector', label: 'Sector (ubicación)' },
]

const tamano = ref('70x35')
const borderless = ref(false)
const modelo = ref('completa')
const ofertasAuto = ref(localStorage.getItem('apex-etiquetas-ofertas-auto') !== '0')
watch(ofertasAuto, v => localStorage.setItem('apex-etiquetas-ofertas-auto', v ? '1' : '0'))

const categorias = ref([])
const sectores = ref([])
const productos = ref([])
const historial = ref([])
const loading = ref(false)
const catalogoCargado = ref(false)
const errorCatalogo = ref('')
const generando = ref(false)
const marcando = ref(false)
const showHistorial = ref(false)
const sectorAsignar = ref(undefined)
const asignandoSector = ref(false)
const confirmandoDesagrupar = ref(false)

const descripcionesEditadas = ref({})
const selectedProductos = ref(new Set())

const busqueda = ref('')
const soloSinSector = ref(false)
const ocultarAgrupados = ref(false)
const soloSeleccionados = ref(false)
const soloOferta = ref(false)

const normalizeStr = v => {
  const s = String(v ?? '').toLowerCase()
  return s === 'null' || s === 'undefined' ? '' : s.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
}

const estaAgrupado = p => !!(p.es_grupo || p.grupo)

function marcaDeFila(row) {
  if (row.marca) return row.marca
  const marcas = [...new Set((row.variantes || []).map(v => v.marca).filter(Boolean))]
  return marcas.join(', ')
}

const productosFiltrados = computed(() => {
  if (soloSeleccionados.value) return productos.value.filter(p => selectedProductos.value.has(p.id))
  let lista = productos.value
  if (soloSinSector.value) lista = lista.filter(p => !p.sector_id)
  if (ocultarAgrupados.value) lista = lista.filter(p => !estaAgrupado(p))
  if (soloOferta.value) lista = lista.filter(p => p.precio_oferta)
  const q = normalizeStr(busqueda.value).trim()
  if (q) {
    lista = lista.filter(p =>
      normalizeStr(p.nombre).includes(q)
      || normalizeStr(p.marca).includes(q)
      || normalizeStr(p.codigo_barras).includes(q)
      || normalizeStr(p.categoria_nombre).includes(q)
      || normalizeStr(p.grupo).includes(q)
      || (p.variantes || []).some(v =>
        normalizeStr(v.nombre).includes(q)
        || normalizeStr(v.marca).includes(q)
        || normalizeStr(v.codigo_barras).includes(q))
    )
  }
  return lista
})

const agrupadosCount = computed(() => productos.value.filter(estaAgrupado).length)
const sinSectorCount = computed(() => productos.value.filter(p => !p.sector_id).length)
const enOfertaCount = computed(() => productos.value.filter(p => p.precio_oferta).length)

watch(productos, (lista) => {
  const existentes = new Set(lista.map(p => p.id))
  for (const id of [...selectedProductos.value]) {
    if (!existentes.has(id)) selectedProductos.value.delete(id)
  }
})

watch(() => selectedProductos.value.size, (n) => {
  if (n === 0) soloSeleccionados.value = false
})

const fueraDeVistaCount = computed(() => {
  const visibles = new Set(productosFiltrados.value.map(p => p.id))
  let n = 0
  for (const id of selectedProductos.value) {
    if (!visibles.has(id)) n++
  }
  return n
})

const tableColumns = [
  { key: 'select', label: '', width: 'w-9', align: 'center', mobile: false },
  { key: 'nombre', label: 'Producto', sortable: true },
  { key: 'motivo', label: 'Motivo', width: 'w-28', mobile: false },
  { key: 'sector_nombre', label: 'Sector', width: 'w-[136px]', sortable: true },
  { key: 'descripcion', label: 'Descripción', width: 'w-36' },
  { key: 'precio', label: 'Precio', align: 'right', width: 'w-24', sortable: true },
  { key: 'stock', label: 'Stock', align: 'right', width: 'w-14', sortable: true },
]

const sortKey = ref('')
const sortDir = ref('asc')

function onSort(key) {
  if (sortKey.value !== key) {
    sortKey.value = key
    sortDir.value = 'asc'
  } else if (sortDir.value === 'asc') {
    sortDir.value = 'desc'
  } else {
    sortKey.value = ''
    sortDir.value = 'asc'
  }
}

function valorOrden(row, key) {
  if (key === 'nombre') return normalizeStr(row.nombre)
  if (key === 'marca') return row.marca_visible ? normalizeStr(row.marca_visible) : null
  if (key === 'sector_nombre') return row.sector_nombre ? normalizeStr(row.sector_nombre) : null
  if (key === 'precio') return Number(row.precio) || 0
  if (key === 'stock') return Number(row.stock_actual) || 0
  return null
}

const tableRows = computed(() => {
  const filas = productosFiltrados.value.map(p => ({
    ...p,
    precio: p.tipo_venta === 'kilo' && p.precio_por_kilo ? p.precio_por_kilo : p.precio_venta,
    marca_visible: marcaDeFila(p),
  }))
  if (!sortKey.value) return filas
  const dir = sortDir.value === 'desc' ? -1 : 1
  const key = sortKey.value
  return filas.sort((a, b) => {
    const va = valorOrden(a, key)
    const vb = valorOrden(b, key)
    if (va === null && vb === null) return 0
    if (va === null) return 1
    if (vb === null) return -1
    const cmp = typeof va === 'string' ? va.localeCompare(vb, 'es') : va - vb
    return cmp !== 0 ? cmp * dir : String(a.nombre).localeCompare(String(b.nombre), 'es')
  })
})

const sinStockCount = computed(() => productosFiltrados.value.filter(p => (p.stock_actual || 0) <= 0).length)
const totalEtiquetas = computed(() => productos.value.length)
const productosSeleccionados = computed(() => productos.value.filter(p => selectedProductos.value.has(p.id)))

const todosSeleccionados = computed(() => {
  if (!productosFiltrados.value.length) return false
  return productosFiltrados.value.every(p => selectedProductos.value.has(p.id))
})

function toggleSelectAll() {
  if (todosSeleccionados.value) {
    productosFiltrados.value.forEach(p => selectedProductos.value.delete(p.id))
  } else {
    productosFiltrados.value.forEach(p => selectedProductos.value.add(p.id))
  }
}

function expandirIds(rowIds) {
  const porId = new Map(productos.value.map(p => [p.id, p]))
  return [...new Set(rowIds.flatMap(id => {
    const fila = porId.get(id)
    return fila?.ids?.length ? fila.ids : [id]
  }))]
}

const expandidos = ref(new Set())

function toggleExpandido(id) {
  if (expandidos.value.has(id)) {
    expandidos.value.delete(id)
  } else {
    expandidos.value.add(id)
  }
}

const gruposExistentes = ref([])
const grupoNombre = ref('')
const agrupando = ref(false)

async function cargarGrupos() {
  try {
    const data = await api.get('/api/productos/grupos-etiqueta')
    gruposExistentes.value = Array.isArray(data) ? data : (data?.data || [])
  } catch {
    gruposExistentes.value = []
  }
}

async function agruparSeleccionados() {
  const nombre = grupoNombre.value.trim()
  const ids = expandirIds([...selectedProductos.value])
  if (!nombre) {
    toast.warning('Escribí el nombre del grupo (ej: Ades 1 L)')
    return
  }
  if (ids.length < 2) {
    toast.warning('Seleccioná al menos 2 productos para agrupar')
    return
  }
  agrupando.value = true
  try {
    const resp = await api.post('/api/productos/asignar-grupo-etiqueta', { productos_ids: ids, grupo: nombre })
    toast.success(`${resp?.asignados ?? ids.length} producto(s) → grupo "${resp?.grupo || nombre}"`)
    grupoNombre.value = ''
    selectedProductos.value.clear()
    await Promise.all([cargarGrupos(), cargarPreview(true)])
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al agrupar')
  } finally {
    agrupando.value = false
  }
}

async function desagruparSeleccionados() {
  const ids = expandirIds([...selectedProductos.value])
  confirmandoDesagrupar.value = false
  if (!ids.length) return
  agrupando.value = true
  try {
    const resp = await api.post('/api/productos/asignar-grupo-etiqueta', { productos_ids: ids, grupo: null })
    toast.success(`${resp?.asignados ?? ids.length} producto(s) sacados del grupo`)
    selectedProductos.value.clear()
    await Promise.all([cargarGrupos(), cargarPreview(true)])
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al desagrupar')
  } finally {
    agrupando.value = false
  }
}

async function darEtiquetaPropia(variante) {
  try {
    await api.post('/api/productos/etiqueta-propia', { productos_ids: [variante.id], propia: true })
    toast.success(`${variante.nombre}: ahora tiene su propia etiqueta`)
    await cargarPreview(true)
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al separar la etiqueta')
  }
}

function limpiarBusqueda() {
  busqueda.value = ''
  soloSinSector.value = false
  ocultarAgrupados.value = false
  soloSeleccionados.value = false
  soloOferta.value = false
}

function toggleProducto(id) {
  if (selectedProductos.value.has(id)) {
    selectedProductos.value.delete(id)
  } else {
    selectedProductos.value.add(id)
  }
}

function filaSeleccionadaClass(row) {
  return selectedProductos.value.has(row.id) ? 'bg-brand-50/70 dark:bg-brand-950/25' : ''
}

function motivoBadge(motivo) {
  if (motivo === 'nuevo') return { variant: 'success', label: 'Nuevo' }
  if (motivo === 'ambos') return { variant: 'info', label: 'Nuevo + Precio' }
  return { variant: 'warning', label: 'Precio' }
}

async function cargarCategorias() {
  try {
    const data = await api.get('/api/categorias?page_size=500')
    categorias.value = Array.isArray(data) ? data : (data?.data || [])
  } catch {
    categorias.value = []
  }
}

async function cargarSectores() {
  try {
    const data = await api.get('/api/sectores')
    sectores.value = Array.isArray(data) ? data : (data?.data || [])
  } catch {
    sectores.value = []
  }
}

async function asignarSectorSeleccionados() {
  const filasSel = [...selectedProductos.value]
  const ids = expandirIds(filasSel)
  if (!ids.length) {
    toast.warning('Seleccioná los productos a los que querés asignar el sector')
    return
  }
  asignandoSector.value = true
  try {
    const sector = sectores.value.find(s => s.id === sectorAsignar.value) || null
    const resp = await api.post('/api/productos/asignar-sector', {
      productos_ids: ids,
      sector_id: sectorAsignar.value ?? null,
    })
    const set = new Set(filasSel)
    productos.value = productos.value.map(p => set.has(p.id)
      ? { ...p, sector_id: sectorAsignar.value ?? null, sector_nombre: sector?.nombre || null }
      : p)
    selectedProductos.value.clear()
    toast.success(`${resp?.asignados ?? ids.length} producto(s) → ${sector?.nombre || 'sin sector'}`)
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al asignar sector')
  } finally {
    asignandoSector.value = false
  }
}

async function cambiarSectorFila(row, valor) {
  const p = productos.value.find(x => x.id === row.id)
  if (!p) return
  const sector = sectores.value.find(s => s.id === valor) || null
  try {
    await api.post('/api/productos/asignar-sector', {
      productos_ids: p.ids?.length ? p.ids : [p.id],
      sector_id: valor ?? null,
    })
    p.sector_id = valor ?? null
    p.sector_nombre = sector?.nombre || null
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al asignar sector')
  }
}

async function cargarHistorial() {
  try {
    const data = await api.get('/api/etiquetas/historial')
    historial.value = Array.isArray(data) ? data : (data?.data || [])
  } catch {
    historial.value = []
  }
}

const POR_PAGINA = 500
const MAX_PAGINAS = 40

async function cargarPreview(silent = false) {
  loading.value = true
  errorCatalogo.value = ''
  try {
    const params = new URLSearchParams()
    params.set('desde', filtros.desde)
    params.set('hasta', filtros.hasta)
    params.set('incluir_cambios_precio', String(filtros.incluir_cambios_precio))
    params.set('incluir_nuevos', String(filtros.incluir_nuevos))
    params.set('solo_con_stock', String(filtros.solo_con_stock))
    if (filtros.categoria_id) params.set('categoria_id', String(filtros.categoria_id))
    if (filtros.sector_id) params.set('sector_id', String(filtros.sector_id))
    params.set('orden', filtros.orden)
    params.set('agrupar', String(filtros.agrupar))
    params.set('page_size', String(POR_PAGINA))

    const vistos = new Set()
    const todos = []
    for (let pagina = 1; pagina <= MAX_PAGINAS; pagina++) {
      params.set('page', String(pagina))
      const data = await api.get(`/api/etiquetas/precios?${params}`)
      const lote = Array.isArray(data) ? data : (data?.data || [])
      for (const fila of lote) {
        if (!vistos.has(fila.id)) {
          vistos.add(fila.id)
          todos.push(fila)
        }
      }
      if (lote.length < POR_PAGINA) break
    }
    productos.value = todos
    catalogoCargado.value = true
    descripcionesEditadas.value = {}
    if (!silent) {
      if (productos.value.length) {
        toast.success(`${productos.value.length} producto(s) para etiquetar`)
      } else {
        toast.info('Sin productos para esos filtros.')
      }
    }
  } catch (e) {
    errorCatalogo.value = e?.data?.detail || e.message || 'Error al cargar productos'
    catalogoCargado.value = true
    if (!silent) toast.error(errorCatalogo.value)
  } finally {
    loading.value = false
  }
}

const viendoTodoCatalogo = computed(() => !filtros.incluir_cambios_precio && !filtros.incluir_nuevos)

function verTodoCatalogo() {
  filtros.incluir_cambios_precio = false
  filtros.incluir_nuevos = false
  cargarPreview()
}

function volverAPendientes() {
  filtros.incluir_cambios_precio = true
  filtros.incluir_nuevos = true
  cargarPreview()
}

const stockCeroModal = ref(false)
const stockCeroData = ref(null)

function parsearDetalle409(e) {
  let crudo = e?.data?.detail
  if (typeof crudo === 'string') {
    try { crudo = JSON.parse(crudo) } catch { return null }
  }
  if (crudo?.codigo) return crudo
  if (crudo?.detail && typeof crudo.detail === 'object') return crudo.detail
  return null
}

const preciosModal = ref(false)
const preciosModalData = ref([])

function descargarBlob(blob, filename) {
  const url = window.URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.URL.revokeObjectURL(url)
}

async function generarPDF(forzar = false, preciosConfirmados = false) {
  const idsAImprimir = selectedProductos.value.size > 0
    ? [...selectedProductos.value]
    : productosFiltrados.value.map(p => p.id)

  if (!idsAImprimir.length) {
    toast.error('No hay productos para generar etiquetas')
    return
  }

  if (!preciosConfirmados) {
    const aImprimir = new Set(idsAImprimir)
    const conAviso = productos.value.filter(p => aImprimir.has(p.id) && p.precios_distintos)
    if (conAviso.length) {
      preciosModalData.value = conAviso
      preciosModal.value = true
      return
    }
  }

  generando.value = true
  try {
    const payload = {
      filtros: { ...filtros },
      tamano: tamano.value,
      borderless: borderless.value,
      descripciones_editadas: descripcionesEditadas.value,
      productos_ids: idsAImprimir,
      forzar,
      modelo: modelo.value,
      ofertas_auto: ofertasAuto.value,
    }

    const response = await api.request('POST', '/api/etiquetas/precios/generar-pdf', payload, null, { responseType: 'blob' })

    if (response instanceof Blob) {
      descargarBlob(response, `etiquetas-${filtros.desde}-a-${filtros.hasta}-${tamano.value}${modelo.value !== 'completa' ? `-${modelo.value}` : ''}.pdf`)
      toast.success('PDF generado y descargado')
    } else {
      throw new Error('Respuesta inesperada del servidor')
    }
  } catch (e) {
    const detalle = parsearDetalle409(e)
    if (e?.status === 409 && detalle?.codigo === 'STOCK_CERO') {
      stockCeroData.value = detalle
      stockCeroModal.value = true
    } else {
      toast.error(typeof e?.data?.detail === 'string' ? e.data.detail : (detalle?.mensaje || 'Error al generar PDF'))
    }
  } finally {
    generando.value = false
  }
}

function confirmarGenerarConStockCero() {
  stockCeroModal.value = false
  generarPDF(true, true)
}

function confirmarGenerarConPreciosDistintos() {
  preciosModal.value = false
  generarPDF(false, true)
}

async function marcarImpreso() {
  const idsAMarcar = expandirIds(selectedProductos.value.size > 0
    ? [...selectedProductos.value]
    : productosFiltrados.value.map(p => p.id))

  if (!idsAMarcar.length) {
    toast.error('No hay productos para marcar')
    return
  }

  marcando.value = true
  try {
    const resp = await api.post('/api/etiquetas/marcar-impreso', {
      productos_ids: idsAMarcar,
      tamano: tamano.value,
      borderless: borderless.value,
      tipo: ofertasAuto.value ? 'auto' : 'normal',
    })
    const marcados = resp?.marcados ?? idsAMarcar.length
    toast.success(`${marcados} producto(s) marcados como etiquetados`)
    await Promise.all([cargarHistorial(), cargarPendientes(), cargarPreview(true)])
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al marcar como impreso')
  } finally {
    marcando.value = false
  }
}

function actualizarDescripcion(id, valor) {
  descripcionesEditadas.value = { ...descripcionesEditadas.value, [id]: valor }
}

const pendientes = ref(null)
const cargandoPendientes = ref(false)
const errorPendientes = ref('')
const seleccionPendientes = ref(new Set())
const imprimiendoPendientes = ref(false)

const gruposPendientes = computed(() => [
  { clave: 'precio_cambiado', label: 'Precio cambió desde la última etiqueta', hint: 'El precio de venta actual no coincide con el último que se imprimió', tono: 'amber', filas: pendientes.value?.precio_cambiado || [] },
  { clave: 'sin_etiqueta', label: 'Nunca etiquetados', hint: 'Productos nuevos o sin impresión previa', tono: 'indigo', filas: pendientes.value?.sin_etiqueta || [] },
  { clave: 'ofertas', label: 'Ofertas activas', hint: 'Salen con formato de oferta: banner OFERTA, precio anterior tachado y precio nuevo', tono: 'red', filas: pendientes.value?.ofertas || [] },
])

const filasPendientes = computed(() => gruposPendientes.value.flatMap(g => g.filas))
const totalFilasPendientes = computed(() => filasPendientes.value.length)

const todosPendientesSeleccionados = computed(() => {
  return totalFilasPendientes.value > 0 && filasPendientes.value.every(f => seleccionPendientes.value.has(f.id))
})

const filasPendientesElegidas = computed(() => seleccionPendientes.value.size > 0
  ? filasPendientes.value.filter(f => seleccionPendientes.value.has(f.id))
  : filasPendientes.value)

const aImprimirPendientes = computed(() => filasPendientesElegidas.value.length)

const ultimaImpresion = computed(() => historial.value[0] ? formatDateShort(historial.value[0].fecha_impresion) : null)

async function cargarPendientes() {
  cargandoPendientes.value = true
  errorPendientes.value = ''
  try {
    const data = await api.get('/api/etiquetas/pendientes')
    pendientes.value = data || null
    const vigentes = new Set([
      ...(data?.sin_etiqueta || []),
      ...(data?.precio_cambiado || []),
      ...(data?.ofertas || []),
    ].map(f => f.id))
    seleccionPendientes.value = new Set([...seleccionPendientes.value].filter(id => vigentes.has(id)))
  } catch (e) {
    errorPendientes.value = e?.data?.detail || e.message || 'Error al cargar las etiquetas pendientes'
  } finally {
    cargandoPendientes.value = false
  }
}

function togglePendiente(id) {
  const nueva = new Set(seleccionPendientes.value)
  if (nueva.has(id)) nueva.delete(id)
  else nueva.add(id)
  seleccionPendientes.value = nueva
}

function toggleTodosPendientes() {
  if (todosPendientesSeleccionados.value) {
    seleccionPendientes.value = new Set()
    return
  }
  seleccionPendientes.value = new Set(filasPendientes.value.map(f => f.id))
}

function idsPendientes(filas) {
  const ids = new Set()
  for (const f of filas) {
    for (const id of (f.ids?.length ? f.ids : [f.id])) ids.add(id)
  }
  return [...ids]
}

async function imprimirPendientes() {
  const elegidas = filasPendientesElegidas.value
  const ids = idsPendientes(elegidas)
  if (!ids.length) {
    toast.warning('No hay etiquetas para imprimir')
    return
  }

  const conPreciosDistintos = elegidas.filter(f => f.precios_distintos)
  if (conPreciosDistintos.length && !await confirmar({
    titulo: conPreciosDistintos.length === 1 ? 'Un grupo tiene precios distintos' : `${conPreciosDistintos.length} grupos tienen precios distintos`,
    detalle: conPreciosDistintos.map(f => ({ etiqueta: f.nombre })),
    texto: 'La etiqueta del grupo lleva un solo precio: se imprime el más común entre sus variantes.',
    aceptar: 'Imprimir igual',
  })) return

  imprimiendoPendientes.value = true
  try {
    const payload = {
      filtros: {
        ...filtros,
        desde: '2000-01-01',
        hasta: '2999-12-31',
        categoria_id: null,
        sector_id: null,
        incluir_cambios_precio: true,
        incluir_nuevos: true,
        solo_con_stock: false,
        agrupar: true,
        orden: 'fecha_desc',
      },
      tamano: tamano.value,
      borderless: borderless.value,
      descripciones_editadas: descripcionesEditadas.value,
      productos_ids: ids,
      forzar: true,
      modelo: modelo.value,
      ofertas_auto: ofertasAuto.value,
    }
    const response = await api.request('POST', '/api/etiquetas/precios/generar-pdf', payload, null, { responseType: 'blob' })
    if (!(response instanceof Blob)) throw new Error('Respuesta inesperada del servidor')

    descargarBlob(response, `etiquetas-pendientes-${new Date().toISOString().slice(0, 10)}.pdf`)

    try {
      await api.post('/api/etiquetas/marcar-impreso', {
        productos_ids: ids,
        tamano: tamano.value,
        borderless: borderless.value,
        tipo: ofertasAuto.value ? 'auto' : 'normal',
      })
    } catch {
      toast.warning('El PDF se generó, pero no se pudieron marcar como impresas')
    }

    toast.success(`${ids.length} etiqueta(s) generadas`)
    await Promise.all([cargarPendientes(), cargarHistorial(), catalogoCargado.value ? cargarPreview(true) : Promise.resolve()])
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al generar el PDF')
  } finally {
    imprimiendoPendientes.value = false
  }
}

async function marcarPendientes() {
  const ids = idsPendientes(filasPendientesElegidas.value)
  if (!ids.length) {
    toast.error('No hay productos para marcar')
    return
  }
  marcando.value = true
  try {
    const resp = await api.post('/api/etiquetas/marcar-impreso', {
      productos_ids: ids,
      tamano: tamano.value,
      borderless: borderless.value,
      tipo: ofertasAuto.value ? 'auto' : 'normal',
    })
    const marcados = resp?.marcados ?? ids.length
    toast.success(`${marcados} producto(s) marcados como etiquetados`)
    await Promise.all([cargarPendientes(), cargarHistorial(), catalogoCargado.value ? cargarPreview(true) : Promise.resolve()])
  } catch (e) {
    toast.error(e?.data?.detail || 'Error al marcar como impreso')
  } finally {
    marcando.value = false
  }
}

function cambiarVista(nueva) {
  if (vista.value === nueva) return
  vista.value = nueva
  if (nueva === 'catalogo' && !catalogoCargado.value) cargarPreview(true)
}

const enPendientes = computed(() => vista.value === 'pendientes')

const cantidadImprimir = computed(() => {
  if (enPendientes.value) return aImprimirPendientes.value
  return selectedProductos.value.size > 0 ? selectedProductos.value.size : productosFiltrados.value.length
})

const generandoActual = computed(() => enPendientes.value ? imprimiendoPendientes.value : generando.value)

const textoMarcar = computed(() => enPendientes.value ? 'Marcar impreso sin imprimir' : 'Marcar impreso')

const totalPendientes = computed(() => pendientes.value?.totales?.total || 0)

const previewItem = computed(() => {
  if (enPendientes.value) {
    const f = filasPendientesElegidas.value[0]
    if (!f) return null
    return {
      nombre: f.nombre,
      marca: f.marca,
      descripcion: f.nombre,
      precio: f.precio_venta,
      esKilo: false,
      codigo: f.codigo_barras,
      esGrupo: !!f.es_grupo,
      precioOferta: f.precio_oferta ?? null,
      ofertaTexto: f.oferta_texto ?? null,
    }
  }
  const p = productosSeleccionados.value[0] || productosFiltrados.value[0]
  if (!p) return null
  const desc = descripcionesEditadas.value[p.id] ?? p.descripcion ?? ''
  const precio = p.tipo_venta === 'kilo' && p.precio_por_kilo ? p.precio_por_kilo : p.precio_venta
  return {
    nombre: p.nombre,
    marca: p.marca,
    descripcion: desc,
    precio,
    esKilo: p.tipo_venta === 'kilo' && p.precio_por_kilo,
    codigo: p.codigo_barras,
    esGrupo: !!p.es_grupo,
    precioOferta: p.precio_oferta ?? null,
    ofertaTexto: p.oferta_texto ?? null,
  }
})

function accionarImprimir() {
  if (enPendientes.value) imprimirPendientes()
  else generarPDF()
}

function accionarMarcar() {
  if (enPendientes.value) marcarPendientes()
  else marcarImpreso()
}

onMounted(async () => {
  await Promise.all([cargarCategorias(), cargarSectores(), cargarGrupos(), cargarHistorial(), cargarPendientes()])
})
</script>

<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="min-w-0">
        <h1 class="font-display text-xl md:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">Etiquetas de Precios</h1>
        <p class="text-xs md:text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          {{ enPendientes ? 'Lo que falta imprimir: productos nuevos, cambios de precio y ofertas activas' : 'Explorá el catálogo, elegí productos y armá tus etiquetas' }}
        </p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <span
          v-if="ultimaImpresion"
          class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs font-medium text-slate-600 dark:text-slate-300"
        >
          Última impresión
          <span class="font-mono-data font-bold text-slate-900 dark:text-white">{{ ultimaImpresion }}</span>
        </span>
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:border-slate-300 dark:hover:border-slate-600 hover:text-slate-900 dark:hover:text-white transition-colors"
          @click="showHistorial = true"
        >
          <i class="fa-solid fa-clock-rotate-left"></i>
          Historial
          <span v-if="historial.length" class="text-[10px] font-bold bg-brand-100 dark:bg-brand-900/40 text-brand-700 dark:text-brand-300 px-1.5 py-0.5 rounded-full">{{ historial.length }}</span>
        </button>
      </div>
    </div>

    <div class="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_320px] 2xl:grid-cols-[minmax(0,1fr)_360px] gap-4 md:gap-5 items-start">
      <div class="space-y-4 min-w-0">
        <template v-if="enPendientes">
          <PendientesImpresion
            :grupos="gruposPendientes"
            :totales="pendientes?.totales || {}"
            :a-imprimir="aImprimirPendientes"
            :seleccionados="seleccionPendientes"
            :todos-seleccionados="todosPendientesSeleccionados"
            :total-filas="totalFilasPendientes"
            :loading="cargandoPendientes"
            :error="errorPendientes"
            :imprimiendo="imprimiendoPendientes"
            @toggle="togglePendiente"
            @toggle-todo="toggleTodosPendientes"
            @reintentar="cargarPendientes"
            @explorar="cambiarVista('catalogo')"
            @imprimir="imprimirPendientes"
          />
        </template>

        <template v-else>
          <BaseCard padding="md" class="space-y-4">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div class="min-w-0">
                <h2 class="font-display text-base font-bold text-slate-900 dark:text-white">Explorar catálogo</h2>
                <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Elegí etiquetas por fecha, sector o categoría; editá la descripción debajo de cada producto</p>
              </div>
              <BaseButton variant="ghost" size="sm" @click="cambiarVista('pendientes')">
                <i class="fa-solid fa-arrow-left"></i>
                Volver a lo pendiente
              </BaseButton>
            </div>

            <div class="flex items-center gap-2 flex-wrap">
              <button
                v-for="p in presets"
                :key="p.key"
                type="button"
                class="min-h-[36px] px-3.5 py-1.5 text-xs font-semibold rounded-full border transition-colors"
                :class="presetActivo === p.key
                  ? 'bg-brand-600 text-white border-brand-600'
                  : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-brand-300 dark:hover:border-brand-700'"
                @click="aplicarPreset(p.key)"
              >
                {{ p.label }}
              </button>
              <span v-if="!presetActivo" class="text-[11px] text-slate-500 dark:text-slate-400">Personalizado</span>
            </div>

            <div class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-3">
              <BaseInput v-model="filtros.desde" type="date" label="Desde" size="sm" @update:modelValue="onFechaChange" />
              <BaseInput v-model="filtros.hasta" type="date" label="Hasta" size="sm" @update:modelValue="onFechaChange" />
              <BaseSelect
                v-model="filtros.categoria_id"
                label="Categoría"
                size="sm"
                :options="[{ value: null, label: 'Todas' }, ...categorias.map(c => ({ value: c.id, label: c.nombre }))]"
                option-value="value"
                option-label="label"
              />
              <BaseSelect
                v-model="filtros.sector_id"
                label="Sector"
                size="sm"
                :options="[{ value: null, label: 'Todos' }, ...sectores.map(s => ({ value: s.id, label: s.nombre }))]"
                option-value="value"
                option-label="label"
              />
              <BaseSelect
                v-model="filtros.orden"
                label="Orden"
                size="sm"
                :options="ordenOptions"
                option-value="value"
                option-label="label"
              />
            </div>

            <div class="flex flex-wrap items-center gap-x-5 gap-y-2 pt-3 border-t border-slate-100 dark:border-slate-800">
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" v-model="filtros.incluir_cambios_precio" class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500">
                <span class="text-xs text-slate-700 dark:text-slate-300">Cambios de precio</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" v-model="filtros.incluir_nuevos" class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500">
                <span class="text-xs text-slate-700 dark:text-slate-300">Productos nuevos</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" v-model="filtros.solo_con_stock" class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500">
                <span class="text-xs text-slate-700 dark:text-slate-300">Solo con stock</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer" title="Las variantes del mismo grupo (sabores, colores) salen en una sola etiqueta">
                <input type="checkbox" v-model="filtros.agrupar" class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500">
                <span class="text-xs text-slate-700 dark:text-slate-300">Agrupar variantes</span>
              </label>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <BaseButton @click="cargarPreview()" :loading="loading" variant="secondary" size="sm">
                <i v-if="!loading" class="fa-solid fa-arrows-rotate mr-1.5"></i>
                Actualizar vista previa
              </BaseButton>
              <BaseButton
                v-if="!viendoTodoCatalogo"
                @click="verTodoCatalogo"
                :disabled="loading"
                variant="ghost"
                size="sm"
                title="Lista todos los productos con precio, sin importar las fechas"
              >
                <i class="fa-solid fa-list mr-1.5"></i>
                Ver todo el catálogo
              </BaseButton>
              <div
                v-else
                class="flex items-center justify-between gap-3 px-3 py-2 rounded-xl bg-brand-50 dark:bg-brand-950/30 border border-brand-200 dark:border-brand-800/50 text-xs text-brand-700 dark:text-brand-300"
              >
                <span><i class="fa-solid fa-list mr-1.5"></i>Viendo todo el catálogo</span>
                <button type="button" class="font-bold underline" @click="volverAPendientes">Solo pendientes</button>
              </div>
            </div>

            <div v-if="errorCatalogo" role="alert" class="flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-4 py-3">
              <i class="fa-solid fa-circle-exclamation text-red-500"></i>
              <div class="min-w-0 flex-1">
                <p class="text-sm font-semibold text-red-800 dark:text-red-300">No se pudo cargar el catálogo</p>
                <p class="text-xs text-red-700 dark:text-red-400 mt-1 break-words">{{ errorCatalogo }}</p>
              </div>
              <BaseButton variant="secondary" size="sm" class="self-start sm:self-auto flex-shrink-0" @click="cargarPreview(true)">
                <i class="fa-solid fa-arrows-rotate"></i>
                Reintentar
              </BaseButton>
            </div>
          </BaseCard>

          <div v-if="productos.length" class="flex flex-wrap items-center gap-2">
            <div class="relative flex-1 min-w-[180px]">
              <BaseInput
                v-model="busqueda"
                size="md"
                placeholder="Buscar por nombre, código, marca o categoría…"
                aria-label="Buscar en la vista previa de etiquetas"
                input-class="pr-9"
              >
                <template #prefix>
                  <i class="fa-solid fa-magnifying-glass text-slate-400"></i>
                </template>
                <template #suffix>
                  <button
                    v-if="busqueda"
                    type="button"
                    aria-label="Limpiar búsqueda"
                    class="w-6 h-6 rounded-full flex items-center justify-center text-slate-500 hover:text-slate-800 dark:hover:text-slate-100 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                    @click="busqueda = ''"
                  >
                    <i class="fa-solid fa-xmark text-[11px]"></i>
                  </button>
                </template>
              </BaseInput>
            </div>
            <button
              type="button"
              class="min-h-[44px] sm:min-h-0 px-3 py-2 rounded-lg text-xs font-semibold border flex items-center gap-1.5 transition-all"
              :class="soloSinSector
                ? 'bg-amber-500 text-white border-amber-500 shadow-sm shadow-amber-500/20'
                : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-amber-300 dark:hover:border-amber-700'"
              :aria-pressed="soloSinSector"
              @click="soloSinSector = !soloSinSector"
            >
              <i class="fa-solid fa-location-dot"></i>
              Sin sector
              <span
                class="px-1.5 py-0.5 rounded-full text-[10px] font-bold"
                :class="soloSinSector ? 'bg-white/25 text-white' : 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300'"
              >{{ sinSectorCount }}</span>
            </button>
            <button
              type="button"
              class="min-h-[44px] sm:min-h-0 px-3 py-2 rounded-lg text-xs font-semibold border flex items-center gap-1.5 transition-all"
              :class="ocultarAgrupados
                ? 'bg-brand-600 text-white border-brand-600 shadow-sm shadow-brand-600/20'
                : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-brand-300 dark:hover:border-brand-700'"
              :aria-pressed="ocultarAgrupados"
              title="Oculta los productos que ya pertenecen a un grupo de etiqueta, para quedarte con los que faltan agrupar"
              @click="ocultarAgrupados = !ocultarAgrupados"
            >
              <i :class="ocultarAgrupados ? 'fa-solid fa-eye-slash' : 'fa-solid fa-layer-group'"></i>
              {{ ocultarAgrupados ? 'Agrupados ocultos' : 'Ocultar agrupados' }}
              <span
                class="px-1.5 py-0.5 rounded-full text-[10px] font-bold"
                :class="ocultarAgrupados ? 'bg-white/25 text-white' : 'bg-brand-100 dark:bg-brand-900/40 text-brand-700 dark:text-brand-300'"
              >{{ agrupadosCount }}</span>
            </button>
            <button
              type="button"
              class="min-h-[44px] sm:min-h-0 px-3 py-2 rounded-lg text-xs font-semibold border flex items-center gap-1.5 transition-all"
              :class="soloOferta
                ? 'bg-red-600 text-white border-red-600 shadow-sm shadow-red-600/20'
                : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-red-300 dark:hover:border-red-700'"
              :aria-pressed="soloOferta"
              title="Muestra solo los productos con una oferta activa, para imprimir sus etiquetas de oferta"
              @click="soloOferta = !soloOferta"
            >
              <i class="fa-solid fa-tags"></i>
              En oferta
              <span
                class="px-1.5 py-0.5 rounded-full text-[10px] font-bold"
                :class="soloOferta ? 'bg-white/25 text-white' : 'bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300'"
              >{{ enOfertaCount }}</span>
            </button>
            <button
              v-if="selectedProductos.size"
              type="button"
              class="min-h-[44px] sm:min-h-0 px-3 py-2 rounded-lg text-xs font-semibold border flex items-center gap-1.5 transition-all"
              :class="soloSeleccionados
                ? 'bg-brand-600 text-white border-brand-600 shadow-sm shadow-brand-600/20'
                : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-brand-300 dark:hover:border-brand-700'"
              :aria-pressed="soloSeleccionados"
              title="Muestra solo los productos seleccionados, aunque no coincidan con la búsqueda o los filtros"
              @click="soloSeleccionados = !soloSeleccionados"
            >
              <i class="fa-solid fa-square-check"></i>
              Solo seleccionados
              <span
                class="px-1.5 py-0.5 rounded-full text-[10px] font-bold"
                :class="soloSeleccionados ? 'bg-white/25 text-white' : 'bg-brand-100 dark:bg-brand-900/40 text-brand-700 dark:text-brand-300'"
              >{{ selectedProductos.size }}</span>
            </button>
          </div>

          <div v-if="productos.length" class="flex flex-wrap items-center gap-2 px-1">
            <span class="text-xs text-slate-500 dark:text-slate-400">
              Viendo <b class="text-slate-800 dark:text-white">{{ productosFiltrados.length }}</b><span v-if="productosFiltrados.length !== totalEtiquetas"> de {{ totalEtiquetas }}</span>
              <span v-if="selectedProductos.size"> · <b class="text-brand-600 dark:text-brand-400">{{ selectedProductos.size }}</b> sel.</span>
              <span v-if="fueraDeVistaCount" class="text-amber-700 dark:text-amber-400"> ({{ fueraDeVistaCount }} fuera de esta vista)</span>
            </span>
            <button
              type="button"
              class="ml-auto min-h-[36px] px-2.5 py-1.5 text-xs font-medium rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors disabled:opacity-40"
              :disabled="!productosFiltrados.length"
              @click="toggleSelectAll"
            >
              <i :class="todosSeleccionados ? 'fa-solid fa-square-minus' : 'fa-solid fa-square-check'" class="mr-1"></i>
              {{ todosSeleccionados ? 'Deseleccionar' : 'Seleccionar todo lo filtrado' }}
            </button>
          </div>

          <div
            v-if="productos.length && selectedProductos.size"
            class="flex flex-col gap-2.5 px-4 py-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
          >
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs text-slate-500 dark:text-slate-400"><i class="fa-solid fa-location-dot mr-1"></i>Sector para los seleccionados:</span>
              <div class="w-full sm:w-48 shrink-0">
                <BaseSelect
                  v-model="sectorAsignar"
                  size="sm"
                  aria-label="Sector a asignar"
                  :options="[{ value: null, label: 'Sin sector (quitar)' }, ...sectores.map(s => ({ value: s.id, label: s.nombre }))]"
                  option-value="value"
                  option-label="label"
                  placeholder="Elegir sector…"
                />
              </div>
              <BaseButton
                size="sm"
                variant="primary"
                :loading="asignandoSector"
                :disabled="!selectedProductos.size || sectorAsignar === undefined"
                @click="asignarSectorSeleccionados"
              >
                <i class="fa-solid fa-location-dot mr-1"></i>
                Asignar sector
              </BaseButton>
            </div>
            <div class="flex flex-wrap items-center gap-2 pt-2.5 border-t border-slate-100 dark:border-slate-800">
              <span class="text-xs text-slate-500 dark:text-slate-400"><i class="fa-solid fa-layer-group mr-1"></i>Una etiqueta para varias variantes:</span>
              <input
                v-model="grupoNombre"
                list="grupos-etiqueta-lista"
                type="text"
                maxlength="100"
                aria-label="Nombre del grupo de etiqueta"
                placeholder="Nombre del grupo (ej: Ades 1 L)"
                class="w-56 min-h-[36px] text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 px-2.5 py-1.5 focus:border-brand-500 focus:ring-1 focus:ring-brand-500/30 outline-none"
                @keydown.enter="agruparSeleccionados"
              />
              <datalist id="grupos-etiqueta-lista">
                <option v-for="g in gruposExistentes" :key="g" :value="g"></option>
              </datalist>
              <BaseButton
                size="sm"
                variant="primary"
                :loading="agrupando"
                :disabled="selectedProductos.size < 1 || !grupoNombre.trim()"
                @click="agruparSeleccionados"
              >
                Agrupar
              </BaseButton>
              <template v-if="!confirmandoDesagrupar">
                <BaseButton
                  size="sm"
                  variant="ghost"
                  :disabled="!selectedProductos.size || agrupando"
                  @click="confirmandoDesagrupar = true"
                >
                  Sacar del grupo
                </BaseButton>
              </template>
              <span v-else class="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                ¿Sacar de su grupo los {{ selectedProductos.size }} seleccionado(s)?
                <button type="button" class="font-bold text-rose-600 underline" @click="desagruparSeleccionados">Sí, sacar</button>
                <button type="button" class="font-bold underline" @click="confirmandoDesagrupar = false">No</button>
              </span>
            </div>
          </div>

          <BaseCard v-if="productos.length && productosFiltrados.length" padding="none">
            <BaseTable
              :columns="tableColumns"
              :rows="tableRows"
              :loading="loading"
              compact
              scrollable
              :row-class="filaSeleccionadaClass"
              :sort-key="sortKey"
              :sort-dir="sortDir"
              @sort="onSort"
              empty-title="No hay productos"
              empty-text="Ajustá los filtros y dale a Actualizar"
              empty-icon="fa-tag"
            >
              <template #header-select>
                <input
                  type="checkbox"
                  aria-label="Seleccionar todo lo filtrado"
                  class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 cursor-pointer"
                  :checked="todosSeleccionados"
                  @click="toggleSelectAll"
                />
              </template>
              <template #select="{ row }">
                <input
                  type="checkbox"
                  class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 cursor-pointer"
                  :aria-label="`Seleccionar ${row.nombre}`"
                  :checked="selectedProductos.has(row.id)"
                  @click="toggleProducto(row.id)"
                />
              </template>
              <template #nombre="{ row }">
                <div class="min-w-0">
                  <div class="flex items-center gap-1.5 min-w-0">
                    <i v-if="row.es_grupo" class="fa-solid fa-layer-group text-brand-500 text-[10px] shrink-0" title="Etiqueta de grupo: una sola etiqueta para varias variantes"></i>
                    <span class="text-[13px] font-semibold text-slate-800 dark:text-slate-100 truncate">{{ row.nombre }}</span>
                    <span
                      v-if="row.precio_oferta"
                      class="shrink-0 px-1.5 py-0.5 rounded-full bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 text-[10px] font-bold uppercase"
                      :title="`Oferta activa: ${row.oferta_texto || ''}`"
                    >Oferta {{ row.oferta_texto }}</span>
                  </div>
                  <div class="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                    {{ row.es_grupo ? `${row.variantes.length} variantes · ${row.categoria_nombre || 'sin categoría'}` : [row.marca_visible, row.categoria_nombre || row.codigo_barras].filter(Boolean).join(' · ') }}
                  </div>
                  <div v-if="row.es_grupo" class="flex items-center gap-1.5 mt-1 flex-wrap">
                    <button
                      type="button"
                      class="text-[11px] font-semibold text-brand-600 dark:text-brand-400 hover:underline"
                      @click.stop="toggleExpandido(row.id)"
                    >
                      {{ expandidos.has(row.id) ? 'Ocultar variantes' : 'Ver variantes' }}
                    </button>
                    <button
                      v-if="row.precios_distintos"
                      type="button"
                      class="px-1.5 py-0.5 rounded-full bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300 text-[10px] font-bold"
                      title="Hay variantes con distinto precio: puede ser un precio sin actualizar o una oferta a propósito"
                      @click.stop="toggleExpandido(row.id)"
                    >
                      <i class="fa-solid fa-triangle-exclamation mr-0.5"></i>Precios distintos
                    </button>
                    <span
                      v-if="row.sectores_distintos"
                      class="px-1.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 text-[10px] font-medium"
                      title="Las variantes están en sectores distintos; se muestra el del representante"
                    >Sectores distintos</span>
                  </div>
                  <ul v-if="row.es_grupo && expandidos.has(row.id)" class="mt-1.5 space-y-1" @click.stop>
                    <li
                      v-for="v in row.variantes"
                      :key="v.id"
                      class="flex items-center gap-2 text-[11px] px-2 py-1 rounded-lg"
                      :class="v.distinto ? 'bg-amber-50 dark:bg-amber-900/20 text-amber-800 dark:text-amber-200' : 'bg-slate-50 dark:bg-slate-800/50 text-slate-600 dark:text-slate-300'"
                    >
                      <span class="flex-1 min-w-0 truncate">{{ v.nombre }}</span>
                      <span class="font-mono-data font-bold shrink-0">{{ fc(v.precio_venta) }}</span>
                      <button
                        v-if="v.distinto"
                        type="button"
                        class="shrink-0 font-bold underline"
                        title="Imprimir este producto con su propia etiqueta (oferta, edición especial). Si fue un descuido, corregí el precio en Productos."
                        @click="darEtiquetaPropia(v)"
                      >Etiqueta propia</button>
                    </li>
                  </ul>
                </div>
              </template>
              <template #motivo="{ row }">
                <BaseBadge :variant="motivoBadge(row.motivo).variant" size="xs" class="whitespace-nowrap">
                  {{ motivoBadge(row.motivo).label }}
                </BaseBadge>
              </template>
              <template #sector_nombre="{ row }">
                <select
                  :value="row.sector_id ?? ''"
                  class="w-full min-w-[112px] min-h-[32px] text-[12px] rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 px-2 py-1 cursor-pointer hover:border-brand-300 dark:hover:border-brand-700 focus:border-brand-500 focus:ring-1 focus:ring-brand-500/30 transition-colors"
                  :aria-label="`Sector de ${row.nombre}`"
                  :title="row.sector_nombre ? `Sector: ${row.sector_nombre}` : 'Sin sector'"
                  @click.stop
                  @change="cambiarSectorFila(row, $event.target.value === '' ? null : Number($event.target.value))"
                >
                  <option value="">Sin sector</option>
                  <option v-for="s in sectores" :key="s.id" :value="s.id">{{ s.nombre }}</option>
                </select>
              </template>
              <template #descripcion="{ row }">
                <BaseInput
                  :value="descripcionesEditadas[row.id] ?? row.descripcion ?? ''"
                  :aria-label="`Descripción de ${row.nombre}`"
                  @input="actualizarDescripcion(row.id, $event.target.value)"
                  size="sm"
                  input-class="text-[12px]"
                  placeholder="Descripción"
                />
              </template>
              <template #precio="{ row }">
                <span class="font-mono-data font-bold text-xs text-brand-600 dark:text-brand-400 whitespace-nowrap">
                  {{ fc(row.precio) }}
                  <span v-if="row.tipo_venta === 'kilo'" class="text-[10px] text-amber-600 dark:text-amber-400 ml-0.5">/kg</span>
                </span>
              </template>
              <template #stock="{ row }">
                <span
                  class="font-mono-data text-xs font-semibold"
                  :class="row.stock_actual <= 0 ? 'text-red-600 dark:text-red-400' : row.stock_actual <= 5 ? 'text-amber-600 dark:text-amber-400' : 'text-slate-600 dark:text-slate-400'"
                >
                  {{ row.stock_actual }}
                </span>
              </template>
            </BaseTable>
          </BaseCard>

          <EmptyState
            v-else-if="!loading && !errorCatalogo && productos.length"
            icon="fa-magnifying-glass"
            title="Sin resultados"
            text="Ningún producto de esta vista previa coincide con la búsqueda o el filtro de sector."
            action-text="Limpiar búsqueda"
            compact
            @action="limpiarBusqueda"
          />

          <BaseCard v-else-if="loading && !productos.length" padding="lg">
            <div class="flex items-center gap-3 text-sm text-slate-500 dark:text-slate-400">
              <i class="fa-solid fa-circle-notch fa-spin text-brand-500"></i>
              Cargando productos para etiquetar…
            </div>
          </BaseCard>

          <EmptyState
            v-else-if="!loading && !errorCatalogo"
            icon="fa-tag"
            title="Sin productos para etiquetar"
            text="No hubo cambios de precio ni altas en ese período. Ampliá las fechas o mirá todo el catálogo."
            action-text="Ver todo el catálogo"
            compact
            @action="verTodoCatalogo"
          />
        </template>
      </div>

      <div class="space-y-4 min-w-0 xl:sticky xl:top-4">
        <TarjetaImpresion
          :tamano="tamano"
          :modelo="modelo"
          :borderless="borderless"
          :ofertas-auto="ofertasAuto"
          :preview="previewItem"
          :cantidad="cantidadImprimir"
          :generando="generandoActual"
          :marcando="marcando"
          :texto-marcar="textoMarcar"
          @update:tamano="tamano = $event"
          @update:modelo="modelo = $event"
          @update:borderless="borderless = $event"
          @update:ofertas-auto="ofertasAuto = $event"
          @imprimir="accionarImprimir"
          @marcar="accionarMarcar"
        />

        <BaseCard v-if="enPendientes" padding="md">
          <p class="text-sm font-semibold text-slate-900 dark:text-white">¿Necesitás otra etiqueta?</p>
          <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Buscá en todo el catálogo, por fecha, sector o categoría, y editá sector, descripción o grupos de variantes.
          </p>
          <BaseButton variant="secondary" block size="md" class="mt-3" @click="cambiarVista('catalogo')">
            <i class="fa-solid fa-list"></i>
            Explorar catálogo
          </BaseButton>
        </BaseCard>
        <BaseCard v-else padding="md">
          <p class="text-sm font-semibold text-slate-900 dark:text-white">Etiquetas pendientes</p>
          <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">
            {{ totalPendientes ? `Hay ${totalPendientes} etiqueta(s) esperando impresión.` : 'No hay etiquetas pendientes: todo al día.' }}
          </p>
          <BaseButton variant="secondary" block size="md" class="mt-3" @click="cambiarVista('pendientes')">
            <i class="fa-solid fa-arrow-left"></i>
            Volver a lo pendiente
          </BaseButton>
        </BaseCard>

        <p class="text-[11px] text-slate-500 dark:text-slate-400 text-center px-2">
          {{ enPendientes ? 'Los grupos con precios distintos se avisan antes de imprimir.' : 'Se avisa antes de imprimir si hay productos con stock 0 o grupos con precios distintos.' }}
        </p>
      </div>
    </div>

    <BaseModal v-model="showHistorial" title="Historial de impresiones" size="md">
      <div v-if="historial.length" class="space-y-2">
        <div
          v-for="(h, i) in historial"
          :key="i"
          class="flex items-center gap-3 px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-100 dark:border-slate-800"
        >
          <div class="w-9 h-9 rounded-lg bg-brand-100 dark:bg-brand-900/30 flex items-center justify-center shrink-0">
            <i class="fa-solid fa-print text-brand-500 text-sm"></i>
          </div>
          <div class="flex-1 min-w-0">
            <div class="text-xs font-medium text-slate-800 dark:text-slate-200">{{ formatDateTime(h.fecha_impresion) }}</div>
            <div class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">{{ formatDateShort(h.desde) }} – {{ formatDateShort(h.hasta) }}</div>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <BaseBadge variant="default" size="xs">{{ h.total_etiquetas }}</BaseBadge>
            <BaseBadge :variant="h.tamano === '70x35' ? 'info' : 'success'" size="xs">{{ h.tamano }}</BaseBadge>
          </div>
        </div>
      </div>
      <p v-else class="text-sm text-slate-500 dark:text-slate-400 text-center py-6">Sin impresiones previas</p>
    </BaseModal>

    <BaseModal v-model="preciosModal" title="Grupos con precios distintos" size="md">
      <div class="space-y-3">
        <p class="text-sm text-slate-600 dark:text-slate-300">
          En estos grupos hay variantes con un precio diferente al de la etiqueta. Puede ser un precio sin actualizar o una oferta a propósito. La etiqueta del grupo se imprime con el precio más común.
        </p>
        <ul class="max-h-56 overflow-y-auto space-y-2">
          <li
            v-for="g in preciosModalData"
            :key="g.id"
            class="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800/40 text-xs"
          >
            <div class="flex items-center justify-between gap-3">
              <span class="font-semibold text-slate-700 dark:text-slate-200 truncate">{{ g.nombre }}</span>
              <span class="font-mono-data font-bold text-brand-600 dark:text-brand-400 shrink-0">{{ fc(g.precio_venta) }}</span>
            </div>
            <div
              v-for="v in g.variantes.filter(x => x.distinto)"
              :key="v.id"
              class="flex items-center justify-between gap-3 mt-1 text-amber-700 dark:text-amber-300"
            >
              <span class="truncate">{{ v.nombre }}</span>
              <span class="font-mono-data shrink-0">{{ fc(v.precio_venta) }}</span>
            </div>
          </li>
        </ul>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <BaseButton variant="secondary" size="sm" @click="preciosModal = false">Revisar</BaseButton>
          <BaseButton variant="primary" size="sm" @click="confirmarGenerarConPreciosDistintos">Imprimir igual</BaseButton>
        </div>
      </template>
    </BaseModal>

    <BaseModal v-model="stockCeroModal" title="Productos con stock cero" size="md">
      <div class="space-y-3">
        <p class="text-sm text-slate-600 dark:text-slate-300">
          {{ stockCeroData?.mensaje }}. Se generarán las etiquetas igualmente.
        </p>
        <ul v-if="stockCeroData?.productos?.length" class="max-h-48 overflow-y-auto space-y-1">
          <li
            v-for="p in stockCeroData.productos"
            :key="p.id"
            class="flex items-center justify-between gap-3 px-3 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800/40 text-sm"
          >
            <span class="text-slate-700 dark:text-slate-300 truncate text-xs">{{ p.nombre }}</span>
            <BaseBadge variant="danger" size="xs" class="shrink-0">stock {{ p.stock }}</BaseBadge>
          </li>
        </ul>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <BaseButton variant="secondary" size="sm" @click="stockCeroModal = false">Cancelar</BaseButton>
          <BaseButton variant="primary" size="sm" @click="confirmarGenerarConStockCero">Generar igual</BaseButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>
