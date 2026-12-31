---
version: 1
slug: "frontend-src-views-preciosonlineview-vue"
primary_target: "frontend/src/views/PreciosOnlineView.vue"
related_targets: []
---

# Precios Online — surface brief

- **Target:** `frontend/src/views/PreciosOnlineView.vue`
- **Scope:** rediseño total de la superficie (ruta `/precios-online`, roles admin, encargado, repositor). Se mantienen los endpoints y el contrato de datos; no se toca backend, router, sidebar ni otras vistas.
- **Mode:** operate (app de trabajo, escritorio y celular, tema claro y oscuro).
- **Audience:** dueño/encargado que decide compras y repositor que repone mercadería; usan escáner o tipean código, y también entran por productos con stock bajo. Trabajan rápido, muchas veces con el código a mano.
- **Job:** comparar el precio online de un producto contra el precio de venta propio, el costo y el historial; y recorrer productos con stock bajo para buscarles precio. Ambas tareas pesan igual.
- **Pain to remove:** la búsqueda y el filtrado son confusos (dos buscadores compitiendo, el panel de Stock Bajo tapa los resultados, el flujo no se entiende); los precios online quedan lejos del producto.
- **Must keep:** búsqueda por código de barras (Enter/escáner), panel de Stock Bajo, análisis de compra (proveedores e historial), filtro de resultados, link a la tienda. La Ficha PDF se conserva como acción secundaria accesible.
- **States:** vacío inicial, cargando (lookup + scraping), producto local con resultados, producto local sin resultados online, producto no local con resultados, producto no encontrado en ninguna fuente, error de red con reintento, resultados filtrados a cero, stock bajo vacío / cargando / con ítems, modal de productos del proveedor.
- **Constraints:** componentes base del repo, tokens de marca, `formatCurrency`/`formatDateShort`, sin comentarios nuevos, `npm run build` limpio, commit + push al terminar, `MAESTRO.md` §11 actualizado.
- **Open decisions:** ninguna de producto; la dirección visual queda fija en el sistema existente del ERP.

## Direction contract

- **THESIS:** Precios Online es un taller de decisión con dos modos —comparar un código o reponer stock bajo— donde el veredicto (tu precio, costo, online más barato, margen) vive junto al producto; rechaza la pila vertical de tarjetas donde los resultados quedan lejos del producto y dos buscadores compiten.
- **OWN-WORLD:** Sistema existente del ERP: superficies blancas/slate con borde de 1px y rounded-xl, marca indigo `#4f46e5` para precios y acción primaria, esmeralda para el más barato, ámbar para stock bajo y fuentes experimentales, JetBrains Mono para montos, Inter/Plus Jakarta para texto. El modo se lee como un segmento de dos píldoras; el panel izquierdo es Producto y el derecho Precios online.
- **STORY:** Quien entra elige modo, escanea o tipea (o toca un producto de la cola de stock bajo) y en la misma vista entiende cuánto le deja comprar online; filtra fuentes, abre la tienda y revisa proveedores e historial debajo, sin perder de vista el precio local.
- **FIRST VIEWPORT:** Título y segmento de modo centrado; grilla 470px + 1fr. Izquierda: búsqueda, producto con badges, tabla de tres líneas (tu precio, costo, online más barato), veredicto verde en una línea y acciones (Ficha PDF / Ver en tienda). Derecha: tarjeta con filtro y cuatro fuentes rankeadas (la más barata destacada) y pestañas de análisis (Proveedores, Historial, Resumen) debajo.
- **FORM:** Estructura "Dos modos", posición 6 de 7 en la lista ordenada por resonancia (carta `dealt` elegida por el usuario en la página de decisión); seed:a2dc66591a0b15cd.
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance".
