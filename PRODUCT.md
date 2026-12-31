# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Comercios minoristas argentinos (almacenes, autoservicios, panaderías). Roles del sistema: admin (dueño), encargado, cajero, repositor. En Precios Online trabajan admin, encargado y repositor: el dueño o encargado que decide compras y el repositor que repone mercadería.

## Product Purpose

ERP de punto de venta y gestión para comercios minoristas: vender (POS 1 y POS 2), controlar stock y lotes, caja y arqueo, compras, clientes con cuenta corriente, proveedores, reportes, etiquetas de precio, facturación y un comparador de precios online de supermercados (Carrefour, Vea, MasOnline, Supercoco experimental) para decidir a quién comprarle.

## Positioning

Todo el circuito del comercio en una sola app que corre también en el celular y tolera cortes de red: la venta, el stock, la caja y la decisión de compra (precio online vs. proveedor vs. precio de venta propio) viven en el mismo lugar, sin planillas ni integraciones externas.

## Operating Context

Se usa en el mostrador y en la trastienda, en escritorio y en celular, con modo claro y modo oscuro. Precios Online se usa antes de reponer o comprar: se escanea o tipea un código de barras, o se entra por un producto con stock bajo, y se compara el precio online contra el precio de venta propio, el costo y el historial de compras. La app es una PWA con modo offline parcial; la consulta online depende de scraping de terceros y puede tardar varios segundos.

## Capabilities and Constraints

- Frontend: Vue 3 (`<script setup>`) + Vite 5 + Tailwind CSS; componentes base (`BaseCard`, `BaseInput`, `BaseButton`, `BaseSelect`, `BaseBadge`, `BaseModal`, `BaseTable`, `KpiCard`, `EmptyState`), tokens de marca indigo (`brand`), tipografías Inter / Plus Jakarta Sans / JetBrains Mono para montos, iconos FontAwesome. Tema claro y oscuro con clase `dark`.
- Backend: Python FastAPI + SQLAlchemy + SQLite. Errores con `HTTPException`; el frontend muestra `detail` por toast.
- Precios Online (ruta `/precios-online`, roles admin / encargado / repositor) usa: `POST /api/productos/lookup`, `GET /api/productos/precios-online/{barcode}`, `GET /api/productos/{id}/info-detallada`, `GET /api/productos/stock-bajo`, `GET /api/proveedores/{id}/productos`, `GET /api/productos/{id}/analisis-precios`, `GET /api/productos/{id}/analisis-precios/pdf`.
- La búsqueda online nunca se cachea en el cliente; un 404 del lookup no es error (producto no está en el catálogo local). El nombre canónico de la fuente lo manda el backend (`nombre_fuente`, `experimental`).
- Funciones que el usuario necesita sí o sí en el rediseño de Precios Online: búsqueda por código de barras (escanear/Enter), panel de Stock Bajo, análisis de compra (proveedores e historial), filtro de resultados y link a la tienda.
- Reglas del repo: no romper features documentadas en `MAESTRO.md`; `npm run build` sin errores; commit + push por cambio relevante; sin comentarios en código nuevo.

## Evidence on Hand

- `MAESTRO.md` (sección §11 Precios Online), `frontend/src/views/PreciosOnlineView.vue` (implementación actual), `app/routers/productos.py`, `app/services/analisis_precios_service.py`, `app/services/lookup_service.py` y tests de scraping en `tests/`.
- Sin `PRODUCT.md` ni `DESIGN.md` previos; el sistema visual vigente vive en el código (`frontend/src/assets/main.css`, `frontend/tailwind.config.js`, `frontend/src/components/ui/*`).

## Product Principles

- El número que decide la compra tiene que estar a la vista primero: precio online más bajo, precio de venta local y margen, sin scroll.
- Una sola entrada clara por tarea: comparar un código o recorrer stock bajo, sin dos buscadores compitiendo.
- El análisis respalda la decisión, no la tapa: proveedores e historial aparecen cuando el producto está en foco.
- Los errores y la lentitud del scraping se explican con recuperación clara (reintentar, seguir con el resultado parcial).

## Accessibility & Inclusion

Objetivo estándar del repo: contraste AA, foco visible, targets táctiles de 44 px en móvil, `prefers-reduced-motion` respetado. Uso intensivo con teclado y lector de código de barras (Enter dispara la búsqueda).
