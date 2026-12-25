<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toasts'
import { confirmar } from '@/composables/useConfirmar'
import { useProductosStore } from '@/stores/productos'
import api from '@/services/api'
import { colorDeCategoria } from '@/services/categorias'
import { formatCurrency as fc } from '@/composables/useUtils'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseSelect from '@/components/ui/BaseSelect.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseToggle from '@/components/ui/BaseToggle.vue'
import LaboratorioQr from '@/components/ajustes/LaboratorioQr.vue'
import AyudaMercadoPago from '@/components/ajustes/AyudaMercadoPago.vue'
import AjustesIndice from '@/components/ajustes/AjustesIndice.vue'
import AjusteBloque from '@/components/ajustes/AjusteBloque.vue'
import AjusteNota from '@/components/ajustes/AjusteNota.vue'
import { SECCIONES, PROVINCIAS } from '@/components/ajustes/secciones'

const toast = useToastStore()

const saving = ref(false)
const generando = ref(false)
const subiendo = ref(false)
const csrGenerado = ref(false)
const csrContent = ref('')
const claveContent = ref('')
const certInfo = ref(null)
const certUpload = ref('')

// Laboratorio de QR: oculto a pedido del usuario. El componente, los endpoints
// y qr_interop_service.py siguen en el repo. Revertir a `true` para volver a
// mostrarlo (los QR generados por el propio ERP no son aceptados por las
// billeteras: ver notas de diagnostico).
const MOSTRAR_LABORATORIO_QR = false
const iaProbando = ref(false)
const iaConfig = ref(null)
const iaKeyNueva = ref('')
const iaLimiteTexto = ref('')

const ESTADO_IA = computed(() => {
  const c = iaConfig.value
  if (!c) return { texto: 'Cargando…' }
  if (!c.plan_incluye_ia) return { texto: `Plan ${c.plan}: sin IA` }
  if (c.configure_key) return { texto: 'Sin API key' }
  if (!c.habilitada) return { texto: 'Deshabilitada' }
  return { texto: 'Activa' }
})

const USO_IA = computed(() => {
  const c = iaConfig.value
  if (!c) return { llamadas: 0, limite: null, texto: '', pct: 0, sinLimite: true }
  const llamadas = c.uso_mes?.llamadas || 0
  const limite = c.limite_mes
  const sinLimite = !limite || limite <= 0
  return {
    llamadas,
    limite,
    sinLimite,
    pct: sinLimite ? 0 : Math.min(100, Math.round((llamadas / limite) * 100)),
    texto: sinLimite ? `${llamadas} / sin límite` : `${llamadas} / ${limite}`,
  }
})

async function loadIaConfig() {
  iaConfig.value = await api.get('/api/ia/config')
  const crudo = iaConfig.value.limite_configurado
  iaLimiteTexto.value = (crudo === null || crudo === undefined || crudo === '') ? '' : String(crudo)
}

function onIaProviderChange(valor) {
  iaConfig.value.provider = valor
  const p = iaConfig.value.proveedores.find(x => x.id === valor)
  if (p) {
    iaConfig.value.base_url = p.base_url
    iaConfig.value.modelo = p.modelo
  }
}

async function guardarIaConfig({ silencioso = false } = {}) {
  const cfg = iaConfig.value
  if (!cfg) return false
  saving.value = true
  try {
    const limite = String(iaLimiteTexto.value ?? '').trim()
    const cambios = {
      habilitada: cfg.habilitada,
      provider: cfg.provider,
      base_url: cfg.base_url,
      modelo: cfg.modelo,
      limite_mes: limite === '' ? null : Number(limite),
    }
    if (iaKeyNueva.value.trim()) cambios.api_key = iaKeyNueva.value.trim()
    iaConfig.value = { ...cfg, ...(await api.put('/api/ia/config', cambios)) }
    iaKeyNueva.value = ''
    marcarGuardada('ia')
    if (!silencioso) toast.success('Configuración de IA guardada')
  } catch (e) {
    toast.error(e.message || 'No se pudo guardar la configuración de IA')
    saving.value = false
    return false
  }
  saving.value = false
  return true
}

async function borrarIaKey() {
  saving.value = true
  try {
    iaConfig.value = { ...iaConfig.value, ...(await api.put('/api/ia/config', { api_key: '' })) }
    toast.success('API key eliminada')
  } catch (e) {
    toast.error(e.message || 'No se pudo borrar la API key')
  }
  saving.value = false
}

async function probarIa() {
  if (!await guardarIaConfig({ silencioso: true })) return
  iaProbando.value = true
  try {
    const r = await api.post('/api/ia/probar')
    if (r.ok) toast.success(r.detalle)
    else toast.error(r.detalle)
    await cargar(CARGAS.ia)
  } catch (e) {
    toast.error(e.status === 402
      ? (e.message || 'Tu plan no incluye IA. Actualizá la licencia para usarla.')
      : (e.message || 'No se pudo conectar con el proveedor'))
  }
  iaProbando.value = false
}

const MEDIOS_PAGO_POS = [
  { value: 'efectivo', label: 'Efectivo' },
  { value: 'transferencia', label: 'Transferencia' },
  { value: 'mercadopago_qr', label: 'MercadoPago QR' },
  { value: 'mercadopago_pos', label: 'MercadoPago Point' },
  { value: 'qr_interop', label: 'QR para cualquier billetera' },
  { value: 'smartpoint', label: 'Smart Point' },
  { value: 'cta_corriente', label: 'Cuenta corriente' },
]

const MEDIOS_FACTURA = [
  { value: 'efectivo', label: 'Efectivo' },
  { value: 'debito', label: 'Débito' },
  { value: 'credito', label: 'Crédito' },
  { value: 'transferencia', label: 'Transferencia' },
  { value: 'cta_corriente', label: 'Cuenta corriente' },
  { value: 'mercadopago_qr', label: 'MercadoPago QR' },
  { value: 'mercadopago_pos', label: 'MercadoPago Point' },
]

const HORAS = Array.from({ length: 24 }, (_, i) => ({ value: i, label: `${String(i).padStart(2, '0')}:00` }))

const posConfig = ref({
  showStatsPanel: false,
  productViewMode: 'grilla',
  enabledPaymentMethods: MEDIOS_PAGO_POS.map(m => m.value)
})

async function loadPosConfig() {
  const data = await api.get('/api/config/pos')
  if (!data) return
  posConfig.value.showStatsPanel = data.showStatsPanel ?? false
  posConfig.value.productViewMode = data.productViewMode || 'grilla'
  if (Array.isArray(data.enabledPaymentMethods)) {
    posConfig.value.enabledPaymentMethods = data.enabledPaymentMethods
  }
}

async function savePosConfig() {
  saving.value = true
  try {
    await api.put('/api/config/pos', {
      showStatsPanel: posConfig.value.showStatsPanel,
      productViewMode: posConfig.value.productViewMode,
      enabledPaymentMethods: posConfig.value.enabledPaymentMethods
    })
    toast.success('Pantalla de venta guardada')
    return true
  } catch (e) {
    toast.error(e?.message || 'No se pudo guardar la configuración')
  } finally {
    saving.value = false
  }
}

function togglePosPaymentMethod(method) {
  const idx = posConfig.value.enabledPaymentMethods.indexOf(method)
  if (idx >= 0) {
    posConfig.value.enabledPaymentMethods.splice(idx, 1)
  } else {
    posConfig.value.enabledPaymentMethods.push(method)
  }
}

// --- Configuración de Caja ---
const cajaConfig = ref({
  caja_cierre_automatico: true,
  caja_cierre_automatico_hora: 6
})

async function loadCajaConfig() {
  const data = await api.get('/api/caja/config')
  if (!data) return
  cajaConfig.value.caja_cierre_automatico = data.caja_cierre_automatico ?? true
  cajaConfig.value.caja_cierre_automatico_hora = data.caja_cierre_automatico_hora ?? 6
}

async function saveCajaConfig() {
  saving.value = true
  try {
    await api.put('/api/caja/config', {
      caja_cierre_automatico: cajaConfig.value.caja_cierre_automatico,
      caja_cierre_automatico_hora: cajaConfig.value.caja_cierre_automatico_hora
    })
    toast.success('Cierre automático guardado')
    return true
  } catch (e) {
    toast.error(e?.message || 'No se pudo guardar la configuración')
  } finally {
    saving.value = false
  }
}

// --- Servicio de recargas ---
const savingRecargas = ref(false)
const recargas = ref({ monto_base: 1000, adicional_pct: 10, medio_pago_carga: 'smartpoint', producto_id: null, genera_egreso: true })
const productosRecarga = ref([])

const MEDIOS_CARGA = [
  { value: 'smartpoint', label: 'Smart Point' },
  { value: 'mercadopago_qr', label: 'MercadoPago QR' },
  { value: 'mercadopago_pos', label: 'MercadoPago POS' },
  { value: 'qr_interop', label: 'QR BCRA (Interoperable)' },
  { value: 'debito', label: 'Débito' },
  { value: 'credito', label: 'Crédito' },
  { value: 'transferencia', label: 'Transferencia' },
  { value: 'efectivo', label: 'Efectivo' },
]
const recargaPrecioUnitario = computed(() => {
  const base = recargas.value.monto_base || 0
  const pct = recargas.value.adicional_pct || 0
  return Math.round(base * (1 + pct / 100) * 100) / 100
})

async function loadRecargas() {
  const [cfg, prods] = await Promise.all([
    api.get('/api/recargas/config'),
    api.get('/api/productos?page_size=500').catch(() => null),
  ])
  if (cfg) {
    recargas.value = {
      monto_base: cfg.monto_base ?? 1000,
      adicional_pct: cfg.adicional_pct ?? 10,
      medio_pago_carga: cfg.medio_pago_carga || 'smartpoint',
      // Sin uno elegido, el servidor usa el que esté marcado como recarga.
      producto_id: cfg.producto_id ?? cfg.producto?.id ?? null,
      genera_egreso: cfg.genera_egreso ?? true,
    }
  }
  const lista = prods?.data || prods || []
  if (Array.isArray(lista)) {
    productosRecarga.value = lista
      .filter(p => p.controla_stock === false)
      .map(p => ({ id: p.id, nombre: p.nombre, precio_venta: p.precio_venta }))
  }
}

async function saveRecargas() {
  savingRecargas.value = true
  try {
    const data = await api.put('/api/recargas/config', {
      monto_base: recargas.value.monto_base,
      adicional_pct: recargas.value.adicional_pct,
      medio_pago_carga: recargas.value.medio_pago_carga,
      producto_id: recargas.value.producto_id,
      genera_egreso: recargas.value.genera_egreso,
    })
    if (data) {
      recargas.value = { ...recargas.value, ...data }
    }
    toast.success('Recargas guardadas')
    return true
  } catch (e) {
    toast.error(e?.message || 'No se pudo guardar la configuración')
  } finally {
    savingRecargas.value = false
  }
}

const denominaciones = ref([])
const denominacionesEliminadas = ref([])
const guardandoDenoms = ref(false)

