<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toasts'
import { useProductosStore } from '@/stores/productos'
import { formatCurrency as fc, formatDateShort } from '@/composables/useUtils'
import { confirmar } from '@/composables/useConfirmar'
import { colorDeCategoria } from '@/services/categorias'
import { esStockBajo, esAgotado } from '@/services/stock'
import api from '@/services/api'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseSelect from '@/components/ui/BaseSelect.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseToggle from '@/components/ui/BaseToggle.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseTable from '@/components/ui/BaseTable.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ProductoProveedoresManager from '@/components/products/ProductoProveedoresManager.vue'
import ProductoLotesManager from '@/components/products/ProductoLotesManager.vue'

const auth = useAuthStore()
const toast = useToastStore()
const route = useRoute()
const router = useRouter()
const productosStore = useProductosStore()

// "Mostrar borrados": en vez de la grilla normal se lista la de productos con
// `activo = false`, que es la que no aparece en ninguna pantalla del sistema.
// Sirve para recuperar uno, o para ver qué producto estaba reteniendo un
// código de barras que no dejaba cargar uno nuevo.
const mostrarBorrados = ref(false)
const borrados = ref([])
const products = computed(() => (mostrarBorrados.value ? borrados.value : productosStore.productos))
const categories = computed(() => productosStore.categorias)
const ofertas = computed(() => productosStore.ofertas)

const ofertasConEstado = computed(() => {
  const now = new Date()
  return (ofertas.value || []).map(o => {
    const prod = products.value.find(p => p.id === o.producto_id)
    let estado = 'activa'
    if (!o.activo) estado = 'desactivada'
    else if (o.fecha_fin && new Date(o.fecha_fin) < now) estado = 'vencida'
    return { ...o, estado, producto_nombre: o.producto_nombre || (prod ? prod.nombre : `Producto #${o.producto_id}`) }
  })
})

const ofertasActivasCount = computed(() => ofertasConEstado.value.filter(o => o.estado === 'activa').length)

function ofertaTabCount(tab) {
  const estado = tab === 'activas' ? 'activa' : tab === 'vencidas' ? 'vencida' : 'desactivada'
  return ofertasConEstado.value.filter(o => o.estado === estado).length
}

const ofertasTableColumns = [
  { key: 'producto', label: 'Producto', primary: true },
  { key: 'beneficio', label: 'Oferta' },
  { key: 'vigencia', label: 'Vigencia' },
  { key: 'estado', label: 'Estado', align: 'center' },
  { key: 'acciones', label: 'Acciones', align: 'right', width: 'w-32' }
]

const ofertasFiltradasGestion = computed(() => {
  if (ofertaTab.value === 'activas') return ofertasConEstado.value.filter(o => o.estado === 'activa')
  if (ofertaTab.value === 'vencidas') return ofertasConEstado.value.filter(o => o.estado === 'vencida')
  return ofertasConEstado.value.filter(o => o.estado === 'desactivada')
})

const ofertasDelProducto = computed(() => {
  if (!ofertasProductoTarget.value) return []
  return (ofertas.value || []).filter(o => o.producto_id === ofertasProductoTarget.value.id)
})

// Color del puntito de la columna Categoría: el que está guardado en la base,
// y si no, el color por defecto del rubro.
function colorDeFila(row) {
  const cat = categories.value.find(c => c.id === row.categoria_id)
  return colorDeCategoria(cat || { nombre: row.categoria })
}

const searchInput = ref('')
const searchQuery = ref('')
const filterCategory = ref(null)
const filterProveedor = ref(null)
const filterStockBajo = ref(false)
const filterPrecioDefasado = ref(false)
const syncing = ref(false)
const saving = ref(false)
const deleting = ref(false)
const lookingUp = ref(false)
const loading = ref(true)

const modoEdicionMasiva = ref(false)
const guardandoMasivo = ref(false)
const progresoMasivo = reactive({ hechos: 0, total: 0 })
const borradoresMasivos = reactive({})

// Los borrados no viven en el catálogo que usa el POS (ahí sólo entran los
// activos), así que se piden aparte, y sólo cuando se los pide: no hay que
// bajar 600 filas nadie las mira.
watch(mostrarBorrados, async (encendido) => {
  if (!encendido) return
  loading.value = true
  try {
    const data = await api.get('/api/productos?solo_activos=false&page_size=100000')
    // `solo_activos=false` trae todos, no sólo los borrados.
    borrados.value = (Array.isArray(data) ? data : []).filter(p => !p.activo)
  } catch {
    borrados.value = []
    toast.error('No se pudieron cargar los productos borrados')
  }
  loading.value = false
})

const showModal = ref(false)
const modalTab = ref('general')
const productoModalTabs = [
  { id: 'general', label: 'General', icon: 'fa-solid fa-circle-info' },
  { id: 'lotes', label: 'Lotes', icon: 'fa-solid fa-boxes-stacked' },
  { id: 'proveedores', label: 'Proveedores', icon: 'fa-solid fa-handshake' }
]
const editingProduct = ref(null)
const deleteTarget = ref(null)
const formError = ref('')
const highlightedIds = ref(new Set())
const showBarcodeHint = ref(false)

// View modal
const showViewModal = ref(false)
const viewProduct = ref(null)
const loadingView = ref(false)

const filterPendientes = ref(false)
const showOfertaModal = ref(false)
const editingOferta = ref(null)
const vistaProductos = ref('productos')
const ofertaTab = ref('activas')
const showOfertasProducto = ref(false)
const ofertasProductoTarget = ref(null)
const deleteOfertaTarget = ref(null)
const savingOferta = ref(false)
const deletingOferta = ref(false)
const filterEnOferta = ref(false)
const filterSinStock = ref(false)
const filterSinCodigo = ref(false)
const filterPorVencer = ref(false)
const filterRevisionStock = ref(false)

let searchDebounceTimer = null
function onSearchInput() {
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  searchDebounceTimer = setTimeout(() => {
    searchQuery.value = searchInput.value
  }, 200)
}

function clearSearch() {
  searchInput.value = ''
  searchQuery.value = ''
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
}

const activeFilterCount = computed(() => {
  let n = 0
  if (filterCategory.value) n++
  if (filterProveedor.value) n++
  if (filterStockBajo.value) n++
  if (filterPrecioDefasado.value) n++
  if (filterEnOferta.value) n++
  if (filterSinStock.value) n++
  if (filterSinCodigo.value) n++
  if (filterPendientes.value) n++
  if (filterPorVencer.value) n++
  if (filterRevisionStock.value) n++
  return n
})

const hasSearch = computed(() => searchQuery.value.trim().length > 0)

function clearAllFilters() {
  filterCategory.value = null
  filterProveedor.value = null
  filterStockBajo.value = false
  filterPrecioDefasado.value = false
  filterEnOferta.value = false
  filterSinStock.value = false
  filterSinCodigo.value = false
  filterPendientes.value = false
  filterPorVencer.value = false
  filterRevisionStock.value = false
  clearSearch()
}

const countStockBajo = computed(() => {
  try {
    return products.value.filter(p => esStockBajo(p)).length
  } catch { return 0 }
})

const countPrecioDefasado = computed(() => {
  try {
    return products.value.filter(p => p && Number(p.precio_venta) > 0 && Number(p.precio_costo) > 0 && Number(p.precio_venta) <= Number(p.precio_costo)).length
  } catch { return 0 }
})

const countEnOferta = computed(() => {
  try {
    const ofertasActivas = Array.isArray(ofertas.value) ? ofertas.value.filter(o => o && o.activo) : []
    const pids = new Set(ofertasActivas.map(o => o.producto_id))
    return products.value.filter(p => p && pids.has(p.id)).length
  } catch { return 0 }
})

const countSinStock = computed(() => {
  try {
    return products.value.filter(p => p && p.controla_stock !== false && Number(p.stock_actual) === 0).length
  } catch { return 0 }
})

const countSinCodigo = computed(() => {
  try {
    return products.value.filter(p => {
      if (!p) return false
      const cb = p.codigo_barras
      if (!cb || String(cb).trim() === '') return true
      const cbs = String(cb).toLowerCase()
      return cbs.startsWith('gen-') || cbs.startsWith('*manual*')
    }).length
  } catch { return 0 }
})

const countPendientes = computed(() => {
  try {
    return products.value.filter(p => {
      if (!p || !p.codigo_barras) return false
      const cbs = String(p.codigo_barras).toLowerCase()
      return cbs.startsWith('gen-') || cbs.startsWith('*manual*')
    }).length
  } catch { return 0 }
})

const countRevisionStock = computed(() => {
  try {
    return products.value.filter(p => p && p.flag_revision_stock).length
  } catch { return 0 }
})

const vencimientos = ref([])
const diasVencimientoFiltro = ref(30)

const vtoMap = computed(() => {
  const m = {}
  for (const l of vencimientos.value) {
    const pid = l.producto_id
    if (pid == null) continue
    if (!m[pid]) m[pid] = { fecha: null, dias: null, vencido: false, cantidad: 0 }
    const cur = m[pid]
    if (l.vencido) cur.vencido = true
    if (l.dias_para_vencer == null) continue
    if (cur.dias == null || l.dias_para_vencer < cur.dias) {
      cur.dias = l.dias_para_vencer
      cur.fecha = l.fecha_vencimiento
    }
    cur.cantidad += Number(l.cantidad_actual) || 0
  }
  return m
})

const vtoUrgencia = (dias, vencido) => {
  if (vencido || (dias != null && dias <= 0)) return 'danger'
  if (dias != null && dias <= 7) return 'warning'
  if (dias != null && dias <= 15) return 'amber'
  return 'info'
}

const countPorVencer = computed(() => {
  try { return Object.keys(vtoMap.value).length } catch { return 0 }
})

const showCatQuick = ref(false)
const newCatNombre = ref('')
const showProvQuick = ref(false)
const newProvNombre = ref('')
const newProvCelular = ref('')

const defaultOfertaForm = () => ({
  producto_id: null,
  tipo: 'porcentaje',
  valor: 10,
  requiere_cantidad: 2,
  fecha_inicio: null,
  fecha_fin: null,
  max_unidades: null,
  descripcion: ''
})
const ofertaForm = reactive(defaultOfertaForm())

const proveedores = ref([])
const sectores = ref([])
const showSectorQuick = ref(false)
const newSectorNombre = ref('')

const defaultForm = () => ({
  codigo_barras: '',
  nombre: '',
  marca: '',
  precio_venta: 0,
  precio_costo: 0,
  categoria_id: null,
  sector_id: null,
  stock_actual: 0,
  stock_minimo: 0,
  fecha_vencimiento: null,
  proveedor_id: null,
  observaciones: '',
  tipo_venta: 'unidad',
  controla_stock: true,
  grupo_etiqueta: '',
  etiqueta_propia: false,
  destacado_pos: false,
})

const form = reactive(defaultForm())

const margenForm = computed(() => {
  const venta = Number(form.precio_venta) || 0
  const costo = Number(form.precio_costo) || 0
  if (venta <= 0) return null
  const monto = venta - costo
  return { monto, pct: Math.round((monto / venta) * 100), ok: monto >= 0 }
})

const tableColumnsBase = [
  { key: 'image', label: '', width: 'w-10' },
  { key: 'nombre', label: 'Nombre' },
  { key: 'codigo_barras', label: 'Código' },
  { key: 'marca', label: 'Marca', width: 'w-28' },
  { key: 'precio_costo', label: 'Costo', align: 'right' },
  { key: 'precio_venta', label: 'Precio', align: 'right' },
  { key: 'stock_actual', label: 'Stock', align: 'right' },
  { key: 'vencimiento', label: 'Vto.', align: 'center', width: 'w-36' },
  { key: 'categoria', label: 'Categoría' },
  { key: 'acciones', label: '', align: 'right', width: 'w-24' }
]

// En edición masiva la tabla muestra solo los datos editables del producto:
// stock y vencimiento salen de los lotes y quedan fuera para ganar lugar.
const tableColumns = computed(() => modoEdicionMasiva.value
  ? [
      { key: 'nombre', label: 'Nombre' },
      { key: 'codigo_barras', label: 'Código' },
      { key: 'marca', label: 'Marca' },
      { key: 'precio_costo', label: 'Costo', align: 'right' },
      { key: 'precio_venta', label: 'Precio', align: 'right' },
      { key: 'categoria', label: 'Categoría' },
      { key: 'acciones', label: '', align: 'right', width: 'w-12' }
    ]
  : tableColumnsBase)

// Helper to normalize string: lowercase + remove accents (tildes)
const normalizeStr = v => {
  if (v == null) return ''
  const s = String(v).toLowerCase()
  return s === 'null' || s === 'undefined' ? '' : s.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
}

const filteredProducts = computed(() => {
  try {
    let list = Array.isArray(products.value) ? products.value : []

    const safeStr = v => {
      if (v == null) return ''
      const s = String(v).toLowerCase()
      return s === 'null' || s === 'undefined' ? '' : s
    }

    if (filterCategory.value) {
      const catId = Number(filterCategory.value)
      list = list.filter(p => p && Number(p.categoria_id) === catId)
    }
    if (filterProveedor.value) {
      const provId = Number(filterProveedor.value)
      list = list.filter(p => p && Array.isArray(p.proveedor_ids) && p.proveedor_ids.some(id => Number(id) === provId))
    }
    if (filterStockBajo.value) {
      list = list.filter(p => esStockBajo(p))
    }
    if (filterPrecioDefasado.value) {
      list = list.filter(p => p && Number(p.precio_venta) > 0 && Number(p.precio_costo) > 0 && Number(p.precio_venta) <= Number(p.precio_costo))
    }
    if (filterEnOferta.value) {
      const ofertasActivas = Array.isArray(ofertas.value) ? ofertas.value.filter(o => o && o.activo) : []
      const pids = new Set(ofertasActivas.map(o => o.producto_id))
      list = list.filter(p => p && pids.has(p.id))
    }
    if (filterSinStock.value) {
      list = list.filter(p => p && p.controla_stock !== false && Number(p.stock_actual) === 0)
    }
    if (filterSinCodigo.value) {
      list = list.filter(p => {
        if (!p) return false
        const cb = p.codigo_barras
        return !cb || String(cb).trim() === '' || safeStr(cb).startsWith('gen-') || safeStr(cb).startsWith('*manual*')
      })
    }
    if (filterPendientes.value) {
      list = list.filter(p => {
        if (!p) return false
        const cb = p.codigo_barras
        if (!cb) return false
        const cbs = safeStr(cb)
        return cbs.startsWith('gen-') || cbs.startsWith('*manual*')
      })
    }
    if (filterPorVencer.value) {
      list = list.filter(p => p && vtoMap.value[p.id])
      list = [...list].sort((a, b) => {
        const va = vtoMap.value[a.id]
        const vb = vtoMap.value[b.id]
        if (!va) return 1
        if (!vb) return -1
        const da = va.vencido ? -1 : (va.dias ?? 9999)
        const db = vb.vencido ? -1 : (vb.dias ?? 9999)
        return da - db
      })
    }
    if (filterRevisionStock.value) {
      list = list.filter(p => p && p.flag_revision_stock)
    }
    if (hasSearch.value) {
      const q = normalizeStr(searchQuery.value).trim()
      if (q) {
        list = list.filter(p => {
          if (!p) return false
          return normalizeStr(p.nombre).includes(q)
              || normalizeStr(p.marca).includes(q)
              || normalizeStr(p.codigo_barras).includes(q)
              || normalizeStr(p.categoria_nombre).includes(q)
              || normalizeStr(p.observaciones).includes(q)
        })
      }
    }
    return list
  } catch (err) {
    console.error('[ProductsView] Error en filteredProducts, fallback a lista completa:', err)
    return Array.isArray(products.value) ? products.value : []
  }
})

