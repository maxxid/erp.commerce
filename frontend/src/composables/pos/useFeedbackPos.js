import { ref } from 'vue'

const CLAVE = 'apex-pos2-sonido'
const sonidoActivo = ref(localStorage.getItem(CLAVE) !== 'false')
let ctx = null

function contexto() {
  const Audio = window.AudioContext || window.webkitAudioContext
  if (!Audio) return null
  if (!ctx) ctx = new Audio()
  if (ctx.state === 'suspended') ctx.resume().catch(() => {})
  return ctx
}

function tocar(notas, tipo = 'sine') {
  if (!sonidoActivo.value) return
  const c = contexto()
  if (!c) return
  let t = c.currentTime + 0.01
  for (const [frecuencia, duracion] of notas) {
    const osc = c.createOscillator()
    const vol = c.createGain()
    osc.type = tipo
    osc.frequency.value = frecuencia
    vol.gain.setValueAtTime(0.22, t)
    vol.gain.exponentialRampToValueAtTime(0.001, t + duracion)
    osc.connect(vol).connect(c.destination)
    osc.start(t)
    osc.stop(t + duracion)
    t += duracion
  }
}

// iPhone no tiene esta función en ningún navegador, y Firefox en Android la
// acepta pero no vibra.
const puedeVibrar = typeof navigator.vibrate === 'function' && !/firefox/i.test(navigator.userAgent)

// Por debajo de ~150 ms muchos teléfonos no llegan a hacerse notar.
function vibrar(patron) {
  if (puedeVibrar) navigator.vibrate(patron)
}

export function useFeedbackPos() {
  function alternarSonido() {
    sonidoActivo.value = !sonidoActivo.value
    localStorage.setItem(CLAVE, String(sonidoActivo.value))
    if (sonidoActivo.value) tocar([[1180, 0.09]])
  }

  return {
    sonidoActivo,
    alternarSonido,
    puedeVibrar,
    probarVibracion: () => vibrar(400),
    prepararSonido: () => { if (sonidoActivo.value) contexto() },
    avisarAgregado: () => { tocar([[1180, 0.09]]); vibrar(200) },
    avisarFalta: () => { tocar([[330, 0.12], [250, 0.18]], 'square'); vibrar([200, 100, 200]) },
    avisarCobrado: () => { tocar([[660, 0.09], [880, 0.09], [1320, 0.2]]); vibrar([100, 60, 300]) },
  }
}