// Carritos del POS por defecto ("Mostrador", "Mesa 1", ...). Se guardan como
// JSON en la config pos_carritos_default y el POS los respeta por nombre.
const carritosDefault = ref([])
const nombreCarritoDefault = ref('')

const TIPOS_DENOM = [
  { value: 'billete', label: 'Billete' },
  { value: 'moneda', label: 'Moneda' },
]

// MercadoPago store/POS creation
const creandoStore = ref(false)
const creandoCaja = ref(false)
const mpDiagnostico = ref(null)
const mpDiagnosticando = ref(false)
const mpAyuda = ref(false)
const mpAyudaVista = ref('alta')
const storeForm = ref({
  nombre: '',
  external_id: 'SUC001',
  street_number: '',
  street_name: '',
  city_name: 'San Salvador de Jujuy',
  state_name: 'Jujuy',
  latitude: -34.6037,
  longitude: -58.3816,
  reference: ''
})
const cajaForm = ref({
  nombre: '',
  external_id: 'CAJA001'
})

const config = ref({
    afip_mode: 'testing',
    facturacion_provider: 's360',
    afip_cuit: '',
    afip_pto_vta: '1',
    afip_cert: '',
    afip_key: '',
    facturacion_s360_token: '',
    banco_nombre: '',
    banco_titular: '',
    banco_alias: '',
    pos_carritos_default: '',
    empresa_nombre: '',
  empresa_domicilio: '',
  empresa_condicion_iva: 'responsable_inscripto',
  empresa_ingresos_brutos: '',
  empresa_fecha_inicio: '',
  mercadopago_enabled: 'false',
  mercadopago_access_token: '',
  mercadopago_store_id: '',
  mercadopago_external_store_id: '',
  mercadopago_external_pos_id: '',
  mercadopago_pos_id_qr: '',
  mercadopago_pos_id_smart: '',
  mercadopago_mode: 'sandbox',
  mercadopago_qr_fijo_url: '',
  mercadopago_qr_fijo_modo: 'dinamico',
  mercadopago_webhook_secret: '',
  qr_interop_cuit: '',
  qr_interop_cuenta: '',
  qr_interop_nombre: '',
  qr_interop_ciudad: '',
  qr_interop_mcc: '9700',
  avisos_lectura: 'usuario',
  avisos_granularidad: 'tipo',
  stock_aviso_enabled: 'false',
  stock_aviso_hora: '09:00',
  telegram_bot_token: '',
  telegram_chat_id: '',
  telegram_bot_interactivo: 'false',
  telegram_alertas_proactivas: 'false',
  alerta_resumen_diario: 'true',
})

const facturaAuto = ref({
  efectivo: false,
  debito: false,
  credito: false,
  transferencia: false,
  cta_corriente: false,
  mercadopago_qr: true,
  mercadopago_pos: true,
})

async function loadConfig() {
  const data = await api.get('/api/config/ajustes')
  if (!data) return
  for (const key of Object.keys(config.value)) {
    if (data[key]) config.value[key] = data[key].valor || ''
  }
  try {
    const lista = JSON.parse(config.value.pos_carritos_default || '[]')
    carritosDefault.value = (Array.isArray(lista) ? lista : []).map(n => String(n).trim()).filter(Boolean)
  } catch {
    carritosDefault.value = []
  }
  for (const { value: medio } of MEDIOS_FACTURA) {
    const guardado = data[`factura_auto_${medio}`]
    if (guardado) facturaAuto.value[medio] = guardado.valor === 'true'
  }
}

async function loadCertInfo() {
  try {
    const resp = await api.get('/api/facturacion/afip/certificado-info')
    certInfo.value = (resp && resp !== null) ? resp : null
  } catch {
    certInfo.value = null
  }
  try {
    const pemResp = await api.get('/api/facturacion/afip/certificado-pem')
    if (pemResp && pemResp.cert_pem) {
      certUpload.value = pemResp.cert_pem
    }
  } catch {
    // no saved cert
  }
  try {
    const csrResp = await api.get('/api/facturacion/afip/csr-guardado')
    if (csrResp && csrResp.csr_pem) {
      csrContent.value = csrResp.csr_pem
      csrGenerado.value = true
    }
  } catch {
    // no saved CSR
  }
}

const AFIP_BASIC_KEYS = ['afip_mode', 'facturacion_provider', 'afip_cuit', 'afip_pto_vta']
const BANCOS_KEYS = ['banco_nombre', 'banco_titular', 'banco_alias']
const EMISOR_KEYS = ['empresa_nombre', 'empresa_domicilio', 'empresa_condicion_iva', 'empresa_ingresos_brutos', 'empresa_fecha_inicio']
const AVISOS_KEYS = ['avisos_lectura', 'avisos_granularidad']
const TELEGRAM_KEYS = ['stock_aviso_enabled', 'stock_aviso_hora', 'telegram_bot_token', 'telegram_chat_id', 'telegram_bot_interactivo', 'telegram_alertas_proactivas', 'alerta_resumen_diario']

const descs = {
  afip_mode: 'Entorno AFIP: testing | production',
  facturacion_provider: 'Proveedor: s360 (recomendado) o afip (directo)',
  afip_cuit: 'CUIT del emisor (11 dígitos sin guiones)',
  afip_pto_vta: 'Número de punto de venta habilitado en AFIP',
  afip_cert: 'Certificado X.509 (.crt) en formato PEM',
  afip_key: 'Clave privada RSA (.key) en formato PEM',
  banco_nombre: 'Nombre del banco para transferencias',
  banco_titular: 'Nombre del titular de la cuenta',
  banco_alias: 'Alias de CBU/Alias para transferencias',
  avisos_lectura: 'Avisos: quién marca la lectura. usuario = cada uno tiene la suya; global = lo que lee uno vale para todos',
  avisos_granularidad: 'Avisos: cómo llega el stock bajo. tipo = un aviso por día; producto = un aviso por producto',
  stock_aviso_enabled: 'Enviar el aviso de stock bajo por Telegram todos los días a la hora configurada',
  stock_aviso_hora: 'Hora (Argentina) a la que se manda el aviso de stock bajo por Telegram',
  telegram_bot_token: 'Token del bot de Telegram (lo da @BotFather, va después de "bot")',
  telegram_chat_id: 'Chat ID o ID del canal donde se manda el aviso (lo da @userinfobot)',
  alerta_resumen_diario: 'Manda todos los días a la noche un "todo bien" con el estado de los respaldos. Es la prueba de que las alertas andan',
  empresa_nombre: 'Razón Social para facturas electrónicas',
  empresa_domicilio: 'Domicilio comercial para facturas',
  empresa_condicion_iva: 'Condición frente al IVA: responsable_inscripto, monotributista, exento',
  empresa_ingresos_brutos: 'Número de Ingresos Brutos (o "Exento")',
  empresa_fecha_inicio: 'Fecha de inicio de actividades (YYYY-MM-DD)',
  mercadopago_enabled: 'Habilitar cobros con QR de MercadoPago',
  mercadopago_access_token: 'Access Token de MercadoPago (del portal de desarrolladores)',
  mercadopago_pos_id_qr: 'ID del POS para QR (genera códigos QR dinámicos)',
  mercadopago_pos_id_smart: 'ID del Smart Point (dispositivo físico)',
  mercadopago_mode: 'Entorno: sandbox (pruebas) o prod (producción)',
  mercadopago_qr_fijo_url: 'URL o código base64 del QR fijo (imagen para imprimir)',
  mercadopago_qr_fijo_modo: 'Modo QR: dinamico (solo QR en pantalla) o hibrido (QR fijo + dinámico)',
  mercadopago_webhook_secret: 'Clave secreta para validar webhooks de MercadoPago',
  qr_interop_cuit: 'CUIT/CUIL del comercio (11 dígitos, obligatorio en el QR interoperable)',
  qr_interop_cuenta: 'CBU (22) o CVU (23), o alias de la cuenta donde llega el pago',
  qr_interop_nombre: 'Nombre corto del comercio que se muestra en el QR (máx. 25 caracteres)',
  qr_interop_ciudad: 'Ciudad del comercio (opcional, máx. 15 caracteres)',
  qr_interop_mcc: 'Código de categoría del comercio (MCC, 4 dígitos). "9700" es el valor estándar de los QRs de transferencia',
  factura_auto_efectivo: 'Emitir factura electrónica automáticamente al cobrar en efectivo',
  factura_auto_debito: 'Emitir factura electrónica automáticamente al cobrar con débito',
  factura_auto_credito: 'Emitir factura electrónica automáticamente al cobrar con crédito',
  factura_auto_transferencia: 'Emitir factura electrónica automáticamente al cobrar con transferencia',
  factura_auto_cta_corriente: 'Emitir factura electrónica automáticamente al cobrar a cuenta corriente',
  factura_auto_mercadopago_qr: 'Emitir factura electrónica automáticamente al cobrar con MercadoPago QR',
  factura_auto_mercadopago_pos: 'Emitir factura electrónica automáticamente al cobrar con MercadoPago POS',
}

const MP_KEYS = ['mercadopago_enabled', 'mercadopago_access_token', 'mercadopago_store_id', 'mercadopago_external_store_id', 'mercadopago_external_pos_id', 'mercadopago_pos_id_qr', 'mercadopago_pos_id_smart', 'mercadopago_mode', 'mercadopago_qr_fijo_url', 'mercadopago_qr_fijo_modo', 'mercadopago_webhook_secret']

const QR_INTEROP_KEYS = ['qr_interop_cuit', 'qr_interop_cuenta', 'qr_interop_nombre', 'qr_interop_ciudad', 'qr_interop_mcc']

const VENTAS_KEYS = ['factura_auto_efectivo', 'factura_auto_debito', 'factura_auto_credito', 'factura_auto_transferencia', 'factura_auto_cta_corriente', 'factura_auto_mercadopago_qr', 'factura_auto_mercadopago_pos']

async function saveConfig(keys = null) {
  saving.value = true
  try {
    if (keys && keys === VENTAS_KEYS) {
      for (const [key, value] of Object.entries(facturaAuto.value)) {
        const configKey = `factura_auto_${key}`
        await api.put('/api/config/ajustes', { clave: configKey, valor: String(value), descripcion: descs[configKey] || '' })
      }
    } else {
      const entries = keys
        ? Object.entries(config.value).filter(([k]) => keys.includes(k))
        : Object.entries(config.value)
      for (const [clave, valor] of entries) {
        await api.put('/api/config/ajustes', { clave, valor, descripcion: descs[clave] || '' })
      }
    }
    if (keys) marcarClavesGuardadas(keys)
    toast.success('Cambios guardados')
    return true
  } catch (e) {
    toast.error(`No se pudo guardar: ${e?.message || 'probá de nuevo'}`)
    return false
  } finally {
    saving.value = false
  }
}

const probando = ref(false)

