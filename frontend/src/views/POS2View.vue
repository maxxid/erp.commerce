<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/services/api'
import { useProductosStore } from '@/stores/productos'
import { useToastStore } from '@/stores/toasts'
import { formatCurrency as fc } from '@/composables/useUtils'
import { useOfflineSync } from '@/composables/useOfflineSync'
import { useRefrescoPeriodico } from '@/composables/useRefrescoPeriodico'
import { useAperturaCaja } from '@/composables/pos/useAperturaCaja'
import { useBusquedaVenta } from '@/composables/pos/useBusquedaVenta'
import { useCarritoVenta } from '@/composables/pos/useCarritoVenta'
import { useCobroVenta } from '@/composables/pos/useCobroVenta'
import { useFeedbackPos } from '@/composables/pos/useFeedbackPos'
import { useCapturaLector } from '@/composables/pos/useCapturaLector'
import AperturaCajaModal from '@/components/caja/AperturaCajaModal.vue'
import TicketModal from '@/components/layout/TicketModal.vue'
import BarraCarrito from '@/components/pos/BarraCarrito.vue'
import QuickCreateModal from '@/components/pos/QuickCreateModal.vue'
import PosCarrito from '@/components/pos2/PosCarrito.vue'
import PosCarritos from '@/components/pos2/PosCarritos.vue'
import PosCatalogo from '@/components/pos2/PosCatalogo.vue'
import PosCobro from '@/components/pos2/PosCobro.vue'
import PosEscaner from '@/components/pos2/PosEscaner.vue'
import PosEsperaPago from '@/components/pos2/PosEsperaPago.vue'
import PosPeso from '@/components/pos2/PosPeso.vue'
import PosPorResolver from '@/components/pos2/PosPorResolver.vue'
import PosRecarga from '@/components/pos2/PosRecarga.vue'
import PosResultado from '@/components/pos2/PosResultado.vue'
import PosSheet from '@/components/pos2/PosSheet.vue'
import PosUltimasVentas from '@/components/pos2/PosUltimasVentas.vue'

const router = useRouter()
const toast = useToastStore()
const productosStore = useProductosStore()
const { sincronizarPendientes } = useOfflineSync()
useRefrescoPeriodico()

const feedback = useFeedbackPos()
const { sonidoActivo } = feedback
const venta = useCarritoVenta()
const { carritoStore, carrito, items, total, unidades, ultimo, ultimoItem, cantidadPorProducto } = venta
const apertura = useAperturaCaja()
const { caja, visible: aperturaVisible, cargando: abriendoCaja, saldosUltimos } = apertura
const cobro = useCobroVenta({ venta, feedback, asegurarCaja: apertura.asegurarAbierta })
const { resultado, espera } = cobro

const itemPeso = ref(null)
const busqueda = useBusquedaVenta({ venta, feedback, alPedirPeso: item => { itemPeso.value = item } })
const { texto, palabras, categoria, soloKilo, resultados, conteos, porResolver, evento } = busqueda

const consultaMovil = window.matchMedia('(max-width: 767px)')
const esMovil = ref(consultaMovil.matches)
const conTeclado = window.matchMedia('(pointer: fine)').matches
const actualizarMovil = e => { esMovil.value = e.matches }

const buscador = ref(null)
const buscadorActivo = ref(false)
const catalogo = ref(null)
const recargando = ref(false)
const cobroColumna = ref(null)
const camara = ref(false)
const panel = ref(null)
const hojas = reactive({ carritos: false, recarga: false, ventas: false, menu: false })
const creando = ref(false)
const codigoNuevo = ref('')
const ayuda = ref('')
const ticket = ref(null)
const recarga = ref({})

const hojaVenta = computed({
  get: () => esMovil.value && Boolean(panel.value),
  set: abierta => { if (!abierta) panel.value = null },
})
const hayModal = computed(() =>
  Boolean(panel.value && esMovil.value) || Object.values(hojas).some(Boolean) || creando.value
  || Boolean(itemPeso.value || ticket.value || resultado.value || espera.estado) || aperturaVisible.value
)

const estadoCatalogo = computed(() => {
  if (productosStore.productos.length) return 'listo'
  if (recargando.value || (!productosStore.lastSync && !productosStore.sinRed)) return 'cargando'
  return productosStore.sinRed ? 'error' : 'listo'
})
async function recargarCatalogo() {
  recargando.value = true
  await productosStore.fetchAll()
  recargando.value = false
}

