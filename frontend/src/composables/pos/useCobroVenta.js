import { computed, onScopeDispose, reactive, ref, watch } from 'vue'
import QRCode from 'qrcode'
import api, { esErrorDeRed } from '@/services/api'
import { useCajaStore } from '@/stores/caja'
import { usePosPreferencesStore } from '@/stores/posPreferences'
import { useProductosStore } from '@/stores/productos'
import { esIdTemporal, useOfflineSales } from '@/composables/useOfflineSales'
import { useConfetti } from '@/composables/useConfetti'
import { aNumero, redondear, textoOferta } from '@/composables/pos/numeros'

const MEDIOS = [
  { value: 'efectivo', label: 'Efectivo', corto: 'Efectivo', icon: 'fa-money-bill-wave' },
  { value: 'transferencia', label: 'Transferencia', corto: 'Transf.', icon: 'fa-building-columns' },
  { value: 'mercadopago_qr', label: 'QR Mercado Pago', corto: 'QR MP', icon: 'fa-qrcode' },
  { value: 'qr_interop', label: 'QR BCRA', corto: 'QR BCRA', icon: 'fa-wallet' },
  { value: 'mercadopago_pos', label: 'POS Mercado Pago', corto: 'POS MP', icon: 'fa-mobile-button' },
  { value: 'smartpoint', label: 'SmartPoint', corto: 'SmartPoint', icon: 'fa-credit-card' },
  { value: 'cta_corriente', label: 'Cta. corriente', corto: 'Cta. cte.', icon: 'fa-file-invoice-dollar' },
]
const ORDEN_MP = {
  mercadopago_qr: '/api/pagos/mercadopago/crear-orden',
  mercadopago_pos: '/api/pagos/mercadopago/crear-orden-pos',
}
const SIN_MIXTO = ['efectivo', 'cta_corriente', ...Object.keys(ORDEN_MP)]
const BILLETES = [100, 500, 1000, 2000, 5000, 10000, 20000]
const MS_CONSULTA_PAGO = 3000

export function esMercadoPago(medio) {
  return medio in ORDEN_MP
}

