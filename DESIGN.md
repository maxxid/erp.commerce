---
name: ApexERP
description: Sistema de gestión y punto de venta para comercios minoristas
colors:
  brand-indigo: "#4f46e5"
  brand-indigo-deep: "#4338ca"
  brand-indigo-soft: "#eef2ff"
  savings-emerald: "#059669"
  savings-emerald-deep: "#047857"
  savings-emerald-soft: "#ecfdf5"
  attention-amber: "#f59e0b"
  attention-amber-soft: "#fffbeb"
  danger-red: "#dc2626"
  ink-900: "#0f172a"
  slate-700: "#334155"
  slate-500: "#64748b"
  slate-200: "#e2e8f0"
  slate-50: "#f8fafc"
  surface-white: "#ffffff"
  night-950: "#020617"
  night-900: "#0f172a"
  night-800: "#1e293b"
  night-700: "#334155"
typography:
  display:
    fontFamily: "Plus Jakarta Sans, Inter, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: "1.75rem"
    letterSpacing: "-0.025em"
  heading:
    fontFamily: "Plus Jakarta Sans, Inter, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: "1.5rem"
    letterSpacing: "-0.025em"
  body:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: "1.25rem"
  label:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: "1rem"
  amount:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: "1"
    letterSpacing: "0em"
rounded:
  sm: "0.5rem"
  md: "0.625rem"
  lg: "0.75rem"
  xl: "1rem"
  full: "9999px"
spacing:
  xs: "0.25rem"
  sm: "0.5rem"
  md: "0.75rem"
  lg: "1rem"
  xl: "1.25rem"
  2xl: "1.5rem"
components:
  button-primary:
    backgroundColor: "{colors.brand-indigo}"
    textColor: "{colors.surface-white}"
    typography: "{typography.body}"
    rounded: "{rounded.lg}"
    padding: "0.625rem 1.25rem"
  button-primary-hover:
    backgroundColor: "{colors.brand-indigo-deep}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.lg}"
  button-secondary:
    backgroundColor: "{colors.surface-white}"
    textColor: "{colors.slate-700}"
    typography: "{typography.body}"
    rounded: "{rounded.lg}"
    padding: "0.625rem 1.25rem"
  card:
    backgroundColor: "{colors.surface-white}"
    rounded: "{rounded.xl}"
    padding: "1.25rem"
  input:
    backgroundColor: "{colors.surface-white}"
    textColor: "{colors.ink-900}"
    typography: "{typography.body}"
    rounded: "{rounded.lg}"
    padding: "0.625rem 0.875rem"
  badge:
    backgroundColor: "{colors.brand-indigo-soft}"
    textColor: "{colors.brand-indigo-deep}"
    typography: "{typography.label}"
    rounded: "{rounded.full}"
    padding: "0.125rem 0.5rem"
---

# Design System: ApexERP

## Overview

**Creative North Star: "Mostrador iluminado"**

ApexERP se usa de pie, con apuro y con el código de barras en la mano. La interfaz se comporta como un mostrador bien iluminado: superficies claras y tranquilas, bordes finos que separan sin gritar, y el color reservado para lo que exige una decisión (el precio que conviene, el stock que falta, el error que hay que resolver). No hay decoración: cada tarjeta existe porque agrupa una tarea y cada número usa monoespaciada porque se compara de un vistazo.

El sistema es el mismo en tema claro y oscuro; el oscuro invierte la superficie pero no la lógica: el indigo de marca sigue marcando acción y precio propio, el esmeralda lo conveniente, el ámbar la atención y el rojo el peligro. En pantallas de trabajo (POS, Caja, Precios Online) el lujo es la precisión: jerarquía por tamaño y peso, alineación estricta y estados completos (cargando, vacío, error con reintento).

