// Producción o Testing, elegido en el login. Vive en sessionStorage a propósito:
// una pestaña nueva o la app reabierta arrancan siempre en Producción, para que
// nadie cobre en Testing sin darse cuenta.
const CLAVE = 'apex-ambiente'

function leer() {
  try { return sessionStorage.getItem(CLAVE) === 'testing' ? 'testing' : 'produccion' } catch { return 'produccion' }
}

export const ambiente = leer()
export const esTesting = ambiente === 'testing'

// Lo que el navegador guarda del negocio (sesión, ventas sin subir, carritos)
// va separado: una venta de prueba hecha sin conexión no puede subirse a la real.
export function claveAmbiente(clave) {
  return esTesting ? `testing:${clave}` : clave
}

// Recarga porque los stores ya leyeron los datos del ambiente anterior.
export function cambiarAmbiente(nuevo) {
  if (nuevo === ambiente) return
  try {
    if (nuevo === 'testing') sessionStorage.setItem(CLAVE, nuevo)
    else sessionStorage.removeItem(CLAVE)
  } catch { return }
  window.location.reload()
}