const tableRows = computed(() => {
  try {
    return filteredProducts.value.map(p => {
      const oferta = ofertas.value.find(o => o && o.producto_id === p.id && o.activo)
      return { ...p, categoria: categoryName(p.categoria_id), _oferta: oferta || null, _vto: vtoMap.value[p.id] || null }
    })
  } catch (err) {
    console.error('[ProductsView] Error en tableRows, fallback a filteredProducts:', err)
    return filteredProducts.value
  }
})

function categoryName(catId) {
  const cat = categories.value.find(c => c.id === catId)
  return cat ? cat.nombre : '\u2014'
}

// --- Edición masiva en la tabla ---
// Los borradores viven por id de producto; así se puede filtrar o buscar sin
// perder lo que ya se tipeó. Stock y vencimiento no se editan acá: salen de lotes.
function valoresEditablesProducto(p) {
  const precio = p.tipo_venta === 'kilo' ? p.precio_por_kilo : p.precio_venta
  return {
    nombre: p.nombre ?? '',
    codigo_barras: p.codigo_barras ?? '',
    marca: p.marca ?? '',
    precio_costo: p.precio_costo == null ? '' : String(p.precio_costo),
    precio: precio == null ? '' : String(precio),
    categoria_id: p.categoria_id ?? null,
  }
}

function numeroBorrador(v) {
  if (v === '' || v === null || v === undefined) return 0
  const s = String(v).trim().replace(',', '.')
  if (!/^\d+(\.\d+)?$/.test(s)) return NaN
  return Number(s)
}

function originalCanonico(p) {
  const precio = p.tipo_venta === 'kilo' ? p.precio_por_kilo : p.precio_venta
  return {
    nombre: String(p.nombre ?? '').trim(),
    codigo_barras: String(p.codigo_barras ?? '').trim(),
    marca: String(p.marca ?? '').trim(),
    precio_costo: Number(p.precio_costo ?? 0) || 0,
    precio: Number(precio ?? 0) || 0,
    categoria_id: p.categoria_id == null ? null : Number(p.categoria_id),
  }
}

function borradorCanonico(b) {
  return {
    nombre: String(b.nombre ?? '').trim(),
    codigo_barras: String(b.codigo_barras ?? '').trim(),
    marca: String(b.marca ?? '').trim(),
    precio_costo: numeroBorrador(b.precio_costo),
    precio: numeroBorrador(b.precio),
    categoria_id: b.categoria_id == null || b.categoria_id === '' ? null : Number(b.categoria_id),
  }
}

function cambiosFilaMasiva(p) {
  const b = borradoresMasivos[p.id]
  if (!b) return {}
  const orig = originalCanonico(p)
  const act = borradorCanonico(b)
  const cambios = {}
  if (act.nombre !== orig.nombre) cambios.nombre = act.nombre
  if (act.codigo_barras !== orig.codigo_barras) cambios.codigo_barras = act.codigo_barras
  if (act.marca !== orig.marca) cambios.marca = act.marca
  if (!Object.is(act.precio_costo, orig.precio_costo)) cambios.precio_costo = act.precio_costo
  if (!Object.is(act.precio, orig.precio)) {
    if (p.tipo_venta === 'kilo') cambios.precio_por_kilo = act.precio
    else cambios.precio_venta = act.precio
  }
  if (act.categoria_id !== orig.categoria_id) cambios.categoria_id = act.categoria_id
  return cambios
}

const cambiosMasivosCount = computed(() => {
  if (!modoEdicionMasiva.value) return 0
  let n = 0
  for (const p of products.value || []) {
    if (p && p.activo !== false && Object.keys(cambiosFilaMasiva(p)).length) n += 1
  }
  return n
})

function filaTieneCambios(row) {
  return Object.keys(cambiosFilaMasiva(row)).length > 0
}

function restablecerFilaMasiva(row) {
  borradoresMasivos[row.id] = valoresEditablesProducto(row)
}

function activarEdicionMasiva() {
  if (mostrarBorrados.value) return
  if (!products.value?.length) return
  for (const k of Object.keys(borradoresMasivos)) delete borradoresMasivos[k]
  for (const p of products.value) {
    if (p && p.activo !== false && p.id != null) borradoresMasivos[p.id] = valoresEditablesProducto(p)
  }
  modoEdicionMasiva.value = true
}

function salirEdicionMasiva() {
  modoEdicionMasiva.value = false
  for (const k of Object.keys(borradoresMasivos)) delete borradoresMasivos[k]
}

async function cancelarEdicionMasiva() {
  if (guardandoMasivo.value) return
  const n = cambiosMasivosCount.value
  if (n && !await confirmar({
    titulo: '¿Descartar la edición masiva?',
    texto: `Tenés ${n} producto${n === 1 ? '' : 's'} con cambios sin guardar.`,
    aceptar: 'Descartar cambios',
    cancelar: 'Seguir editando',
    peligro: true,
  })) return
  salirEdicionMasiva()
}

function validarEdicionMasiva(items) {
  const porCodigo = new Map()
  for (const p of products.value || []) {
    if (!p || p.activo === false) continue
    const cambios = cambiosFilaMasiva(p)
    const codigo = cambios.codigo_barras !== undefined ? cambios.codigo_barras : String(p.codigo_barras ?? '').trim()
    if (!codigo) continue
    if (!porCodigo.has(codigo)) porCodigo.set(codigo, [])
    porCodigo.get(codigo).push(p.nombre)
  }
  for (const { p, cambios } of items) {
    if ('nombre' in cambios && !cambios.nombre) return `"${p.nombre}": el nombre no puede quedar vacío`
    if ('codigo_barras' in cambios) {
      if (!cambios.codigo_barras) return `"${p.nombre}": el código de barras no puede quedar vacío`
      if ((porCodigo.get(cambios.codigo_barras) || []).length > 1) return `El código ${cambios.codigo_barras} está repetido`
    }
    if ('precio_costo' in cambios && (!Number.isFinite(cambios.precio_costo) || cambios.precio_costo < 0)) {
      return `"${p.nombre}": precio de costo inválido`
    }
    const clavePrecio = p.tipo_venta === 'kilo' ? 'precio_por_kilo' : 'precio_venta'
    if (clavePrecio in cambios && (!Number.isFinite(cambios[clavePrecio]) || cambios[clavePrecio] < 0)) {
      return `"${p.nombre}": precio de venta inválido`
    }
    if ('categoria_id' in cambios && cambios.categoria_id == null) {
      return `"${p.nombre}": elegí una categoría`
    }
  }
  return ''
}

async function guardarEdicionMasiva() {
  if (guardandoMasivo.value) return
  const items = []
  for (const p of products.value || []) {
    if (!p || p.activo === false) continue
    const cambios = cambiosFilaMasiva(p)
    if (Object.keys(cambios).length) items.push({ p, cambios })
  }
  if (!items.length) return
  const error = validarEdicionMasiva(items)
  if (error) {
    toast.error(error)
    return
  }
  guardandoMasivo.value = true
  progresoMasivo.total = items.length
  progresoMasivo.hechos = 0
  let ok = 0
  let fallos = 0
  let primerError = ''
  for (const { p, cambios } of items) {
    try {
      const resp = await api.put(`/api/productos/${p.id}`, cambios)
      const idx = productosStore.productos.findIndex(x => x.id === p.id)
      const actualizado = idx !== -1
        ? { ...productosStore.productos[idx], ...(resp || cambios) }
        : { ...p, ...cambios }
      if (idx !== -1) productosStore.productos[idx] = actualizado
      borradoresMasivos[p.id] = valoresEditablesProducto(actualizado)
      ok += 1
    } catch (e) {
      fallos += 1
      if (!primerError) primerError = `${p.nombre}: ${e.message || 'error'}`
    }
    progresoMasivo.hechos += 1
  }
  guardandoMasivo.value = false
  if (ok) toast.success(`${ok} producto${ok === 1 ? '' : 's'} actualizado${ok === 1 ? '' : 's'}`)
  if (fallos) {
    toast.error(`${fallos} producto${fallos === 1 ? '' : 's'} sin guardar. ${primerError}`)
  } else {
    salirEdicionMasiva()
    productosStore.refreshProductos()
  }
}

function fmtVto(vto) {
  if (!vto || !vto.fecha) return '—'
  try {
    const d = new Date(vto.fecha)
    const fecha = d.toLocaleDateString('es-AR', { day: '2-digit', month: '2-digit' })
    if (vto.vencido) return `${fecha} · VTO!!`
    if (vto.dias != null && vto.dias <= 0) return `${fecha} · HOY`
    return `${fecha} · ${Number(vto.cantidad) || 0}u`
  } catch {
    return '—'
  }
}

async function fetchProductsData(checkPendientes = false) {
  loading.value = true
  try {
    const [res, alertas] = await Promise.all([
      productosStore.fetchAll(),
      api.get(`/api/lotes/alertas?dias=${diasVencimientoFiltro.value}`).catch(() => null)
    ])
    if (alertas) {
      vencimientos.value = [...(alertas.por_vencer || []), ...(alertas.vencidos || [])]
    }

    if (checkPendientes && Array.isArray(products.value)) {
      const pendientes = products.value.filter(p =>
        (p.codigo_barras && (p.codigo_barras.startsWith('*MANUAL*') || p.codigo_barras.startsWith('GEN-'))) ||
        (p.fuente === 'manual' && p.stock_actual === 0 && !p.precio_costo)
      )
      if (pendientes.length) {
        highlightedIds.value = new Set(pendientes.map(p => p.id))
        setTimeout(() => { highlightedIds.value = new Set() }, 3000)
      }
    }
  } catch (err) {
    console.error('[ProductsView] fetchProductsData error:', err)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await fetchProductsData(true)
  fetchProveedores()
  fetchSectores()
  abrirDesdeQuery()
  aplicarFiltrosDesdeQuery()
})
watch(() => route.path, async (path) => {
  if (path === '/products') {
    await fetchProductsData()
    abrirDesdeQuery()
    aplicarFiltrosDesdeQuery()
  }
})
watch(() => route.query.editar, abrirDesdeQuery)

// La campana de avisos e Inicio mandan ?stock=bajo, ?stock=agotado o ?vencen=1:
// abre Productos con ese filtro puesto, así el aviso lleva a donde se arregla.
function aplicarFiltrosDesdeQuery() {
  filterStockBajo.value = route.query.stock === 'bajo'
  filterSinStock.value = route.query.stock === 'agotado'
  filterPorVencer.value = route.query.vencen === '1'
}

// El dashboard manda ?editar=<id> cuando desplegás una categoría y tocás un
// producto, para corregir de una qué categoría tiene puesta. Espera a que los
// productos estén cargados: si no, no lo encuentra en la lista y no abre nada.
async function abrirDesdeQuery() {
  const id = Number(route.query.editar)
  if (!id) return
  if (editingProduct.value?.id === id && showModal.value) return
  let p = products.value.find(x => x.id === id)
  if (!p) {
    // La lista puede estar filtrada o paginada: el id puede no estar en memoria.
    p = await api.get(`/api/productos/${id}`).catch(() => null)
  }
  if (!p) {
    toast.error('No se encontró el producto')
    return
  }
  highlightedIds.value = new Set([id])
  openEditModal(p)
}

async function syncProducts() {
  syncing.value = true
  try {
    await productosStore.fetchAll()
    toast.success('Productos sincronizados')
  } catch (err) {
    console.error('[ProductsView] syncProducts error:', err)
    toast.info('Usando datos locales')
  } finally {
    syncing.value = false
  }
}

function openCreateModal(codigoBarras = null) {
  editingProduct.value = null
  modalTab.value = 'general'
  formError.value = ''
  Object.assign(form, defaultForm())
  if (codigoBarras) {
    form.codigo_barras = codigoBarras
  }
  showModal.value = true
}

function openEditModal(product) {
  editingProduct.value = product
  modalTab.value = 'general'
  formError.value = ''
  showBarcodeHint.value = false
  // El codigo de un producto existente no se toca: `*MANUAL*` y `GEN-` son
  // marcadores que el POS y el cobro movil usan para saber que fue cargado a
  // mano. Antes se regeneraba un GEN-XXXX aqui con el numero de la lista
  // filtrada, que podia chocar con otro producto y dejar el guardado en 500.
  const barcode = product.codigo_barras
  if (!barcode || String(barcode).trim() === '') {
    showBarcodeHint.value = true
    setTimeout(() => { showBarcodeHint.value = false }, 5000)
  }
    Object.assign(form, {
    codigo_barras: barcode,
    nombre: product.nombre,
    marca: product.marca,
    precio_venta: product.tipo_venta === 'kilo' ? (product.precio_por_kilo || product.precio_venta) : product.precio_venta,
    precio_costo: product.precio_costo,
    categoria_id: product.categoria_id,
    sector_id: product.sector_id || null,
    stock_actual: product.stock_actual,
    stock_minimo: product.stock_minimo || 0,
    fecha_vencimiento: product.fecha_vencimiento ? product.fecha_vencimiento.slice(0, 10) : null,
    proveedor_id: product.proveedor_id || null,
    observaciones: product.observaciones || '',
    tipo_venta: product.tipo_venta || 'unidad',
    controla_stock: product.controla_stock !== false,
    grupo_etiqueta: product.grupo_etiqueta || '',
    etiqueta_propia: !!product.etiqueta_propia,
    destacado_pos: !!product.destacado_pos,
  })
  showModal.value = true
}

function closeModal() {
  showModal.value = false
  editingProduct.value = null
  formError.value = ''
  showBarcodeHint.value = false
}

function openViewModal(product) {
  loadingView.value = true
  viewProduct.value = null
  showViewModal.value = true
  api.get(`/api/productos/${product.id}/info-detallada`)
    .then(resp => {
      if (resp) {
        viewProduct.value = resp
      }
    })
    .catch(e => {
      toast.error('Error al cargar el detalle: ' + (e?.message || ''))
      showViewModal.value = false
    })
    .finally(() => {
      loadingView.value = false
    })
}

function closeViewModal() {
  showViewModal.value = false
  viewProduct.value = null
}

