import { computed, reactive, ref } from 'vue'
import { useCarritoStore } from '@/stores/carrito'
import { useProductosStore } from '@/stores/productos'
import { esIdTemporal } from '@/composables/useOfflineSales'
import { aNumero, redondear } from '@/composables/pos/numeros'

let secuencia = 0

function nuevoUid() {
  secuencia += 1
  return `l${Date.now().toString(36)}${secuencia}${Math.random().toString(36).slice(2, 6)}`
}

export function esManual(item) {
  const codigo = item?.codigo_barras || ''
  return esIdTemporal(item?.producto_id ?? item?.id) || codigo.startsWith('*MANUAL*') || codigo.startsWith('GEN-')
}

export function totalBruto(item) {
  if (item.por_kilo) {
    return item._importe > 0 ? item._importe : (item.precio_unitario || 0) * (item.peso || 0)
  }
  return (item.precio_unitario || 0) * (item.cantidad || 0)
}

export function totalNeto(item) {
  const bruto = totalBruto(item)
  if (!item.oferta || item.por_kilo) return bruto
  const cantidad = item.cantidad || 0
  const requiere = item.oferta.requiere_cantidad || 2
  if (cantidad < requiere) return bruto
  const grupos = Math.floor(cantidad / requiere)
  if (item.oferta.tipo === 'porcentaje') return Math.max(0, bruto * (1 - item.oferta.valor / 100))
  if (item.oferta.tipo === 'monto_fijo') return Math.max(0, bruto - item.oferta.valor * grupos)
  if (item.oferta.tipo === '2x1') return (item.precio_unitario || 0) * (cantidad - grupos)
  return bruto
}

