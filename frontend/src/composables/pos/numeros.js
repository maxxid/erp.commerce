export function aNumero(valor) {
  if (typeof valor === 'number') return Number.isFinite(valor) ? valor : 0
  let s = String(valor ?? '').replace(/[^\d.,]/g, '')
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.')
  else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '')
  return parseFloat(s) || 0
}

export function redondear(valor, decimales = 2) {
  const f = 10 ** decimales
  return Math.round((Number(valor) || 0) * f) / f
}

export function formatoPeso(peso) {
  return `${(Number(peso) || 0).toLocaleString('es-AR', { maximumFractionDigits: 3 })} kg`
}

export function textoOferta(oferta) {
  if (!oferta) return ''
  if (oferta.tipo === 'porcentaje') return `${oferta.valor}% OFF`
  if (oferta.tipo === 'monto_fijo') return `$${oferta.valor} OFF`
  return '2x1'
}

export function normalizar(valor) {
  return String(valor ?? '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
}

// Parte un nombre en tramos para resaltar lo que coincidió con la búsqueda.
// Se normaliza letra por letra para no perder la posición cuando hay acentos.
export function partesResaltadas(nombre, palabras) {
  const letras = [...String(nombre ?? '').normalize('NFC')]
  const marcadas = new Array(letras.length).fill(false)
  const base = letras.map(l => normalizar(l).charAt(0) || ' ').join('')
  for (const palabra of palabras) {
    for (let i = base.indexOf(palabra); i !== -1; i = base.indexOf(palabra, i + 1)) marcadas.fill(true, i, i + palabra.length)
  }
  const partes = []
  letras.forEach((letra, i) => {
    const ultima = partes[partes.length - 1]
    if (ultima && ultima.marca === marcadas[i]) ultima.texto += letra
    else partes.push({ texto: letra, marca: marcadas[i] })
  })
  return partes
}