// Manda un mensaje de prueba al canal, sin esperar a la hora del aviso. Guarda
// antes porque el servidor prueba con lo guardado, no con lo que hay en pantalla.
async function probarEnvio() {
  if (!await saveConfig(TELEGRAM_KEYS)) return
  probando.value = true
  try {
    const resp = await api.post('/api/avisos/probar', {})
    if (resp?.ok === false) toast.error(resp?.message || resp?.data?.detalle || 'No se pudo enviar el mensaje')
    else toast.success('Mensaje de prueba enviado a Telegram')
  } catch (e) {
    toast.error(e?.message || 'No se pudo enviar el mensaje')
  }
  probando.value = false
}

function agregarCarritoDefault() {
  const nombre = nombreCarritoDefault.value.trim().slice(0, 40)
  if (!nombre) return
  if (carritosDefault.value.includes(nombre)) {
    toast.warning(`"${nombre}" ya está en la lista`)
    return
  }
  carritosDefault.value.push(nombre)
  nombreCarritoDefault.value = ''
}

function quitarCarritoDefault(nombre) {
  carritosDefault.value = carritosDefault.value.filter(n => n !== nombre)
}

async function saveCarritosDefault() {
  saving.value = true
  try {
    await api.put('/api/config/ajustes', {
      clave: 'pos_carritos_default',
      valor: JSON.stringify(carritosDefault.value),
      descripcion: 'Lista de carritos por defecto del POS (JSON)',
    })
    config.value.pos_carritos_default = JSON.stringify(carritosDefault.value)
    toast.success('Carritos fijos guardados')
    return true
  } catch (e) {
    toast.error(e?.message || 'No se pudieron guardar los carritos')
  } finally {
    saving.value = false
  }
}

async function loadDenominaciones() {
  const resp = await api.get('/api/denominaciones?incluir_inactivas=true')
  denominaciones.value = (resp || []).map(d => ({ ...d }))
  denominacionesEliminadas.value = []
}

function agregarDenominacion() {
  const ultimo = denominaciones.value[denominaciones.value.length - 1]
  denominaciones.value.push({
    id: null,
    valor: null,
    tipo: ultimo ? ultimo.tipo : 'moneda',
    activo: true,
  })
}

function quitarDenominacion(d) {
  if (d.id) denominacionesEliminadas.value.push(d.id)
  denominaciones.value = denominaciones.value.filter(x => x !== d)
}

function cambiarTipoDenominacion(d, tipo) {
  d.tipo = tipo
}

function formatearDenominacion(valor) {
  const n = Number(valor)
  return n > 0 ? '$ ' + n.toLocaleString('es-AR') : '—'
}

async function guardarDenominaciones() {
  const lista = denominaciones.value
  if (!lista.length) {
    toast.warning('Tiene que haber al menos un valor')
    return false
  }
  guardandoDenoms.value = true
  try {
    for (const id of denominacionesEliminadas.value) {
      await api.delete(`/api/denominaciones/${id}`)
    }
    for (const d of lista) {
      const body = { valor: Number(d.valor), tipo: d.tipo, activo: !!d.activo }
      if (d.id) await api.put(`/api/denominaciones/${d.id}`, body)
      else await api.post('/api/denominaciones', body)
    }
    toast.success('Billetes y monedas guardados')
    await cargar(CARGAS.efectivo)
    return true
  } catch (e) {
    toast.error(e?.message || 'No se pudieron guardar los billetes y monedas')
    // Pudo haberse guardado una parte: se muestra lo que quedó en el servidor.
    await cargar(CARGAS.efectivo)
    return false
  } finally {
    guardandoDenoms.value = false
  }
}

async function restaurarDefaultsDenominaciones() {
  if (!await confirmar({
    titulo: '¿Restaurar la lista original de billetes y monedas?',
    texto: 'Se reemplaza la lista actual y no se puede deshacer.',
    aceptar: 'Restaurar lista',
    peligro: true,
  })) return
  guardandoDenoms.value = true
  try {
    await api.post('/api/denominaciones/restaurar-defaults')
    toast.success('Lista original restaurada')
    await cargar(CARGAS.efectivo)
  } catch {
    toast.error('Error al restaurar las denominaciones')
  }
  guardandoDenoms.value = false
}

function abrirAyudaMp(vista) {
  mpAyudaVista.value = vista
  mpAyuda.value = true
}

// El Access Token termina con el número de la cuenta dueña.
const mpCuentaToken = computed(() => config.value.mercadopago_access_token.trim().match(/-(\d+)$/)?.[1] || '')

// Se revisa lo guardado: sin guardar antes, contesta por el token anterior.
async function diagnosticarMp() {
  mpDiagnostico.value = null
  if (!await saveConfig(MP_KEYS)) return
  mpDiagnosticando.value = true
  try {
    mpDiagnostico.value = await api.get('/api/pagos/mercadopago/diagnostico')
  } catch (e) {
    mpDiagnostico.value = null
    toast.error(e.message || 'No se pudo revisar la conexión')
  }
  mpDiagnosticando.value = false
}

async function crearSucursalMp() {
  if (!storeForm.value.nombre) {
    toast.warning('Ingresá un nombre para la sucursal')
    return
  }
  if (!storeForm.value.external_id) {
    toast.warning('Ingresá un ID externo para la sucursal')
    return
  }
  creandoStore.value = true
  try {
    const resp = await api.post('/api/pagos/mercadopago/crear-sucursal', storeForm.value)
    if (resp && resp.success) {
      config.value.mercadopago_store_id = String(resp.store_id)
      config.value.mercadopago_external_store_id = storeForm.value.external_id
      await saveConfig(['mercadopago_store_id', 'mercadopago_external_store_id'])
      toast.success(`Sucursal creada! ID: ${resp.store_id}`)
    }
  } catch (e) {
    toast.error(e.message || 'Error al crear sucursal')
  }
  creandoStore.value = false
}

async function crearCajaMp() {
  if (!config.value.mercadopago_store_id) {
    toast.warning('Primero tenés que crear una sucursal')
    return
  }
  if (!cajaForm.value.nombre) {
    toast.warning('Ingresá un nombre para la caja')
    return
  }
  if (!cajaForm.value.external_id) {
    toast.warning('Ingresá un ID externo para la caja')
    return
  }
  creandoCaja.value = true
  try {
    const resp = await api.post('/api/pagos/mercadopago/crear-caja', {
      nombre: cajaForm.value.nombre,
      external_id: cajaForm.value.external_id,
      external_store_id: config.value.mercadopago_external_store_id,
      fixed_amount: true,
      category: 621102
    })
    if (resp && resp.success) {
      config.value.mercadopago_pos_id_qr = String(resp.pos_id)
      config.value.mercadopago_external_pos_id = cajaForm.value.external_id
      config.value.mercadopago_qr_fijo_url = resp.qr_image_url || ''
      await saveConfig(['mercadopago_pos_id_qr', 'mercadopago_external_pos_id', 'mercadopago_qr_fijo_url'])
      toast.success(`Caja creada! POS ID: ${resp.pos_id}`)
    }
  } catch (e) {
    toast.error(e.message || 'Error al crear caja')
  }
  creandoCaja.value = false
}

async function generarCsr() {
  if (soloDigitos(config.value.afip_cuit).length !== 11) {
    toast.warning('Ingresá un CUIT de 11 dígitos primero')
    return
  }
  generando.value = true
  try {
    const resp = await api.post('/api/facturacion/afip/generar-csr', {
      cuit: soloDigitos(config.value.afip_cuit),
      pto_vta: parseInt(config.value.afip_pto_vta) || 1,
      razon_social: '',
    })
    csrContent.value = resp.csr_pem
    csrGenerado.value = true
    toast.success('CSR generado. Descargalo y subilo a ARCA.')
  } catch (e) {
    toast.error(e.message || 'Error al generar CSR')
  }
  generando.value = false
}

