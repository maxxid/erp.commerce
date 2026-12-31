<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useToastStore } from '@/stores/toasts'
import { formatCurrency as fc } from '@/composables/useUtils'
import api from '@/services/api'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'
import ProductoResumen from '@/components/precios-online/ProductoResumen.vue'
import PreciosOnlinePanel from '@/components/precios-online/PreciosOnlinePanel.vue'
import AnalisisCompra from '@/components/precios-online/AnalisisCompra.vue'
import ColaStockBajo from '@/components/precios-online/ColaStockBajo.vue'
import { nombreFuenteDe } from '@/components/precios-online/fuentes'

const toast = useToastStore()

const modo = ref('comparar')
const barcodeInput = ref('')
const barcodeRef = ref(null)
const textSearch = ref('')
const loading = ref(false)
const loadingInfo = ref(false)
const resultados = ref([])
const productoInfo = ref(null)
const noEstaEnLocal = ref(false)
const busquedaRealizada = ref(false)
const errorPrecios = ref('')
const resultadoRef = ref(null)

const productosStockBajo = ref([])
const loadingStockBajo = ref(false)
const errorStockBajo = ref('')
const stockCargado = ref(false)
const stockFiltro = ref('')
const seleccionadoId = ref(null)

const analisis = ref(null)
const loadingAnalisis = ref(false)
const errorAnalisis = ref('')
const descargandoPdf = ref(false)
let analisisSeq = 0

const mostrarProductosProveedor = ref(false)
const productosProveedor = ref([])
const proveedorSeleccionado = ref(null)
const loadingProductosProveedor = ref(false)
const errorProductosProveedor = ref('')

function num(v) {
  if (v === null || v === undefined || v === '') return null
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}

async function cargarInfoLocal(id) {
  loadingInfo.value = true
  try {
    const info = await api.get(`/api/productos/${id}/info-detallada`)
    if (info?.producto) {
      const p = info.producto
      productoInfo.value = {
        id,
        nombre: p.nombre,
        marca: p.marca,
        precio_local: num(p.precio_venta),
        precio_costo: num(p.precio_costo),
        stock: num(p.stock_actual),
        stock_minimo: num(p.stock_minimo),
        imagen: p.imagen_url,
        proveedores: Array.isArray(info.proveedores) ? info.proveedores : [],
        ultima_compra: info.ultima_compra || null
      }
    }
  } catch (e) {
    toast.error(e?.data?.detail || e.message || 'No se pudo leer la info del producto')
  } finally {
    loadingInfo.value = false
  }
}

async function cargarAnalisis(id) {
  const seq = ++analisisSeq
  loadingAnalisis.value = true
  errorAnalisis.value = ''
  try {
    const resp = await api.get(`/api/productos/${id}/analisis-precios`)
    if (seq !== analisisSeq) return
    analisis.value = resp
  } catch (e) {
    if (seq !== analisisSeq) return
    errorAnalisis.value = e?.data?.detail || e.message || 'No se pudo cargar el historial de precios'
  } finally {
    if (seq === analisisSeq) loadingAnalisis.value = false
  }
}