function enfocarBuscador() {
  if (conTeclado && !camara.value) nextTick(() => buscador.value?.focus())
}

function enviarBusqueda() {
  feedback.prepararSonido()
  const r = busqueda.enviarTexto()
  ayuda.value = r.mensaje || ''
  if (r.sinResultados) crearProducto()
  if (!conTeclado && r.ok) buscador.value?.blur()
}

function alTeclearBuscador(e) {
  if (e.key === 'ArrowDown' && resultados.value.length) {
    e.preventDefault()
    catalogo.value?.enfocarPrimero()
    return
  }
  if (e.key !== 'Tab' || e.shiftKey || !items.value.length || !cobroColumna.value) return
  e.preventDefault()
  cobroColumna.value.enfocarMedios()
}

function escribirDesdeLector(ch) {
  texto.value = ch
  ayuda.value = ''
  nextTick(() => {
    const el = buscador.value
    if (!el) return
    el.focus()
    const fin = el.value.length
    try { el.setSelectionRange(fin, fin) } catch { /* sin selección */ }
  })
}

function capturarCodigoLector(codigo) {
  feedback.prepararSonido()
  busqueda.procesarCodigo(codigo)
}

useCapturaLector({
  habilitado: () => !hayModal.value,
  alEscribir: escribirDesdeLector,
  alCapturar: capturarCodigoLector,
})

function elegirProducto(producto, origen) {
  feedback.prepararSonido()
  busqueda.agregarProducto(producto)
  volarAlCarrito(origen)
}

function restarProducto(producto) {
  const item = items.value.find(i => i.producto_id === producto.id && !i._recarga && !i.por_kilo)
  if (item) venta.cambiarCantidad(item, item.cantidad - 1)
}