function descargarCsr() {
  const content = csrContent.value.replace(/\\n/g, '\n')
  const blob = new Blob([content], { type: 'text/plain' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `afip_csr_${config.value.afip_cuit}.csr`
  a.click()
  URL.revokeObjectURL(url)
}

async function descargarKey() {
  try {
    const resp = await api.get('/api/facturacion/afip/descargar-clave')
    const content = resp.clave_pem
    const blob = new Blob([content], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `afip_key_${config.value.afip_cuit}.key`
    a.click()
    URL.revokeObjectURL(url)
    toast.success('Clave privada descargada')
  } catch {
    toast.error('No hay clave para descargar')
  }
}

async function subirCertificado() {
  if (!certUpload.value.trim()) {
    toast.warning('Pegá el contenido del certificado .crt')
    return
  }
  subiendo.value = true
  try {
    const resp = await api.post('/api/facturacion/afip/subir-certificado', {
      cert_pem: certUpload.value,
    })
    certInfo.value = resp
    certUpload.value = ''
    toast.success(resp.message || resp.mensaje || 'Certificado guardado')
  } catch (e) {
    toast.error(e.message || 'Error al subir certificado')
  }
  subiendo.value = false
}

function cargarCsrDesdeArchivo(event) {
  const file = event.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = async (e) => {
    const content = e.target.result
    csrContent.value = content.replace(/\n/g, '\\n')
    csrGenerado.value = true
    try {
      await api.post('/api/facturacion/afip/cargar-csr', { csr_pem: content })
    } catch {
      // guardar igual en memoria aunque falle el sync
    }
    toast.success('CSR cargado. Ahora subilo a ARCA para obtener el certificado.')
  }
  reader.readAsText(file)
}

function cargarCertDesdeArchivo(event) {
  const file = event.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = (e) => {
    certUpload.value = e.target.result
    toast.success('Certificado cargado. Tocá “Guardar certificado” para terminar.')
  }
  reader.readAsText(file)
}

function cargarKeyDesdeArchivo(event) {
  const file = event.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = async (e) => {
    try {
      await api.post('/api/facturacion/afip/subir-key', { key_pem: e.target.result })
      toast.success('Clave privada .key guardada')
    } catch (err) {
      toast.error(err.message || 'Error al guardar clave')
    }
  }
  reader.readAsText(file)
}

function cargarPemDesdeArchivo(event) {
  const file = event.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = async (e) => {
    try {
      await api.post('/api/facturacion/afip/subir-pem', { contenido: e.target.result })
      toast.success('Archivo .pem guardado')
      await loadCertInfo()
    } catch (err) {
      toast.error(err.message || 'Error al guardar .pem')
    }
  }
  reader.readAsText(file)
}

function copiarCsr() {
  navigator.clipboard.writeText(csrContent.value.replace(/\\n/g, '\n'))
  toast.success('CSR copiado al portapapeles')
}

function displayCsr() {
  return csrContent.value.replace(/\\n/g, '\n')
}

// Colores por rubro (se ven en Productos y en Recategorizar)
const productosStore = useProductosStore()
const categoriasColores = ref([])
const coloresNuevos = reactive({})

async function cargarCategoriasColores() {
  const data = await api.get('/api/categorias?page_size=500')
  categoriasColores.value = Array.isArray(data) ? data : (data?.data || [])
}

function elegirColor(cat, valor) {
  coloresNuevos[cat.id] = valor
}

async function guardarColores() {
  saving.value = true
  try {
    for (const cat of categoriasColores.value.filter(c => coloresNuevos[c.id])) {
      const resp = await api.put(`/api/categorias/${cat.id}`, { color: coloresNuevos[cat.id] })
      cat.color = resp?.data?.color ?? coloresNuevos[cat.id]
      delete coloresNuevos[cat.id]
      // Las otras pantallas leen el color del store: si ya está cargado hay que
      // actualizarlo ahí, si no se queda con el anterior hasta el próximo reload.
      const enStore = productosStore.categorias.find(c => c.id === cat.id)
      if (enStore) enStore.color = cat.color
    }
    toast.success('Colores guardados')
    return true
  } catch (e) {
    toast.error(e?.message || 'No se pudieron guardar los colores')
    return false
  } finally {
    saving.value = false
  }
}

// --- Secciones: qué datos tiene cada una, cómo se guardan y de dónde se cargan ---
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const copia = v => JSON.parse(JSON.stringify(v))
const soloDigitos = v => String(v ?? '').replace(/\D/g, '')

const deConfig = keys => ({
  keys,
  leer: () => Object.fromEntries(keys.map(k => [k, config.value[k]])),
  poner: v => Object.assign(config.value, v),
  guardar: () => saveConfig(keys),
})
const ordenMedios = MEDIOS_PAGO_POS.map(m => m.value)

const DATOS = {
  venta: {
    // El orden de los medios depende de cómo se fueron tildando: no es un cambio.
    leer: () => ({
      ...posConfig.value,
      enabledPaymentMethods: [...posConfig.value.enabledPaymentMethods].sort((a, b) => ordenMedios.indexOf(a) - ordenMedios.indexOf(b)),
    }),
    poner: v => { posConfig.value = v },
    guardar: savePosConfig,
  },
  carritos: { leer: () => carritosDefault.value, poner: v => { carritosDefault.value = v }, guardar: saveCarritosDefault },
  recargas: { leer: () => recargas.value, poner: v => { recargas.value = v }, guardar: saveRecargas },
  'cierre-caja': { leer: () => cajaConfig.value, poner: v => { cajaConfig.value = v }, guardar: saveCajaConfig },
  efectivo: {
    leer: () => ({ lista: denominaciones.value, quitadas: denominacionesEliminadas.value }),
    poner: v => { denominaciones.value = v.lista; denominacionesEliminadas.value = v.quitadas },
    guardar: guardarDenominaciones,
  },
  mercadopago: deConfig(MP_KEYS),
  'qr-interoperable': deConfig(QR_INTEROP_KEYS),
  transferencias: deConfig(BANCOS_KEYS),
  arca: deConfig(AFIP_BASIC_KEYS),
  negocio: deConfig(EMISOR_KEYS),
  'factura-automatica': { leer: () => facturaAuto.value, poner: v => { facturaAuto.value = v }, guardar: () => saveConfig(VENTAS_KEYS) },
  avisos: deConfig(AVISOS_KEYS),
  telegram: deConfig(TELEGRAM_KEYS),
  ia: {
    leer: () => {
      const c = iaConfig.value || {}
      return { habilitada: c.habilitada, provider: c.provider, base_url: c.base_url, modelo: c.modelo, limite: String(iaLimiteTexto.value ?? ''), key: iaKeyNueva.value }
    },
    poner: ({ limite, key, ...resto }) => { Object.assign(iaConfig.value, resto); iaLimiteTexto.value = limite; iaKeyNueva.value = key },
    guardar: () => guardarIaConfig(),
  },
  colores: {
    leer: () => ({ ...coloresNuevos }),
    poner: v => { for (const k of Object.keys(coloresNuevos)) delete coloresNuevos[k]; Object.assign(coloresNuevos, v) },
    guardar: guardarColores,
  },
}

const CARGAS = {
  ajustes: { ids: ['carritos', 'mercadopago', 'qr-interoperable', 'transferencias', 'arca', 'negocio', 'factura-automatica', 'avisos', 'telegram'], pedir: loadConfig },
  venta: { ids: ['venta'], pedir: loadPosConfig },
  recargas: { ids: ['recargas'], pedir: loadRecargas },
  caja: { ids: ['cierre-caja'], pedir: loadCajaConfig },
  efectivo: { ids: ['efectivo'], pedir: loadDenominaciones },
  ia: { ids: ['ia'], pedir: loadIaConfig },
  colores: { ids: ['colores'], pedir: cargarCategoriasColores },
}
const fuenteDe = id => Object.values(CARGAS).find(c => c.ids.includes(id))

const estadoCarga = reactive(Object.fromEntries(SECCIONES.map(s => [s.id, 'cargando'])))
// Lo último que se sabe que está en el servidor, por sección.
const guardadas = reactive({})

function marcarGuardada(id) {
  guardadas[id] = copia(DATOS[id].leer())
}

// Algunas acciones guardan solo unas claves (crear la sucursal de MercadoPago):
// el resto de la sección sigue figurando sin guardar.
function marcarClavesGuardadas(keys) {
  for (const [id, d] of Object.entries(DATOS)) {
    if (!d.keys || !guardadas[id]) continue
    for (const k of d.keys) if (keys.includes(k)) guardadas[id][k] = config.value[k]
  }
}

async function cargar({ ids, pedir }) {
  for (const id of ids) if (estadoCarga[id] !== 'listo') estadoCarga[id] = 'cargando'
  try {
    await pedir()
    for (const id of ids) { marcarGuardada(id); estadoCarga[id] = 'listo' }
  } catch {
    for (const id of ids) estadoCarga[id] = 'error'
  }
}

const sinGuardar = computed(() => SECCIONES
  .map(s => s.id)
  .filter(id => estadoCarga[id] === 'listo' && JSON.stringify(DATOS[id].leer()) !== JSON.stringify(guardadas[id])))

// --- Sección abierta (vive en la URL: ?seccion=) ---
const seccionRuta = computed(() => SECCIONES.some(s => s.id === route.query.seccion) ? route.query.seccion : '')
const seccion = computed(() => seccionRuta.value || SECCIONES[0].id)
const actual = computed(() => SECCIONES.find(s => s.id === seccion.value))
const cambiada = computed(() => sinGuardar.value.includes(seccion.value))
const ocupada = computed(() => saving.value || savingRecargas.value || guardandoDenoms.value)
const cuandoAplica = computed(() => ['venta', 'carritos'].includes(seccion.value) ? 'Se aplica al recargar el POS' : 'Se aplica apenas guardás')

const titulo = ref(null)
let scrollIndice = 0
watch(seccionRuta, async (nueva, anterior) => {
  const esCelular = !window.matchMedia('(min-width: 1024px)').matches
  if (!anterior) scrollIndice = window.scrollY
  visitados.clear()
  await nextTick()
  // Al volver al índice en el celular, queda donde estaba.
  window.scrollTo({ top: esCelular && !nueva ? scrollIndice : 0, behavior: 'instant' })
  // En el celular el índice se va de la pantalla: el foco pasa al título.
  if (esCelular && nueva) titulo.value?.focus({ preventScroll: true })
})

// --- Validación: al salir del campo y al guardar ---
const visitados = reactive(new Set())

const VALIDAR = {
  recargas: () => ({
    monto_base: Number(recargas.value.monto_base) > 0 ? '' : 'Poné un monto mayor a 0, por ejemplo 1000',
    adicional_pct: recargas.value.adicional_pct !== '' && recargas.value.adicional_pct >= 0 && recargas.value.adicional_pct <= 100 ? '' : 'Poné un porcentaje entre 0 y 100',
  }),
  efectivo: () => {
    const valores = denominaciones.value.map(d => Number(d.valor))
    return Object.fromEntries(valores.map((v, i) => [
      `denom-${i}`,
      !(v > 0) ? 'Poné un valor mayor a 0' : valores.indexOf(v) !== i ? 'Este valor ya está en la lista' : '',
    ]))
  },
  'qr-interoperable': () => ({
    qr_interop_cuit: errorCuit(config.value.qr_interop_cuit),
    qr_interop_nombre: config.value.qr_interop_nombre.length > 25 ? `Tiene ${config.value.qr_interop_nombre.length} letras y entran 25` : '',
    qr_interop_ciudad: config.value.qr_interop_ciudad.length > 15 ? `Tiene ${config.value.qr_interop_ciudad.length} letras y entran 15` : '',
    qr_interop_mcc: !config.value.qr_interop_mcc || /^\d{4}$/.test(config.value.qr_interop_mcc) ? '' : 'Son 4 dígitos, por ejemplo 9700',
  }),
  arca: () => ({
    afip_cuit: errorCuit(config.value.afip_cuit),
    afip_pto_vta: /^\d{1,5}$/.test(config.value.afip_pto_vta) ? '' : 'Poné el número del punto de venta, por ejemplo 1',
  }),
}

function errorCuit(valor) {
  const n = soloDigitos(valor).length
  return !String(valor ?? '').trim() || n === 11 ? '' : `Un CUIT tiene 11 dígitos y este tiene ${n}`
}

const errores = computed(() => VALIDAR[seccion.value]?.() || {})
const err = campo => (visitados.has(campo) && errores.value[campo]) || ''

function alSalirDeCampo(e) {
  const id = e.target?.id || ''
  if (id.startsWith('campo-')) visitados.add(id.slice(6))
}

async function guardarActual() {
  const malos = Object.keys(errores.value).filter(c => errores.value[c])
  if (malos.length) {
    malos.forEach(c => visitados.add(c))
    await nextTick()
    document.getElementById(`campo-${malos[0]}`)?.focus()
    return
  }
  // El CUIT se puede escribir con guiones; se guarda con los 11 dígitos.
  if (seccion.value === 'arca') config.value.afip_cuit = soloDigitos(config.value.afip_cuit)
  if (seccion.value === 'qr-interoperable') config.value.qr_interop_cuit = soloDigitos(config.value.qr_interop_cuit)
  const id = seccion.value
  if (await DATOS[id].guardar()) marcarGuardada(id)
}

function descartar() {
  DATOS[seccion.value].poner(copia(guardadas[seccion.value]))
  visitados.clear()
}

// Los interruptores de `config` se guardan como texto 'true' / 'false'.
const interruptor = clave => ({
  modelValue: config.value[clave] === 'true',
  'onUpdate:modelValue': v => { config.value[clave] = String(v) },
})

const telegramIncompleto = computed(() => !config.value.telegram_bot_token || !config.value.telegram_chat_id)

// --- Resumen de cada sección en el índice: siempre lo guardado, no lo que se está editando ---
const hayOtros = (lista, n = 2) => lista.length > n ? `${lista.slice(0, n).join(', ')} y ${lista.length - n} más` : lista.join(', ')
const RESUMEN = {
  venta: g => g.enabledPaymentMethods.length ? `${g.enabledPaymentMethods.length} medios de pago` : { falta: 'Sin medios de pago' },
  carritos: g => g.length ? hayOtros(g) : 'Ninguno',
  recargas: g => g.producto_id ? `${fc(g.monto_base)} más ${g.adicional_pct}%` : { falta: 'Falta elegir el producto' },
  'cierre-caja': g => g.caja_cierre_automatico ? `A las ${String(g.caja_cierre_automatico_hora).padStart(2, '0')}:00` : 'Apagado',
  efectivo: g => `${g.lista.filter(d => d.activo).length} en el contador`,
  mercadopago: g => {
    if (g.mercadopago_enabled !== 'true') return 'Apagado'
    if (!g.mercadopago_access_token) return { falta: 'Falta el Access Token' }
    return g.mercadopago_mode === 'prod' ? 'Activo' : { falta: 'En modo de pruebas' }
  },
  'qr-interoperable': g => {
    if (!g.qr_interop_cuenta && !g.qr_interop_cuit) return 'Sin configurar'
    if (!g.qr_interop_cuenta) return { falta: 'Falta la cuenta' }
    return g.qr_interop_cuit ? g.qr_interop_cuenta : { falta: 'Falta el CUIT' }
  },
  transferencias: g => [g.banco_alias, g.banco_nombre].filter(Boolean).join(', ') || 'Sin configurar',
  arca: g => {
    if (!g.afip_cuit) return 'Sin configurar'
    if (g.facturacion_provider === 'afip' && !certInfo.value) return { falta: 'Falta el certificado' }
    const servicio = g.facturacion_provider === 'afip' ? 'ARCA directo' : 'Sistemas360'
    return g.afip_mode === 'production' ? servicio : { falta: `${servicio}, en pruebas` }
  },
  negocio: g => g.empresa_nombre || 'Sin completar',
  'factura-automatica': g => {
    const activos = MEDIOS_FACTURA.filter(m => g[m.value]).map(m => m.label)
    return activos.length ? hayOtros(activos) : 'Siempre a mano'
  },
  avisos: g => g.avisos_lectura === 'global' ? 'Compartida entre todos' : 'Cada persona la suya',
  telegram: g => {
    if (!g.telegram_bot_token && !g.telegram_chat_id) return 'Sin configurar'
    if (!g.telegram_bot_token) return { falta: 'Falta el token' }
    if (!g.telegram_chat_id) return { falta: 'Falta el chat ID' }
    return g.stock_aviso_enabled === 'true' ? `Resumen a las ${g.stock_aviso_hora}` : 'Conectado'
  },
  ia: () => ESTADO_IA.value.texto,
  colores: () => `${categoriasColores.value.length} categorías`,
}
const resumenes = computed(() => Object.fromEntries(SECCIONES.map(({ id }) => {
  if (estadoCarga[id] === 'cargando') return [id, { cargando: true }]
  if (estadoCarga[id] === 'error') return [id, { texto: 'No se pudo cargar', falta: true }]
  const r = RESUMEN[id](guardadas[id])
  return [id, typeof r === 'string' ? { texto: r } : { texto: r.falta, falta: true }]
})))

// --- Salir con cambios sin guardar ---
const avisoSalida = ref(false)
let destino = null
let salidaConfirmada = false
const nombresSinGuardar = computed(() => sinGuardar.value.map(id => SECCIONES.find(s => s.id === id).titulo).join(', '))

onBeforeRouteLeave((to) => {
  // Con la sesión cerrada o vencida hay que dejar pasar al login.
  if (salidaConfirmada || !sinGuardar.value.length || !auth.authenticated) return true
  destino = to.fullPath
  avisoSalida.value = true
  return false
})

function salirSinGuardar() {
  salidaConfirmada = true
  avisoSalida.value = false
  router.push(destino)
}

function avisarAlCerrar(e) {
  if (sinGuardar.value.length) e.preventDefault()
}

onMounted(() => {
  window.addEventListener('beforeunload', avisarAlCerrar)
  Object.values(CARGAS).forEach(cargar)
  loadCertInfo()
})
onUnmounted(() => window.removeEventListener('beforeunload', avisarAlCerrar))
</script>

<template>
  <div class="lg:grid lg:grid-cols-[16rem_minmax(0,1fr)] xl:grid-cols-[18rem_minmax(0,1fr)] lg:gap-8 max-w-6xl">
    <AjustesIndice
      :class="seccionRuta ? 'hidden lg:block' : ''"
      :activa="seccion"
      :resumenes="resumenes"
      :sin-guardar="sinGuardar"
    />

    <section
      aria-labelledby="titulo-seccion"
      class="min-w-0"
      :class="seccionRuta ? '' : 'hidden lg:block'"
    >
      <router-link
        :to="{ name: 'ajustes' }"
        class="lg:hidden inline-flex items-center gap-2 min-h-[44px] mb-1 text-sm font-medium text-brand-700 dark:text-brand-300"
      >
        <i class="fa-solid fa-chevron-left text-xs" aria-hidden="true"></i>Todos los ajustes
      </router-link>

      <div class="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800">
        <header class="px-4 sm:px-6 pt-5 pb-5">
          <h2 id="titulo-seccion" ref="titulo" tabindex="-1" class="text-xl font-semibold font-display tracking-normal text-slate-900 dark:text-white outline-none">
            {{ actual.titulo }}
          </h2>
          <p class="mt-1 max-w-xl text-sm text-slate-600 dark:text-slate-400">{{ actual.descripcion }}</p>
        </header>

        <div v-if="estadoCarga[seccion] === 'cargando'" class="px-4 sm:px-6 pb-8 space-y-5 max-w-xl" role="status">
          <span class="sr-only">Cargando la configuración</span>
          <div v-for="n in 3" :key="n" class="space-y-2">
            <div class="skeleton h-3 w-28"></div>
            <div class="skeleton h-10 w-full"></div>
          </div>
        </div>

        <!-- Sin los datos reales no se muestra el formulario: guardar los valores por
             defecto pisaría la configuración que sí está en el servidor. -->
        <div v-else-if="estadoCarga[seccion] === 'error'" class="px-4 sm:px-6 pb-8" role="alert">
          <p class="text-sm text-slate-700 dark:text-slate-300">
            No se pudo cargar esta configuración. Revisá la conexión y probá de nuevo; lo guardado no cambió.
          </p>
          <BaseButton variant="secondary" class="mt-4" @click="cargar(fuenteDe(seccion))">Volver a cargar</BaseButton>
        </div>

        <template v-else>
          <div class="px-4 sm:px-6 pb-6" @focusout="alSalirDeCampo">
            <!-- Pantalla de venta -->
            <template v-if="seccion === 'venta'">
              <AjusteBloque titulo="Al abrir el POS" ayuda="Es el punto de partida: después cada uno puede cambiarlo en su equipo.">
                <BaseSelect
                  v-model="posConfig.productViewMode"
                  label="Cómo se ven los productos"
                  placeholder=""
                  :options="[
                    { value: 'grilla', label: 'Grilla (tarjetas)' },
                    { value: 'lista', label: 'Lista (compacta)' }
                  ]"
                />
                <BaseToggle
                  v-model="posConfig.showStatsPanel"
                  label="Mostrar el panel de estadísticas"
                  description="Aparece a la derecha del POS"
                />
              </AjusteBloque>
              <AjusteBloque titulo="Medios de pago habilitados" ayuda="Los que desmarques no aparecen al cobrar.">
                <fieldset class="grid sm:grid-cols-2 gap-x-6">
                  <legend class="sr-only">Medios de pago habilitados</legend>
                  <label
                    v-for="m in MEDIOS_PAGO_POS"
                    :key="m.value"
                    class="flex items-center gap-3 min-h-[44px] cursor-pointer text-sm text-slate-800 dark:text-slate-200"
                  >
                    <input
                      type="checkbox"
                      class="w-4 h-4 text-brand-600 border-slate-300 rounded"
                      :checked="posConfig.enabledPaymentMethods.includes(m.value)"
                      @change="togglePosPaymentMethod(m.value)"
                    />
                    {{ m.label }}
                  </label>
                </fieldset>
                <AjusteNota v-if="!posConfig.enabledPaymentMethods.length" tipo="aviso">
                  Sin ningún medio de pago no se va a poder cobrar en el POS.
                </AjusteNota>
              </AjusteBloque>
            </template>

            <!-- Carritos fijos -->
            <AjusteBloque v-else-if="seccion === 'carritos'">
              <ul v-if="carritosDefault.length" class="divide-y divide-slate-200 dark:divide-slate-800 border-y border-slate-200 dark:border-slate-800">
                <li v-for="nombre in carritosDefault" :key="nombre" class="flex items-center gap-3 min-h-[44px] text-sm text-slate-800 dark:text-slate-200">
                  <span class="flex-1 truncate">{{ nombre }}</span>
                  <BaseButton variant="ghost" size="sm" :aria-label="`Quitar ${nombre}`" @click="quitarCarritoDefault(nombre)">Quitar</BaseButton>
                </li>
              </ul>
              <p v-else class="text-sm text-slate-600 dark:text-slate-400">
                Todavía no hay carritos fijos. Agregá el primero, por ejemplo “Mostrador” o “Mesa 1”.
              </p>
              <div class="flex gap-2 items-end">
                <BaseInput :input-attrs="{ maxlength: '40' }" v-model="nombreCarritoDefault" label="Nombre del carrito" placeholder="Mesa 1" @enter="agregarCarritoDefault" />
                <BaseButton variant="secondary" class="shrink-0 md:h-[42px]" @click="agregarCarritoDefault">Agregar</BaseButton>
              </div>
            </AjusteBloque>

            <!-- Recargas -->
            <template v-else-if="seccion === 'recargas'">
              <AjusteBloque titulo="Precio">
                <div class="grid sm:grid-cols-2 gap-4">
                  <BaseInput :input-attrs="{ min: '1', step: '100', inputmode: 'numeric' }"
                    id="campo-monto_base"
                    v-model.number="recargas.monto_base"
                    type="number"                     label="Monto por unidad ($)"
                    hint="Solo se venden múltiplos de este monto"
                    :error="err('monto_base')"
                  />
                  <BaseInput :input-attrs="{ min: '0', max: '100', step: '1', inputmode: 'numeric' }"
                    id="campo-adicional_pct"
                    v-model.number="recargas.adicional_pct"
                    type="number"                     label="Adicional del negocio (%)"
                    :hint="`El cliente paga ${fc(recargaPrecioUnitario)} por unidad`"
                    :error="err('adicional_pct')"
                  />
                </div>
              </AjusteBloque>
              <AjusteBloque titulo="Caja" ayuda="Al vender una recarga, el monto cargado puede registrarse como egreso. El adicional queda como ganancia.">
                <BaseToggle
                  v-model="recargas.genera_egreso"
                  label="Registrar el egreso en la caja"
                  description="Apagalo si la recarga no tiene que afectar el cierre"
                />
                <BaseSelect
                  v-if="recargas.genera_egreso"
                  v-model="recargas.medio_pago_carga"
                  label="De qué cuenta sale el dinero"
                  placeholder=""
                  :options="MEDIOS_CARGA"
                />
              </AjusteBloque>
              <AjusteBloque titulo="Producto">
                <BaseSelect
                  v-model="recargas.producto_id"
                  label="Producto que representa la recarga"
                  placeholder=""
                  :options="[{ value: null, label: 'Sin elegir' }, ...productosRecarga.map(p => ({ value: p.id, label: `${p.nombre} (${fc(p.precio_venta)})` }))]"
                  hint="Se listan solo los productos sin control de stock"
                />
              </AjusteBloque>
            </template>

            <!-- Cierre automático -->
            <AjusteBloque v-else-if="seccion === 'cierre-caja'">
              <BaseToggle
                v-model="cajaConfig.caja_cierre_automatico"
                label="Cerrar la caja si quedó abierta del día anterior"
                description="Se cierra con el monto calculado y queda para conciliar en el Historial de caja"
              />
              <BaseSelect
                v-if="cajaConfig.caja_cierre_automatico"
                v-model="cajaConfig.caja_cierre_automatico_hora"
                label="Hora en que empieza un día nuevo"
                placeholder=""
                :options="HORAS"
                hint="Hora argentina. Si cerrás de madrugada, elegí una hora posterior al cierre"
              />
              <AjusteNota v-else tipo="aviso">
                La caja va a quedar abierta hasta que alguien la cierre, y mientras tanto no se puede abrir la del día siguiente.
              </AjusteNota>
            </AjusteBloque>

            <!-- Billetes y monedas -->
            <AjusteBloque v-else-if="seccion === 'efectivo'">
              <p v-if="!denominaciones.length" class="text-sm text-slate-600 dark:text-slate-400">
                No hay ningún valor cargado. Agregá al menos uno o restaurá la lista original.
              </p>
              <ul v-else class="divide-y divide-slate-200 dark:divide-slate-800 border-y border-slate-200 dark:border-slate-800">
                <li v-for="(d, i) in denominaciones" :key="d.id ?? 'nuevo' + i" class="py-3">
                  <div class="grid grid-cols-2 sm:grid-cols-[1fr_8rem_6rem_auto] gap-x-3 gap-y-2 items-center">
                    <BaseInput :input-attrs="{ min: '0', step: '1', inputmode: 'numeric' }"
                      :id="`campo-denom-${i}`"
                      v-model.number="d.valor"
                      type="number" size="sm"
                      :aria-label="`Valor ${i + 1}`"
                      input-class="text-right tabular-nums"
                    >
                      <template #prefix>$</template>
                    </BaseInput>
                    <BaseSelect :model-value="d.tipo" :options="TIPOS_DENOM" placeholder="" size="sm" :aria-label="`Tipo del valor ${i + 1}`" @update:model-value="cambiarTipoDenominacion(d, $event)" />
                    <BaseToggle v-model="d.activo" size="sm" label="Usar" />
                    <BaseButton variant="ghost" size="sm" class="justify-self-end" :aria-label="`Quitar ${formatearDenominacion(d.valor)}`" @click="quitarDenominacion(d)">Quitar</BaseButton>
                  </div>
                  <p v-if="err(`denom-${i}`)" class="mt-1.5 text-xs font-medium text-red-600 dark:text-red-400">{{ err(`denom-${i}`) }}</p>
                </li>
              </ul>
              <div class="flex flex-wrap gap-2">
                <BaseButton variant="secondary" @click="agregarDenominacion">Agregar valor</BaseButton>
                <BaseButton variant="ghost" :loading="guardandoDenoms" @click="restaurarDefaultsDenominaciones">Restaurar la lista original</BaseButton>
              </div>
            </AjusteBloque>

            <!-- MercadoPago -->
            <template v-else-if="seccion === 'mercadopago'">
              <AyudaMercadoPago v-model="mpAyuda" v-model:vista="mpAyudaVista" />
              <AjusteBloque titulo="Tu cuenta">
                <BaseToggle v-bind="interruptor('mercadopago_enabled')" label="Cobrar con MercadoPago" />
                <BaseSelect
                  v-model="config.mercadopago_mode"
                  label="Entorno"
                  placeholder=""
                  :options="[
                    { value: 'sandbox', label: 'Pruebas (no cobra de verdad)' },
                    { value: 'prod', label: 'Producción' }
                  ]"
                />
                <BaseInput :input-attrs="{ autocomplete: 'off' }"
                  v-model="config.mercadopago_access_token"
                  label="Access Token"
                  type="password"
                                    placeholder="APP_USR-..."
                  :hint="mpCuentaToken ? `Es de la cuenta ${mpCuentaToken}` : 'Está en MercadoPago Developers, Tus integraciones, Credenciales de producción'"
                />
                <AjusteNota v-if="config.mercadopago_enabled === 'true' && !config.mercadopago_access_token" tipo="aviso">
                  Falta el Access Token: sin él no se puede cobrar con MercadoPago.
                </AjusteNota>
                <BaseButton variant="secondary" @click="abrirAyudaMp('alta')">Ver el alta paso a paso</BaseButton>
              </AjusteBloque>

              <AjusteBloque titulo="Sucursal y caja" ayuda="MercadoPago las pide para saber a dónde mandar cada cobro.">
                <div v-if="config.mercadopago_store_id || config.mercadopago_external_pos_id" class="flex flex-wrap gap-4 text-sm text-slate-700 dark:text-slate-300">
                  <dl class="flex-1 min-w-[12rem] space-y-2">
                    <div>
                      <dt class="text-xs text-slate-500 dark:text-slate-400">Sucursal en uso</dt>
                      <dd class="font-medium text-slate-900 dark:text-white">{{ config.mercadopago_external_store_id || 'Sin crear' }}<span v-if="config.mercadopago_store_id" class="font-normal text-slate-500 dark:text-slate-400"> (ID {{ config.mercadopago_store_id }})</span></dd>
                    </div>
                    <div>
                      <dt class="text-xs text-slate-500 dark:text-slate-400">Caja en uso</dt>
                      <dd class="font-medium text-slate-900 dark:text-white">{{ config.mercadopago_external_pos_id || 'Sin crear' }}<span v-if="config.mercadopago_pos_id_qr" class="font-normal text-slate-500 dark:text-slate-400"> (ID {{ config.mercadopago_pos_id_qr }})</span></dd>
                    </div>
                    <p class="text-xs text-slate-500 dark:text-slate-400">Si cambiaste de cuenta, creá de nuevo las dos.</p>
                  </dl>
                  <div v-if="config.mercadopago_qr_fijo_url">
                    <img :src="config.mercadopago_qr_fijo_url" alt="QR fijo de la caja" class="w-28 h-28 bg-white rounded-lg p-1" />
                    <a :href="config.mercadopago_qr_fijo_url" target="_blank" rel="noopener noreferrer" class="inline-block py-1 text-sm font-medium text-brand-700 dark:text-brand-300 underline">Abrir para imprimir</a>
                  </div>
                </div>

                <details class="ajuste-detalle">
                  <summary>Crear la sucursal</summary>
                  <div class="space-y-4 pb-4">
                    <BaseInput v-model="storeForm.nombre" label="Nombre de la sucursal" placeholder="Mi tienda central" />
                    <BaseInput v-model="storeForm.external_id" label="Código propio" placeholder="SUC001" hint="Un identificador que elegís vos" />
                    <div class="grid grid-cols-[1fr_6rem] gap-3">
                      <BaseInput v-model="storeForm.street_name" label="Calle" />
                      <BaseInput v-model="storeForm.street_number" label="Número" />
                    </div>
                    <div class="grid sm:grid-cols-2 gap-4">
                      <BaseInput v-model="storeForm.city_name" label="Ciudad" />
                      <BaseSelect v-model="storeForm.state_name" label="Provincia" :options="PROVINCIAS" />
                    </div>
                    <BaseInput v-model="storeForm.reference" label="Referencia (opcional)" placeholder="Cerca de la plaza" />
                    <BaseButton variant="secondary" :loading="creandoStore" @click="crearSucursalMp">Crear sucursal</BaseButton>
                  </div>
                </details>
                <details class="ajuste-detalle !mt-0">
                  <summary>Crear la caja</summary>
                  <p v-if="!config.mercadopago_store_id" class="pb-4 text-sm text-slate-600 dark:text-slate-400">
                    Primero creá la sucursal: la caja se registra dentro de ella.
                  </p>
                  <div v-else class="space-y-4 pb-4">
                    <BaseInput v-model="cajaForm.nombre" label="Nombre de la caja" placeholder="Caja principal" />
                    <BaseInput v-model="cajaForm.external_id" label="Código propio" placeholder="CAJA001" :hint="`Se crea en la sucursal ${config.mercadopago_external_store_id}`" />
                    <BaseButton variant="secondary" :loading="creandoCaja" @click="crearCajaMp">Crear caja</BaseButton>
                  </div>
                </details>
                <details class="ajuste-detalle !mt-0">
                  <summary>Ya tengo la caja creada en MercadoPago</summary>
                  <div class="space-y-4 pb-4">
                    <BaseInput v-model="config.mercadopago_external_pos_id" label="Código de la caja (external_id)" placeholder="CAJA001" />
                    <BaseInput :input-attrs="{ inputmode: 'numeric' }" v-model="config.mercadopago_pos_id_qr" label="ID numérico de la caja (POS ID)" />
                  </div>
                </details>
              </AjusteBloque>

              <AjusteBloque titulo="QR">
                <BaseSelect
                  v-model="config.mercadopago_qr_fijo_modo"
                  label="Dónde paga el cliente"
                  placeholder=""
                  :options="[
                    { value: 'dinamico', label: 'Con el QR de la pantalla' },
                    { value: 'hibrido', label: 'Con el de la pantalla o el impreso' }
                  ]"
                  :hint="config.mercadopago_qr_fijo_modo === 'hibrido' ? 'El importe llega a los dos. Cada caja cobra una venta por vez' : ''"
                />
                <BaseInput
                  v-if="config.mercadopago_qr_fijo_modo === 'hibrido'"
                  v-model="config.mercadopago_qr_fijo_url"
                  label="Imagen del QR impreso (URL)"
                  hint="Se completa sola al crear la caja"
                />
              </AjusteBloque>

              <AjusteBloque titulo="Terminal Point">
                <BaseInput
                  v-model="config.mercadopago_pos_id_smart"
                  label="ID de la terminal"
                  placeholder="NEWLAND_N950__N950NCB801293324"
                  hint="Modelo, dos guiones bajos y número de serie. La terminal tiene que estar en modo PDV (integrado)"
                />
              </AjusteBloque>

              <AjusteBloque titulo="Confirmación de los pagos">
                <BaseInput :input-attrs="{ autocomplete: 'off' }"
                  v-model="config.mercadopago_webhook_secret"
                  label="Clave secreta del webhook"
                  type="password"
                                    hint="Recomendada. Está en MercadoPago Developers, Webhooks. Si no coincide, los avisos de pago se rechazan"
                />
                <BaseButton v-if="config.mercadopago_webhook_secret" variant="ghost" size="sm" @click="config.mercadopago_webhook_secret = ''">Borrar la clave</BaseButton>
              </AjusteBloque>

              <AjusteBloque titulo="Revisar la conexión" ayuda="Guarda los cambios y consulta a MercadoPago si la cuenta, la caja y la terminal responden.">
                <BaseButton variant="secondary" :loading="mpDiagnosticando || saving" @click="diagnosticarMp">Guardar y revisar</BaseButton>
                <div v-if="mpDiagnostico" class="space-y-3 text-sm text-slate-700 dark:text-slate-300" role="status">
                  <div v-for="p in mpDiagnostico.puntos" :key="p.titulo" class="flex gap-2.5">
                    <i :class="['fa-solid mt-1', { ok: 'fa-circle-check text-emerald-600', aviso: 'fa-triangle-exclamation text-amber-500', error: 'fa-circle-xmark text-red-600' }[p.estado]]" aria-hidden="true"></i>
                    <p><strong>{{ p.titulo }}:</strong> {{ p.detalle }}</p>
                  </div>
                  <BaseButton v-if="mpDiagnostico.puntos.some(p => p.estado === 'error')" variant="secondary" @click="abrirAyudaMp('errores')">Ver cómo resolverlo</BaseButton>
                  <div v-if="mpDiagnostico.ordenes.length" class="pt-3 border-t border-slate-200 dark:border-slate-800">
                    <p class="font-semibold mb-1">Últimos cobros según MercadoPago</p>
                    <p v-for="o in mpDiagnostico.ordenes" :key="o.order_id">
                      {{ o.venta_numero }}, ${{ o.monto }}, {{ o.estado }}{{ o.detalle ? ` (${o.detalle})` : '' }} {{ o.mensaje }}
                    </p>
                  </div>
                </div>
              </AjusteBloque>
            </template>

            <!-- QR interoperable -->
            <template v-else-if="seccion === 'qr-interoperable'">
              <AjusteBloque>
                <AjusteNota tipo="aviso">
                  El sistema no se entera solo de que pagaron: la venta se cierra cuando confirmás a mano que entró el dinero. Probá el primer cobro con un monto bajo.
                </AjusteNota>
                <BaseInput id="campo-qr_interop_cuenta" v-model="config.qr_interop_cuenta" label="CBU, CVU o alias" placeholder="mi.negocio.alias" hint="La cuenta donde llega el pago" />
                <BaseInput :input-attrs="{ inputmode: 'numeric' }" id="campo-qr_interop_cuit" v-model="config.qr_interop_cuit" label="CUIT o CUIL" placeholder="20111222333" :error="err('qr_interop_cuit')" />
                <BaseInput id="campo-qr_interop_nombre" v-model="config.qr_interop_nombre" label="Nombre del comercio" placeholder="MI NEGOCIO" hint="Es lo que ve el cliente al pagar. Sin acentos, hasta 25 letras" :error="err('qr_interop_nombre')" />
                <BaseInput id="campo-qr_interop_ciudad" v-model="config.qr_interop_ciudad" label="Ciudad (opcional)" placeholder="MAR DEL PLATA" hint="Hasta 15 letras" :error="err('qr_interop_ciudad')" />
                <BaseInput :input-attrs="{ inputmode: 'numeric' }" id="campo-qr_interop_mcc" v-model="config.qr_interop_mcc" label="Código de rubro, MCC (opcional)" placeholder="9700" hint="4 dígitos. 9700 es un comercio sin rubro específico" :error="err('qr_interop_mcc')" />
              </AjusteBloque>
              <AjusteBloque v-if="MOSTRAR_LABORATORIO_QR" titulo="Laboratorio de QR">
                <LaboratorioQr
                  :cuit="config.qr_interop_cuit"
                  :cuenta="config.qr_interop_cuenta"
                  :nombre="config.qr_interop_nombre"
                  :ciudad="config.qr_interop_ciudad"
                  :mcc="config.qr_interop_mcc"
                />
              </AjusteBloque>
            </template>

            <!-- Transferencias -->
            <AjusteBloque v-else-if="seccion === 'transferencias'">
              <BaseInput v-model="config.banco_alias" label="Alias" placeholder="mi.negocio.alias" />
              <BaseInput v-model="config.banco_titular" label="Titular" placeholder="Nombre completo" />
              <BaseInput v-model="config.banco_nombre" label="Banco" placeholder="Banco Galicia" />
            </AjusteBloque>

            <!-- ARCA -->
            <template v-else-if="seccion === 'arca'">
              <AjusteBloque>
                <BaseSelect
                  v-model="config.facturacion_provider"
                  label="Servicio de facturación"
                  placeholder=""
                  :options="[
                    { value: 's360', label: 'Sistemas360 (recomendado, sin certificados)' },
                    { value: 'afip', label: 'ARCA directo (necesita certificado)' }
                  ]"
                />
                <BaseSelect
                  v-model="config.afip_mode"
                  label="Entorno"
                  placeholder=""
                  :options="[
                    { value: 'testing', label: 'Pruebas (las facturas no son válidas)' },
                    { value: 'production', label: 'Producción' }
                  ]"
                />
                <BaseInput :input-attrs="{ inputmode: 'numeric' }" id="campo-afip_cuit" v-model="config.afip_cuit" label="CUIT del negocio" placeholder="20123456789" :error="err('afip_cuit')" />
                <BaseInput :input-attrs="{ inputmode: 'numeric' }" id="campo-afip_pto_vta" v-model="config.afip_pto_vta" label="Punto de venta" placeholder="1" hint="El número habilitado en ARCA" :error="err('afip_pto_vta')" />
                <details class="ajuste-detalle !mt-8" :open="config.facturacion_provider === 'afip'">
                  <summary>Certificado para ARCA directo</summary>
                  <p class="text-sm text-slate-600 dark:text-slate-400">
                    <template v-if="certInfo">
                      <i class="fa-solid fa-circle-check text-emerald-600 mr-1" aria-hidden="true"></i>Cargado: {{ certInfo.subject }}, válido hasta {{ certInfo.valido_hasta }}.
                    </template>
                    <template v-else>Todavía no hay certificado. Se consigue en tres pasos.</template>
                  </p>

                  <ol class="mt-5 pb-4 space-y-6">
                    <li>
                      <h4 class="text-sm font-semibold font-sans tracking-normal text-slate-900 dark:text-white">1. Generá el pedido (CSR)</h4>
                      <p class="mt-1 text-sm text-slate-600 dark:text-slate-400">Necesita el CUIT y el punto de venta de arriba, ya guardados.</p>
                      <div v-if="!csrGenerado" class="mt-3 flex flex-wrap gap-2">
                        <BaseButton variant="secondary" :loading="generando" @click="generarCsr">Generar pedido</BaseButton>
                        <label class="btn-secondary btn-archivo">
                          Cargar uno que ya tengo
                          <input type="file" accept=".csr,.pem,.txt" class="sr-only" @change="cargarCsrDesdeArchivo" />
                        </label>
                      </div>
                      <div v-else class="mt-3 space-y-3">
                        <AjusteNota tipo="aviso">
                          Descargá la clave privada y guardala en un lugar seguro. Sin ella el certificado no sirve y hay que empezar de nuevo.
                        </AjusteNota>
                        <pre class="max-h-32 overflow-auto rounded-lg bg-slate-100 dark:bg-slate-800 p-3 text-xs text-slate-700 dark:text-slate-300 whitespace-pre-wrap break-all font-mono">{{ displayCsr() }}</pre>
                        <div class="flex flex-wrap gap-2">
                          <BaseButton variant="secondary" @click="descargarKey">Descargar clave privada</BaseButton>
                          <BaseButton variant="secondary" @click="copiarCsr">Copiar pedido</BaseButton>
                          <BaseButton variant="secondary" @click="descargarCsr">Descargar pedido</BaseButton>
                          <BaseButton variant="ghost" @click="csrGenerado = false">Generar otro</BaseButton>
                        </div>
                      </div>
                    </li>
                    <li>
                      <h4 class="text-sm font-semibold font-sans tracking-normal text-slate-900 dark:text-white">2. Subilo a ARCA</h4>
                      <p class="mt-1 text-sm text-slate-600 dark:text-slate-400">
                        Entrá a <a href="https://auth.afip.gob.ar/contribuyente_/login.xhtml" target="_blank" rel="noopener noreferrer" class="font-medium text-brand-700 dark:text-brand-300 underline">auth.afip.gob.ar</a>,
                        abrí Administración de Certificados (WSASS), creá un certificado nuevo y pegá el pedido.
                        Elegí el servicio WSFEV1, confirmá y descargá el archivo .crt.
                      </p>
                    </li>
                    <li>
                      <h4 class="text-sm font-semibold font-sans tracking-normal text-slate-900 dark:text-white">3. Cargá el certificado</h4>
                      <div class="mt-3 space-y-3">
                        <label for="campo-certificado" class="sr-only">Contenido del certificado</label>
                        <textarea
                          id="campo-certificado"
                          v-model="certUpload"
                          rows="4"
                          class="w-full rounded-lg border border-slate-200 dark:border-slate-700 px-3 py-2 text-xs font-mono bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20"
                          placeholder="-----BEGIN CERTIFICATE-----"
                        ></textarea>
                        <div class="flex flex-wrap gap-2">
                          <label class="btn-secondary btn-archivo">
                            Elegir archivo .crt
                            <input type="file" accept=".crt,.pem,.txt" class="sr-only" @change="cargarCertDesdeArchivo" />
                          </label>
                          <BaseButton variant="secondary" :loading="subiendo" @click="subirCertificado">Guardar certificado</BaseButton>
                        </div>
                        <p class="pt-2 text-sm text-slate-600 dark:text-slate-400">¿Ya tenías los archivos de antes? Se guardan apenas los elegís.</p>
                        <div class="flex flex-wrap gap-2">
                          <label class="btn-secondary btn-archivo">
                            Cargar clave .key
                            <input type="file" accept=".key,.pem,.txt" class="sr-only" @change="cargarKeyDesdeArchivo" />
                          </label>
                          <label class="btn-secondary btn-archivo">
                            Cargar .pem completo
                            <input type="file" accept=".pem,.txt" class="sr-only" @change="cargarPemDesdeArchivo" />
                          </label>
                          <label v-if="csrGenerado" class="btn-secondary btn-archivo">
                            Cargar pedido .csr
                            <input type="file" accept=".csr,.pem,.txt" class="sr-only" @change="cargarCsrDesdeArchivo" />
                          </label>
                        </div>
                      </div>
                    </li>
                  </ol>
                </details>
              </AjusteBloque>
            </template>

            <!-- Datos del negocio -->
            <AjusteBloque v-else-if="seccion === 'negocio'">
              <BaseInput :input-attrs="{ autocomplete: 'organization' }" v-model="config.empresa_nombre" label="Razón social" />
              <BaseInput :input-attrs="{ autocomplete: 'street-address' }" v-model="config.empresa_domicilio" label="Domicilio comercial" placeholder="Calle, número, localidad y provincia" />
              <BaseSelect
                v-model="config.empresa_condicion_iva"
                label="Condición frente al IVA"
                placeholder=""
                :options="[
                  { value: 'responsable_inscripto', label: 'Responsable inscripto' },
                  { value: 'monotributista', label: 'Monotributista' },
                  { value: 'exento', label: 'Exento' }
                ]"
              />
              <BaseInput v-model="config.empresa_ingresos_brutos" label="Ingresos Brutos" hint="El número, o “Exento”" />
              <BaseInput v-model="config.empresa_fecha_inicio" label="Inicio de actividades" type="date" />
            </AjusteBloque>

            <!-- Factura automática -->
            <AjusteBloque v-else-if="seccion === 'factura-automatica'">
              <BaseToggle v-for="m in MEDIOS_FACTURA" :key="m.value" v-model="facturaAuto[m.value]" :label="m.label" />
            </AjusteBloque>

            <!-- Campana -->
            <AjusteBloque v-else-if="seccion === 'avisos'">
              <BaseSelect
                v-model="config.avisos_lectura"
                label="Cuando alguien lee un aviso"
                placeholder=""
                :options="[
                  { value: 'usuario', label: 'Se marca leído solo para esa persona' },
                  { value: 'global', label: 'Se marca leído para todos' }
                ]"
              />
              <BaseSelect
                v-model="config.avisos_granularidad"
                label="Avisos de stock bajo"
                placeholder=""
                :options="[
                  { value: 'tipo', label: 'Uno por día, con el listado adentro' },
                  { value: 'producto', label: 'Uno por producto, para ir tildando' }
                ]"
              />
            </AjusteBloque>

            <!-- Telegram -->
            <template v-else-if="seccion === 'telegram'">
              <AjusteBloque titulo="Tu bot" ayuda="Creá un bot con @BotFather, que te da el token, y agregalo a tu canal. El chat ID lo da @userinfobot.">
                <BaseInput :input-attrs="{ autocomplete: 'off' }" v-model="config.telegram_bot_token" label="Token del bot" type="password" placeholder="123456789:ABCdefGHI..." />
                <BaseInput v-model="config.telegram_chat_id" label="Chat ID o canal" placeholder="-1001234567890" hint="Los canales empiezan con -100" />
                <BaseButton variant="secondary" :loading="probando || saving" @click="probarEnvio">Guardar y enviar una prueba</BaseButton>
              </AjusteBloque>
              <AjusteBloque titulo="Qué manda">
                <BaseToggle v-bind="interruptor('stock_aviso_enabled')" label="Resumen del día" description="El cierre de caja y los productos que quedaron con stock bajo. Sale cuando la caja ya está cerrada" />
                <BaseInput v-if="config.stock_aviso_enabled === 'true'" v-model="config.stock_aviso_hora" label="No antes de las (hora argentina)" type="time" class="max-w-[12rem]" />
                <BaseToggle v-bind="interruptor('alerta_resumen_diario')" label="Resumen diario de respaldos" description="Si un respaldo falla o deja de hacerse, avisa aunque esto esté apagado" />
                <BaseToggle v-bind="interruptor('telegram_alertas_proactivas')" label="Alertas durante el día" description="Si la caja sigue abierta después de las 21:00 o hay lotes vencidos" :disabled="config.telegram_bot_interactivo !== 'true'" />
                <p v-if="config.telegram_bot_interactivo !== 'true'" class="text-xs text-slate-500 dark:text-slate-400">Para usar las alertas, encendé “Responder consultas en el chat”.</p>
                <BaseToggle v-bind="interruptor('telegram_bot_interactivo')" label="Responder consultas en el chat" description="El bot contesta lo que le escriban desde Telegram" />
                <AjusteNota v-if="telegramIncompleto" tipo="aviso">
                  Falta el token o el chat ID: mientras tanto no sale ningún aviso.
                </AjusteNota>
              </AjusteBloque>
            </template>

            <!-- IA -->
            <template v-else-if="seccion === 'ia' && iaConfig">
              <AjusteBloque>
                <AjusteNota v-if="!iaConfig.plan_incluye_ia" tipo="aviso">
                  Tu plan {{ iaConfig.plan }} no incluye IA. Podés dejar todo configurado, pero se empieza a usar con una licencia Pro o Enterprise.
                </AjusteNota>
                <BaseToggle
                  v-model="iaConfig.habilitada"
                  label="Usar IA"
                  :description="iaConfig.configure_key ? 'Primero cargá y guardá la API key' : 'En las funciones que la aprovechan, como sugerir la categoría de un producto'"
                  :disabled="iaConfig.configure_key"
                />
                <div class="text-sm">
                  <div class="flex justify-between text-slate-700 dark:text-slate-300">
                    <span>Uso del mes</span>
                    <span class="tabular-nums">{{ USO_IA.texto }}</span>
                  </div>
                  <div v-if="!USO_IA.sinLimite" class="mt-2 h-1.5 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
                    <div class="h-full rounded-full" :class="USO_IA.pct > 80 ? 'bg-amber-500' : 'bg-brand-500'" :style="{ width: USO_IA.pct + '%' }"></div>
                  </div>
                  <p v-if="!USO_IA.sinLimite && USO_IA.pct >= 80" class="mt-1.5 text-xs text-amber-700 dark:text-amber-400">Cerca del límite mensual.</p>
                </div>
              </AjusteBloque>
              <AjusteBloque titulo="Proveedor">
                <BaseSelect
                  :model-value="iaConfig.provider"
                  label="Servicio"
                  placeholder=""
                  :options="iaConfig.proveedores.map(p => ({ value: p.id, label: p.nombre }))"
                  @update:model-value="onIaProviderChange"
                />
                <BaseInput :input-attrs="{ autocomplete: 'off' }"
                  v-model="iaKeyNueva"
                  label="API key"
                  type="password"
                                    :placeholder="iaConfig.api_key_enmascarada ? 'Dejar vacío para mantener la actual' : 'Pegá tu API key'"
                  :hint="iaConfig.api_key_enmascarada
                    ? `Guardada: ${iaConfig.api_key_enmascarada} (origen: ${iaConfig.api_key_origen})`
                    : 'Una vez guardada no se vuelve a mostrar completa'"
                />
                <BaseButton v-if="iaConfig.api_key_origen === 'cliente'" variant="ghost" size="sm" :loading="saving" @click="borrarIaKey">Borrar la API key guardada</BaseButton>
                <details class="ajuste-detalle">
                  <summary>Opciones avanzadas</summary>
                  <div class="space-y-4 pb-4">
                    <BaseInput v-model="iaConfig.base_url" label="URL base" placeholder="https://api.groq.com/openai/v1" hint="Vacío usa la del servicio elegido" />
                    <BaseInput v-model="iaConfig.modelo" label="Modelo" placeholder="openai/gpt-oss-120b" hint="Vacío usa el recomendado del servicio" />
                    <BaseInput :input-attrs="{ min: '0' }" id="campo-limite" v-model="iaLimiteTexto" label="Límite mensual de llamadas" type="number" placeholder="1000" hint="Vacío son 1000 y 0 es sin límite. La licencia puede fijar uno menor" />
                  </div>
                </details>
                <BaseButton variant="secondary" :loading="iaProbando || saving" @click="probarIa">Guardar y probar la conexión</BaseButton>
              </AjusteBloque>
            </template>

            <!-- Colores -->
            <div v-else-if="seccion === 'colores'">
              <p v-if="!categoriasColores.length" class="text-sm text-slate-600 dark:text-slate-400">
                Todavía no hay categorías. Se crean desde Productos.
              </p>
              <ul v-else class="grid sm:grid-cols-2 xl:grid-cols-3 gap-x-6">
                <li v-for="cat in categoriasColores" :key="cat.id">
                  <label class="flex items-center gap-3 min-h-[48px] cursor-pointer">
                    <input
                      type="color"
                      class="w-9 h-9 shrink-0 rounded-lg cursor-pointer border-0 bg-transparent p-0"
                      :value="coloresNuevos[cat.id] || colorDeCategoria(cat)"
                      @input="elegirColor(cat, $event.target.value)"
                    />
                    <span class="min-w-0">
                      <span class="block text-sm text-slate-800 dark:text-slate-200 truncate">{{ cat.nombre }}</span>
                      <span class="block text-xs" :class="coloresNuevos[cat.id] ? 'text-brand-700 dark:text-brand-300' : 'text-slate-500 dark:text-slate-400'">
                        {{ coloresNuevos[cat.id] ? 'Cambiado' : cat.color ? 'Elegido' : 'Por defecto' }}
                      </span>
                    </span>
                  </label>
                </li>
              </ul>
            </div>
          </div>

          <footer
            class="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] md:bottom-0 z-10 flex flex-wrap items-center gap-x-3 gap-y-2 px-4 sm:px-6 py-3 border-t border-slate-200 dark:border-slate-800 rounded-b-xl bg-white dark:bg-slate-900"
          >
            <p class="w-full sm:w-auto sm:flex-1 text-sm" role="status" :class="cambiada ? 'font-medium text-slate-900 dark:text-white' : 'text-slate-500 dark:text-slate-400'">
              {{ cambiada ? 'Cambios sin guardar' : cuandoAplica }}
            </p>
            <BaseButton v-if="cambiada" variant="ghost" :disabled="ocupada" @click="descartar">Descartar</BaseButton>
            <BaseButton variant="primary" class="flex-1 sm:flex-none" :loading="ocupada" @click="guardarActual">Guardar cambios</BaseButton>
          </footer>
        </template>
      </div>
    </section>

    <BaseModal v-model="avisoSalida" title="Hay cambios sin guardar" size="sm">
      <p class="text-sm text-slate-700 dark:text-slate-300">
        Si salís de Ajustes se pierden los cambios en {{ nombresSinGuardar }}.
      </p>
      <template #footer>
        <div class="flex flex-wrap justify-end gap-2">
          <BaseButton variant="danger" @click="salirSinGuardar">Salir sin guardar</BaseButton>
          <BaseButton variant="primary" @click="avisoSalida = false">Seguir editando</BaseButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.ajuste-detalle {
  @apply border-y border-slate-200 dark:border-slate-800;
}
.ajuste-detalle + .ajuste-detalle {
  @apply border-t-0;
}
.ajuste-detalle > summary {
  @apply flex items-center min-h-[44px] cursor-pointer text-sm font-medium text-slate-900 dark:text-white list-none;
}
.ajuste-detalle > summary::-webkit-details-marker {
  display: none;
}
.ajuste-detalle > summary::after {
  content: '';
  @apply ml-auto mr-1 w-2 h-2 border-r-2 border-b-2 border-slate-400 rotate-45 transition-transform duration-200;
}
.ajuste-detalle[open] > summary::after {
  @apply rotate-[225deg];
}
.btn-archivo {
  @apply cursor-pointer min-h-[44px] md:min-h-0;
}
.btn-archivo:focus-within {
  @apply ring-2 ring-brand-500/40;
}
</style>
