import { ref, watch } from 'vue'
import api from '@/services/api'
import { MEDIOS_CUENTA } from '@/composables/cajaCuentas'
import { useCajaStore } from '@/stores/caja'
import { useToastStore } from '@/stores/toasts'
import { useOfflineCaja } from '@/composables/useOfflineCaja'

export function useAperturaCaja() {
  const caja = useCajaStore()
  const toast = useToastStore()
  const { postear } = useOfflineCaja()

  const visible = ref(false)
  const cargando = ref(false)
  const saldosUltimos = ref({})
  let resolver = null

  function terminar(abierta) {
    resolver?.(abierta)
    resolver = null
  }

  async function asegurarAbierta() {
    if (caja.abierta) return true
    const [, datos] = await Promise.all([
      caja.fetchUltimoCierre(),
      api.get('/api/caja/saldos-cuentas').catch(() => null),
    ])
    const saldos = datos?.saldos || {}
    saldosUltimos.value = Object.fromEntries(
      MEDIOS_CUENTA.filter(m => saldos[m] != null).map(m => [m, Number(saldos[m]) || 0])
    )
    terminar(false)
    visible.value = true
    return new Promise(resolve => { resolver = resolve })
  }

  watch(visible, abierto => { if (!abierto) terminar(false) })

  async function confirmar(payload) {
    cargando.value = true
    try {
      const { encolada } = await postear('/api/caja/apertura', {
        monto_inicial: payload.monto_inicial,
        monto_retiro: payload.monto_retiro,
        motivo_retiro: payload.motivo_retiro,
        saldos_cuentas: payload.saldos_cuentas,
      }, 'Apertura de caja')
      await caja.fetchEstado()
      terminar(true)
      visible.value = false
      toast.success(encolada ? 'Caja abierta sin conexión: se registra sola al volver' : 'Caja abierta')
    } catch (e) {
      toast.error(`No se pudo abrir la caja: ${e.message || 'error desconocido'}`)
    } finally {
      cargando.value = false
    }
  }

  return { caja, visible, cargando, saldosUltimos, asegurarAbierta, confirmar }
}