**Key Characteristics:**
- Superficies blancas sobre fondo `slate-50` (`#f8fafc`), con borde de 1 px `slate-200` y sombra suave; en oscuro `slate-900` sobre `slate-950`.
- Marca indigo (`#4f46e5`) para acción primaria y precio de venta propio; esmeralda para ahorro y éxito; ámbar para atención; rojo para peligro.
- Montos siempre en JetBrains Mono con `font-variant-numeric: tabular-nums`.
- Radios generosos (`0.75rem`–`1rem`) y targets táctiles de 44 px en móvil.
- Tema oscuro por clase (`dark`), soporte `prefers-reduced-motion` global.

## Colors

Paleta funcional: neutros fríos slate para la estructura, un solo acento de marca y tres colores semánticos que nunca se usan de adorno.

### Primary
- **Indigo de marca** (`#4f46e5`, `brand-600`): botones primarios, precio de venta propio, estado activo de segmentos y pestañas, foco. Hover `#4338ca` (`brand-700`); fondo suave `#eef2ff` (`brand-50`) para chips y badges; texto sobre suave `#4338ca`.
- **Indigo claro de oscuro** (`#818cf8`, `brand-400`): el mismo rol sobre tema oscuro.

### Secondary
- **Esmeralda de ahorro** (`#059669`, `emerald-600`): precio online más barato, diferencias a favor, veredicto positivo, stock disponible. Texto pequeño en claro usa `emerald-700` (`#047857`); fondo suave `emerald-50` (`#ecfdf5`).
- **Ámbar de atención** (`#f59e0b`, `amber-500`): stock bajo, fuentes experimentales, promociones, advertencias. Texto en `amber-700`/`amber-800` sobre `amber-50`.
- **Rojo de peligro** (`#dc2626`, `red-600`): errores, stock sin unidades, diferencias en contra. Alerta sobre `red-50` con borde `red-200`.

### Neutral
- **Tinta** (`#0f172a`, `slate-900`): texto principal y títulos.
- **Slate 700** (`#334155`): texto secundario fuerte y valores.
- **Slate 500** (`#64748b`): texto auxiliar, subtítulos, fechas (mínimo para texto pequeño en claro).
- **Slate 200** (`#e2e8f0`): bordes de tarjetas y divisores.
- **Slate 50** (`#f8fafc`): fondo de página; **blanco** (`#ffffff`) superficie de tarjeta.
- **Noche**: `slate-950` (`#020617`) fondo oscuro, `slate-900` (`#0f172a`) superficie, `slate-800` (`#1e293b`) superficie elevada, `slate-700` (`#334155`) bordes.

### Named Rules
**La Regla del Color con Trabajo.** Indigo = acción o precio propio; esmeralda = conviene; ámbar = atención; rojo = problema. Un color sin ese trabajo vuelve a neutro.

**La Regla del Texto Chico.** En tema claro, el texto informativo por debajo de 18 px nunca baja de `slate-500`; el texto esmeralda chico usa `emerald-700`.

## Typography

**Display / Body / Label-Mono Fonts:** Plus Jakarta Sans para títulos (`font-display`, pesos 600–800); Inter para el cuerpo (400–700); JetBrains Mono para montos, códigos y datos tabulares (500–700, `tabular-nums`). Todas self-hosted vía `@fontsource`.

### Hierarchy
- **Display** (Plus Jakarta Sans, 700, `1.25rem`/1.75rem, tracking `-0.025em`): título de pantalla (`h1`, ej. "Precios Online").
- **Heading** (Plus Jakarta Sans, 700, `1rem`): títulos de tarjeta y secciones.
- **Title** (Inter, 600–700, `0.875rem`–`1rem`): nombre de producto, filas destacadas.
- **Body** (Inter, 400, `0.875rem`/1.25rem): texto general, tablas, descripciones.
- **Label** (Inter, 600, `0.75rem`): etiquetas de campos, badges, subtítulos auxiliares.
- **Amount** (JetBrains Mono, 700): precios grandes `1.25rem`–`1.875rem`; montos en tabla `0.875rem`; siempre `whitespace-nowrap`.

