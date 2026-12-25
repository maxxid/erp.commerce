import { reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

/**
 * Filtros guardados en la dirección: sobreviven a recargar, a volver atrás y se
 * pueden compartir. La ruta necesita `meta.conservarVista`; sin eso cada cambio
 * de filtro vuelve a montar la pantalla.
 *
 * `opciones` limita los valores válidos de una clave: una dirección vieja o mal
 * escrita cae al valor por defecto en vez de pedirle cualquier cosa al servidor.
 */
export function useFiltrosUrl(porDefecto, opciones = {}) {
  const route = useRoute()
  const router = useRouter()
  const pantalla = route.name

  function leer() {
    const leidos = {}
    for (const [clave, base] of Object.entries(porDefecto)) {
      const valor = route.query[clave]
      const valido = typeof valor === 'string' && (!opciones[clave] || opciones[clave].includes(valor))
      leidos[clave] = valido ? valor : base
    }
    return leidos
  }

  const filtros = reactive(leer())

  // Al salir, la dirección ya es de otra pantalla mientras esta termina de irse.
  watch(() => route.query, () => {
    if (route.name === pantalla) Object.assign(filtros, leer())
  })

  function cambiar(cambios, { historial = false } = {}) {
    Object.assign(filtros, cambios)
    const query = { ...route.query }
    for (const clave of Object.keys(porDefecto)) {
      if (filtros[clave] === porDefecto[clave]) delete query[clave]
      else query[clave] = filtros[clave]
    }
    return router[historial ? 'push' : 'replace']({ query })
  }

  return { filtros, cambiar }
}
