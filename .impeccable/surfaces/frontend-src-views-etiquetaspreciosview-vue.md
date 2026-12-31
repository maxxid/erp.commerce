---
version: 1
slug: "frontend-src-views-etiquetaspreciosview-vue"
primary_target: "frontend/src/views/EtiquetasPreciosView.vue"
related_targets: []
---

# Etiquetas de Precios — surface brief

- **Target:** `frontend/src/views/EtiquetasPreciosView.vue` (+ `app/services/etiquetas_service.py`, `app/services/etiquetas_pdf.py`, `app/routers/etiquetas.py`, `app/schemas/etiquetas.py` para ofertas pendientes).
- **Scope:** rediseño total de la superficie `/etiquetas-precios` (sin restricción de rol en router; la usan admin y encargado). Se mantiene el contrato de endpoints existente y se lo amplía de forma retrocompatible: `pendientes` suma el grupo `ofertas`; `marcar-impreso` acepta `tipo: "auto"`; `generar-pdf` acepta `ofertas_auto`.
- **Mode:** operate (pantalla de trabajo, escritorio y celular, claro y oscuro).
- **Audience:** dueño/encargado que mantiene los precios de góndola al día; entra al local a la mañana o después de actualizar precios y necesita sacar las etiquetas que faltan sin pensar filtros.
- **Job:** al entrar, ver las etiquetas que sí o sí hay que imprimir: productos nuevos, productos con precio cambiado desde su última etiqueta y ofertas activas (con su propio formato). Elegir formato y modelo, ver la etiqueta como va a salir e imprimir. Si necesita otra etiqueta (por fecha, sector, categoría, búsqueda o para editar descripción/agrupar variantes), entra a "Explorar catálogo".
- **Must keep:** sugerencias/pendientes, filtros y orden (fecha desde/hasta con presets, categoría, sector, orden, cambios/nuevos, solo con stock, agrupar variantes), sector por fila y en lote, agrupar/sacar del grupo, etiqueta propia, editar descripción por producto, avisos de stock cero y grupos con precios distintos, historial de impresiones.
- **Nuevo:** grupo "Ofertas activas" en la bandeja de pendientes, con su formato de oferta (banner OFERTA + precio tachado + precio nuevo) aplicado automáticamente en el PDF; al marcar impreso se limpia también la oferta impresa; la bandeja es la pantalla principal y el catálogo queda como modo secundario.
- **States:** cargando (skeletons), sin pendientes (todo al día), pendientes con grupos vacíos, error de carga con reintento, selección parcial, catálogo vacío, búsqueda sin resultados, encabezado de grupos con precios distintos, stock cero, modal de historial, modal de avisos.
- **Constraints:** componentes base del repo, tokens de `DESIGN.md`, `formatCurrency`, sin comentarios nuevos, `npm run build` limpio, tests backend en verde, commit + push al terminar, `MAESTRO.md` actualizado.

## Direction contract

- **THESIS:** Etiquetas de Precios es una hoja de ruta de impresión: al entrar, el operador ve exactamente qué etiquetas falta imprimir —nuevas, precio cambiado y ofertas activas— con la impresión y la vista previa al costado; rechaza el taller de filtros donde hay que armar la consulta antes de saber qué falta.
- **OWN-WORLD:** Sistema existente del ERP: fondo slate-50, tarjetas blancas con borde de 1 px y rounded-xl, indigo `#4f46e5` para acción principal y "nuevo", ámbar para precio cambiado, rojo para ofertas y stock cero, esmeralda para lo que está al día; montos en JetBrains Mono; contadores en tarjetas tintadas; riel de impresión con formato, modelo y vista previa real de la etiqueta.
- **STORY:** Quien entra ve cuántas etiquetas debe imprimir y por qué; elige cuáles (todas por defecto), el tamaño y el modelo; ve la etiqueta como va a salir; imprime y la bandeja se limpia. Si necesita otra etiqueta, pasa a Explorar catálogo para filtrar, buscar, asignar sector, agrupar variantes y editar la descripción.
- **FIRST VIEWPORT:** Encabezado con `h1` "Etiquetas de Precios", subtítulo y, a la derecha, última impresión e Historial. Grilla `1fr 360px`: a la izquierda "Para imprimir hoy" con cuatro contadores (Nuevos, Precio cambió, Ofertas, A imprimir), lista agrupada con casilla, nombre, meta, motivo, precio anterior tachado → precio actual y stock; a la derecha la tarjeta "Impresión" con tamaño 70×35 / 60×40, modelo Completa / Sencilla, switch de ofertas con formato propio, vista previa de etiqueta, botón primario "Imprimir N etiquetas" y secundario "Marcar impreso sin imprimir". Debajo, tarjeta "¿Necesitás otra etiqueta?" → Explorar catálogo.
- **FORM:** Estructura "Hoja de ruta", posición 7 de 7 en la lista ordenada por resonancia (carta `assigned` del roll, elegida por el usuario en la página de decisión); seed:0909dc7658ab2709.
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance".