## Layout

Contenedor de la app: sidebar + header fijo de 64 px (`TheHeader`) + área con `p-4 md:p-6 lg:p-8`. Las vistas usan `space-y-5`/`space-y-6`. Breakpoints Tailwind: `sm 640px`, `md 768px`, `lg 1024px`, `xl 1280px`, `2xl 1536px`.

- **Precios Online (patrón de referencia):** cabecera en grilla de 3 columnas en `lg` (título/subtítulo a la izquierda, segmento de modo centrado, acción "Actualizar" a la derecha). Debajo, grilla `minmax(0,440px) minmax(0,1fr)` desde `xl` (`470px` desde `2xl`); la columna izquierda es la entrada (búsqueda + producto o cola de stock bajo) y queda `sticky`; la derecha es el resultado (precios online + análisis). Por debajo de `xl` todo se apila en una columna.
- **Caja y Arqueos (consola del turno):** cabecera `h1` + Sincronizar/Ajustes, banda de estado a ancho completo con el total bajo control y el CTA del momento, tira de 4 KPIs compactos y grilla `minmax(0,1fr) 372px` desde `1430px` de viewport (para que el historial no se comprima con la sidebar de 256 px): izquierda = Movimientos del día + Historial (lista/calendario), derecha = Cierre de caja en curso + Diferencias de arqueo. Por debajo, el riel baja debajo del contenido (en `md` como dos columnas).
- **Ritmo:** grupos internos de tarjeta `space-y-4`; separación entre tarjetas `1rem`–`1.25rem`; padding de tarjeta `p-5` (`1.25rem`) o `p-6`.
- **Densidad:** tablas con celdas `py-2 px-3`; en `<sm` las tablas de proveedores/historial se reemplazan por filas apiladas, nunca se corta una columna a medias.

## Elevation & Depth

La profundidad es funcional y contenida: la tarjeta se separa del fondo con borde de 1 px y sombra mínima; los estados activos y el foco agregan un halo, no una sombra dura.

**Shadow Vocabulary**
- `shadow-sm` (`0 1px 3px rgb(0 0 0 / 0.08), 0 1px 2px -1px rgb(0 0 0 / 0.08)`): tarjetas en reposo.
- `shadow-md` (`0 4px 6px -1px rgb(0 0 0 / 0.08), 0 2px 4px -2px rgb(0 0 0 / 0.08)`): hover de tarjeta interactiva y botón primario en hover.
- `shadow-glow` (`0 0 0 3px rgba(99,102,241,0.15)`): tarjeta activa/seleccionada.
- Sombra de botón primario: `shadow-sm shadow-brand-500/20` y en hover `shadow-md shadow-brand-500/25`.

## Shapes

- **Tarjetas:** `rounded-xl` (`1rem`) con borde `1px`.
- **Controles:** inputs y botones `rounded-lg` (`0.75rem`); el botón es `rounded-lg` con `active:scale-[0.97]`.
- **Segmento de modo:** contenedor `rounded-2xl` (`1.25rem`) con píldoras internas `rounded-xl`; la activa en `brand-600` con texto blanco.
- **Badges:** píldora completa (`rounded-full`), `text-[10px]`–`text-xs`, con icono FontAwesome opcional al lado.
- **Foco:** `box-shadow: 0 0 0 2px var(--bg-page), 0 0 0 4px var(--border-focus)` (`:focus-visible` global).
- Sin bordes laterales de color ni sombras duras desplazadas.

## Components

**Tarjetas (`BaseCard`).** Superficie blanca (oscuro `slate-900`), borde `slate-200/70`, `rounded-xl`, `shadow-sm`; padding `none | sm (p-4) | md (p-5) | lg (p-6)`. Hover/elevación solo si es interactiva. Nunca se anidan tarjetas dentro de tarjetas.

