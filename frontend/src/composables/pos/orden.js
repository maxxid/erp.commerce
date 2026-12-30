export function ordenarParaPos(lista) {
  return [...lista].sort((a, b) => Number(!!b?.destacado_pos) - Number(!!a?.destacado_pos))
}