function editarDesdeVista() {
  const row = viewProduct.value?.producto
  if (!row) return
  const producto = products.value.find(p => p.id === row.id)
  if (!producto) {
    toast.error('No se encontró el producto en la lista para editar')
    return
  }
  closeViewModal()
  openEditModal(producto)
}

function verCompra(compraId) {
  if (!compraId) return
  closeViewModal()
  router.push({ path: '/compras', query: { detalle: compraId } })
}

const margen = computed(() => {
  if (!viewProduct.value) return 0
  return (viewProduct.value.producto.precio_venta || 0) - (viewProduct.value.producto.precio_costo || 0)
})

const margenPct = computed(() => {
  if (!viewProduct.value || !viewProduct.value.producto.precio_venta) return 0
  const pvp = viewProduct.value.producto.precio_venta
  const costo = viewProduct.value.producto.precio_costo
  if (!pvp) return 0
  return Math.round(((pvp - costo) / pvp) * 100)
})

function formatNumber(val) {
  if (val == null) return '—'
  return Number(val).toLocaleString('es-AR', { minimumFractionDigits: 0, maximumFractionDigits: 2 })
}

// --- Revisión de stock (bandera por déficit) ---
const revisionTarget = ref(null)
const revisionStockReal = ref('')
const resolvingRevision = ref(false)

function openRevisionModal(product) {
  revisionTarget.value = product
  revisionStockReal.value = product.stock_actual
  resolvingRevision.value = false
}

async function resolverRevision() {
  if (!revisionTarget.value) return
  resolvingRevision.value = true
  try {
    const stockReal = revisionStockReal.value === '' || revisionStockReal.value === null
      ? null
      : parseFloat(String(revisionStockReal.value).replace(',', '.'))
    await api.post(`/api/productos/revision-stock/${revisionTarget.value.id}/resolver`, { stock_real: stockReal })
    toast.success('Revisión resuelta')
    revisionTarget.value = null
    await fetchProductsData(true)
  } catch (e) {
    toast.error(e.data?.detail || e.message || 'Error al resolver revisión')
  } finally {
    resolvingRevision.value = false
  }
}

async function lookupBarcode() {
  const code = form.codigo_barras?.trim()
  if (!code || code.length < 8) return
  lookingUp.value = true
  try {
    const resp = await api.post('/api/productos/lookup', { barcode: code })
    if (resp) {
      form.nombre = resp.nombre || form.nombre
      form.marca = resp.marca || form.marca
      form.precio_costo = resp.precio_referencia || form.precio_costo
      form.categoria_id = categories.value.find(c => c.nombre === resp.categoria)?.id || form.categoria_id
      toast.success(`Encontrado en ${resp.fuente || 'fuente externa'}`)
    } else {
      toast.info('Producto no encontrado en fuentes externas')
    }
  } catch {
    toast.info('Búsqueda sin resultados')
  }
  lookingUp.value = false
}

async function saveProduct() {
  formError.value = ''
  if (!form.nombre || !form.categoria_id) {
    formError.value = 'Completá los campos obligatorios'
    return
  }

  saving.value = true
  try {
    const payload = { ...form }
    // BaseSelect emite string (o '' al elegir "Sin sector"): normalizar a int|null.
    payload.sector_id = form.sector_id === '' ? null : form.sector_id
    payload.controla_stock = form.controla_stock !== false
    // Un campo de fecha vacío manda '': el servidor espera null para quitarla.
    payload.fecha_vencimiento = form.fecha_vencimiento || null
    if (form.tipo_venta === 'kilo') {
      payload.precio_por_kilo = form.precio_venta
      payload.precio_venta = null
    }
    let productoId = null
    if (editingProduct.value) {
      const resp = await api.put(`/api/productos/${editingProduct.value.id}`, payload)
      productoId = editingProduct.value.id

      const idx = products.value.findIndex(p => p.id === editingProduct.value.id)
      if (idx !== -1) {
        products.value[idx] = { ...products.value[idx], ...resp }
      }
      toast.success('Producto actualizado')
    } else {
      const resp = await api.post('/api/productos', payload)
      productoId = resp.id
      products.value.push({ id: resp.id, ...payload })
      toast.success('Producto creado')
    }

    const oldProveedorId = editingProduct.value?.proveedor_id || null
    if (productoId && form.proveedor_id !== oldProveedorId) {
      try {
        if (form.proveedor_id) {
          await api.post(`/api/productos/${productoId}/proveedores`, { proveedor_id: form.proveedor_id })
        }
      } catch (e) {
        toast.error('Producto guardado, pero no se pudo asociar el proveedor: ' + (e.message || 'error desconocido'))
      }
    }

    closeModal()
    productosStore.refreshProductos()
  } catch (e) {
    formError.value = e.message || 'Error al guardar'
  }
  saving.value = false
}

async function toggleDestacado(row) {
  const nuevo = !row.destacado_pos
  try {
    const resp = await api.put(`/api/productos/${row.id}`, { destacado_pos: nuevo })
    const idx = products.value.findIndex(p => p.id === row.id)
    if (idx !== -1) {
      products.value[idx] = { ...products.value[idx], destacado_pos: resp?.destacado_pos ?? nuevo }
    }
    toast.success(nuevo ? `"${row.nombre}" fijado primero en POS` : `"${row.nombre}" ya no está fijado en POS`)
    productosStore.refreshProductos()
  } catch (e) {
    toast.error(e.message || 'No se pudo cambiar el orden en POS')
  }
}

const recuperando = ref(null)
async function recuperarProducto(row) {
  recuperando.value = row.id
  try {
    const p = await api.post(`/api/productos/${row.id}/recuperar`)
    borrados.value = borrados.value.filter(b => b.id !== row.id)
    toast.success(`"${row.nombre}" volvió al catálogo`)
    // Tenía el código retirado y ahora lo usa otro producto.
    if (/-borrado-\d+$/.test(row.codigo_barras || '') && p.codigo_barras?.startsWith('MAN-')) {
      toast.warning(`Su código de barras ya lo usa otro producto: quedó con el ${p.codigo_barras}`)
    }
    productosStore.refreshProductos()
  } catch (e) {
    toast.error(`No se recuperó "${row.nombre}": ${e.message || 'error desconocido'}`)
  } finally {
    recuperando.value = null
  }
}

function confirmDelete(product) {
  deleteTarget.value = product
}

async function executeDelete() {
  if (!deleteTarget.value) return

  const { id, nombre } = deleteTarget.value
  deleting.value = true
  try {
    await api.delete(`/api/productos/${id}`)
    productosStore.productos = productosStore.productos.filter(p => p.id !== id)
    toast.success('Producto eliminado')
    productosStore.refreshProductos()
    deleteTarget.value = null
  } catch (e) {
    toast.error(`No se eliminó "${nombre}": ${e.message || 'error desconocido'}`)
  } finally {
    deleting.value = false
  }
}

function openCreateOfertaModal(productoId = null) {
  editingOferta.value = null
  Object.assign(ofertaForm, defaultOfertaForm())
  if (productoId) ofertaForm.producto_id = productoId
  showOfertaModal.value = true
}

// Crea una oferta sugerida para un producto con lote próximo a vencer.
// Pre-carga descuento y vigencia según los días al vencimiento, y la cantidad
// máxima con el stock del lote. Muestra el margen resultante para no vender
// a pérdida.
function openOfertaDesdeVencimiento(row) {
  if (!row) return
  const vto = row._vto
  const dias = vto?.vencido ? 0 : (vto?.dias ?? 30)
  let pct = 10
  if (vto?.vencido || dias <= 0) pct = 50
  else if (dias <= 7) pct = 40
  else if (dias <= 14) pct = 25
  else if (dias <= 21) pct = 15
  else pct = 10

  editingOferta.value = null
  Object.assign(ofertaForm, defaultOfertaForm())
  ofertaForm.producto_id = row.id
  ofertaForm.tipo = 'porcentaje'
  ofertaForm.valor = pct
  ofertaForm.requiere_cantidad = 1
  if (vto?.fecha) {
    try {
      const d = new Date(vto.fecha)
      // fecha_fin = vencimiento del lote (fin del día)
      const yyyy = d.getFullYear()
      const mm = String(d.getMonth() + 1).padStart(2, '0')
      const dd = String(d.getDate()).padStart(2, '0')
      ofertaForm.fecha_fin = `${yyyy}-${mm}-${dd}T23:59`
    } catch { /* ignore */ }
  }
  if (vto?.cantidad) ofertaForm.max_unidades = Math.max(1, Math.round(Number(vto.cantidad)))
  showOfertaModal.value = true
  toast.info(`Sugerencia: ${pct}% OFF (ajustá si querés)`)
}

function openEditOfertaModal(oferta) {
  editingOferta.value = oferta
  Object.assign(ofertaForm, {
    producto_id: oferta.producto_id,
    tipo: oferta.tipo,
    valor: oferta.valor,
    requiere_cantidad: oferta.requiere_cantidad,
    fecha_inicio: oferta.fecha_inicio ? oferta.fecha_inicio.slice(0, 16) : null,
    fecha_fin: oferta.fecha_fin ? oferta.fecha_fin.slice(0, 16) : null,
    max_unidades: oferta.max_unidades,
    descripcion: oferta.descripcion || ''
  })
  showOfertaModal.value = true
}

function closeOfertaModal() {
  showOfertaModal.value = false
  editingOferta.value = null
}

function abrirOfertasProducto(product) {
  ofertasProductoTarget.value = product
  showOfertasProducto.value = true
}

function cambiarVistaProductos(vista) {
  if (modoEdicionMasiva.value && vista !== 'productos') {
    toast.info('Guardá o cancelá la edición masiva antes de cambiar de sección')
    return
  }
  vistaProductos.value = vista
  if (vista === 'ofertas') productosStore.refreshOfertas()
}

async function toggleOfertaActiva(oferta) {
  try {
    await api.put(`/api/ofertas/${oferta.id}`, { activo: !oferta.activo })
    toast.success(oferta.activo ? 'Oferta desactivada' : 'Oferta activada')
    productosStore.refreshOfertas()
  } catch (e) {
    toast.error(e.message || 'Error al cambiar estado')
  }
}

async function duplicarOferta(oferta) {
  try {
    const payload = {
      producto_id: oferta.producto_id,
      tipo: oferta.tipo,
      valor: oferta.valor,
      requiere_cantidad: oferta.requiere_cantidad,
      fecha_inicio: null,
      fecha_fin: null,
      max_unidades: oferta.max_unidades,
      descripcion: oferta.descripcion || ''
    }
    const resp = await api.post('/api/ofertas', payload)
    toast.success('Oferta duplicada (borrador)')
    await productosStore.refreshOfertas()
    const nueva = (productosStore.ofertas || []).find(o => o.id === resp.id)
    if (nueva) openEditOfertaModal(nueva)
  } catch (e) {
    toast.error(e.message || 'Error al duplicar')
  }
}

async function saveOferta() {
  if (!ofertaForm.producto_id) {
    toast.error('Seleccioná un producto')
    return
  }
  savingOferta.value = true
  try {
    const payload = {
      ...ofertaForm,
      fecha_inicio: ofertaForm.fecha_inicio || null,
      fecha_fin: ofertaForm.fecha_fin || null,
      max_unidades: ofertaForm.max_unidades || null
    }
    if (editingOferta.value) {
      await api.put(`/api/ofertas/${editingOferta.value.id}`, payload)
      toast.success('Oferta actualizada')
    } else {
      await api.post('/api/ofertas', payload)
      toast.success('Oferta creada')
    }
    closeOfertaModal()
    productosStore.refreshOfertas()
  } catch (e) {
    toast.error(e.message || 'Error al guardar oferta')
  }
  savingOferta.value = false
}

function confirmDeleteOferta(oferta) {
  deleteOfertaTarget.value = oferta
}

async function executeDeleteOferta() {
  if (!deleteOfertaTarget.value) return
  deletingOferta.value = true
  try {
    await api.delete(`/api/ofertas/${deleteOfertaTarget.value.id}`)
    toast.success('Oferta eliminada')
    productosStore.refreshOfertas()
  } catch {
    toast.error('Error al eliminar oferta')
  }
  deleteOfertaTarget.value = null
  deletingOferta.value = false
}

function ofertaTipoLabel(tipo) {
  return { '2x1': '2x1', porcentaje: '%', monto_fijo: '$' }[tipo] || tipo
}

function ofertaTipoColor(tipo) {
  return { '2x1': 'warning', porcentaje: 'success', monto_fijo: 'info' }[tipo] || 'default'
}

const ofertaMargen = computed(() => {
  const p = products.value.find(x => x.id === ofertaForm.producto_id)
  if (!p) return null
  const precioVenta = Number(p.precio_venta) || 0
  const costo = Number(p.precio_costo) || 0
  let precioOferta = precioVenta
  if (ofertaForm.tipo === 'porcentaje') precioOferta = precioVenta * (1 - (Number(ofertaForm.valor) || 0) / 100)
  else if (ofertaForm.tipo === 'monto_fijo') precioOferta = precioVenta - (Number(ofertaForm.valor) || 0)
  else if (ofertaForm.tipo === '2x1') precioOferta = precioVenta / 2
  const margen = precioOferta - costo
  const margenPct = precioOferta > 0 ? Math.round((margen / precioOferta) * 100) : 0
  return { precioOferta, costo, margen, margenPct, ok: margen >= 0 }
})

async function quickCreateCategoria() {
  const nombre = newCatNombre.value.trim()
  if (!nombre) return
  try {
    const resp = await api.post('/api/categorias', { nombre })
    if (resp && resp.id) {
      categories.value.push({ id: resp.id, nombre: resp.nombre })
      form.categoria_id = resp.id
      toast.success(`Categoría "${nombre}" creada`)
    }
  } catch (e) {
    toast.error(e.message || 'Error al crear categoría')
  }
  newCatNombre.value = ''
  showCatQuick.value = false
}

async function quickCreateProveedor() {
  const nombre = newProvNombre.value.trim()
  if (!nombre) return
  try {
    const resp = await api.post('/api/proveedores', { nombre, telefono: newProvCelular.value.trim() || undefined })
    if (resp && resp.id) {
      proveedores.value.push({ id: resp.id, nombre: resp.nombre })
      form.proveedor_id = resp.id
      toast.success(`Proveedor "${nombre}" creado`)
    }
  } catch (e) {
    toast.error(e.message || 'Error al crear proveedor')
  }
  newProvNombre.value = ''
  newProvCelular.value = ''
  showProvQuick.value = false
}

async function fetchProveedores() {
  try {
    const data = await api.get('/api/proveedores?page_size=100000')
    proveedores.value = Array.isArray(data) ? data : []
  } catch (e) {
    toast.error('No se pudieron cargar los proveedores')
    proveedores.value = []
  }
}