**Botones (`BaseButton`).** `primary` (indigo lleno, texto blanco), `secondary` (blanco, borde `slate-200`, texto `slate-700`), `ghost` (sin fondo, texto `slate-600`), `danger` (borde rojo). Tamaños `xs/sm/md/lg`; en móvil `md/lg` garantizan `min-h-[44px]`. Estado `loading` con spinner centrado y slot oculto; `disabled` con `opacity-60`.

**Botón esmeralda de mejor oferta.** El CTA de la fila más barata es secundario con borde `emerald-300`, fondo `emerald-50`, texto `emerald-800` (oscuro: borde `emerald-700`, fondo `emerald-950/40`, texto `emerald-300`). El único primario lleno de la vista es "Ver en {fuente}" de la tarjeta de producto.

**Inputs (`BaseInput`).** `rounded-lg`, borde `slate-200`, foco `border-brand-500 ring-2 ring-brand-500/20`, placeholder `slate-500` en claro; label `text-xs font-semibold` arriba; slots `prefix`/`suffix`; `size="lg"` para el buscador principal. En `<sm` el buscador de código ocupa todo el ancho y el botón "Buscar" va debajo.

**Segmento de modo.** `role="group"` con dos botones `role` implícito y `aria-pressed`; activo `bg-brand-600 text-white shadow-sm shadow-brand-500/30`; inactivo `text-brand-700` con hover `bg-white/70`; contador opcional en píldora ámbar (oculto en móvil).

**Badges (`BaseBadge`).** Variantes `default`, `brand`, `amber`, `success`, `warning`, `danger`, `info`; tamaños `xs/sm/md`; usados para fuente online, "Más barato", "Experimental", "Principal", "Mejor", "Mínimo" y stock.

**Tabla comparativa de compra (`ProductoResumen`).** Lista de definiciones de 3 filas dentro de `rounded-xl` con borde y divisores: "Tu precio de venta" (indigo, mono, grande), "Costo actual" (slate), "Online más barato · {fuente}" (fondo `emerald-50/70`, verde). Debajo, veredicto en una línea (`emerald-50` + texto `emerald-800` si conviene; `slate-100` + `slate-700` si no).

**Fila de fuente online (`PreciosOnlinePanel`).** Dividida por `divide-y`; la más barata con fondo `emerald-50/60` + badge "Más barato"; badges de fuente por color (Carrefour `info`, Vea `danger`, MasOnline `success`, Supercoco `brand`), precio en mono a la derecha con `diferencia_vs_local` debajo, botón "Ver en {fuente}". En móvil precio y botón se apilan a ancho completo.

**Pestañas de análisis (`AnalisisCompra`).** `role="tablist"` con borde inferior; activa `text-brand-600 border-brand-600`; contadores en píldora; navegación con flechas ←/→. En `<sm` las tablas se vuelven filas apiladas.

**Contadores de estado (Etiquetas de Precios).** Cuatro tarjetas tintadas en fila (`grid-cols-2 sm:grid-cols-4`): fondo y borde del color semántico (`brand-50`, `amber-50`, `red-50`, `emerald-50`), rótulo en mayúsculas de 10 px (`font-bold tracking-wider`) y número en `font-mono-data text-2xl font-bold`. Mientras carga o si falló la carga muestran "—", nunca 0.

**Riel de impresión y vista previa de etiqueta.** Columna derecha `sticky` de 320 px (`360px` desde `2xl`): tarjeta con opciones segmentadas de tamaño y modelo (`aria-pressed`, activa con borde `brand-500` + `bg-brand-50` + `ring-1`), switch de ofertas, mockup de la etiqueta blanca sobre el fondo slate (radios `rounded-md`, borde `slate-300`, precio en mono, simulación de código de barras con barras `slate-800`) y un único botón primario indigo "Imprimir N etiqueta(s)" con su secundario "Marcar impreso". El rendimiento por hoja se calcula igual que el generador (20/24 según tamaño y bordes).