function volarAlCarrito(origen) {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const destino = document.querySelector('[data-destino-carrito]')
  if (!destino || !origen) return
  const a = origen.getBoundingClientRect()
  const b = destino.getBoundingClientRect()
  const punto = document.createElement('span')
  punto.className = 'fixed z-[60] w-5 h-5 rounded-full bg-brand-600 pointer-events-none'
  punto.style.left = `${a.left + a.width / 2 - 10}px`
  punto.style.top = `${a.top + a.height / 2 - 10}px`
  document.body.appendChild(punto)
  const x = b.left + Math.min(b.width / 2, 36) - (a.left + a.width / 2)
  const y = b.top + b.height / 2 - (a.top + a.height / 2)
  punto.animate([
    { transform: 'translate(0, 0) scale(1)', opacity: 1 },
    { transform: `translate(${x * 0.5}px, ${y * 0.5 - 40}px) scale(1.2)`, opacity: 1, offset: 0.5 },
    { transform: `translate(${x}px, ${y}px) scale(0.4)`, opacity: 0.6 },
  ], { duration: 380, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' }).finished.finally(() => punto.remove())
}

function alternarCamara() {
  feedback.prepararSonido()
  buscador.value?.blur()
  camara.value = !camara.value
  ayuda.value = ''
}

function ajustarUltimo(delta) {
  if (ultimoItem.value) venta.cambiarCantidad(ultimoItem.value, ultimoItem.value.cantidad + delta)
}

function crearProducto() {
  const valor = texto.value.trim()
  codigoNuevo.value = /^\d{8,}$/.test(valor) ? valor : ''
  creando.value = true
}
function productoCreado(producto) {
  creando.value = false
  texto.value = ''
  ayuda.value = ''
  productosStore.updateProductoLocal(producto)
  busqueda.agregarProducto(producto)
}

function cerrarPeso() {
  itemPeso.value = null
  enfocarBuscador()
}

function cerrarResultado() {
  resultado.value = null
  panel.value = null
  enfocarBuscador()
}
function verTicket(datos) {
  resultado.value = null
  panel.value = null
  hojas.ventas = false
  ticket.value = datos
}
function cerrarTicket() {
  ticket.value = null
  enfocarBuscador()
}

async function corregirResultado() {
  const id = resultado.value?.ticket?.venta_id
  if (!id) return
  try {
    const v = await api.get(`/api/ventas/${id}`)
    resultado.value = null
    await corregirVenta(v)
  } catch (e) {
    toast.error(e.message || 'No se pudo abrir la venta para corregirla')
  }
}

async function emitirFactura(ventaId) {
  try {
    const r = await api.post(`/api/facturacion/facturas/${ventaId}/emitir`)
    if (r?.estado === 'rechazada') toast.error(`Factura rechazada: ${r.error_message || 'revisá la configuración de AFIP'}`)
    else if (r?.cae) {
      if (ticket.value) ticket.value = { ...ticket.value, factura: `CAE: ${r.cae}` }
      toast.success(`Factura emitida. CAE ${r.cae}`)
    } else toast.info(r?.error_message || 'Factura procesada')
  } catch (e) {
    toast.error(e.message || 'No se pudo emitir la factura')
  }
}

async function corregirVenta(v) {
  try {
    await api.put(`/api/ventas/${v.id}/anular?edit=true`, {})
  } catch (e) {
    toast.error(e.message || 'No se pudo abrir la venta para corregirla')
    return
  }
  if (items.value.length) carritoStore.crear(`Corrige ${v.numero}`)
  const c = carrito.value
  c.items = v.items.map(i => ({
    producto_id: i.producto_id,
    nombre: i.producto_nombre,
    codigo_barras: productosStore.productos.find(p => p.id === i.producto_id)?.codigo_barras || '',
    precio_unitario: i.precio_unitario,
    cantidad: i.cantidad,
    oferta: null,
    tipo_venta: i.por_kilo ? 'kilo' : 'unidad',
    por_kilo: Boolean(i.por_kilo),
    peso: i.peso,
    _importe: i.por_kilo ? i.subtotal : null,
  }))
  c.descuento = v.descuento || 0
  c.medio_pago = v.medio_pago
  c.cliente_id = v.cliente_id || ''
  c.comprador_cuit = v.comprador_cuit || ''
  venta.recalcular()
  hojas.ventas = false
  if (esMovil.value) panel.value = 'carrito'
  toast.info(`Se anuló ${v.numero}. Corregí el carrito y volvé a cobrar.`)
}

function abrirDesdeMenu(nombre) {
  hojas.menu = false
  hojas[nombre] = true
}

onMounted(async () => {
  consultaMovil.addEventListener('change', actualizarMovil)
  if (items.value.length) venta.recalcular()
  enfocarBuscador()
  caja.fetchEstado()
  cobro.cargarConfig()
  api.get('/api/recargas/config').then(r => { recarga.value = r || {} }).catch(() => {})
  await productosStore.fetchAll()
  const { subidas } = await sincronizarPendientes()
  if (subidas > 0) toast.success(`${subidas} operación(es) sin conexión ya sincronizada(s)`)
})
onUnmounted(() => {
  consultaMovil.removeEventListener('change', actualizarMovil)
})
</script>

<template>
  <div class="pos2 dark fixed inset-x-0 z-[45] flex flex-col text-slate-100 md:px-4 lg:static lg:z-auto lg:px-0">
    <div class="flex-1 min-h-0 flex md:gap-4">
      <main class="flex-1 min-w-0 min-h-0 flex flex-col">
        <header class="shrink-0 flex items-center gap-1 h-14 px-2 md:px-0 pt-[env(safe-area-inset-top)] box-content border-b border-white/[0.07] bg-slate-950/55 backdrop-blur-xl md:border-0 md:bg-transparent md:backdrop-blur-none">
          <button type="button" class="icono lg:!hidden" aria-label="Salir del POS" @click="router.push('/dashboard')"><i class="fa-solid fa-arrow-left"></i></button>
          <button type="button" class="min-w-0 h-11 px-2.5 flex items-center gap-2 rounded-2xl border border-transparent text-slate-100 transition-colors hover:border-white/10 hover:bg-white/[0.06]" @click="hojas.carritos = true">
            <span class="truncate text-base font-bold text-white">{{ carrito.nombre }}</span>
            <span v-if="carritoStore.cantidadCarritos > 1" class="shrink-0 rounded-full border border-brand-400/20 bg-brand-500/15 px-1.5 text-xs font-semibold text-brand-200">+{{ carritoStore.cantidadCarritos - 1 }}</span>
            <i v-if="carritoStore.sospechosos.length" class="fa-solid fa-clock text-xs text-amber-300" title="Hay carritos abiertos hace más de 2 horas"></i>
            <i class="fa-solid fa-chevron-down text-[10px] text-slate-400"></i>
          </button>
          <span class="ml-auto hidden xl:inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold" :class="caja.abierta ? 'border-emerald-400/25 bg-emerald-500/10 text-emerald-200' : 'border-amber-400/25 bg-amber-500/10 text-amber-200'">
            <span class="h-1.5 w-1.5 rounded-full" :class="caja.abierta ? 'bg-emerald-400' : 'bg-amber-400'"></span>
            {{ caja.abierta ? `Caja abierta${caja.desdeTexto ? ` desde ${caja.desdeTexto}` : ''}` : 'Caja cerrada' }}
          </span>
          <div class="hidden md:flex items-center gap-1.5 ml-auto xl:ml-3">
            <button v-if="recarga.producto_id" type="button" class="accion" @click="hojas.recarga = true">Recarga</button>
            <button type="button" class="accion" @click="hojas.ventas = true">Ventas de hoy</button>
            <button type="button" class="icono" :aria-pressed="sonidoActivo" :aria-label="sonidoActivo ? 'Silenciar' : 'Activar sonido'" @click="feedback.alternarSonido"><i :class="sonidoActivo ? 'fa-solid fa-volume-high' : 'fa-solid fa-volume-xmark'"></i></button>
          </div>
          <button type="button" class="icono ml-auto md:!hidden" aria-label="Más opciones" @click="hojas.menu = true"><i class="fa-solid fa-ellipsis-vertical"></i></button>
        </header>

        <div v-if="!caja.abierta" class="mx-3 mt-2 shrink-0 flex items-center gap-3 rounded-2xl border border-red-400/25 bg-red-500/10 px-4 py-2.5 text-red-100 backdrop-blur-xl md:mx-0">
          <p class="flex-1 text-sm font-medium">
            {{ caja.cerroDeOtroDia ? 'La caja quedó abierta de otro día y el sistema la cerró. Abrí la de hoy.' : 'La caja está cerrada. Abrila para poder cobrar.' }}
          </p>
          <button type="button" class="h-11 shrink-0 rounded-xl bg-gradient-to-r from-rose-500 to-red-600 px-4 text-sm font-bold text-white shadow-lg shadow-rose-900/30 transition hover:brightness-110 active:scale-[0.97]" @click="apertura.asegurarAbierta()">Abrir caja</button>
        </div>

        <div v-if="!(camara && esMovil)" class="shrink-0 px-3 md:px-0 pt-2">
          <form class="flex gap-2" role="search" @submit.prevent="enviarBusqueda">
            <label class="relative flex-1 min-w-0">
              <span class="sr-only">Buscar producto por nombre, marca o código</span>
              <i class="fa-solid fa-magnifying-glass absolute left-4 top-1/2 z-10 -translate-y-1/2 transition-colors duration-200" :class="buscadorActivo ? 'text-brand-300' : 'text-slate-400'"></i>
              <input
                ref="buscador" v-model="texto" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search"
                :placeholder="buscadorActivo ? 'Escaneá o escribí…' : 'Buscar'"
                class="buscador w-full h-12 text-[16px] rounded-2xl border border-white/10 bg-slate-900/70 text-slate-100 placeholder:text-slate-400 shadow-[0_12px_30px_-20px_rgba(0,0,0,0.9)] backdrop-blur-xl"
                :class="{ 'buscador-activo': buscadorActivo }"
                @focus="buscadorActivo = true" @blur="buscadorActivo = false"
                @input="ayuda = ''" @keydown="alTeclearBuscador"
              >
              <span v-if="buscadorActivo && !texto" class="pointer-events-none absolute right-3 top-1/2 z-10 flex -translate-y-1/2 items-center gap-1.5 text-[10px] font-medium tracking-wide text-emerald-300/90">
                <span class="relative flex h-1.5 w-1.5">
                  <span class="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60"></span>
                  <span class="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
                </span>
                <span class="hidden sm:inline">Escuchando</span>
              </span>
              <button v-if="texto" type="button" class="absolute right-1 top-0.5 z-10 w-11 h-11 text-slate-400 hover:text-white" aria-label="Borrar búsqueda" @click="texto = ''; ayuda = ''; buscador.focus()"><i class="fa-solid fa-xmark"></i></button>
            </label>
            <button
              type="button" class="shrink-0 h-12 px-4 rounded-2xl text-sm font-bold flex items-center gap-2 transition-all duration-200 active:scale-[0.97]"
              :class="camara ? 'border border-white/15 bg-white text-slate-900' : 'bg-gradient-to-br from-brand-500 via-brand-600 to-violet-600 text-white shadow-[0_14px_30px_-14px_rgba(99,102,241,0.9)] hover:brightness-110'"
              :aria-pressed="camara" @click="alternarCamara"
            ><i class="fa-solid fa-barcode text-lg"></i>{{ camara ? 'Cerrar' : 'Escanear' }}</button>
          </form>
          <p v-if="ayuda" role="status" class="pt-2 text-sm font-medium text-slate-300">{{ ayuda }}</p>
        </div>

        <PosEscaner
          v-if="camara" class="md:mt-3"
          :evento="evento" :item="ultimoItem" :pausado="hayModal"
          @codigo="busqueda.procesarCodigo" @cantidad="ajustarUltimo" @cerrar="camara = false"
        />

        <PosPorResolver :pendientes="porResolver" :resolver="busqueda.resolverPendiente" @descartar="busqueda.descartarPendiente" />

        <PosCarrito v-if="camara && esMovil" :venta="venta" compacto class="bg-slate-950/50 backdrop-blur-xl" @peso="itemPeso = $event" />
        <PosCatalogo
          v-else ref="catalogo" v-model:categoria="categoria" v-model:solo-kilo="soloKilo"
          :estado="estadoCatalogo" :ofertas="productosStore.ofertas" :palabras="palabras" :conteos="conteos"
          :productos="resultados" :categorias="productosStore.categorias" :cantidades="cantidadPorProducto" :buscando="texto.trim()"
          @elegir="elegirProducto" @restar="restarProducto" @crear="crearProducto"
          @reintentar="recargarCatalogo" @salir="buscador?.focus()"
        />
      </main>

      <aside v-if="!esMovil" class="pos-glass w-[352px] xl:w-[404px] shrink-0 min-h-0 mt-2 mb-2 lg:my-0 flex flex-col overflow-hidden rounded-3xl" aria-label="Carrito">
        <div data-destino-carrito class="shrink-0 h-12 px-4 flex items-center justify-between border-b border-white/[0.06]">
          <h2 class="text-[11px] font-bold uppercase tracking-[0.18em] text-slate-400">{{ unidades }} {{ unidades === 1 ? 'producto' : 'productos' }}</h2>
          <button v-if="items.length" type="button" class="h-10 px-2 text-xs font-semibold text-slate-400 transition-colors hover:text-rose-300" @click="hojas.carritos = true">Vaciar o apartar</button>
        </div>
        <PosCarrito :venta="venta" compacto @peso="itemPeso = $event" />
        <PosCobro ref="cobroColumna" columna class="shrink-0 border-t border-white/[0.07]" :venta="venta" :cobro="cobro" />
      </aside>
    </div>

    <BarraCarrito
      v-if="esMovil" premium :unidades="unidades" :total="total" :ultimo="ultimoItem?.nombre" :pulso="ultimo.pulso" :vacio="!items.length"
      @carrito="panel = 'carrito'" @cobrar="panel = 'cobro'"
    />

    <PosSheet v-model="hojaVenta" :titulo="panel === 'cobro' ? 'Cobrar' : carrito.nombre" alto="lleno" :volver="panel === 'cobro'" @volver="panel = 'carrito'">
      <Transition :name="panel === 'cobro' ? 'avanza' : 'retrocede'" mode="out-in">
        <PosCobro v-if="panel === 'cobro'" :venta="venta" :cobro="cobro" />
        <div v-else class="flex-1 min-h-0 flex flex-col">
          <PosCarrito :venta="venta" @peso="itemPeso = $event" />
          <div class="shrink-0 p-4 border-t border-white/[0.07]">
            <button type="button" class="pos-btn-success w-full h-14 text-lg" :disabled="!items.length" @click="panel = 'cobro'">Cobrar {{ fc(total) }}</button>
          </div>
        </div>
      </Transition>
    </PosSheet>

    <PosSheet v-model="hojas.menu" titulo="Más opciones">
      <nav class="px-2 pb-4">
        <button v-if="recarga.producto_id" type="button" class="opcion" @click="abrirDesdeMenu('recarga')"><i class="fa-solid fa-mobile-screen-button"></i>Recarga de saldo</button>
        <button type="button" class="opcion" @click="abrirDesdeMenu('ventas')"><i class="fa-solid fa-receipt"></i>Ventas de hoy</button>
        <button type="button" class="opcion" @click="abrirDesdeMenu('carritos')"><i class="fa-solid fa-layer-group"></i>Carritos abiertos</button>
        <button type="button" class="opcion" :aria-pressed="sonidoActivo" @click="feedback.alternarSonido"><i :class="sonidoActivo ? 'fa-solid fa-volume-high' : 'fa-solid fa-volume-xmark'"></i>Sonido al escanear<span class="ml-auto text-slate-400">{{ sonidoActivo ? 'Activado' : 'Apagado' }}</span></button>
        <button type="button" class="opcion disabled:opacity-60" :disabled="!feedback.puedeVibrar" @click="feedback.probarVibracion"><i class="fa-solid fa-mobile-vibrate"></i>Probar vibración<span v-if="!feedback.puedeVibrar" class="ml-auto text-slate-400">Este navegador no vibra</span></button>
        <router-link to="/caja" class="opcion"><i class="fa-solid fa-vault"></i>Caja<span class="ml-auto text-slate-400">{{ caja.abierta ? 'Abierta' : 'Cerrada' }}</span></router-link>
        <router-link to="/pos" class="opcion"><i class="fa-solid fa-cash-register"></i>Ir al POS original</router-link>
      </nav>
    </PosSheet>

    <PosCarritos v-model="hojas.carritos" :venta="venta" />
    <PosRecarga v-model="hojas.recarga" :config="recarga" @agregar="venta.agregarRecarga" />
    <PosUltimasVentas v-model="hojas.ventas" @ticket="verTicket" @editar="corregirVenta" />
    <PosPeso :item="itemPeso" :venta="venta" @cerrar="cerrarPeso" />
    <PosEsperaPago :cobro="cobro" />
    <PosResultado :resultado="resultado" @cerrar="cerrarResultado" @ticket="verTicket" @editar="corregirResultado" />

    <TicketModal :show="!!ticket" :ticket="ticket || { items: [] }" @close="cerrarTicket" @emitir-factura="emitirFactura" />
    <QuickCreateModal :show="creando" :barcode="codigoNuevo" :categories="productosStore.categorias" @close="creando = false" @created="productoCreado" />
    <AperturaCajaModal v-model="aperturaVisible" :ultimo-cierre="caja.ultimoCierre" :saldos-ultimos="saldosUltimos" :loading="abriendoCaja" @confirmar="apertura.confirmar" />
  </div>
</template>

<style scoped>
.pos2 {
  top: var(--alto-aviso, 0px);
  height: calc(100dvh - var(--alto-aviso, 0px));
  background-color: #05070f;
  background-image:
    radial-gradient(ellipse 60% 48% at 10% -5%, rgba(79, 70, 229, 0.34), transparent 65%),
    radial-gradient(ellipse 55% 50% at 96% 102%, rgba(124, 58, 237, 0.28), transparent 65%),
    radial-gradient(ellipse 45% 40% at 58% 58%, rgba(16, 185, 129, 0.09), transparent 70%),
    linear-gradient(rgba(148, 163, 184, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.04) 1px, transparent 1px);
  background-size: auto, auto, auto, 44px 44px, 44px 44px;
}
.buscador { padding-left: 2.75rem; padding-right: 2.75rem; transition: box-shadow 200ms, border-color 200ms, background-color 200ms; }
.buscador-activo {
  border-color: rgba(129, 140, 248, 0.75);
  background-color: rgba(255, 255, 255, 0.06);
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.16), 0 12px 24px -18px rgba(0, 0, 0, 0.85);
}
.icono { @apply w-11 h-11 shrink-0 rounded-xl flex items-center justify-center text-slate-300 transition-colors hover:bg-white/[0.08] hover:text-white; }
.accion { @apply h-10 px-3 rounded-xl border border-white/10 bg-white/[0.04] text-sm font-semibold text-slate-200 transition-colors hover:bg-white/[0.08] hover:text-white; }
.opcion { @apply w-full h-14 px-3 flex items-center gap-4 rounded-xl text-left text-[15px] font-medium text-slate-100 transition-colors hover:bg-white/[0.06]; }
.opcion > i { @apply w-6 text-center text-slate-400; }
.avanza-enter-active, .avanza-leave-active, .retrocede-enter-active, .retrocede-leave-active { transition: transform 160ms ease-out, opacity 160ms; }
.avanza-enter-from, .retrocede-leave-to { opacity: 0; transform: translateX(32px); }
.avanza-leave-to, .retrocede-enter-from { opacity: 0; transform: translateX(-32px); }
@media (min-width: 1024px) { .pos2 { height: calc(100dvh - 9.5rem); min-height: 560px; } }
</style>
