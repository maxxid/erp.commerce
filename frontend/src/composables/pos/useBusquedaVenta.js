import { computed, reactive, ref } from 'vue'
import api from '@/services/api'
import { useProductosStore } from '@/stores/productos'
import { aNumero, normalizar } from '@/composables/pos/numeros'
import { ordenarParaPos } from '@/composables/pos/orden'

const ENTRADA_MANUAL = /^\*([^*]+)\*(\d[\d.,]*)$/

function idTemporal() {
  return Date.now() + Math.random() * 0.9 + 0.05
}

export function useBusquedaVenta({ venta, feedback, alPedirPeso }) {
  const productosStore = useProductosStore()

  const texto = ref('')
  const categoria = ref(null)
  const soloKilo = ref(false)
  const porResolver = ref([])
  const evento = reactive({ id: 0, tipo: null, titulo: '', detalle: '', uid: null })

  function emitir(tipo, titulo, detalle = '', uid = null) {
    Object.assign(evento, { id: evento.id + 1, tipo, titulo, detalle, uid })
  }

  const indice = computed(() =>
    ordenarParaPos(productosStore.productos.filter(Boolean)).map(p => ({
      p,
      t: `${normalizar(p.nombre)} ${normalizar(p.marca)} ${normalizar(p.codigo_barras)}`,
    }))
  )
  const porCodigo = computed(() => {
    const mapa = new Map()
    for (const p of productosStore.productos) if (p?.codigo_barras) mapa.set(String(p.codigo_barras), p)
    return mapa
  })
  const palabras = computed(() => {
    const crudo = texto.value.trim()
    return crudo.startsWith('*') ? [] : normalizar(crudo).split(/\s+/).filter(Boolean)
  })
  const seVendePorKilo = p => p.tipo_venta === 'kilo' || p.tipo_venta === 'ambos'
  // Lo que coincide con el texto, antes de los filtros: de acá salen los conteos.
  const coincidencias = computed(() =>
    indice.value.filter(({ t }) => palabras.value.every(x => t.includes(x))).map(x => x.p)
  )
  const resultados = computed(() =>
    coincidencias.value.filter(p =>
      (!categoria.value || p.categoria_id === categoria.value) && (!soloKilo.value || seVendePorKilo(p)))
  )
  const delCatalogo = computed(() => ({
    existe: new Set(indice.value.map(({ p }) => p.categoria_id)),
    hayKilo: indice.value.some(({ p }) => seVendePorKilo(p)),
  }))
  const conteos = computed(() => {
    const porCategoria = new Map()
    let kilo = 0
    for (const p of coincidencias.value) {
      porCategoria.set(p.categoria_id, (porCategoria.get(p.categoria_id) || 0) + 1)
      if (seVendePorKilo(p)) kilo += 1
    }
    return { total: coincidencias.value.length, kilo, porCategoria, ...delCatalogo.value }
  })

  function agregarProducto(producto, opciones) {
    const r = venta.agregar(producto, opciones)
    const { item } = r
    feedback.avisarAgregado()
    emitir('ok', item.nombre, item._revision ? 'Supera el stock registrado' : '', item._uid)
    if (r.pidePeso) alPedirPeso(item)
    return r
  }

  function agregarSinCatalogo({ codigo, nombre, marca = '', precio, cantidad = 1 }) {
    return agregarProducto({
      id: idTemporal(),
      codigo_barras: codigo || `GEN-${String(Date.now()).slice(-8)}`,
      nombre,
      marca,
      precio_venta: precio,
      tipo_venta: 'unidad',
    }, { cantidad, precio })
  }

  function descartarPendiente(id) {
    porResolver.value = porResolver.value.filter(x => x.id !== id)
  }

  async function procesarCodigo(crudo) {
    const codigo = String(crudo).trim()
    if (!codigo) return
    const local = porCodigo.value.get(codigo)
    if (local) return void agregarProducto(local)

    const enCarrito = venta.buscarPorCodigo(codigo)
    if (enCarrito) {
      venta.cambiarCantidad(enCarrito, enCarrito.cantidad + 1)
      feedback.avisarAgregado()
      emitir('ok', enCarrito.nombre, '', enCarrito._uid)
      return
    }

    const yaPendiente = porResolver.value.find(x => x.codigo === codigo)
    if (yaPendiente) {
      yaPendiente.cantidad += 1
      feedback.avisarFalta()
      emitir('falta', 'Este código espera su precio', codigo)
      return
    }

    porResolver.value.push({
      id: `${codigo}-${Date.now()}`, codigo, estado: 'buscando',
      nombre: '', marca: '', precio: '', cantidad: 1, fuentes: [],
    })
    const pendiente = porResolver.value[porResolver.value.length - 1]
    emitir('buscando', 'Código nuevo, buscando…', codigo)

    const resp = await api.post('/api/productos/lookup', { barcode: codigo }).catch(() => null)
    if (!porResolver.value.some(x => x.id === pendiente.id)) return

    if (resp?.id) {
      descartarPendiente(pendiente.id)
      const conocido = productosStore.productos.find(p => p.id === resp.id)
      if (!conocido) productosStore.updateProductoLocal({ ...resp, tipo_venta: resp.tipo_venta || 'unidad' })
      agregarProducto(conocido || resp, { cantidad: pendiente.cantidad })
      return
    }
    if (resp?.nombre) {
      Object.assign(pendiente, {
        estado: 'encontrado',
        nombre: resp.nombre,
        marca: resp.marca || '',
        precio: resp.precio_referencia || resp.precio_venta || '',
        fuentes: resp.comparacion || [],
      })
      emitir('falta', resp.nombre, 'Confirmá el precio para sumarlo')
    } else {
      pendiente.estado = 'manual'
      emitir('falta', 'No está en el catálogo', 'Cargá nombre y precio')
    }
    feedback.avisarFalta()
  }

  function resolverPendiente(pendiente) {
    const precio = aNumero(pendiente.precio)
    const nombre = pendiente.nombre.trim()
    if (!nombre || precio <= 0) return false
    descartarPendiente(pendiente.id)
    agregarSinCatalogo({ ...pendiente, nombre, precio, cantidad: Math.max(1, aNumero(pendiente.cantidad)) })
    return true
  }

  function enviarTexto() {
    const valor = texto.value.trim()
    if (!valor) return { ok: true }
    if (valor.startsWith('*')) {
      const m = valor.match(ENTRADA_MANUAL)
      const precio = m ? aNumero(m[2]) : 0
      if (!m || precio <= 0) return { ok: false, mensaje: 'Formato: *Nombre*Precio. Ejemplo: *Coca 1,5 L*1500' }
      texto.value = ''
      agregarSinCatalogo({ nombre: m[1].trim(), precio })
      return { ok: true }
    }
    if (porCodigo.value.has(valor) || /^\d{8,}$/.test(valor)) {
      texto.value = ''
      procesarCodigo(valor)
      return { ok: true }
    }
    if (resultados.value.length === 1) {
      const [producto] = resultados.value
      texto.value = ''
      agregarProducto(producto)
      return { ok: true }
    }
    if (!resultados.value.length) return { ok: false, sinResultados: true }
    return { ok: false, mensaje: `${resultados.value.length} coincidencias: seguí escribiendo o tocá una` }
  }

  return {
    texto, palabras, categoria, soloKilo, resultados, conteos, porResolver, evento,
    agregarProducto, procesarCodigo, resolverPendiente, descartarPendiente, enviarTexto,
  }
}