**Consola de caja (`EstadoCajaBand`, `ResumenCajaKpis`, `RielCierreCaja`, `DiferenciasArqueo`, `ArqueoMedios`).** Banda de estado con `BaseCard`: punto semántico (esmeralda abierta, ámbar cerrada), título "Caja abierta/cerrada" en `font-display`, subtítulo "Desde las HH:MM · usuario · hace X", bloque derecho "Total bajo control" en `font-mono-data` grande y botón danger "Cerrar caja" o primary "Abrir caja". KPIs en `grid-cols-2 lg:grid-cols-4` con rótulo `text-[11px] uppercase tracking-wider`, monto `font-mono-data text-2xl font-bold`, sub-línea `text-xs` en una línea (`truncate` + `title`). Riel de cierre: badge "N de M medios", barra de progreso `h-2 rounded-full bg-brand-600`, filas de dos líneas (nombre + diferencia; Esperado + Real/Sin cargar) y botón primario al pie; diferencias: 4 tiles tintados y lista de sesiones con chips por medio. En modales de cierre/conciliación, `ArqueoMedios` usa una fila compacta por medio (nombre · Esperado · input real · diferencia inline · contador como acción sufijo), secciones plegables para extracción y pago a proveedor, y las acciones viven en el `#footer` del modal (`size="2xl"`).

**Icono de app (PWA).** Fuente vectorial en `frontend/public/icons/icon.svg` (tile indigo `#4f46e5` con radio 112/512) y `icon-maskable.svg` (fondo a sangre para maskable). La marca es una "A" blanca de trazo geométrico redondeado cuyo travesaño se extiende como mostrador y termina en un punto esmeralda `#6ee7b7` (la venta encendida); todo el contenido cae dentro del círculo seguro del 80%. PNG: `icon-180.png` (apple-touch, a sangre), `icon-192/512.png` (any, esquinas redondeadas transparentes) e `icon-maskable-192/512.png` (maskable, a sangre).

**Tema oscuro.** `.dark` en `<html>` (persistido en `apex-dark-mode`), tokens `:root`/`.dark` en `frontend/src/assets/main.css`, `color-scheme` correspondiente y variantes `dark:` en todos los componentes.

## Do's and Don'ts

### Do:
- **Do** usar `fc` (`formatCurrency` de `composables/useUtils`) y `font-mono-data` para todo monto, con `whitespace-nowrap` para que el `$` no se separe del número.
- **Do** usar los componentes base (`BaseCard`, `BaseButton`, `BaseInput`, `BaseBadge`, `BaseModal`, `BaseSkeleton`) y los tokens de `tailwind.config.js` antes de escribir estilos nuevos.
- **Do** mantener `min-h-[44px]` en controles táctiles en móvil y `:focus-visible` visible en todo control.
- **Do** dar a cada estado su salida: cargando con skeleton, vacío con instructivo, error con detalle y "Reintentar".
- **Do** respetar `prefers-reduced-motion` y usar transiciones `ease-out-expo` (`cubic-bezier(0.16, 1, 0.3, 1)`).
- **Do** escribir en español rioplatense, con la acción nombrada en el botón ("Buscar", "Reintentar", "Ver en Vea").

### Don't:
- **Don't** usar `text-slate-400` para texto informativo en tema claro (no llega a 4.5:1); reservarlo para iconos decorativos.
- **Don't** repetir dos botones primarios llenos para la misma acción en una vista (ej. "Ver en {fuente}" en la tarjeta y en la fila más barata).
- **Don't** usar gradientes en texto, vidrio/blur decorativo, sombras duras desplazadas ni bordes laterales de color.
- **Don't** mostrar una tabla ancha cortada a mitad de columna en móvil: apilar filas o esconder columnas con criterio.
- **Don't** reemplazar iconos FontAwesome por emojis o glifos Unicode.
- **Don't** crear tarjetas dentro de tarjetas ni grillas de tarjetas decorativas como estructura de página.
- **Don't** cambiar el color semántico por gusto: esmeralda/ámbar/rojo tienen significado fijo.