export function useCarritoVenta() {
  const carritoStore = useCarritoStore()
  const productosStore = useProductosStore()

  const carrito = computed(() => carritoStore.activo)
  const items = computed(() => carrito.value.items)
  const total = computed(() => carrito.value.total)
  const unidades = computed(() =>
    items.value.reduce((n, i) => n + (i.por_kilo ? 1 : Number(i.cantidad) || 0), 0)
  )
  const cantidadPorProducto = computed(() => {
    const mapa = new Map()
    for (const i of items.value) {
      mapa.set(i.producto_id, (mapa.get(i.producto_id) || 0) + (i.por_kilo ? 1 : Number(i.cantidad) || 0))
    }
    return mapa
  })

  const ultimo = reactive({ uid: null, pulso: 0 })
  const quitado = ref(null)
  let timerQuitado = null

  function marcar(item) {
    ultimo.uid = item._uid
    ultimo.pulso += 1
  }

  const ultimoItem = computed(() => items.value.find(i => i._uid === ultimo.uid) || null)

  function recalcular(c = carrito.value) {
    let subtotal = 0
    for (const item of c.items) {
      if (!item._uid) item._uid = nuevoUid()
      const neto = totalNeto(item)
      const cantidad = item.por_kilo ? (item.peso || 0) : (item.cantidad || 0)
      item._precio_neto = cantidad > 0 ? neto / cantidad : (item.precio_unitario || 0)
      subtotal += neto
    }
    c.subtotal = redondear(subtotal)
    c.total = Math.max(0, redondear(c.subtotal - aNumero(c.descuento)))
    c.actualizado = new Date().toISOString()
  }

  function revisarStock(item) {
    const producto = productosStore.productos.find(p => p.id === item.producto_id)
    const controla = producto && producto.controla_stock !== false && producto.stock_actual != null
    const pedido = item.por_kilo ? (item.peso || 0) : item.cantidad
    item._revision = Boolean(controla && !esManual(item) && pedido > producto.stock_actual)
  }

  function buscarPorCodigo(codigo) {
    return items.value.find(i => i.codigo_barras === codigo) || null
  }

  function agregar(producto, { cantidad = 1, precio = null } = {}) {
    let item = items.value.find(i => i.producto_id === producto.id && !i._recarga)
    const nuevo = !item
    if (item) {
      if (!item.por_kilo) item.cantidad += cantidad
    } else {
      const porKilo = producto.tipo_venta === 'kilo' || (producto.tipo_venta === 'ambos' && Boolean(producto.precio_por_kilo))
      const base = precio ?? ((porKilo && producto.precio_por_kilo) || producto.precio_venta || 0)
      const temporal = esIdTemporal(producto.id)
      const oferta = temporal ? null : productosStore.ofertas.find(o => o.producto_id === producto.id && o.activo)
      items.value.unshift({
        _uid: nuevoUid(),
        producto_id: producto.id,
        nombre: producto.nombre,
        codigo_barras: producto.codigo_barras,
        precio_unitario: base,
        cantidad,
        oferta: oferta ? { ...oferta } : null,
        tipo_venta: producto.tipo_venta || 'unidad',
        precio_kilo: producto.precio_por_kilo || null,
        precio_unidad: producto.precio_por_unidad || producto.precio_venta || null,
        por_kilo: porKilo,
        peso: porKilo ? 1 : null,
        _importe: porKilo ? redondear(base) : null,
        _categoria_id: producto.categoria_id || null,
        _revision: false,
      })
      item = items.value[0]
    }
    revisarStock(item)
    recalcular()
    marcar(item)
    return { item, nuevo, pidePeso: Boolean(item.por_kilo) }
  }

  function cambiarCantidad(item, cantidad) {
    const n = redondear(aNumero(cantidad), 3)
    if (n <= 0) return quitar(item)
    item.cantidad = n
    revisarStock(item)
    recalcular()
    marcar(item)
  }

  function cambiarPeso(item, valor) {
    const peso = redondear(aNumero(valor), 3)
    item.peso = peso > 0 ? peso : null
    item._importe = peso > 0 ? redondear(peso * (item.precio_unitario || 0)) : null
    revisarStock(item)
    recalcular()
  }

  function cambiarImporte(item, valor) {
    const importe = aNumero(valor)
    item._importe = importe > 0 ? importe : null
    item.peso = importe > 0 && item.precio_unitario > 0 ? redondear(importe / item.precio_unitario, 3) : null
    revisarStock(item)
    recalcular()
  }

  function cambiarModo(item, porKilo) {
    if (item.por_kilo === porKilo) return
    item.por_kilo = porKilo
    item.precio_unitario = (porKilo ? item.precio_kilo : item.precio_unidad) || item.precio_unitario
    item.peso = porKilo ? 1 : null
    item._importe = porKilo ? redondear(item.precio_unitario) : null
    revisarStock(item)
    recalcular()
  }

  function quitar(item) {
    const indice = items.value.findIndex(i => i._uid === item._uid)
    if (indice === -1) return
    const [linea] = items.value.splice(indice, 1)
    recalcular()
    clearTimeout(timerQuitado)
    quitado.value = { linea, indice, carritoId: carrito.value.id }
    timerQuitado = setTimeout(() => { quitado.value = null }, 6000)
  }

  function deshacerQuitar() {
    const q = quitado.value
    quitado.value = null
    if (!q || q.carritoId !== carrito.value.id) return
    items.value.splice(Math.min(q.indice, items.value.length), 0, q.linea)
    recalcular()
    marcar(q.linea)
  }

  function agregarRecarga(datos) {
    const item = items.value.find(i => i._recarga && i.producto_id === datos.producto_id
      && i.medio_pago_carga === datos.medio_pago_carga)
    if (item) {
      item.cantidad += datos.cantidad
      item._recarga.monto_cargado += datos._recarga.monto_cargado
      item._recarga.adicional += datos._recarga.adicional
    } else {
      items.value.unshift({ _uid: nuevoUid(), ...datos })
    }
    recalcular()
    marcar(item || items.value[0])
  }

  function vaciar(id = carrito.value.id) {
    const c = carritoStore.carritos.find(x => x.id === id)
    if (!c) return
    carritoStore.cerrar(id)
    c.comprador_cuit = ''
    c._venta_en_curso = null
    if (quitado.value?.carritoId === id) quitado.value = null
  }

  return {
    carritoStore, carrito, items, total, unidades, cantidadPorProducto,
    ultimo, ultimoItem, quitado,
    recalcular, buscarPorCodigo, agregar, agregarRecarga, cambiarCantidad,
    cambiarPeso, cambiarImporte, cambiarModo, quitar, deshacerQuitar, vaciar,
  }
}