async function buscarPrecios() {
  const barcode = barcodeInput.value.trim()
  if (!barcode) {
    toast.warning('Ingresá un código de barras')
    barcodeRef.value?.focus?.()
    return
  }
  if (loading.value) return

  analisisSeq++
  loading.value = true
  errorPrecios.value = ''
  resultados.value = []
  productoInfo.value = null
  analisis.value = null
  errorAnalisis.value = ''
  loadingAnalisis.value = false
  noEstaEnLocal.value = false
  textSearch.value = ''
  busquedaRealizada.value = true

  let fallo = ''

  try {
    let idLocal = null
    try {
      const lookup = await api.post('/api/productos/lookup', { barcode })
      idLocal = lookup?.id ?? null
    } catch (e) {
      if (e?.status === 404) noEstaEnLocal.value = true
      else fallo = e?.data?.detail || e.message || 'No se pudo consultar el catálogo'
    }

    if (idLocal) {
      await cargarInfoLocal(idLocal)
      cargarAnalisis(idLocal)
    }

    try {
      const precios = await api.get(`/api/productos/precios-online/${encodeURIComponent(barcode)}`)
      if (Array.isArray(precios)) {
        resultados.value = precios
          .map(r => ({
            fuente: r.fuente,
            nombre_fuente: r.nombre_fuente || '',
            experimental: r.experimental === true,
            nombre: r.nombre,
            marca: r.marca || '',
            precio: num(r.precio),
            url: r.url,
            descuento: r.descuento || null,
            imagen: r.imagen_url || '',
            diferencia_vs_local: num(r.diferencia_vs_local),
            porcentaje_vs_local: num(r.porcentaje_vs_local)
          }))
          .filter(r => r.precio !== null)
          .sort((a, b) => a.precio - b.precio)
      }
    } catch (e) {
      fallo = fallo || e?.data?.detail || e.message || 'Error al buscar precios online'
    }

    if (fallo && resultados.value.length === 0) errorPrecios.value = fallo
  } finally {
    loading.value = false
  }
}

async function cargarProductosStockBajo() {
  loadingStockBajo.value = true
  errorStockBajo.value = ''
  try {
    const resp = await api.get('/api/productos/stock-bajo')
    productosStockBajo.value = Array.isArray(resp) ? resp : []
    stockCargado.value = true
  } catch (e) {
    errorStockBajo.value = e?.data?.detail || e.message || 'Error al cargar productos con stock bajo'
  } finally {
    loadingStockBajo.value = false
  }
}

function cambiarModo(nuevo) {
  if (modo.value === nuevo) return
  modo.value = nuevo
  if (nuevo === 'reponer' && !stockCargado.value && !loadingStockBajo.value) {
    cargarProductosStockBajo()
  }
  if (nuevo === 'comparar' && window.matchMedia('(min-width: 1024px)').matches) {
    nextTick(() => barcodeRef.value?.focus?.())
  }
}

function seleccionarDesdeStock(producto) {
  seleccionadoId.value = producto.id
  barcodeInput.value = producto.codigo_barras
  buscarPrecios()
  if (window.matchMedia('(max-width: 1023px)').matches) {
    nextTick(() => {
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      resultadoRef.value?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' })
    })
  }
}

function buscarDesdeProveedor(producto) {
  barcodeInput.value = producto.codigo_barras
  seleccionadoId.value = null
  modo.value = 'comparar'
  mostrarProductosProveedor.value = false
  buscarPrecios()
}

async function verProductosProveedor(proveedor) {
  proveedorSeleccionado.value = proveedor
  mostrarProductosProveedor.value = true
  loadingProductosProveedor.value = true
  errorProductosProveedor.value = ''
  productosProveedor.value = []
  try {
    const resp = await api.get(`/api/proveedores/${proveedor.id}/productos`)
    productosProveedor.value = Array.isArray(resp) ? resp : []
  } catch (e) {
    errorProductosProveedor.value = e?.data?.detail || e.message || 'Error al cargar productos del proveedor'
  } finally {
    loadingProductosProveedor.value = false
  }
}

function abrirFuente(url) {
  if (url) window.open(url, '_blank', 'noopener,noreferrer')
}