export function useCobroVenta({ venta, feedback, asegurarCaja }) {
  const caja = useCajaStore()
  const productosStore = useProductosStore()
  const preferencias = usePosPreferencesStore()
  const { addPendingSale } = useOfflineSales()
  const { firstSaleOfDay } = useConfetti()

  const carrito = venta.carrito
  const clientes = ref([])
  const banco = reactive({ nombre: '', titular: '', alias: '' })
  const qrFijo = ref('')
  const procesando = ref(false)
  const error = ref('')
  const resultado = ref(null)
  const espera = reactive({ estado: null, medio: '', ventaId: null, numero: '', monto: 0, qr: '', error: '', cuentaPrueba: false })
  let carritoEnEspera = null
  let timer = null

  const medios = computed(() => MEDIOS.filter(m => preferencias.isPaymentMethodEnabled(m.value)))
  const etiquetaMedio = valor => MEDIOS.find(m => m.value === valor)?.label || valor

  watch([medios, () => carrito.value.id], () => {
    if (medios.value.length && !medios.value.some(m => m.value === carrito.value.medio_pago)) {
      carrito.value.medio_pago = medios.value[0].value
    }
  }, { immediate: true })

  watch(() => [carrito.value.id, carrito.value.total, carrito.value.medio_pago, carrito.value.cliente_id, carrito.value.recibido], () => {
    error.value = ''
  })

  const recibido = computed(() => aNumero(carrito.value.recibido))
  const esEfectivo = computed(() => carrito.value.medio_pago === 'efectivo')
  const vuelto = computed(() => esEfectivo.value && recibido.value ? Math.max(0, redondear(recibido.value - carrito.value.total)) : 0)
  const falta = computed(() => esEfectivo.value && recibido.value ? Math.max(0, redondear(carrito.value.total - recibido.value)) : 0)
  const admiteMixto = computed(() => !SIN_MIXTO.includes(carrito.value.medio_pago))
  const parteEfectivo = computed(() => admiteMixto.value ? aNumero(carrito.value.efectivo_pagado) : 0)
  const resto = computed(() => Math.max(0, redondear(carrito.value.total - parteEfectivo.value)))
  const sugerencias = computed(() => {
    const t = carrito.value.total
    if (t <= 0) return []
    const montos = new Set(BILLETES.map(b => Math.ceil(t / b) * b).filter(m => m > t))
    return [...montos].sort((a, b) => a - b).slice(0, 4)
  })

  async function cargarConfig() {
    const [clis, cfg, pos] = await Promise.all([
      api.get('/api/clientes').catch(() => null),
      api.get('/api/config/ajustes').catch(() => null),
      api.get('/api/config/pos').catch(() => null),
    ])
    if (Array.isArray(clis)) clientes.value = clis
    if (Array.isArray(pos?.enabledPaymentMethods)) preferencias.setEnabledPaymentMethods(pos.enabledPaymentMethods)
    if (!cfg) return
    banco.nombre = cfg.banco_nombre?.valor || ''
    banco.titular = cfg.banco_titular?.valor || ''
    banco.alias = cfg.banco_alias?.valor || ''
    if (cfg.mercadopago_qr_fijo_modo?.valor === 'hibrido') qrFijo.value = cfg.mercadopago_qr_fijo_url?.valor || ''
    try {
      venta.carritoStore.asegurarDefaults(JSON.parse(cfg.pos_carritos_default?.valor || '[]'))
    } catch {
      venta.carritoStore.asegurarDefaults([])
    }
  }

  function validar(c) {
    if (!c.items.length) return 'El carrito está vacío.'
    if (c.items.some(i => i.por_kilo && !(i.peso > 0))) return 'Hay un producto por kilo sin peso ni importe.'
    if (c.total <= 0) return 'El total tiene que ser mayor a cero.'
    if (falta.value > 0) return 'El efectivo recibido no alcanza para cubrir el total.'
    if (parteEfectivo.value >= c.total && admiteMixto.value) return 'Si paga todo en efectivo, elegí Efectivo como medio de pago.'
    if (c.medio_pago === 'cta_corriente' && !c.cliente_id) return 'Elegí el cliente al que se le carga la cuenta corriente.'
    return ''
  }

  function lineaParaServidor(item) {
    return {
      producto_id: item.producto_id,
      cantidad: item.cantidad || 1,
      precio_unitario: item.por_kilo ? item.precio_unitario : (item._precio_neto || item.precio_unitario),
      oferta_tipo: item.oferta?.tipo || null,
      oferta_valor: item.oferta?.valor || null,
      oferta_info: textoOferta(item.oferta) || null,
      por_kilo: Boolean(item.por_kilo),
      peso: item.por_kilo ? item.peso : null,
      importe: item.por_kilo && item._importe ? item._importe : null,
      medio_pago_carga: item.medio_pago_carga || null,
    }
  }

  function altaProducto(item) {
    return {
      codigo_barras: item.codigo_barras || null,
      nombre: item.nombre,
      precio_venta: item.precio_unitario,
      precio_costo: 0,
      fuente: 'manual',
      cantidad_inicial: item.cantidad,
      categoria_id: item._categoria_id || productosStore.categorias[0]?.id || 1,
    }
  }

  async function crearTemporales(c) {
    for (const item of c.items) {
      if (!esIdTemporal(item.producto_id)) continue
      const datos = altaProducto(item)
      let creado
      try {
        creado = await api.post('/api/productos/pos', datos)
      } catch (e) {
        if (![400, 409].includes(e.status) || !datos.codigo_barras) throw e
        creado = await api.post('/api/productos/lookup', { barcode: datos.codigo_barras })
      }
      if (!creado?.id) throw new Error(`No se pudo dar de alta "${item.nombre}".`)
      item.producto_id = creado.id
    }
  }

  function firmaDe(c) {
    return JSON.stringify([
      c.cliente_id || null,
      c.items.map(i => [i._uid, i.producto_id, i.cantidad, i._precio_neto, i.peso, i._importe, i.medio_pago_carga]),
    ])
  }

  async function prepararVenta(c) {
    const firma = firmaDe(c)
    const enCurso = c._venta_en_curso
    const esLaMisma = enCurso?.firma === firma
    if (enCurso && (esLaMisma || enCurso.dudosa || enCurso.conOrden)) {
      const previa = await api.get(`/api/ventas/${enCurso.id}`)
      // Mercado Pago exige una referencia única por orden: si sigue impaga, otro QR va con otra venta.
      const renovar = enCurso.conOrden && previa.estado === 'pendiente' && esMercadoPago(c.medio_pago)
      if (esLaMisma && previa.estado !== 'anulada' && !renovar) return previa
      if (previa.estado === 'confirmada') {
        c._venta_en_curso = null
        throw new Error(`La venta ${enCurso.numero} anterior sí se había registrado. Si es la misma compra, vaciá el carrito; si es otra, tocá Cobrar de nuevo.`)
      }
    }
    c._venta_en_curso = null
    const creada = await api.post('/api/ventas', { cliente_id: c.cliente_id || undefined })
    if (!creada?.id) throw new Error('El servidor no devolvió la venta creada.')
    for (const item of c.items) await api.post(`/api/ventas/${creada.id}/items`, lineaParaServidor(item))
    c._venta_en_curso = { id: creada.id, numero: creada.numero, firma }
    return creada
  }

  function confirmarEnServidor(c, ventaId, medio) {
    return api.put(`/api/ventas/${ventaId}/confirmar`, {
      medio_pago: medio,
      efectivo_pagado: parteEfectivo.value,
      descuento: aNumero(c.descuento),
      cliente_id: c.cliente_id || undefined,
      comprador_cuit: c.comprador_cuit || undefined,
    })
  }

  function finalizar(c, { id = null, numero = '', total = c.total, medio = c.medio_pago, sinConexion = false }) {
    resultado.value = {
      sinConexion,
      vuelto: medio === 'efectivo' ? vuelto.value : 0,
      ticket: {
        numero: numero || `#${String(Date.now()).slice(-6)}`,
        fecha: new Date().toLocaleString('es-AR'),
        items: c.items.map(i => ({ ...i })),
        total,
        descuento: aNumero(c.descuento),
        medio_pago: etiquetaMedio(medio),
        cliente: clientes.value.find(x => x.id === c.cliente_id)?.nombre || '',
        sucursal: '',
        venta_id: id,
      },
    }
    venta.vaciar(c.id)
    c.medio_pago = medios.value[0]?.value || 'efectivo'
    error.value = ''
    feedback.avisarCobrado()
    firstSaleOfDay()
    if (!sinConexion) {
      productosStore.refreshProductos()
      caja.fetchEstado()
    }
  }

  function guardarSinConexion(c) {
    addPendingSale({
      cliente_id: c.cliente_id || undefined,
      comprador_cuit: c.comprador_cuit || undefined,
      items: c.items.map(item => ({
        ...lineaParaServidor(item),
        producto_nuevo: esIdTemporal(item.producto_id) ? altaProducto(item) : null,
      })),
      medio_pago: c.medio_pago,
      efectivo_pagado: parteEfectivo.value,
      descuento: aNumero(c.descuento),
    })
    for (const item of c.items) {
      const producto = productosStore.productos.find(p => p.id === item.producto_id)
      if (producto && producto.controla_stock !== false) {
        productosStore.decrementarStock(item.producto_id, item.por_kilo ? item.peso : item.cantidad)
      }
    }
    finalizar(c, { sinConexion: true })
  }

  async function cobrar() {
    if (procesando.value || espera.estado) return
    const c = carrito.value
    error.value = validar(c)
    if (error.value) return
    if (!(await asegurarCaja())) return

    procesando.value = true
    const generaOrden = esMercadoPago(c.medio_pago) || c.medio_pago === 'qr_interop'
    let confirmando = false
    try {
      const dudosa = Boolean(c._venta_en_curso?.dudosa)
      let registrada
      try {
        await crearTemporales(c)
        registrada = await prepararVenta(c)
      } catch (e) {
        if (!esErrorDeRed(e) || generaOrden || dudosa) throw e
        guardarSinConexion(c)
        return
      }
      if (registrada.estado === 'confirmada') {
        finalizar(c, { id: registrada.id, numero: registrada.numero, total: registrada.total, medio: registrada.medio_pago })
        return
      }
      if (generaOrden) {
        await iniciarEspera(c, registrada)
        return
      }
      confirmando = true
      const resp = await confirmarEnServidor(c, registrada.id, c.medio_pago)
      finalizar(c, { id: registrada.id, numero: registrada.numero, total: resp?.total ?? c.total })
    } catch (e) {
      if (!esErrorDeRed(e)) {
        error.value = e.message || 'No se pudo registrar la venta.'
        caja.fetchEstado()
      } else if (confirmando || c._venta_en_curso?.dudosa) {
        c._venta_en_curso.dudosa = true
        error.value = 'Se cortó la conexión y no sabemos si la venta entró. Tocá Cobrar de nuevo: primero se verifica, no se cobra dos veces.'
      } else {
        error.value = 'Sin conexión no se puede generar este cobro. Elegí efectivo u otro medio.'
      }
    } finally {
      procesando.value = false
    }
  }

  async function iniciarEspera(c, registrada) {
    const medio = c.medio_pago
    carritoEnEspera = c
    Object.assign(espera, {
      estado: 'generando', medio, ventaId: registrada.id, numero: registrada.numero,
      monto: medio === 'qr_interop' ? resto.value : c.total, qr: '', error: '', cuentaPrueba: false,
    })
    try {
      const resp = await api.post(
        ORDEN_MP[medio] || '/api/pagos/interoperable/crear-orden',
        medio === 'qr_interop'
          ? { venta_id: registrada.id, monto: espera.monto }
          : { venta_id: registrada.id, descuento: aNumero(c.descuento) }
      )
      if (!resp?.success) throw new Error(resp?.detail || 'No se pudo generar la orden de pago.')
      if (espera.ventaId !== registrada.id) return
      espera.monto = resp.monto ?? espera.monto
      espera.cuentaPrueba = Boolean(resp.cuenta_prueba)
      if (resp.qr_data) espera.qr = await QRCode.toDataURL(resp.qr_data, { width: 640, margin: 1 })
      espera.estado = 'listo'
      if (esMercadoPago(medio)) programarConsulta()
    } catch (e) {
      espera.estado = 'error'
      espera.error = e.message || 'Error desconocido'
    }
  }

  function limpiarEspera() {
    clearTimeout(timer)
    timer = null
    carritoEnEspera = null
    Object.assign(espera, { estado: null, medio: '', ventaId: null, numero: '', monto: 0, qr: '', error: '', cuentaPrueba: false })
  }

  async function verificarPago() {
    const id = espera.ventaId
    const c = carritoEnEspera
    if (!id || !c) return false
    const orden = await api.get(`/api/pagos/mercadopago/venta/${id}`).catch(() => null)
    return aplicarOrden(orden, id, c)
  }

  async function aplicarOrden(orden, id, c) {
    if (!orden || espera.ventaId !== id) return false
    espera.error = orden.mensaje || ''
    if (!orden.registrada) {
      if (orden.estado !== 'created' && !orden.cobrada) espera.estado = 'error'
      return false
    }
    const v = await api.get(`/api/ventas/${id}`).catch(() => null)
    if (v?.estado !== 'confirmada' || espera.ventaId !== id) return false
    const { medio } = espera
    limpiarEspera()
    finalizar(c, { id, numero: v.numero, total: v.total, medio })
    return true
  }

  function programarConsulta() {
    clearTimeout(timer)
    timer = setTimeout(async () => {
      if (!(await verificarPago()) && espera.estado === 'listo') programarConsulta()
    }, MS_CONSULTA_PAGO)
  }

  async function confirmarTransferencia() {
    const c = carritoEnEspera
    if (!c || espera.estado !== 'listo') return
    const { ventaId, numero } = espera
    espera.estado = 'confirmando'
    espera.error = ''
    try {
      const previa = await api.get(`/api/ventas/${ventaId}`)
      const v = previa.estado === 'confirmada' ? previa : await confirmarEnServidor(c, ventaId, 'transferencia')
      limpiarEspera()
      finalizar(c, { id: ventaId, numero, total: v?.total ?? c.total, medio: 'transferencia' })
    } catch (e) {
      espera.estado = 'listo'
      espera.error = e.message || 'No se pudo confirmar el pago.'
    }
  }

  async function cancelarEspera() {
    if (espera.estado === 'confirmando') return
    const c = carritoEnEspera
    const conMercadoPago = esMercadoPago(espera.medio)
    if (conMercadoPago && espera.estado === 'listo') {
      clearTimeout(timer)
      const id = espera.ventaId
      espera.estado = 'confirmando'
      let orden
      try {
        orden = await api.post(`/api/pagos/mercadopago/venta/${id}/cancelar`, {})
      } catch (e) {
        espera.estado = 'listo'
        espera.error = `${e.message || 'Sin conexión.'} El cliente todavía puede pagarlo.`
        programarConsulta()
        return
      }
      if (await aplicarOrden(orden, id, c)) return
      if (orden.cobrada) {
        espera.estado = 'listo'
        programarConsulta()
        return
      }
    }
    if (conMercadoPago && c?._venta_en_curso) c._venta_en_curso.conOrden = true
    limpiarEspera()
  }

  onScopeDispose(() => clearTimeout(timer))

  return {
    clientes, banco, qrFijo, medios, procesando, error, resultado, espera,
    recibido, vuelto, falta, admiteMixto, parteEfectivo, resto, sugerencias, esEfectivo,
    cargarConfig, cobrar, cancelarEspera, confirmarTransferencia,
  }
}
