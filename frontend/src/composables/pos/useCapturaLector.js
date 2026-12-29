import { onMounted, onUnmounted } from 'vue'

const MIN_LARGO_ENTER = 4
const MIN_LARGO_SIN_ENTER = 6
const MAX_MS_TOTAL = 800
const MAX_MS_POR_TECLA = 65
const MS_ESPERA_FIN = 140

function esCampoEditable(el) {
  if (!el) return false
  const tag = el.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable === true
}

function hayDialogo() {
  return Boolean(document.querySelector('[role="dialog"], [role="alertdialog"]'))
}

// Captura lo que escribe un lector de código de barras (teclado emulado) aunque
// el foco no esté en el buscador. En puntero fino manda el primer carácter al
// buscador (enfoca y sigue escribiendo normalmente); en táctil junta la ráfaga
// y la entrega lista sin abrir el teclado.
export function useCapturaLector({ alCapturar, alEscribir, habilitado = () => true }) {
  let buffer = ''
  let inicio = 0
  let ultimo = 0
  let timer = null
  let punteroFino = true

  function limpiar() {
    if (timer) clearTimeout(timer)
    timer = null
    buffer = ''
    inicio = 0
    ultimo = 0
  }

  function confirmar(porEnter) {
    const texto = buffer
    const duracion = ultimo - inicio
    const largo = texto.length
    limpiar()
    if (!texto || !habilitado()) return
    if (largo < (porEnter ? MIN_LARGO_ENTER : MIN_LARGO_SIN_ENTER)) return
    const msPorTecla = duracion / Math.max(1, largo - 1)
    if (duracion > MAX_MS_TOTAL || msPorTecla > MAX_MS_POR_TECLA) return
    alCapturar(texto)
  }

  function enKeydown(e) {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return
    if (esCampoEditable(document.activeElement) || hayDialogo() || !habilitado()) {
      if (buffer) limpiar()
      return
    }
    if (e.key === 'Enter') {
      if (!buffer) return
      e.preventDefault()
      e.stopPropagation()
      confirmar(true)
      return
    }
    if (e.key.length !== 1 || e.key === ' ') return

    if (punteroFino && alEscribir) {
      limpiar()
      e.preventDefault()
      alEscribir(e.key)
      return
    }

    const ahora = performance.now()
    if (buffer && ahora - ultimo > MS_ESPERA_FIN * 2) limpiar()
    if (!buffer) inicio = ahora
    buffer += e.key
    ultimo = ahora
    e.preventDefault()
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => confirmar(false), MS_ESPERA_FIN)
  }

  onMounted(() => {
    punteroFino = window.matchMedia('(pointer: fine)').matches
    window.addEventListener('keydown', enKeydown, true)
  })

  onUnmounted(() => {
    window.removeEventListener('keydown', enKeydown, true)
    limpiar()
  })

  return { limpiar }
}