async function descargarAnalisisPdf() {
  if (!productoInfo.value?.id || descargandoPdf.value) return
  descargandoPdf.value = true
  try {
    const url = `/api/productos/${productoInfo.value.id}/analisis-precios/pdf`
    const blob = await api.request('GET', url, null, null, { responseType: 'blob' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `analisis-precios-${productoInfo.value.id}.pdf`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(link.href)
  } catch (e) {
    toast.error(e?.data?.detail || e.message || 'No se pudo generar el PDF')
  } finally {
    descargandoPdf.value = false
  }
}

function limpiarBusqueda() {
  if (loading.value) return
  barcodeInput.value = ''
  textSearch.value = ''
  resultados.value = []
  productoInfo.value = null
  analisis.value = null
  errorAnalisis.value = ''
  loadingAnalisis.value = false
  noEstaEnLocal.value = false
  busquedaRealizada.value = false
  errorPrecios.value = ''
  seleccionadoId.value = null
  barcodeRef.value?.focus?.()
}

function refrescar() {
  if (modo.value === 'reponer') {
    if (!loadingStockBajo.value) cargarProductosStockBajo()
    if (productoInfo.value?.id) cargarAnalisis(productoInfo.value.id)
    return
  }
  if (barcodeInput.value.trim()) buscarPrecios()
}

const precioMasBajo = computed(() => resultados.value.find(r => r.precio !== null) || null)

const precioLocal = computed(() => productoInfo.value?.precio_local ?? null)

const ahorroContraLocal = computed(() => {
  const local = precioLocal.value
  const bajo = precioMasBajo.value
  if (local === null || !bajo) return null
  return Number((local - bajo.precio).toFixed(2))
})

const porcentajeContraLocal = computed(() => {
  const local = precioLocal.value
  const bajo = precioMasBajo.value
  if (local === null || !bajo || !bajo.precio) return null
  return Number((((local - bajo.precio) / bajo.precio) * 100).toFixed(1))
})

const filteredResultados = computed(() => {
  const q = textSearch.value.trim().toLowerCase()
  if (!q) return resultados.value
  return resultados.value.filter(r =>
    (r.nombre || '').toLowerCase().includes(q) ||
    (r.marca || '').toLowerCase().includes(q) ||
    (r.fuente || '').toLowerCase().includes(q) ||
    nombreFuenteDe(r).toLowerCase().includes(q)
  )
})

const renderedResultados = computed(() =>
  filteredResultados.value.map(r => ({
    ...r,
    esMasBajo: precioMasBajo.value?.fuente === r.fuente && r.precio === precioMasBajo.value?.precio
  }))
)

const estadoPrecios = computed(() => {
  if (loading.value) return 'cargando'
  if (errorPrecios.value) return 'error'
  if (resultados.value.length > 0) return renderedResultados.value.length > 0 ? 'resultados' : 'sin-coincidencias'
  if (productoInfo.value) return 'sin-fuentes'
  if (busquedaRealizada.value) return 'sin-resultados'
  return 'inicial'
})

const mostrarResumenDerecha = computed(() => modo.value === 'reponer')
const cargandoProducto = computed(() => loadingInfo.value || loading.value)
const refrescando = computed(() => loading.value || loadingStockBajo.value)

onMounted(() => {
  if (window.matchMedia('(min-width: 1024px)').matches) {
    nextTick(() => barcodeRef.value?.focus?.())
  }
  cargarProductosStockBajo()
})
</script>

<template>
  <div class="space-y-5">
    <div class="flex flex-col gap-3 lg:grid lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] lg:items-center">
      <div class="min-w-0">
        <h1 class="font-display text-xl font-bold tracking-tight text-slate-900 dark:text-white">Precios Online</h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">Compará precios online contra tu precio de venta y tu costo.</p>
      </div>

      <div class="flex items-center gap-2 w-full lg:contents">
        <div
          role="group"
          aria-label="Modo de trabajo"
          class="grid grid-cols-2 sm:flex gap-1 flex-1 lg:flex-none lg:justify-self-center rounded-2xl border border-brand-100 dark:border-brand-900/60 bg-brand-50/70 dark:bg-brand-900/20 p-1"
        >
          <button
            type="button"
            :aria-pressed="modo === 'comparar'"
            class="inline-flex items-center justify-center gap-1.5 sm:gap-2 rounded-xl px-2 sm:px-4 py-2.5 text-[12px] sm:text-sm font-semibold whitespace-nowrap transition-all duration-200"
            :class="modo === 'comparar'
              ? 'bg-brand-600 text-white shadow-sm shadow-brand-500/30'
              : 'text-brand-700 dark:text-brand-300 hover:bg-white/70 dark:hover:bg-slate-800/70'"
            @click="cambiarModo('comparar')"
          >
            <i class="fa-solid fa-barcode"></i>
            Comparar por código
          </button>
          <button
            type="button"
            :aria-pressed="modo === 'reponer'"
            class="inline-flex items-center justify-center gap-1.5 sm:gap-2 rounded-xl px-2 sm:px-4 py-2.5 text-[12px] sm:text-sm font-semibold whitespace-nowrap transition-all duration-200"
            :class="modo === 'reponer'
              ? 'bg-brand-600 text-white shadow-sm shadow-brand-500/30'
              : 'text-brand-700 dark:text-brand-300 hover:bg-white/70 dark:hover:bg-slate-800/70'"
            @click="cambiarModo('reponer')"
          >
            <i class="fa-solid fa-triangle-exclamation"></i>
            Reponer stock bajo
            <span
              v-if="stockCargado && productosStockBajo.length"
              class="hidden sm:inline-flex items-center justify-center rounded-full px-1.5 py-0.5 text-[11px] font-bold min-w-[22px]"
              :class="modo === 'reponer' ? 'bg-white/20 text-white' : 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300'"
            >{{ productosStockBajo.length }}</span>
          </button>
        </div>

        <BaseButton
          variant="secondary"
          size="md"
          :loading="refrescando"
          :disabled="modo === 'comparar' && !barcodeInput.trim()"
          aria-label="Actualizar"
          class="shrink-0 px-3 sm:px-4 lg:justify-self-end"
          @click="refrescar"
        >
          <i v-if="!refrescando" class="fa-solid fa-arrows-rotate"></i>
          <span class="hidden sm:inline">Actualizar</span>
        </BaseButton>
      </div>
    </div>

    <div class="grid grid-cols-1 xl:grid-cols-[minmax(0,440px)_minmax(0,1fr)] 2xl:grid-cols-[minmax(0,470px)_minmax(0,1fr)] gap-5 items-start">
      <div class="space-y-4 min-w-0 xl:sticky xl:top-4">
        <BaseCard v-if="modo === 'comparar'" padding="lg">
          <form @submit.prevent="buscarPrecios">
            <div class="flex flex-col sm:flex-row sm:items-end gap-2">
              <BaseInput
                id="precios-barcode"
                ref="barcodeRef"
                v-model="barcodeInput"
                class="flex-1 w-full"
                label="Código de barras"
                placeholder="Escaneá o ingresá el código…"
                size="lg"
                :loading="loading"
                :input-attrs="{ autocomplete: 'off', autocapitalize: 'off', spellcheck: false, enterkeyhint: 'search' }"
              >
                <template #prefix>
                  <i class="fa-solid fa-barcode text-slate-400"></i>
                </template>
                <template v-if="barcodeInput && !loading" #suffix>
                  <button
                    type="button"
                    class="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
                    aria-label="Limpiar código"
                    @click="barcodeInput = ''"
                  >
                    <i class="fa-solid fa-xmark"></i>
                  </button>
                </template>
              </BaseInput>
              <BaseButton type="submit" variant="primary" size="lg" :loading="loading" class="h-[50px] w-full sm:w-auto shrink-0">
                <i v-if="!loading" class="fa-solid fa-magnifying-glass"></i>
                Buscar
              </BaseButton>
            </div>
          </form>

          <div class="mt-5">
            <ProductoResumen
              v-if="productoInfo"
              :producto="productoInfo"
              :precio-mas-bajo="precioMasBajo"
              :ahorro="ahorroContraLocal"
              :porcentaje="porcentajeContraLocal"
              :descargando-pdf="descargandoPdf"
              :mostrar-proveedores="true"
              @descargar-pdf="descargarAnalisisPdf"
              @abrir-fuente="abrirFuente"
              @ver-proveedor="verProductosProveedor"
            />

            <div v-else-if="cargandoProducto" class="space-y-4" aria-hidden="true">
              <div class="flex items-start gap-4">
                <BaseSkeleton width="4.5rem" height="4.5rem" rounded="lg" />
                <div class="flex-1 space-y-2 pt-1">
                  <BaseSkeleton height="1.25rem" width="70%" />
                  <BaseSkeleton height="0.75rem" width="40%" />
                </div>
              </div>
              <div class="rounded-xl border border-slate-200 dark:border-slate-700 p-4 space-y-3">
                <BaseSkeleton height="1rem" width="100%" />
                <BaseSkeleton height="1rem" width="100%" />
                <BaseSkeleton height="1rem" width="100%" />
              </div>
              <BaseSkeleton height="2.75rem" width="100%" rounded="lg" />
              <div class="flex gap-2">
                <BaseSkeleton height="2.5rem" width="7rem" rounded="lg" />
                <BaseSkeleton height="2.5rem" width="9rem" rounded="lg" />
              </div>
            </div>

            <div
              v-else-if="noEstaEnLocal && resultados.length > 0"
              class="rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/30 p-4 flex items-start gap-3"
            >
              <i class="fa-solid fa-circle-info text-amber-500 mt-0.5"></i>
              <div>
                <p class="text-sm font-semibold text-slate-900 dark:text-white">Ese producto no está en tu catálogo</p>
                <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Encontramos precios online, pero para comparar contra tu precio y costo podés crearlo desde Productos.
                </p>
              </div>
            </div>

            <div v-else class="rounded-xl border border-dashed border-slate-200 dark:border-slate-700 px-5 py-6 text-center">
              <i class="fa-solid fa-barcode text-2xl text-slate-300 dark:text-slate-600"></i>
              <p class="text-sm font-medium text-slate-600 dark:text-slate-300 mt-2">Escaneá el código o escribilo y presioná Enter</p>
              <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Si el producto no tiene stock, también podés buscarlo desde
                <button type="button" class="font-semibold text-brand-600 dark:text-brand-400 hover:underline" @click="cambiarModo('reponer')">Reponer stock bajo</button>.
              </p>
            </div>
          </div>
        </BaseCard>

        <ColaStockBajo
          v-else
          :productos="productosStockBajo"
          :loading="loadingStockBajo"
          :filtro="stockFiltro"
          :seleccionado-id="seleccionadoId"
          :error="errorStockBajo"
          @update:filtro="stockFiltro = $event"
          @seleccionar="seleccionarDesdeStock"
          @recargar="cargarProductosStockBajo"
        />
      </div>

      <div ref="resultadoRef" class="space-y-4 min-w-0">
        <BaseCard v-if="mostrarResumenDerecha && productoInfo" padding="lg">
          <ProductoResumen
            :producto="productoInfo"
            :precio-mas-bajo="precioMasBajo"
            :ahorro="ahorroContraLocal"
            :porcentaje="porcentajeContraLocal"
            :descargando-pdf="descargandoPdf"
            :mostrar-proveedores="false"
            @descargar-pdf="descargarAnalisisPdf"
            @abrir-fuente="abrirFuente"
            @ver-proveedor="verProductosProveedor"
          />
        </BaseCard>

        <BaseCard v-else-if="mostrarResumenDerecha && cargandoProducto" padding="lg" aria-hidden="true">
          <div class="space-y-4">
            <div class="flex items-start gap-4">
              <BaseSkeleton width="4.5rem" height="4.5rem" rounded="lg" />
              <div class="flex-1 space-y-2 pt-1">
                <BaseSkeleton height="1.25rem" width="70%" />
                <BaseSkeleton height="0.75rem" width="40%" />
              </div>
            </div>
            <BaseSkeleton height="9rem" width="100%" rounded="lg" />
            <BaseSkeleton height="2.75rem" width="100%" rounded="lg" />
          </div>
        </BaseCard>

        <PreciosOnlinePanel
          :estado="estadoPrecios"
          :resultados="renderedResultados"
          :total="resultados.length"
          :filtro="textSearch"
          :error="errorPrecios"
          :contexto="modo"
          :barcode="barcodeInput.trim()"
          @update:filtro="textSearch = $event"
          @abrir-fuente="abrirFuente"
          @reintentar="buscarPrecios"
          @limpiar-filtro="textSearch = ''"
          @limpiar="limpiarBusqueda"
        />

        <AnalisisCompra
          v-if="productoInfo"
          :analisis="analisis"
          :loading="loadingAnalisis"
          :error="errorAnalisis"
          @reintentar="cargarAnalisis(productoInfo.id)"
          @ver-proveedor="verProductosProveedor"
        />
      </div>
    </div>

    <BaseModal
      :model-value="mostrarProductosProveedor"
      :title="`Productos de ${proveedorSeleccionado?.nombre || 'Proveedor'}`"
      size="lg"
      @update:model-value="mostrarProductosProveedor = $event"
    >
      <div v-if="loadingProductosProveedor" class="py-6 space-y-3" aria-hidden="true">
        <div v-for="i in 5" :key="i" class="flex items-center gap-4">
          <BaseSkeleton width="2.5rem" height="2.5rem" rounded="lg" />
          <div class="flex-1 space-y-2">
            <BaseSkeleton height="0.875rem" width="60%" />
            <BaseSkeleton height="0.75rem" width="30%" />
          </div>
          <BaseSkeleton width="4rem" height="1rem" />
        </div>
      </div>

      <div v-else-if="errorProductosProveedor" class="py-4" role="alert">
        <div class="rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-4 py-3 flex flex-col sm:flex-row sm:items-center gap-3">
          <i class="fa-solid fa-circle-exclamation text-red-500"></i>
          <p class="text-sm text-red-800 dark:text-red-300 flex-1 break-words">{{ errorProductosProveedor }}</p>
          <BaseButton variant="secondary" size="sm" class="self-start sm:self-auto flex-shrink-0" @click="verProductosProveedor(proveedorSeleccionado)">
            <i class="fa-solid fa-arrows-rotate"></i>
            Reintentar
          </BaseButton>
        </div>
      </div>

      <div v-else-if="!productosProveedor.length" class="py-8 text-center">
        <i class="fa-solid fa-box-open text-4xl text-slate-300 dark:text-slate-600"></i>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-2">Este proveedor no tiene productos asociados</p>
      </div>

      <div v-else class="space-y-2">
        <button
          v-for="producto in productosProveedor"
          :key="producto.id"
          type="button"
          class="w-full text-left flex items-center gap-3 p-3 rounded-xl bg-slate-50 hover:bg-slate-100 dark:bg-slate-800/50 dark:hover:bg-slate-800 transition-colors"
          :aria-label="`Buscar precios de ${producto.nombre}`"
          @click="buscarDesdeProveedor(producto)"
        >
          <div v-if="producto.imagen_url" class="w-11 h-11 rounded-lg overflow-hidden bg-white dark:bg-slate-900 flex-shrink-0">
            <img :src="producto.imagen_url" :alt="producto.nombre" class="w-full h-full object-cover">
          </div>
          <div v-else class="w-11 h-11 rounded-lg bg-white dark:bg-slate-900 flex items-center justify-center flex-shrink-0">
            <i class="fa-solid fa-box text-slate-400"></i>
          </div>

          <div class="flex-1 min-w-0">
            <p class="font-semibold text-slate-900 dark:text-white text-sm truncate">{{ producto.nombre }}</p>
            <p class="text-xs text-slate-500 dark:text-slate-400 truncate">
              <span v-if="producto.marca">{{ producto.marca }} · </span><span class="font-mono-data">{{ producto.codigo_barras }}</span>
            </p>
          </div>

          <div class="text-right flex-shrink-0">
            <p class="font-mono-data font-bold text-sm text-slate-900 dark:text-white">{{ fc(producto.precio_venta) }}</p>
            <BaseBadge :variant="producto.stock_actual > 0 ? 'success' : 'danger'" size="xs">
              Stock: {{ producto.stock_actual }}
            </BaseBadge>
          </div>
        </button>
      </div>
    </BaseModal>
  </div>
</template>