async function fetchSectores() {
  try {
    const data = await api.get('/api/sectores')
    if (Array.isArray(data)) sectores.value = data
  } catch {
    sectores.value = []
  }
}

async function quickCreateSector() {
  const nombre = newSectorNombre.value.trim()
  if (!nombre) return
  try {
    const resp = await api.post('/api/sectores', { nombre })
    if (resp && resp.id) {
      if (!sectores.value.some(s => s.id === resp.id)) sectores.value = [...sectores.value, resp]
      form.sector_id = resp.id
      toast.success(`Sector "${resp.nombre}" creado`)
    }
  } catch (e) {
    toast.error(e.message || 'Error al crear sector')
  }
  newSectorNombre.value = ''
  showSectorQuick.value = false
}

async function copiarCodigo(code) {
  try {
    await navigator.clipboard.writeText(String(code))
    toast.success('Código copiado')
  } catch {
    toast.error('No se pudo copiar')
  }
}

function formatFecha(fechaStr) {
  return formatDateShort(fechaStr)
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <p class="text-sm text-slate-500 dark:text-slate-400">Catálogo de productos</p>
      </div>
      <div class="flex flex-wrap items-center justify-end gap-2 sm:gap-3">
        <template v-if="vistaProductos === 'productos' && modoEdicionMasiva">
          <BaseButton variant="secondary" size="sm" :disabled="guardandoMasivo" @click="cancelarEdicionMasiva">
            Cancelar
          </BaseButton>
          <BaseButton variant="primary" size="sm" :loading="guardandoMasivo" :disabled="!cambiosMasivosCount || guardandoMasivo" @click="guardarEdicionMasiva">
            <i v-if="!guardandoMasivo" class="fa-solid fa-floppy-disk"></i>
            {{ guardandoMasivo ? `Guardando ${progresoMasivo.hechos}/${progresoMasivo.total}...` : `Guardar cambios${cambiosMasivosCount ? ` (${cambiosMasivosCount})` : ''}` }}
          </BaseButton>
        </template>
        <template v-else>
          <BaseButton v-if="vistaProductos === 'productos'" variant="secondary" size="sm" :loading="syncing" @click="syncProducts">
            <i :class="syncing ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-arrows-rotate'"></i>
            {{ syncing ? 'Sincronizando...' : 'Sincronizar' }}
          </BaseButton>
          <BaseButton v-if="vistaProductos === 'productos'" variant="secondary" size="sm" :disabled="!products.length || mostrarBorrados" @click="activarEdicionMasiva">
            <i class="fa-solid fa-pen-to-square"></i>
            Edición masiva
          </BaseButton>
          <BaseButton v-if="vistaProductos === 'productos'" variant="primary" size="sm" @click="openCreateModal(searchQuery || null)">
            <i class="fa-solid fa-plus"></i> Nuevo Producto
          </BaseButton>
          <BaseButton variant="primary" size="sm" @click="openCreateOfertaModal()">
            <i class="fa-solid fa-tag"></i> Nueva Oferta
          </BaseButton>
        </template>
      </div>
    </div>

    <div class="flex items-center gap-6 border-b border-slate-200 dark:border-slate-800" role="tablist" aria-label="Secciones de productos">
      <button
        type="button"
        role="tab"
        :aria-selected="vistaProductos === 'productos'"
        class="-mb-px inline-flex items-center gap-2 border-b-2 px-1 py-2.5 text-sm font-semibold transition-colors"
        :class="vistaProductos === 'productos'
          ? 'border-brand-600 text-brand-700 dark:border-brand-400 dark:text-brand-300'
          : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'"
        @click="cambiarVistaProductos('productos')"
      >
        <i class="fa-solid fa-box"></i>
        Productos
        <span
          class="rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums"
          :class="vistaProductos === 'productos' ? 'bg-brand-100 text-brand-700 dark:bg-brand-900/40 dark:text-brand-300' : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400'"
        >{{ products.length }}</span>
      </button>
      <button
        type="button"
        role="tab"
        :aria-selected="vistaProductos === 'ofertas'"
        class="-mb-px inline-flex items-center gap-2 border-b-2 px-1 py-2.5 text-sm font-semibold transition-colors"
        :class="vistaProductos === 'ofertas'
          ? 'border-orange-500 text-orange-600 dark:border-orange-400 dark:text-orange-300'
          : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'"
        @click="cambiarVistaProductos('ofertas')"
      >
        <i class="fa-solid fa-tags"></i>
        Ofertas
        <span
          class="rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums"
          :class="vistaProductos === 'ofertas' ? 'bg-orange-100 text-orange-700 dark:bg-orange-900/40 dark:text-orange-300' : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400'"
        >{{ ofertasActivasCount }}</span>
      </button>
    </div>

    <template v-if="vistaProductos === 'productos'">
    <!-- Filters -->
    <div class="flex flex-col sm:flex-row gap-3">
      <div class="relative flex-1">
        <BaseInput
          v-model="searchInput"
          placeholder="Buscar por nombre, código, marca, categoría u observaciones..."
          input-class="pl-10"
          @input="onSearchInput"
        >
          <template #prefix>
            <i class="fa-solid fa-magnifying-glass text-slate-400"></i>
          </template>
        </BaseInput>
        <button
          v-if="searchInput"
          type="button"
          aria-label="Limpiar búsqueda"
          class="absolute right-3 top-1/2 -translate-y-1/2 w-6 h-6 rounded-full flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          @click="clearSearch"
        >
          <i class="fa-solid fa-xmark text-[10px]"></i>
        </button>
      </div>
      <BaseSelect
        v-model="filterCategory"
        :options="[{ value: null, label: 'Todas las categorías' }, ...categories.map(c => ({ value: c.id, label: c.nombre }))]"
        option-value="value"
        option-label="label"
        class="sm:w-56"
      />
      <BaseSelect
        v-model="filterProveedor"
        :options="[{ value: null, label: 'Todos los proveedores' }, ...proveedores.map(p => ({ value: p.id, label: p.nombre }))]"
        option-value="value"
        option-label="label"
        class="sm:w-56"
      />
    </div>

    <!-- Quick filter toggles -->
    <div class="flex flex-wrap items-center gap-2">
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterStockBajo
          ? 'bg-red-600 text-white border-red-600 shadow-sm shadow-red-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        @click="filterStockBajo = !filterStockBajo"
      >
        <i class="fa-solid fa-triangle-exclamation"></i> Bajo stock
        <span
          v-if="countStockBajo > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterStockBajo ? 'bg-white/20 text-white' : 'bg-red-100 text-red-600 dark:bg-red-900/40 dark:text-red-300'"
        >{{ countStockBajo }}</span>
      </button>
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterPrecioDefasado
          ? 'bg-amber-500 text-white border-amber-500 shadow-sm shadow-amber-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        @click="filterPrecioDefasado = !filterPrecioDefasado"
      >
        <i class="fa-solid fa-dollar-sign"></i> Precio ≤ costo
        <span
          v-if="countPrecioDefasado > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterPrecioDefasado ? 'bg-white/20 text-white' : 'bg-amber-100 text-amber-600 dark:bg-amber-900/40 dark:text-amber-300'"
        >{{ countPrecioDefasado }}</span>
      </button>
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterEnOferta
          ? 'bg-orange-500 text-white border-orange-500 shadow-sm shadow-orange-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        @click="filterEnOferta = !filterEnOferta"
      >
        <i class="fa-solid fa-tag"></i> En oferta
        <span
          v-if="countEnOferta > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterEnOferta ? 'bg-white/20 text-white' : 'bg-orange-100 text-orange-600 dark:bg-orange-900/40 dark:text-orange-300'"
        >{{ countEnOferta }}</span>
      </button>
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterSinStock
          ? 'bg-slate-700 text-white border-slate-700 shadow-sm shadow-slate-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        @click="filterSinStock = !filterSinStock"
      >
        <i class="fa-solid fa-circle-xmark"></i> Sin stock
        <span
          v-if="countSinStock > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterSinStock ? 'bg-white/20 text-white' : 'bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200'"
        >{{ countSinStock }}</span>
      </button>
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterSinCodigo
          ? 'bg-slate-700 text-white border-slate-700 shadow-sm shadow-slate-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        @click="filterSinCodigo = !filterSinCodigo"
      >
        <i class="fa-solid fa-barcode"></i> Sin código
        <span
          v-if="countSinCodigo > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterSinCodigo ? 'bg-white/20 text-white' : 'bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200'"
        >{{ countSinCodigo }}</span>
      </button>
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterPorVencer
          ? 'bg-amber-500 text-white border-amber-500 shadow-sm shadow-amber-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        @click="filterPorVencer = !filterPorVencer"
      >
        <i class="fa-solid fa-hourglass-half"></i> Por vencer <span class="text-[9px] opacity-70">{{ diasVencimientoFiltro }}d</span>
        <span
          v-if="countPorVencer > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterPorVencer ? 'bg-white/20 text-white' : 'bg-amber-100 text-amber-600 dark:bg-amber-900/40 dark:text-amber-300'"
        >{{ countPorVencer }}</span>
      </button>
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterPendientes
          ? 'bg-blue-600 text-white border-blue-600 shadow-sm shadow-blue-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        @click="filterPendientes = !filterPendientes"
      >
        <i class="fa-solid fa-clock"></i> Pendientes
        <span
          v-if="countPendientes > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterPendientes ? 'bg-white/20 text-white' : 'bg-blue-100 text-blue-600 dark:bg-blue-900/40 dark:text-blue-300'"
        >{{ countPendientes }}</span>
      </button>
      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5"
        :class="filterRevisionStock
          ? 'bg-rose-600 text-white border-rose-600 shadow-sm shadow-rose-500/20'
          : 'bg-white dark:bg-slate-900 text-rose-600 dark:text-rose-400 border-rose-200 dark:border-rose-900 hover:border-rose-300 dark:hover:border-rose-700'"
        @click="filterRevisionStock = !filterRevisionStock"
      >
        <i class="fa-solid fa-flag"></i> A revisar
        <span
          v-if="countRevisionStock > 0"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full"
          :class="filterRevisionStock ? 'bg-white/20 text-white' : 'bg-rose-100 text-rose-600 dark:bg-rose-900/40 dark:text-rose-300'"
        >{{ countRevisionStock }}</span>
      </button>

      <button
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 border flex items-center gap-1.5 disabled:opacity-50 disabled:cursor-not-allowed"
        :class="mostrarBorrados
          ? 'bg-rose-600 text-white border-rose-600 shadow-sm shadow-rose-500/20'
          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
        title="Muestra los productos que borraste: no aparecen en el POS ni en ninguna lista. Sirve para recuperarlos o para ver cuál retenía un código de barras"
        :disabled="modoEdicionMasiva"
        @click="mostrarBorrados = !mostrarBorrados"
      >
        <i class="fa-solid fa-trash"></i> Borrados
        <span
          v-if="mostrarBorrados && borrados.length"
          class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-white/20 text-white"
        >{{ borrados.length }}</span>
      </button>

      <button
        v-if="activeFilterCount > 0 || hasSearch"
        type="button"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 flex items-center gap-1.5 text-slate-500 dark:text-slate-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 ml-auto"
        title="Limpiar todos los filtros"
        @click="clearAllFilters"
      >
        <i class="fa-solid fa-filter-circle-xmark"></i>
        Limpiar filtros
        <span class="ml-1 px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-red-100 text-red-600 dark:bg-red-900/40 dark:text-red-300">
          {{ activeFilterCount + (hasSearch ? 1 : 0) }}
        </span>
      </button>
    </div>

    <!-- Products table -->
    <div v-if="modoEdicionMasiva" class="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-brand-200 dark:border-brand-800/60 bg-brand-50/70 dark:bg-brand-900/20 px-3 py-2 text-xs">
      <span class="inline-flex items-center gap-1.5 font-bold text-brand-700 dark:text-brand-300"><i class="fa-solid fa-pen-to-square"></i> Edición masiva</span>
      <span class="text-slate-600 dark:text-slate-400">Editá nombre, código, marca, precios y categoría directo en la tabla. Stock y vencimiento salen de los lotes y no se tocan.</span>
      <span class="ml-auto inline-flex items-center gap-1 font-semibold" :class="cambiosMasivosCount ? 'text-amber-700 dark:text-amber-300' : 'text-slate-400'">
        <i class="fa-solid fa-circle text-[7px]" :class="cambiosMasivosCount ? '' : 'opacity-40'"></i>
        {{ cambiosMasivosCount }} cambio{{ cambiosMasivosCount === 1 ? '' : 's' }} sin guardar
      </span>
    </div>
    <BaseTable
      :columns="tableColumns"
      :rows="tableRows"
      :loading="loading"
      :compact="modoEdicionMasiva"
      :scrollable="modoEdicionMasiva"
      :row-class="row => highlightedIds.has(row.id) ? 'bg-amber-100/40 dark:bg-amber-900/20' : ''"
      empty-title="Sin productos"
      empty-text="Todavía no hay productos cargados."
      :filtrado="activeFilterCount > 0 || hasSearch"
      @limpiar-filtros="clearAllFilters"
      empty-icon="fa-box-open"
    >
      <template #image="{ row }">
        <div class="w-8 h-8 rounded-lg bg-slate-100 dark:bg-slate-800 flex items-center justify-center text-slate-400 dark:text-slate-500">
          <i class="fa-solid fa-box text-[10px]"></i>
        </div>
      </template>
      <template #nombre="{ row }">
        <input
          v-if="modoEdicionMasiva && borradoresMasivos[row.id]"
          v-model="borradoresMasivos[row.id].nombre"
          type="text"
          aria-label="Nombre"
          class="w-full sm:min-w-[170px] px-2 py-1.5 text-xs font-semibold text-left rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition"
        />
        <div v-else class="flex items-center gap-1.5 min-w-0">
          <div class="min-h-[2.5em] flex items-center">
            <p class="text-xs font-bold text-slate-900 dark:text-white line-clamp-2 max-w-[260px] break-words">{{ row.nombre }}</p>
          </div>
          <i
            class="fa-solid fa-tag text-[10px] shrink-0 cursor-pointer transition"
            :class="row._oferta ? 'text-orange-500 hover:text-orange-600' : 'text-slate-300 dark:text-slate-600 hover:text-slate-500'"
            title="Ofertas del producto"
            @click.stop="abrirOfertasProducto(row)"
          ></i>
          <span
            v-if="row.activo === false"
            class="shrink-0 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wide rounded bg-rose-100 text-rose-600 dark:bg-rose-900/40 dark:text-rose-300"
            title="Producto borrado: no aparece en el POS ni en ninguna lista"
          >Borrado</span>
          <button
            v-if="row.activo === false"
            type="button"
            class="shrink-0 h-8 px-2.5 rounded-lg text-xs font-semibold text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-900/30 hover:bg-emerald-100 dark:hover:bg-emerald-900/50 transition-colors disabled:opacity-60"
            :aria-label="`Recuperar ${row.nombre}`"
            :disabled="recuperando !== null"
            @click.stop="recuperarProducto(row)"
          ><i :class="recuperando === row.id ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-rotate-left'" class="mr-1"></i>Recuperar</button>
        </div>
      </template>
      <template #codigo_barras="{ row }">
        <input
          v-if="modoEdicionMasiva && borradoresMasivos[row.id]"
          v-model="borradoresMasivos[row.id].codigo_barras"
          type="text"
          aria-label="Código de barras"
          class="w-full sm:min-w-[125px] px-2 py-1.5 text-xs text-left font-mono-data rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition"
        />
        <div v-else class="flex items-center gap-1">
          <span class="text-xs font-mono-data text-slate-500 dark:text-slate-400" :title="row.codigo_barras">
            {{ row.codigo_barras ? '\u2026' + String(row.codigo_barras).slice(-5) : '\u2014' }}
          </span>
          <button
            v-if="row.codigo_barras"
            type="button"
            class="text-slate-400 hover:text-brand-600 dark:hover:text-brand-400 transition"
            title="Copiar código completo"
            @click.stop="copiarCodigo(row.codigo_barras)"
          >
            <i class="fa-solid fa-copy text-[9px]"></i>
          </button>
        </div>
      </template>
      <template #marca="{ row }">
        <input
          v-if="modoEdicionMasiva && borradoresMasivos[row.id]"
          v-model="borradoresMasivos[row.id].marca"
          type="text"
          aria-label="Marca"
          class="w-full sm:min-w-[95px] px-2 py-1.5 text-xs text-left rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition"
        />
        <div v-else class="min-h-[2.5em] flex items-center">
          <span class="text-xs text-slate-600 dark:text-slate-300 line-clamp-2 break-words">{{ row.marca || '\u2014' }}</span>
        </div>
      </template>
      <template #precio_costo="{ row }">
        <input
          v-if="modoEdicionMasiva && borradoresMasivos[row.id]"
          v-model="borradoresMasivos[row.id].precio_costo"
          type="number"
          min="0"
          step="0.01"
          inputmode="decimal"
          aria-label="Precio de costo"
          class="w-full sm:min-w-[88px] max-w-[110px] ml-auto px-2 py-1.5 text-xs text-right font-mono-data rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition"
        />
        <span v-else class="text-xs font-mono-data text-slate-600 dark:text-slate-300 whitespace-nowrap">{{ fc(row.precio_costo) }}</span>
      </template>
      <template #precio_venta="{ row }">
        <div v-if="modoEdicionMasiva && borradoresMasivos[row.id]" class="flex items-center justify-end gap-1">
          <input
            v-model="borradoresMasivos[row.id].precio"
            type="number"
            min="0"
            step="0.01"
            inputmode="decimal"
            :aria-label="row.tipo_venta === 'kilo' ? 'Precio por kilo' : 'Precio de venta'"
            class="w-full sm:min-w-[92px] max-w-[110px] px-2 py-1.5 text-xs text-right font-mono-data font-bold rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-brand-700 dark:text-brand-300 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition"
          />
          <span v-if="row.tipo_venta === 'kilo'" class="text-[9px] text-amber-500 shrink-0">/kg</span>
        </div>
        <span v-else class="text-xs font-mono-data font-bold text-brand-600 dark:text-brand-400 whitespace-nowrap">
          {{ fc(row.tipo_venta === 'kilo' ? row.precio_por_kilo : row.precio_venta) }}
          <span v-if="row.tipo_venta === 'kilo'" class="text-[9px] text-amber-500">/kg</span>
        </span>
      </template>
      <template #stock_actual="{ row }">
        <div class="flex items-center justify-end gap-1.5">
          <BaseBadge
            v-if="row.controla_stock === false"
            variant="default"
            size="xs"
            title="No controla stock: venderlo no descuenta lotes ni genera alertas"
          >
            <i class="fa-solid fa-ban mr-0.5 text-[8px]"></i> s/ctrl
          </BaseBadge>
          <BaseBadge
            v-else
            :variant="row.stock_actual <= 5 ? 'danger' : 'default'"
            size="xs"
          >
            {{ row.stock_actual }}
          </BaseBadge>
          <BaseBadge
            v-if="row.flag_revision_stock && row.controla_stock !== false"
            variant="danger"
            size="xs"
            title="Se vendió por encima del stock registrado en lotes. Conteo/corrección pendiente."
          >
            <i class="fa-solid fa-flag mr-0.5 text-[8px]"></i>
            Déficit {{ row.deficit_stock }}
          </BaseBadge>
        </div>
      </template>
      <template #vencimiento="{ row }">
        <div v-if="row._vto" class="flex items-center justify-center">
          <BaseBadge
            :variant="vtoUrgencia(row._vto.dias, row._vto.vencido)"
            size="xs"
            :dot="true"
            title="Lote por vencer"
          >
            <span class="font-mono-data font-bold leading-tight">
              {{ fmtVto(row._vto) }}
            </span>
          </BaseBadge>
        </div>
        <span v-else class="text-slate-300 dark:text-slate-600 text-xs">—</span>
      </template>
        <template #categoria="{ row }">
          <select
            v-if="modoEdicionMasiva && borradoresMasivos[row.id]"
            v-model="borradoresMasivos[row.id].categoria_id"
            aria-label="Categoría"
            class="w-full sm:min-w-[125px] px-2 py-1.5 text-xs text-left rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition"
          >
            <option v-if="row.categoria_id == null" :value="null" disabled>Sin categoría</option>
            <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.nombre }}</option>
          </select>
          <span v-else class="flex items-center gap-1.5 min-w-0">
            <span
              class="w-2 h-2 rounded-full shrink-0"
              :style="{ backgroundColor: colorDeFila(row) }"
            ></span>
            <span class="text-xs text-slate-500 dark:text-slate-400 truncate">{{ row.categoria }}</span>
          </span>
        </template>
      <template #acciones="{ row }">
        <div v-if="modoEdicionMasiva" class="flex items-center justify-end">
          <button
            v-if="filaTieneCambios(row)"
            type="button"
            class="w-7 h-7 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-900/20 flex items-center justify-center transition"
            title="Restablecer esta fila"
            aria-label="Restablecer fila"
            @click.stop="restablecerFilaMasiva(row)"
          >
            <i class="fa-solid fa-rotate-left text-[10px]"></i>
          </button>
          <span v-else class="text-[10px] text-slate-300 dark:text-slate-600" title="Sin cambios en esta fila">—</span>
        </div>
        <div v-else class="flex items-center justify-end gap-1">
          <button
            type="button"
            aria-label="Ver detalle"
            class="w-7 h-7 rounded-lg text-blue-400 hover:text-blue-600 hover:bg-blue-50 dark:hover:bg-blue-900/20 flex items-center justify-center transition"
            title="Ver detalle del producto"
            @click="openViewModal(row)"
          >
            <i class="fa-solid fa-eye text-[10px]"></i>
          </button>
          <button
            type="button"
            :aria-label="row.destacado_pos ? 'Quitar de fijados en POS' : 'Fijar primero en POS'"
            :aria-pressed="!!row.destacado_pos"
            class="w-7 h-7 rounded-lg flex items-center justify-center transition"
            :class="row.destacado_pos ? 'text-amber-500 hover:text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-900/20' : 'text-slate-300 hover:text-amber-500 hover:bg-amber-50 dark:text-slate-600 dark:hover:bg-amber-900/20'"
            :title="row.destacado_pos ? 'Fijado primero en POS (clic para quitar)' : 'Fijar primero en POS'"
            @click="toggleDestacado(row)"
          >
            <i :class="row.destacado_pos ? 'fa-solid fa-star' : 'fa-regular fa-star'" class="text-[10px]"></i>
          </button>
          <button
            v-if="row.flag_revision_stock"
            type="button"
            aria-label="Resolver revisión de stock"
            class="w-7 h-7 rounded-lg text-rose-500 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-900/20 flex items-center justify-center transition"
            title="Contó y corrigió el stock: marcar revisión resuelta"
            @click="openRevisionModal(row)"
          >
            <i class="fa-solid fa-flag text-[10px]"></i>
          </button>
          <button
            v-if="row._vto"
            type="button"
            aria-label="Crear oferta por vencimiento"
            class="w-7 h-7 rounded-lg text-amber-500 hover:text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-900/20 flex items-center justify-center transition"
            title="Crear oferta para liquidar este producto por vencimiento"
            @click="openOfertaDesdeVencimiento(row)"
          >
            <i class="fa-solid fa-tag text-[10px]"></i>
          </button>
          <button
            v-if="row._oferta"
            type="button"
            aria-label="Editar oferta"
            class="w-7 h-7 rounded-lg text-orange-400 hover:text-orange-600 hover:bg-orange-50 dark:hover:bg-orange-900/20 flex items-center justify-center transition"
            @click="openEditOfertaModal(row._oferta)"
          >
            <i class="fa-solid fa-tag text-[10px]"></i>
          </button>
          <button
            type="button"
            aria-label="Editar"
            class="w-7 h-7 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-900/20 flex items-center justify-center transition"
            @click="openEditModal(row)"
          >
            <i class="fa-solid fa-pen text-[10px]"></i>
          </button>
          <button
            v-if="!mostrarBorrados"
            type="button"
            aria-label="Eliminar"
            class="w-7 h-7 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-900/20 flex items-center justify-center transition"
            @click="confirmDelete(row)"
          >
            <i class="fa-solid fa-trash text-[10px]"></i>
          </button>
        </div>
      </template>
    </BaseTable>

    <div class="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400 font-medium px-1 pt-1">
      <div class="flex items-center gap-3">
        <span>
          <span class="font-bold text-slate-900 dark:text-white">{{ filteredProducts.length }}</span>
          de <span class="font-semibold">{{ products.length }}</span> producto{{ products.length !== 1 ? 's' : '' }}
        </span>
        <span
          v-if="activeFilterCount > 0 || hasSearch"
          class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-brand-50 dark:bg-brand-900/30 text-brand-700 dark:text-brand-300 text-[10px] font-semibold"
        >
          <i class="fa-solid fa-filter text-[9px]"></i>
          {{ activeFilterCount + (hasSearch ? 1 : 0) }} filtro{{ (activeFilterCount + (hasSearch ? 1 : 0)) !== 1 ? 's' : '' }} activo{{ (activeFilterCount + (hasSearch ? 1 : 0)) !== 1 ? 's' : '' }}
        </span>
      </div>
      <button
        v-if="activeFilterCount > 0 || hasSearch"
        type="button"
        class="text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1 transition"
        @click="clearAllFilters"
      >
        <i class="fa-solid fa-filter-circle-xmark"></i>
        Limpiar
      </button>
    </div>
    </template>

    <!-- Tab Ofertas: gestión de promociones de todo el catálogo -->
    <template v-else>
      <div class="space-y-4">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p class="text-xs text-slate-500 dark:text-slate-400">
            <strong class="font-semibold text-slate-700 dark:text-slate-200">{{ ofertasActivasCount }}</strong>
            {{ ofertasActivasCount === 1 ? 'activa' : 'activas' }}
            · {{ ofertaTabCount('vencidas') }} vencida{{ ofertaTabCount('vencidas') === 1 ? '' : 's' }}
            · {{ ofertaTabCount('desactivadas') }} desactivada{{ ofertaTabCount('desactivadas') === 1 ? '' : 's' }}
          </p>
          <div class="flex gap-2">
            <button
              v-for="tab in ['activas','vencidas','desactivadas']"
              :key="tab"
              type="button"
              class="px-3 py-1.5 rounded-lg text-xs font-semibold transition border"
              :class="ofertaTab === tab
                ? 'bg-brand-600 text-white border-brand-600'
                : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
              @click="ofertaTab = tab"
            >
              {{ tab.charAt(0).toUpperCase() + tab.slice(1) }}
              <span class="ml-1 opacity-70">({{ ofertaTabCount(tab) }})</span>
            </button>
          </div>
        </div>

        <BaseTable
          :columns="ofertasTableColumns"
          :rows="ofertasFiltradasGestion"
          empty-icon="fa-tags"
          empty-title="Sin ofertas"
          empty-text="No hay ofertas en esta categoría."
        >
          <template #producto="{ row }">
            <div class="min-w-0">
              <p class="text-xs font-semibold text-slate-900 dark:text-white truncate">{{ row.producto_nombre }}</p>
              <p v-if="row.descripcion" class="text-[10px] text-slate-400 truncate">{{ row.descripcion }}</p>
            </div>
          </template>
          <template #beneficio="{ row }">
            <span class="inline-flex items-center gap-1.5 whitespace-nowrap">
              <BaseBadge :variant="ofertaTipoColor(row.tipo)" size="xs">{{ ofertaTipoLabel(row.tipo) }}</BaseBadge>
              <span class="font-mono-data font-bold text-slate-800 dark:text-slate-100">
                {{ row.tipo === '2x1' ? `2x1 (${row.requiere_cantidad || 2} u.)` : row.tipo === 'porcentaje' ? `${row.valor}%` : fc(row.valor) }}
              </span>
            </span>
          </template>
          <template #vigencia="{ row }">
            <div class="text-[11px] text-slate-500 dark:text-slate-400 leading-snug">
              <span>{{ row.fecha_inicio ? formatDateShort(row.fecha_inicio) : '—' }} → {{ row.fecha_fin ? formatDateShort(row.fecha_fin) : 'sin fin' }}</span>
              <span v-if="row.max_unidades || row.unidades_vendidas" class="block text-[10px] text-slate-400">
                {{ row.unidades_vendidas || 0 }}/{{ row.max_unidades || '∞' }} vendidas
              </span>
            </div>
          </template>
          <template #estado="{ row }">
            <BaseBadge
              :variant="row.estado === 'activa' ? 'success' : row.estado === 'vencida' ? 'warning' : 'default'"
              size="xs"
            >
              {{ row.estado === 'activa' ? 'Activa' : row.estado === 'vencida' ? 'Vencida' : 'Desactivada' }}
            </BaseBadge>
          </template>
          <template #acciones="{ row }">
            <div class="flex items-center justify-end gap-1">
              <button
                type="button"
                class="w-8 h-8 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-900/20 flex items-center justify-center transition"
                :title="row.activo ? 'Desactivar' : 'Activar'"
                :aria-label="row.activo ? 'Desactivar oferta' : 'Activar oferta'"
                @click="toggleOfertaActiva(row)"
              ><i :class="row.activo ? 'fa-solid fa-toggle-on' : 'fa-solid fa-toggle-off'" class="text-sm"></i></button>
              <button
                type="button"
                class="w-8 h-8 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-900/20 flex items-center justify-center transition"
                title="Duplicar"
                aria-label="Duplicar oferta"
                @click="duplicarOferta(row)"
              ><i class="fa-solid fa-copy text-[11px]"></i></button>
              <button
                type="button"
                class="w-8 h-8 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-900/20 flex items-center justify-center transition"
                title="Editar"
                aria-label="Editar oferta"
                @click="openEditOfertaModal(row)"
              ><i class="fa-solid fa-pen text-[11px]"></i></button>
              <button
                type="button"
                class="w-8 h-8 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-900/20 flex items-center justify-center transition"
                title="Eliminar"
                aria-label="Eliminar oferta"
                @click="confirmDeleteOferta(row)"
              ><i class="fa-solid fa-trash text-[11px]"></i></button>
            </div>
          </template>
        </BaseTable>
      </div>
    </template>

    <!-- Create/Edit Modal (v2) -->
    <BaseModal v-model="showModal" size="3xl" :show-close="false" full-mobile @close="closeModal">
      <template #header="{ close }">
        <div class="flex items-center gap-3 min-w-0 flex-1">
          <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-violet-600 text-white shadow-lg shadow-brand-900/25">
            <i :class="editingProduct ? 'fa-solid fa-pen' : 'fa-solid fa-plus'"></i>
          </div>
          <div class="min-w-0">
            <h3 class="font-display text-base sm:text-lg font-bold text-slate-900 dark:text-white leading-tight">
              {{ editingProduct ? 'Editar producto' : 'Nuevo producto' }}
            </h3>
            <p class="text-xs text-slate-500 dark:text-slate-400 truncate">
              {{ editingProduct ? ([form.marca, form.nombre].filter(Boolean).join(' · ') || 'Sin nombre') : 'Completá los datos para agregarlo al catálogo' }}
            </p>
          </div>
        </div>
        <button type="button" aria-label="Cerrar" class="w-9 h-9 shrink-0 rounded-xl flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors" @click="close">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </template>

      <div v-if="editingProduct" class="mb-5 flex items-center gap-1 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 p-1" role="tablist" aria-label="Secciones del producto">
        <button
          v-for="t in productoModalTabs" :key="t.id" type="button" role="tab" :aria-selected="modalTab === t.id"
          class="flex-1 inline-flex items-center justify-center gap-1.5 h-9 px-2 rounded-lg text-xs font-semibold transition-all"
          :class="modalTab === t.id ? 'bg-white dark:bg-slate-900 text-brand-700 dark:text-brand-300 shadow-sm ring-1 ring-slate-200 dark:ring-slate-700' : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'"
          @click="modalTab = t.id"
        ><i :class="t.icon"></i>{{ t.label }}</button>
      </div>

      <form class="space-y-5" @submit.prevent="saveProduct">
        <template v-if="modalTab === 'general'">
          <!-- Identificación -->
          <section class="rounded-2xl border border-slate-200 dark:border-slate-700/80 p-4 sm:p-5 space-y-4">
            <div class="flex items-center gap-2">
              <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-50 dark:bg-brand-900/30 text-brand-600 dark:text-brand-300 text-xs"><i class="fa-solid fa-barcode"></i></span>
              <h4 class="font-display text-sm font-bold text-slate-900 dark:text-white">Identificación</h4>
            </div>
            <BaseInput v-model="form.nombre" label="Nombre del producto" placeholder="Nombre del producto" required />
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <div class="flex gap-2">
                  <BaseInput
                    v-model="form.codigo_barras"
                    label="Código de barras"
                    placeholder="779..."
                    input-class="font-mono-data"
                    required
                    :disabled="lookingUp"
                    :loading="lookingUp"
                    @enter="lookupBarcode"
                  />
                  <BaseButton
                    type="button"
                    variant="secondary"
                    size="md"
                    class="self-end mb-1 shrink-0"
                    :disabled="lookingUp"
                    title="Buscar en fuentes externas"
                    @click="lookupBarcode"
                  >
                    <i class="fa-solid fa-magnifying-glass"></i>
                  </BaseButton>
                </div>
                <p v-if="showBarcodeHint" class="text-[10px] text-brand-600 dark:text-brand-400 font-semibold mt-1.5 flex items-center gap-1">
                  <i class="fa-solid fa-circle-info"></i> Código genérico. Si el producto tiene código real, reemplazalo acá.
                </p>
              </div>
              <BaseInput v-model="form.marca" label="Marca" placeholder="Marca" />
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div class="flex items-end gap-2">
                <div class="flex-1 min-w-0">
                  <BaseSelect
                    v-model="form.categoria_id"
                    label="Categoría"
                    :options="categories.map(c => ({ value: c.id, label: c.nombre }))"
                    option-value="value"
                    option-label="label"
                    required
                  />
                </div>
                <BaseButton variant="ghost" size="sm" aria-label="Nueva categoría" class="shrink-0 mb-0.5" @click="showCatQuick = true">
                  <i class="fa-solid fa-plus"></i>
                </BaseButton>
              </div>
              <div class="flex items-end gap-2">
                <div class="flex-1 min-w-0">
                  <BaseSelect
                    v-model="form.sector_id"
                    label="Sector"
                    :options="[{ value: null, label: 'Sin sector' }, ...sectores.map(s => ({ value: s.id, label: s.nombre }))]"
                    option-value="value"
                    option-label="label"
                    placeholder=""
                  />
                </div>
                <BaseButton variant="ghost" size="sm" aria-label="Nuevo sector" class="shrink-0 mb-0.5" @click="showSectorQuick = true">
                  <i class="fa-solid fa-plus"></i>
                </BaseButton>
              </div>
              <div v-if="!editingProduct" class="flex items-end gap-2">
                <div class="flex-1 min-w-0">
                  <label class="block text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase mb-1">Proveedor</label>
                  <select v-model="form.proveedor_id" class="w-full px-3 py-2 text-sm bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition">
                    <option :value="null">Sin proveedor</option>
                    <option v-for="p in proveedores" :key="p.id" :value="p.id">{{ p.nombre }}</option>
                  </select>
                </div>
                <BaseButton variant="ghost" size="sm" aria-label="Nuevo proveedor" class="shrink-0 mb-0.5" @click="showProvQuick = true">
                  <i class="fa-solid fa-plus"></i>
                </BaseButton>
              </div>
            </div>

            <div v-if="showCatQuick" class="p-3 bg-brand-50 dark:bg-brand-900/20 border border-brand-200 dark:border-brand-800/40 rounded-xl flex items-center gap-2">
              <BaseInput v-model="newCatNombre" placeholder="Nombre de la categoría" size="sm" class="flex-1" @enter="quickCreateCategoria" />
              <BaseButton variant="primary" size="xs" @click="quickCreateCategoria">Crear</BaseButton>
              <BaseButton variant="ghost" size="xs" @click="showCatQuick = false"><i class="fa-solid fa-xmark"></i></BaseButton>
            </div>
            <div v-if="showSectorQuick" class="p-3 bg-brand-50 dark:bg-brand-900/20 border border-brand-200 dark:border-brand-800/40 rounded-xl flex items-center gap-2">
              <BaseInput v-model="newSectorNombre" placeholder="Nombre del sector" size="sm" class="flex-1" @enter="quickCreateSector" />
              <BaseButton variant="primary" size="xs" @click="quickCreateSector">Crear</BaseButton>
              <BaseButton variant="ghost" size="xs" @click="showSectorQuick = false"><i class="fa-solid fa-xmark"></i></BaseButton>
            </div>
            <div v-if="showProvQuick" class="p-3 bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800/40 rounded-xl space-y-2">
              <BaseInput v-model="newProvNombre" placeholder="Nombre del proveedor" size="sm" />
              <BaseInput v-model="newProvCelular" placeholder="Celular (opcional)" type="tel" size="sm" />
              <div class="flex items-center gap-2">
                <BaseButton variant="primary" size="xs" @click="quickCreateProveedor">Crear proveedor</BaseButton>
                <BaseButton variant="ghost" size="xs" @click="showProvQuick = false"><i class="fa-solid fa-xmark"></i></BaseButton>
              </div>
            </div>
          </section>

          <!-- Precios y stock -->
          <section class="rounded-2xl border border-slate-200 dark:border-slate-700/80 p-4 sm:p-5 space-y-4">
            <div class="flex items-center gap-2">
              <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 dark:bg-emerald-900/30 text-emerald-600 dark:text-emerald-300 text-xs"><i class="fa-solid fa-coins"></i></span>
              <h4 class="font-display text-sm font-bold text-slate-900 dark:text-white">Precios y stock</h4>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <BaseInput v-model.number="form.precio_costo" label="Precio costo" type="number" step="0.01" min="0" required input-class="font-mono-data text-right" />
              <BaseInput v-model.number="form.precio_venta" :label="form.tipo_venta === 'kilo' ? 'Precio por kg' : 'Precio venta'" type="number" step="0.01" min="0" required input-class="font-mono-data text-right" />
            </div>
            <div
              v-if="margenForm"
              class="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-xs"
              :class="margenForm.ok ? 'border-emerald-200 dark:border-emerald-800/50 bg-emerald-50/70 dark:bg-emerald-900/20 text-emerald-700 dark:text-emerald-300' : 'border-rose-200 dark:border-rose-800/50 bg-rose-50/70 dark:bg-rose-900/20 text-rose-700 dark:text-rose-300'"
            >
              <span class="font-semibold"><i class="fa-solid fa-chart-line mr-1.5"></i>Margen estimado</span>
              <span class="font-mono-data font-bold">{{ margenForm.monto >= 0 ? '+' : '' }}{{ fc(margenForm.monto) }} · {{ margenForm.pct }}%</span>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <BaseInput
                v-model.number="form.stock_actual"
                :label="editingProduct ? 'Stock (según lotes)' : 'Stock inicial'"
                type="number"
                min="0"
                :required="!editingProduct"
                :disabled="!!editingProduct"
                input-class="font-mono-data text-right"
              >
                <template v-if="editingProduct" #hint>
                  <span class="text-[10px] text-emerald-600 dark:text-emerald-400">
                    Calculado desde los lotes.
                    <button type="button" class="underline hover:no-underline" @click="modalTab = 'lotes'">Gestionar lotes</button>
                  </span>
                </template>
              </BaseInput>
              <BaseInput v-model.number="form.stock_minimo" label="Stock mínimo" type="number" min="0" input-class="font-mono-data text-right">
                <template #hint><span class="text-[10px] text-slate-400">0 = sin alerta de bajo stock</span></template>
              </BaseInput>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
              <div>
                <label class="block mb-1.5 text-xs font-semibold text-slate-700 dark:text-slate-300">Tipo de venta</label>
                <div class="grid grid-cols-2 gap-1 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 p-1" role="group" aria-label="Tipo de venta">
                  <button
                    v-for="opt in [{ v: 'unidad', l: 'Por unidad', i: 'fa-solid fa-cube' }, { v: 'kilo', l: 'Por kilo', i: 'fa-solid fa-weight-scale' }]"
                    :key="opt.v"
                    type="button"
                    :aria-pressed="form.tipo_venta === opt.v"
                    class="h-9 rounded-lg text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition-all"
                    :class="form.tipo_venta === opt.v ? 'bg-white dark:bg-slate-900 text-brand-700 dark:text-brand-300 shadow-sm ring-1 ring-slate-200 dark:ring-slate-700' : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'"
                    @click="form.tipo_venta = opt.v"
                  ><i :class="opt.i"></i>{{ opt.l }}</button>
                </div>
              </div>
              <BaseToggle v-model="form.controla_stock" label="Controlar stock" description="Desactivalo en fraccionados (panadería, fiambrería): no descuenta lotes ni genera alertas." />
            </div>
          </section>

          <!-- Etiquetas y otros -->
          <section class="rounded-2xl border border-slate-200 dark:border-slate-700/80 p-4 sm:p-5 space-y-4">
            <div class="flex items-center gap-2">
              <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-50 dark:bg-amber-900/30 text-amber-600 dark:text-amber-300 text-xs"><i class="fa-solid fa-tags"></i></span>
              <h4 class="font-display text-sm font-bold text-slate-900 dark:text-white">Etiquetas y otros</h4>
            </div>
            <BaseInput v-model="form.grupo_etiqueta" label="Grupo de etiqueta" placeholder="Ej: Ades 1 L (opcional)">
              <template #hint><span class="text-[10px] text-slate-400">Las variantes con el mismo grupo (sabores, colores) comparten una sola etiqueta de precio</span></template>
            </BaseInput>
            <BaseToggle v-if="form.grupo_etiqueta" v-model="form.etiqueta_propia" label="Etiqueta propia" description="Imprimir este producto con su propia etiqueta aunque tenga grupo (oferta, edición especial con otro precio)." />
            <BaseToggle v-model="form.destacado_pos" label="Fijar primero en POS" description="Aparece arriba de todo en POS 1 y POS 2, incluso al buscar." />
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <BaseInput v-model="form.fecha_vencimiento" label="Fecha de vencimiento (opcional)" type="date" />
              <BaseInput v-model="form.observaciones" label="Observaciones (opcional)" placeholder="Notas internas sobre este producto..." />
            </div>
          </section>
        </template>

        <div v-show="editingProduct && modalTab === 'lotes'" class="space-y-3">
          <ProductoLotesManager
            v-if="editingProduct"
            :producto-id="editingProduct.id"
            :revision-pendiente="!!editingProduct.flag_revision_stock"
            @actualizado="productosStore.refreshProductos()"
          />
        </div>

        <div v-show="editingProduct && modalTab === 'proveedores'" class="space-y-3">
          <ProductoProveedoresManager
            v-if="editingProduct"
            :producto-id="editingProduct.id"
            :proveedores="proveedores"
          />
        </div>

        <div v-if="formError" role="alert" class="p-3 bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-300 rounded-xl border border-red-100 dark:border-red-800/50 text-xs font-medium flex items-center gap-2">
          <i class="fa-solid fa-triangle-exclamation"></i>{{ formError }}
        </div>
      </form>

      <template #footer>
        <div class="flex flex-col-reverse sm:flex-row sm:items-center gap-2 sm:gap-3">
          <p class="hidden sm:block flex-1 text-[11px] text-slate-400">
            {{ editingProduct ? 'Los cambios se guardan al confirmar.' : 'El producto queda disponible para venderlo al instante.' }}
          </p>
          <BaseButton variant="secondary" class="sm:flex-none" @click="closeModal">Cancelar</BaseButton>
          <BaseButton variant="primary" type="button" :loading="saving" class="sm:min-w-[170px]" @click="saveProduct">
            <i :class="saving ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-floppy-disk'"></i>
            {{ saving ? 'Guardando...' : (editingProduct ? 'Guardar cambios' : 'Crear producto') }}
          </BaseButton>
        </div>
      </template>
    </BaseModal>

    <!-- Ofertas del producto modal -->
    <BaseModal v-model="showOfertasProducto" :title="`Ofertas de ${ofertasProductoTarget?.nombre || ''}`" size="lg">
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <p class="text-xs text-slate-500 dark:text-slate-400">Un producto puede tener varias ofertas. Activá, desactivá, duplicá o editá cada una.</p>
          <BaseButton variant="primary" size="xs" @click="openCreateOfertaModal(ofertasProductoTarget?.id); showOfertasProducto = false">
            <i class="fa-solid fa-plus"></i> Nueva oferta
          </BaseButton>
        </div>
        <div v-if="ofertasDelProducto.length" class="border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden">
          <table class="w-full text-xs">
            <thead class="bg-slate-50 dark:bg-slate-800 text-slate-500 dark:text-slate-400 uppercase text-[10px]">
              <tr>
                <th class="px-3 py-2 text-left">#</th>
                <th class="px-3 py-2 text-left">Tipo</th>
                <th class="px-3 py-2 text-right">Valor</th>
                <th class="px-3 py-2 text-left">Vigencia</th>
                <th class="px-3 py-2 text-center">Estado</th>
                <th class="px-3 py-2 text-right">Acciones</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
              <tr v-for="o in ofertasDelProducto" :key="o.id" class="hover:bg-slate-50 dark:hover:bg-slate-800/60">
                <td class="px-3 py-2 font-mono-data text-slate-500 dark:text-slate-400">{{ o.id }}</td>
                <td class="px-3 py-2 text-slate-600 dark:text-slate-300">{{ o.tipo }}</td>
                <td class="px-3 py-2 text-right font-mono-data whitespace-nowrap">{{ o.tipo === '2x1' ? '2x1' : o.tipo === 'porcentaje' ? o.valor + '%' : '$' + o.valor }}</td>
                <td class="px-3 py-2 text-slate-500 dark:text-slate-400 whitespace-nowrap">
                  {{ o.fecha_inicio ? formatDateShort(o.fecha_inicio) : '—' }} → {{ o.fecha_fin ? formatDateShort(o.fecha_fin) : '∞' }}
                </td>
                <td class="px-3 py-2 text-center">
                  <BaseBadge :variant="o.activo ? 'success' : 'default'" size="xs">{{ o.activo ? 'Activa' : 'Inactiva' }}</BaseBadge>
                </td>
                <td class="px-3 py-2 text-right whitespace-nowrap">
                  <button type="button" class="text-slate-400 hover:text-emerald-600 mr-2" :title="o.activo ? 'Desactivar' : 'Activar'" @click="toggleOfertaActiva(o)">
                    <i :class="o.activo ? 'fa-solid fa-toggle-on' : 'fa-solid fa-toggle-off'" class="text-[11px]"></i>
                  </button>
                  <button type="button" class="text-slate-400 hover:text-brand-600 mr-2" title="Duplicar" @click="duplicarOferta(o)">
                    <i class="fa-solid fa-copy text-[10px]"></i>
                  </button>
                  <button type="button" class="text-slate-400 hover:text-brand-600 mr-2" title="Editar" @click="openEditOfertaModal(o); showOfertasProducto = false">
                    <i class="fa-solid fa-pen text-[10px]"></i>
                  </button>
                  <button type="button" class="text-slate-400 hover:text-rose-600" title="Eliminar" @click="confirmDeleteOferta(o)">
                    <i class="fa-solid fa-trash text-[10px]"></i>
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="py-8 text-center text-xs text-slate-400">Este producto no tiene ofertas. Creá una nueva.</div>
      </div>
      <template #footer>
        <BaseButton variant="secondary" class="w-full" @click="showOfertasProducto = false">Cerrar</BaseButton>
      </template>
    </BaseModal>

    <!-- Delete confirmation modal -->
    <BaseModal v-model="deleteTarget" title="Eliminar Producto" size="sm" :close-on-overlay="true">
      <div class="text-center">
        <div class="w-12 h-12 rounded-2xl bg-red-50 dark:bg-red-900/20 flex items-center justify-center mx-auto mb-3">
          <i class="fa-solid fa-triangle-exclamation text-red-500 text-xl"></i>
        </div>
        <h3 class="text-lg font-bold text-slate-950 dark:text-white font-display mb-1">Eliminar Producto</h3>
        <p class="text-sm text-slate-500 dark:text-slate-400 mb-5">
          ¿Estás seguro de eliminar <strong class="text-slate-900 dark:text-slate-100">{{ deleteTarget?.nombre }}</strong>? Deja de aparecer en el POS. Podés recuperarlo desde el filtro Borrados.
        </p>
        <div class="flex items-center gap-3">
          <BaseButton variant="secondary" class="flex-1" @click="deleteTarget = null">Cancelar</BaseButton>
          <BaseButton variant="danger" :loading="deleting" class="flex-1" @click="executeDelete">
            <i :class="deleting ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-trash'"></i>
            {{ deleting ? 'Eliminando...' : 'Eliminar' }}
          </BaseButton>
        </div>
      </div>
    </BaseModal>

    <!-- Revisión de stock Modal -->
    <BaseModal v-model="revisionTarget" title="Resolver revisión de stock" size="sm" :close-on-overlay="true">
      <div class="text-center">
        <div class="w-12 h-12 rounded-2xl bg-rose-50 dark:bg-rose-900/20 flex items-center justify-center mx-auto mb-3">
          <i class="fa-solid fa-flag text-rose-500 text-xl"></i>
        </div>
        <h3 class="text-lg font-bold text-slate-950 dark:text-white font-display mb-1">{{ revisionTarget?.nombre }}</h3>
        <p class="text-sm text-slate-500 dark:text-slate-400 mb-1">
          Se vendió por encima del stock registrado en lotes
          <template v-if="revisionTarget?.deficit_stock"> (déficit: <strong class="text-rose-600 dark:text-rose-400">{{ revisionTarget?.deficit_stock }}</strong> u.)</template>.
        </p>
        <p class="text-xs text-slate-400 dark:text-slate-500 mb-4">Realizá el conteo físico y cargá lo que encontrás para corregir el stock.</p>
        <form class="space-y-4" @submit.prevent="resolverRevision">
          <BaseInput
            v-model="revisionStockReal"
            label="Stock físico real (conteo)"
            type="number"
            step="0.01"
            min="0"
            placeholder="u."
            hint="Si lo dejás vacío, solo se limpia la bandera sin ajustar stock."
          />
          <div class="flex items-center gap-3">
            <BaseButton variant="secondary" class="flex-1" type="button" @click="revisionTarget = null">Cancelar</BaseButton>
            <BaseButton variant="danger" class="flex-1" type="submit" :loading="resolvingRevision">
              <i :class="resolvingRevision ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-check'"></i>
              {{ resolvingRevision ? 'Resolviendo...' : 'Resolver revisión' }}
            </BaseButton>
          </div>
        </form>
      </div>
    </BaseModal>

    <!-- Oferta Modal -->
    <BaseModal v-model="showOfertaModal" :title="editingOferta ? 'Editar Oferta' : 'Nueva Oferta'" size="md">
      <form class="space-y-4" @submit.prevent="saveOferta">
        <BaseSelect
          v-model="ofertaForm.producto_id"
          label="Producto"
          :options="products.map(p => ({ value: p.id, label: p.nombre }))"
          option-value="value"
          option-label="label"
          required
        />

        <BaseSelect
          v-model="ofertaForm.tipo"
          label="Tipo de Oferta"
          :options="[
            { value: 'porcentaje', label: 'Porcentaje (%)' },
            { value: 'monto_fijo', label: 'Monto Fijo ($)' },
            { value: '2x1', label: '2x1 (Llevá 2, Pagá 1)' }
          ]"
          option-value="value"
          option-label="label"
          required
        />

        <div v-if="ofertaForm.tipo !== '2x1'" class="grid grid-cols-2 gap-4">
          <BaseInput
            v-model.number="ofertaForm.valor"
            :label="ofertaForm.tipo === 'porcentaje' ? 'Porcentaje (%)' : 'Monto ($)'"
            type="number"
            step="0.01"
            min="0"
            required
            input-class="font-mono-data text-right"
          />
          <BaseInput
            v-model.number="ofertaForm.requiere_cantidad"
            label="Cantidad Mínima"
            type="number"
            min="1"
            required
            input-class="font-mono-data text-right"
          />
        </div>

        <div v-else class="grid grid-cols-2 gap-4">
          <BaseInput
            v-model.number="ofertaForm.requiere_cantidad"
            label="Cantidad Mínima"
            type="number"
            min="2"
            required
            input-class="font-mono-data text-right"
            placeholder="2"
          />
          <div class="flex items-end">
            <p class="text-xs text-slate-500 dark:text-slate-400">2x1: 50% de descuento automático al llevar 2+ unidades</p>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <BaseInput
            v-model="ofertaForm.fecha_inicio"
            label="Fecha Inicio"
            type="datetime-local"
          />
          <BaseInput
            v-model="ofertaForm.fecha_fin"
            label="Fecha Fin (opcional)"
            type="datetime-local"
          />
        </div>

        <BaseInput
          v-model.number="ofertaForm.max_unidades"
          label="Máx. Unidades en Oferta (opcional)"
          type="number"
          min="1"
          input-class="font-mono-data text-right"
        />

        <BaseInput
          v-model="ofertaForm.descripcion"
          label="Descripción (opcional)"
          placeholder="Ej: Liquidación de stock, Promoción especial..."
        />

        <!-- Preview de margen (ayuda a no vender a pérdida) -->
        <div v-if="ofertaMargen" class="p-3 rounded-xl border text-xs space-y-1"
             :class="ofertaMargen.ok ? 'bg-emerald-50 dark:bg-emerald-900/20 border-emerald-200 dark:border-emerald-800/40' : 'bg-rose-50 dark:bg-rose-900/20 border-rose-200 dark:border-rose-800/40'">
          <div class="flex justify-between">
            <span class="text-slate-500 dark:text-slate-400">Precio oferta</span>
            <span class="font-mono-data font-bold" :class="ofertaMargen.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'">{{ fc(ofertaMargen.precioOferta) }}</span>
          </div>
          <div class="flex justify-between">
            <span class="text-slate-500 dark:text-slate-400">Costo</span>
            <span class="font-mono-data">{{ fc(ofertaMargen.costo) }}</span>
          </div>
          <div class="flex justify-between font-semibold">
            <span>Margen</span>
            <span class="font-mono-data" :class="ofertaMargen.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'">
              {{ ofertaMargen.margen >= 0 ? '+' : '' }}{{ fc(ofertaMargen.margen) }} ({{ ofertaMargen.margenPct }}%)
            </span>
          </div>
          <p v-if="!ofertaMargen.ok" class="text-rose-600 dark:text-rose-400 font-semibold mt-1">
            ⚠️ La oferta queda por debajo del costo.
          </p>
        </div>
      </form>

      <template #footer>
        <div class="flex items-center gap-3">
          <BaseButton variant="secondary" class="flex-1" @click="closeOfertaModal">Cancelar</BaseButton>
          <BaseButton variant="primary" type="submit" :loading="savingOferta" class="flex-1" @click.prevent="saveOferta">
            <i :class="savingOferta ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-tag'"></i>
            {{ savingOferta ? 'Guardando...' : (editingOferta ? 'Actualizar' : 'Crear Oferta') }}
          </BaseButton>
        </div>
      </template>
    </BaseModal>

    <!-- Delete Oferta Modal -->
    <BaseModal v-model="deleteOfertaTarget" title="Eliminar Oferta" size="sm" :close-on-overlay="true">
      <div class="text-center">
        <div class="w-12 h-12 rounded-2xl bg-orange-50 dark:bg-orange-900/20 flex items-center justify-center mx-auto mb-3">
          <i class="fa-solid fa-tag text-orange-500 text-xl"></i>
        </div>
        <h3 class="text-lg font-bold text-slate-950 dark:text-white font-display mb-1">Eliminar Oferta</h3>
        <p class="text-sm text-slate-500 dark:text-slate-400 mb-5">
          ¿Estás seguro de eliminar esta oferta? Esta acción no se puede deshacer.
        </p>
        <div class="flex items-center gap-3">
          <BaseButton variant="secondary" class="flex-1" @click="deleteOfertaTarget = null">Cancelar</BaseButton>
          <BaseButton variant="danger" :loading="deletingOferta" class="flex-1" @click="executeDeleteOferta">
            <i :class="deletingOferta ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-trash'"></i>
            {{ deletingOferta ? 'Eliminando...' : 'Eliminar' }}
          </BaseButton>
        </div>
      </div>
    </BaseModal>

    <!-- Ver Producto Modal (v2) -->
    <BaseModal v-model="showViewModal" size="4xl" :show-close="false" @close="closeViewModal">
      <template #header="{ close }">
        <div class="flex items-center gap-3 min-w-0 flex-1">
          <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-indigo-600 text-white shadow-lg shadow-brand-900/25">
            <i class="fa-solid fa-eye"></i>
          </div>
          <div class="min-w-0">
            <p class="text-[10px] font-bold uppercase tracking-[0.18em] text-slate-400">Detalle de producto</p>
            <h3 class="font-display text-base sm:text-lg font-bold text-slate-900 dark:text-white truncate leading-tight">
              {{ viewProduct?.producto?.nombre || 'Cargando…' }}
            </h3>
          </div>
        </div>
        <button type="button" aria-label="Cerrar" class="w-9 h-9 shrink-0 rounded-xl flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors" @click="close">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </template>

      <div v-if="viewProduct" class="space-y-5">
        <!-- Hero del producto -->
        <div class="relative overflow-hidden rounded-2xl border border-slate-200 dark:border-slate-700/80 bg-gradient-to-br from-slate-50 via-white to-brand-50/40 dark:from-slate-800/80 dark:via-slate-900 dark:to-brand-950/30 p-4 sm:p-5">
          <div class="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-brand-500/10 blur-2xl"></div>
          <div class="relative flex flex-col sm:flex-row sm:items-center gap-4">
            <img
              v-if="viewProduct.producto.imagen_url"
              :src="viewProduct.producto.imagen_url"
              :alt="viewProduct.producto.nombre"
              class="w-16 h-16 sm:w-20 sm:h-20 rounded-2xl object-cover border border-white/60 dark:border-slate-700 shadow-md shrink-0"
            />
            <div v-else class="w-16 h-16 sm:w-20 sm:h-20 rounded-2xl shrink-0 flex items-center justify-center bg-gradient-to-br from-brand-500 to-violet-600 text-white font-display text-2xl font-bold shadow-lg shadow-brand-900/20 ring-1 ring-white/20">
              {{ (viewProduct.producto.nombre || '?').trim().slice(0, 2).toUpperCase() }}
            </div>
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-2 flex-wrap">
                <h4 class="font-display text-lg sm:text-xl font-bold text-slate-900 dark:text-white leading-tight">{{ viewProduct.producto.nombre }}</h4>
                <BaseBadge v-if="viewProduct.producto.destacado_pos" variant="warning" size="xs" title="Fijado primero en POS"><i class="fa-solid fa-star mr-1"></i>Fijado en POS</BaseBadge>
                <BaseBadge v-if="viewProduct.producto.controla_stock === false" variant="default" size="xs" title="No controla stock">s/ctrl stock</BaseBadge>
                <BaseBadge v-else-if="esStockBajo(viewProduct.producto)" variant="danger" size="xs">Stock bajo</BaseBadge>
                <BaseBadge v-else-if="esAgotado(viewProduct.producto)" variant="danger" size="xs">Sin stock</BaseBadge>
              </div>
              <p v-if="viewProduct.producto.marca" class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">{{ viewProduct.producto.marca }}</p>
              <div class="flex items-center gap-2 mt-2 flex-wrap">
                <span v-if="viewProduct.producto.codigo_barras" class="inline-flex items-center gap-1.5 font-mono-data text-[11px] text-slate-600 dark:text-slate-300 bg-white/80 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 px-2.5 py-1 rounded-lg">
                  <i class="fa-solid fa-barcode text-slate-400 text-[10px]"></i>{{ viewProduct.producto.codigo_barras }}
                  <button type="button" class="text-slate-400 hover:text-brand-600 dark:hover:text-brand-300 transition-colors" aria-label="Copiar código de barras" title="Copiar código" @click="copiarCodigo(viewProduct.producto.codigo_barras)">
                    <i class="fa-regular fa-copy text-[10px]"></i>
                  </button>
                </span>
                <BaseBadge v-if="viewProduct.producto.tipo_venta" variant="default" size="xs">{{ viewProduct.producto.tipo_venta === 'kilo' ? 'Por kilo' : 'Por unidad' }}</BaseBadge>
              </div>
            </div>
          </div>
        </div>

        <!-- KPIs -->
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div class="rounded-2xl border p-4" :class="esStockBajo(viewProduct.producto) || esAgotado(viewProduct.producto) ? 'border-rose-200 dark:border-rose-800/50 bg-rose-50/60 dark:bg-rose-950/20' : 'border-slate-200 dark:border-slate-700/80 bg-slate-50/70 dark:bg-slate-800/40'">
            <div class="flex items-center justify-between">
              <span class="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">Stock</span>
              <span class="flex h-7 w-7 items-center justify-center rounded-lg text-xs" :class="esStockBajo(viewProduct.producto) || esAgotado(viewProduct.producto) ? 'bg-rose-100 dark:bg-rose-900/40 text-rose-600 dark:text-rose-300' : 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-300'">
                <i class="fa-solid fa-boxes-stacked"></i>
              </span>
            </div>
            <div class="font-mono-data font-bold text-2xl mt-2" :class="esStockBajo(viewProduct.producto) || esAgotado(viewProduct.producto) ? 'text-rose-600 dark:text-rose-300' : 'text-slate-900 dark:text-white'">{{ formatNumber(viewProduct.producto.stock_actual) }}</div>
            <div class="text-[11px] text-slate-400 mt-0.5">Mínimo: {{ formatNumber(viewProduct.producto.stock_minimo) }}</div>
          </div>
          <div class="rounded-2xl border border-slate-200 dark:border-slate-700/80 bg-slate-50/70 dark:bg-slate-800/40 p-4">
            <div class="flex items-center justify-between">
              <span class="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">Precio venta</span>
              <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-300 text-xs"><i class="fa-solid fa-tag"></i></span>
            </div>
            <div class="font-mono-data font-bold text-2xl mt-2 text-emerald-600 dark:text-emerald-300">{{ fc(viewProduct.producto.precio_venta) }}</div>
            <div class="text-[11px] text-slate-400 mt-0.5">Costo: {{ fc(viewProduct.producto.precio_costo) }}</div>
          </div>
          <div class="rounded-2xl border border-slate-200 dark:border-slate-700/80 bg-slate-50/70 dark:bg-slate-800/40 p-4">
            <div class="flex items-center justify-between">
              <span class="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">Margen</span>
              <span class="flex h-7 w-7 items-center justify-center rounded-lg text-xs" :class="margen >= 0 ? 'bg-indigo-100 dark:bg-indigo-900/40 text-indigo-600 dark:text-indigo-300' : 'bg-rose-100 dark:bg-rose-900/40 text-rose-600 dark:text-rose-300'"><i class="fa-solid fa-chart-line"></i></span>
            </div>
            <div class="font-mono-data font-bold text-2xl mt-2" :class="margen >= 0 ? 'text-indigo-600 dark:text-indigo-300' : 'text-rose-600 dark:text-rose-300'">{{ margen >= 0 ? '+' : '' }}{{ fc(margen) }}</div>
            <div class="mt-2 flex items-center gap-2">
              <div class="h-1.5 flex-1 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
                <div class="h-full rounded-full" :class="margen >= 0 ? 'bg-indigo-500' : 'bg-rose-500'" :style="{ width: Math.max(0, Math.min(100, margenPct)) + '%' }"></div>
              </div>
              <span class="text-[11px] font-semibold text-slate-500 dark:text-slate-400">{{ margenPct }}%</span>
            </div>
          </div>
          <div class="rounded-2xl border border-slate-200 dark:border-slate-700/80 bg-slate-50/70 dark:bg-slate-800/40 p-4">
            <div class="flex items-center justify-between">
              <span class="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">Total vendido</span>
              <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-300 text-xs"><i class="fa-solid fa-cart-shopping"></i></span>
            </div>
            <div class="font-mono-data font-bold text-2xl mt-2 text-slate-900 dark:text-white">{{ formatNumber(viewProduct.historial_ventas.total_vendido) }}</div>
            <div class="text-[11px] text-slate-400 mt-0.5">Promedio: {{ formatNumber(viewProduct.historial_ventas.promedio_semanal) }}/sem</div>
          </div>
        </div>

        <!-- Historiales -->
        <div class="space-y-4">
          <div class="rounded-2xl border border-slate-200 dark:border-slate-700/80 overflow-hidden">
            <div class="flex items-center gap-2 px-4 py-3 bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-700">
              <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-100 dark:bg-indigo-900/40 text-indigo-600 dark:text-indigo-300 text-xs"><i class="fa-solid fa-truck"></i></span>
              <span class="font-display text-sm font-bold text-slate-800 dark:text-slate-100">Compras</span>
              <span class="ml-auto text-[11px] font-semibold text-slate-500 dark:text-slate-400 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 px-2 py-0.5 rounded-full">{{ viewProduct.historial_compras.length }} registro{{ viewProduct.historial_compras.length === 1 ? '' : 's' }}</span>
            </div>
            <div v-if="viewProduct.historial_compras.length" class="max-h-72 overflow-auto">
              <table class="w-full text-xs">
                <thead class="sticky top-0 z-10 bg-white dark:bg-slate-900">
                  <tr class="text-left text-[10px] uppercase tracking-wider text-slate-400 border-b border-slate-100 dark:border-slate-800">
                    <th class="px-3 py-2.5 font-semibold">Fecha</th>
                    <th class="px-3 py-2.5 font-semibold">Proveedor</th>
                    <th class="px-3 py-2.5 font-semibold">N°</th>
                    <th class="px-3 py-2.5 font-semibold text-right">Cant.</th>
                    <th class="px-3 py-2.5 font-semibold text-right">$/u</th>
                    <th class="px-3 py-2.5 font-semibold text-right">Subt.</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="c in viewProduct.historial_compras"
                    :key="c.compra_id || (c.fecha + c.numero_orden)"
                    class="border-b border-slate-50 dark:border-slate-800/50 last:border-0 hover:bg-indigo-50/60 dark:hover:bg-indigo-950/20 transition-colors cursor-pointer"
                    title="Ver detalle de la compra"
                    @click="verCompra(c.compra_id)"
                  >
                    <td class="px-3 py-2.5 font-mono-data text-slate-500 dark:text-slate-400 whitespace-nowrap">{{ formatFecha(c.fecha) }}</td>
                    <td class="px-3 py-2.5 text-slate-700 dark:text-slate-300 break-words">{{ c.proveedor }}</td>
                    <td class="px-3 py-2.5 font-mono-data text-[10px] text-indigo-600 dark:text-indigo-400 whitespace-nowrap">{{ c.numero_orden }}</td>
                    <td class="px-3 py-2.5 font-mono-data text-slate-600 dark:text-slate-400 text-right">{{ c.cantidad }}</td>
                    <td class="px-3 py-2.5 font-mono-data text-slate-600 dark:text-slate-400 text-right">{{ fc(c.precio_unitario) }}</td>
                    <td class="px-3 py-2.5 font-mono-data font-semibold text-slate-900 dark:text-white text-right">{{ fc(c.subtotal) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div v-else class="px-4 py-10 text-center">
              <i class="fa-solid fa-truck text-slate-300 dark:text-slate-600 text-2xl"></i>
              <p class="mt-2 text-xs text-slate-400">Sin compras registradas</p>
            </div>
          </div>

          <div class="rounded-2xl border border-slate-200 dark:border-slate-700/80 overflow-hidden">
            <div class="flex items-center gap-2 px-4 py-3 bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-700">
              <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-300 text-xs"><i class="fa-solid fa-chart-line"></i></span>
              <span class="font-display text-sm font-bold text-slate-800 dark:text-slate-100">Ventas</span>
              <span class="ml-auto text-[11px] font-semibold text-slate-500 dark:text-slate-400 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 px-2 py-0.5 rounded-full">
                {{ viewProduct.historial_ventas.total_vendido > 0 ? `Últimas ${viewProduct.historial_ventas.detalle?.length || 0}` : 'Sin ventas' }}
              </span>
            </div>
            <div v-if="viewProduct.historial_ventas.detalle?.length" class="max-h-72 overflow-auto">
              <table class="w-full text-xs">
                <thead class="sticky top-0 z-10 bg-white dark:bg-slate-900">
                  <tr class="text-left text-[10px] uppercase tracking-wider text-slate-400 border-b border-slate-100 dark:border-slate-800">
                    <th class="px-3 py-2.5 font-semibold">Fecha</th>
                    <th class="px-3 py-2.5 font-semibold">Venta</th>
                    <th class="px-3 py-2.5 font-semibold text-right">Cant.</th>
                    <th class="px-3 py-2.5 font-semibold text-right">$/u</th>
                    <th class="px-3 py-2.5 font-semibold text-right">Subt.</th>
                    <th class="px-3 py-2.5 font-semibold">Pago</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="v in viewProduct.historial_ventas.detalle" :key="v.venta_id" class="border-b border-slate-50 dark:border-slate-800/50 last:border-0">
                    <td class="px-3 py-2.5 font-mono-data text-slate-500 dark:text-slate-400 whitespace-nowrap">{{ formatFecha(v.fecha) }}</td>
                    <td class="px-3 py-2.5 font-mono-data text-[10px] text-slate-500 dark:text-slate-400 whitespace-nowrap">{{ v.numero }}</td>
                    <td class="px-3 py-2.5 font-mono-data text-slate-600 dark:text-slate-400 text-right">{{ v.cantidad }}</td>
                    <td class="px-3 py-2.5 font-mono-data text-slate-600 dark:text-slate-400 text-right">{{ fc(v.precio_unitario) }}</td>
                    <td class="px-3 py-2.5 font-mono-data font-semibold text-slate-900 dark:text-white text-right">{{ fc(v.subtotal) }}</td>
                    <td class="px-3 py-2.5 text-[10px] text-slate-400 whitespace-nowrap">{{ v.medio_pago || '—' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div v-else class="px-4 py-10 text-center">
              <i class="fa-solid fa-chart-line text-slate-300 dark:text-slate-600 text-2xl"></i>
              <p class="mt-2 text-xs text-slate-400">Sin ventas registradas</p>
            </div>
          </div>
        </div>

        <!-- Proveedores asociados -->
        <div class="rounded-2xl border border-slate-200 dark:border-slate-700/80 overflow-hidden">
          <div class="flex items-center gap-2 px-4 py-3 bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-700">
            <span class="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-50 dark:bg-brand-900/30 text-brand-600 dark:text-brand-300 text-xs"><i class="fa-solid fa-handshake"></i></span>
            <span class="font-display text-sm font-bold text-slate-800 dark:text-slate-100">Proveedores</span>
            <span class="ml-auto text-[11px] font-semibold text-slate-400">{{ viewProduct.proveedores.length }}</span>
          </div>
          <div v-if="viewProduct.proveedores.length" class="divide-y divide-slate-100 dark:divide-slate-800/60">
            <div v-for="p in viewProduct.proveedores" :key="p.id" class="flex items-center gap-3 px-4 py-3 text-xs">
              <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400">
                <i class="fa-solid fa-truck-field"></i>
              </div>
              <div class="flex-1 min-w-0">
                <div class="flex items-center gap-2 flex-wrap">
                  <span class="font-semibold text-slate-900 dark:text-white">{{ p.nombre }}</span>
                  <BaseBadge v-if="p.es_principal" variant="warning" size="xs">Principal</BaseBadge>
                  <BaseBadge v-else-if="!p.activo" variant="default" size="xs">Inactivo</BaseBadge>
                </div>
                <div class="text-slate-500 dark:text-slate-400 flex flex-wrap gap-x-4 gap-y-0.5 mt-1">
                  <span v-if="p.codigo_proveedor" class="font-mono-data"><i class="fa-solid fa-hashtag mr-1 text-[9px]"></i>{{ p.codigo_proveedor }}</span>
                  <span v-if="p.costo" class="font-mono-data"><i class="fa-solid fa-dollar-sign mr-1 text-[9px]"></i>{{ fc(p.costo) }}</span>
                  <span v-if="p.plazo_entrega_dias"><i class="fa-solid fa-truck mr-1 text-[9px]"></i>{{ p.plazo_entrega_dias }} días</span>
                </div>
              </div>
              <span class="text-slate-400 font-mono-data whitespace-nowrap hidden sm:inline">{{ p.cuit || '' }}</span>
            </div>
          </div>
          <div v-else class="px-4 py-8 text-center">
            <i class="fa-solid fa-handshake text-slate-300 dark:text-slate-600 text-2xl"></i>
            <p class="mt-2 text-xs text-slate-400">Sin proveedores asociados</p>
          </div>
        </div>
      </div>

      <div v-else class="space-y-5" aria-busy="true" aria-label="Cargando detalle del producto">
        <div class="h-28 rounded-2xl bg-slate-100 dark:bg-slate-800 animate-pulse"></div>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div v-for="n in 4" :key="n" class="h-28 rounded-2xl bg-slate-100 dark:bg-slate-800 animate-pulse"></div>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div class="h-64 rounded-2xl bg-slate-100 dark:bg-slate-800 animate-pulse"></div>
          <div class="h-64 rounded-2xl bg-slate-100 dark:bg-slate-800 animate-pulse"></div>
        </div>
      </div>

      <template #footer>
        <div class="flex items-center justify-end gap-2">
          <BaseButton variant="secondary" @click="closeViewModal">Cerrar</BaseButton>
          <BaseButton variant="primary" :disabled="!viewProduct" @click="editarDesdeVista">
            <i class="fa-solid fa-pen"></i> Editar producto
          </BaseButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>


