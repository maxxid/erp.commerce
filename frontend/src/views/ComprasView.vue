<template>
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <div>
        <p class="text-sm text-slate-500 dark:text-slate-400">Órdenes de compra y stock</p>
      </div>
      <div class="flex items-center gap-2">
        <BaseButton variant="secondary" size="sm" :disabled="syncing" @click="syncData">
          <i :class="syncing ? 'fa-solid fa-circle-notch animate-spin' : 'fa-solid fa-arrows-rotate'"></i>
          {{ syncing ? 'Sincronizando...' : 'Sincronizar' }}
        </BaseButton>
        <BaseButton variant="primary" size="sm" @click="abrirModalNuevaCompra">
          <i class="fa-solid fa-plus"></i> Cargar Mercadería
          <span v-if="borradorInfo" class="ml-1 px-1.5 py-0.5 rounded-full bg-amber-400 text-amber-950 text-[9px] font-bold uppercase tracking-wide">Borrador</span>
        </BaseButton>
      </div>
    </div>

    <BaseCard padding="none">
      <BaseTable
        :columns="[
          { key: 'numero_orden', label: 'N° Orden' },
          { key: 'proveedor', label: 'Proveedor' },
          { key: 'total', label: 'Total', align: 'right' },
          { key: 'cantidad', label: 'Canti.', align: 'right' },
          { key: 'pendiente', label: 'Pendiente', align: 'right' },
          { key: 'estado', label: 'Estado', align: 'center' },
          { key: 'fecha', label: 'Fecha' },
          { key: 'comentarios', label: '', align: 'center', skeleton: false },
          { key: 'acciones', label: 'Acciones', align: 'center' }
        ]"
        :rows="compras"
        :loading="cargandoCompras"
        :error="errorCompras"
        @reintentar="fetchCompras"
        empty-title="Sin órdenes de compra"
        empty-text="No hay órdenes de compra registradas."
        empty-icon="fa-inbox"
      >
        <template #numero_orden="{ row }">
          <span class="text-xs font-bold text-slate-700">{{ row.numero_orden }}</span>
        </template>
        <template #proveedor="{ row }">
          <span class="text-xs text-slate-600">{{ row.proveedor }}</span>
        </template>
        <template #total="{ row }">
          <span class="text-xs font-mono-data font-bold text-brand-600">{{ fc(row.total) }}</span>
        </template>
        <template #cantidad="{ row }">
          <span class="text-xs font-mono-data text-slate-700">{{ row.total_cantidad || 0 }}</span>
        </template>
        <template #pendiente="{ row }">
          <span class="text-xs font-mono-data font-bold" :class="row.total_pendiente > 0 ? 'text-amber-600' : 'text-slate-400'">
            {{ row.total_pendiente || 0 }}
          </span>
        </template>
        <template #estado="{ row }">
          <BaseBadge :variant="estadoBadgeVariant(row.estado)" size="xs">{{ row.estado }}</BaseBadge>
        </template>
        <template #fecha="{ row }">
          <span class="text-xs text-slate-600">{{ row.fecha_hora }}</span>
        </template>
        <template #comentarios="{ row }">
          <button
            v-if="row.notas"
            class="text-brand-500 hover:text-brand-700 transition-colors p-1"
            title="Ver comentarios"
            @click="openVerComentario(row)"
          >
            <i class="fa-solid fa-comment-dots text-sm"></i>
          </button>
        </template>
        <template #acciones="{ row }">
          <div class="flex items-center justify-center gap-1">
            <button
              class="w-7 h-7 rounded-lg text-blue-400 hover:text-blue-600 hover:bg-blue-50 dark:hover:bg-blue-950/30 transition-colors flex items-center justify-center"
              title="Ver detalle de la compra"
              @click="openDetailModal(row)"
            >
              <i class="fa-solid fa-eye text-[10px]"></i>
            </button>
            <a
              v-if="row.proveedor_telefono"
              :href="`https://wa.me/${row.proveedor_telefono.replace(/\D/g,'')}`"
              target="_blank"
              rel="noopener"
              class="inline-flex items-center justify-center w-7 h-7 rounded-full bg-emerald-500 hover:bg-emerald-600 text-white transition-colors"
              title="WhatsApp"
            >
              <i class="fa-brands fa-whatsapp text-sm"></i>
            </a>
            <BaseButton
              v-if="row.estado === 'pendiente' || row.estado === 'parcial'"
              variant="primary"
              size="xs"
              :disabled="receiving"
              @click="openReceiveModal(row)"
            >
              <i class="fa-solid fa-boxes-packing"></i> Recibir
            </BaseButton>
            <BaseButton
              v-else-if="row.estado === 'anulada'"
              variant="ghost"
              size="xs"
              disabled
            >
              <i class="fa-solid fa-ban"></i>
            </BaseButton>
            <span v-else class="text-[10px] text-emerald-600 font-medium">Recibida</span>
          </div>
        </template>
      </BaseTable>
    </BaseCard>

    <BaseModal
      v-model="showModalCompra"
      title="Cargar Mercadería"
      size="4xl"
      full-mobile
      :padding="false"
      :closeOnOverlay="false"
      :closeOnEsc="false"
    >
      <div ref="cabeceraRef" class="px-4 sm:px-6 pt-4 space-y-3">
        <div
          v-if="borradorRestaurado"
          class="px-3 py-2 rounded-xl border border-amber-300 dark:border-amber-700/60 bg-amber-50 dark:bg-amber-900/20 text-xs text-amber-800 dark:text-amber-200 flex flex-wrap items-center justify-between gap-x-3 gap-y-1"
        >
          <span><i class="fa-solid fa-file-pen mr-1.5"></i>Borrador restaurado{{ borradorHora ? ` (guardado ${borradorHora})` : '' }}. Se guarda solo mientras cargás.</span>
          <button v-if="!confirmarDescarte" type="button" class="py-1 font-bold underline" @click="confirmarDescarte = true">Descartar</button>
          <span v-else class="flex items-center gap-3">
            ¿Descartar borrador?
            <button type="button" class="py-1 font-bold underline" @click="descartarBorrador">Sí, descartar</button>
            <button type="button" class="py-1 font-bold underline" @click="confirmarDescarte = false">No</button>
          </span>
        </div>

        <!-- Proveedor -->
        <div class="flex items-start gap-2">
          <BaseSelect
            label="Proveedor"
            required
            :error="errorProveedor"
            :model-value="nuevaCompra.proveedor_id"
            :options="proveedores"
            option-value="id"
            option-label="nombre"
            placeholder="Seleccionar proveedor"
            class="flex-1 min-w-0"
            @update:modelValue="onProveedorChange"
          />
          <BaseButton
            variant="secondary"
            class="shrink-0 mt-[22px] min-h-[42px]"
            aria-label="Nuevo proveedor"
            title="Crear un proveedor que no está en la lista"
            @click="showProvQuick = !showProvQuick"
          >
            <i class="fa-solid fa-plus"></i>
          </BaseButton>
        </div>

        <!-- Alta rápida de proveedor: misma que usa Productos -->
        <div
          v-if="showProvQuick"
          class="p-3 bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800/40 rounded-xl space-y-2"
        >
          <p class="text-xs font-semibold text-emerald-700 dark:text-emerald-300">Nuevo proveedor</p>
          <div class="flex flex-col sm:flex-row gap-2">
            <BaseInput v-model="newProvNombre" placeholder="Nombre del proveedor" class="flex-1" @enter="quickCreateProveedor" />
            <BaseInput v-model="newProvCelular" placeholder="Celular (opcional)" type="tel" class="flex-1" @enter="quickCreateProveedor" />
          </div>
          <div class="flex gap-2">
            <BaseButton variant="primary" size="sm" :loading="creandoProveedor" @click="quickCreateProveedor">Crear y seleccionar</BaseButton>
            <BaseButton variant="ghost" size="sm" @click="showProvQuick = false">Cancelar</BaseButton>
          </div>
        </div>

        <!-- Opcionales: cerrados para que la lista quede cerca -->
        <div class="flex gap-2">
          <button
            v-for="o in opcionales"
            :key="o.id"
            type="button"
            :aria-expanded="panelAbierto === o.id"
            class="flex-1 md:flex-none min-h-[40px] md:min-h-[34px] px-2 md:px-3 rounded-lg border text-xs font-semibold whitespace-nowrap flex items-center justify-center gap-1.5 transition-colors"
            :class="panelAbierto === o.id || o.activo
              ? 'border-brand-500 bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300'
              : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800'"
            @click="panelAbierto = panelAbierto === o.id ? null : o.id"
          >
            <i :class="['fa-solid', o.icono]"></i>{{ o.texto }}
          </button>
        </div>

        <BaseInput
          v-if="panelAbierto === 'notas'"
          v-model="nuevaCompra.notas"
          label="Notas"
          placeholder="Notas u observaciones (opcional)"
        />

        <!-- Pago de la mercadería con plata de la caja -->
        <div v-if="panelAbierto === 'pago'" class="border border-slate-200 dark:border-slate-700 rounded-xl p-3 space-y-3">
          <label class="flex items-start gap-3 cursor-pointer">
            <input
              v-model="nuevaCompra.pagar_con_caja"
              type="checkbox"
              class="mt-0.5 w-5 h-5 md:w-4 md:h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              :disabled="!cajaAbierta"
            />
            <span class="text-sm md:text-xs">
              <span class="font-semibold text-slate-700 dark:text-slate-200">Pagarla con plata de la caja</span>
              <span class="block text-xs md:text-[11px] text-slate-500 dark:text-slate-400">
                <template v-if="cajaAbierta">
                  Al confirmar se registra el egreso por {{ fc(totalCompra) }} y baja el esperado de la caja.
                </template>
                <template v-else>
                  La caja está cerrada: la compra se guarda igual, pero el pago hay que cargarlo desde Caja.
                </template>
              </span>
            </span>
          </label>
          <BaseSelect
            v-if="nuevaCompra.pagar_con_caja && cajaAbierta"
            v-model="nuevaCompra.medio_pago_caja"
            label="Sale de"
            :options="mediosPagoCaja"
            class="sm:max-w-[260px]"
          />
        </div>

        <!-- Pegar ticket del proveedor -->
        <div v-if="panelAbierto === 'ticket'" class="border border-slate-200 dark:border-slate-700 rounded-xl p-3 space-y-2">
          <textarea
            v-model="ticketTexto"
            rows="5"
            class="w-full text-[16px] md:text-xs font-mono bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg px-3 py-2 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none"
            placeholder="Pegá acá el texto del ticket del proveedor..."
          ></textarea>
          <div class="flex flex-wrap items-center gap-2">
            <BaseButton variant="primary" size="sm" :loading="ticketParsing" @click="parsearTicket">
              <i v-if="!ticketParsing" class="fa-solid fa-wand-magic-sparkles"></i>
              {{ ticketParsing ? 'Analizando...' : 'Analizar con IA' }}
            </BaseButton>
            <p class="text-[11px] text-slate-500 dark:text-slate-400">Los artículos se agregan a la lista de abajo para revisar.</p>
          </div>
          <div v-if="ticketNoReconocidos.length" class="bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 rounded-lg p-2 space-y-1">
            <p class="text-xs font-semibold text-amber-700 dark:text-amber-300">
              <i class="fa-solid fa-triangle-exclamation mr-1"></i>
              Líneas no reconocidas (cargalas a mano):
            </p>
            <ul class="text-xs text-amber-700 dark:text-amber-300 list-disc list-inside space-y-0.5">
              <li v-for="(l, i) in ticketNoReconocidos" :key="i">{{ l }}</li>
            </ul>
          </div>
        </div>
      </div>

      <!-- Buscador: queda fijo mientras se recorre la lista -->
      <div class="sticky top-0 z-20 px-4 sm:px-6 py-3 bg-white dark:bg-slate-900">
        <div ref="busquedaWrapRef" class="relative">
          <div class="flex gap-2">
            <div class="relative flex-1 min-w-0">
              <i class="fa-solid fa-magnifying-glass absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 text-sm"></i>
              <input
                ref="busquedaInputRef"
                v-model="busqueda"
                type="text"
                aria-label="Buscar producto por código o nombre"
                autocomplete="off"
                enterkeyhint="search"
                placeholder="Código o nombre"
                class="w-full h-11 md:h-10 pl-9 pr-10 text-[16px] md:text-sm bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 border border-slate-200 dark:border-slate-700 rounded-xl focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition"
                @input="onBusquedaInput"
                @keydown="onBusquedaKeydown"
                @focus="onBusquedaFocus"
              >
              <button
                v-if="busqueda"
                type="button"
                aria-label="Borrar búsqueda"
                class="absolute right-0 top-0 h-full w-10 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                @mousedown.prevent
                @click="limpiarBusqueda"
              >
                <i class="fa-solid fa-xmark text-sm"></i>
              </button>
            </div>
            <BaseButton variant="secondary" aria-label="Escanear con la cámara" @click="abrirEscaner">
              <i class="fa-solid fa-camera"></i>
              <span class="hidden sm:inline ml-1">Escanear</span>
            </BaseButton>
          </div>

          <!-- Resultados -->
          <div
            v-if="dropdownAbierto && busqueda.trim().length >= 2"
            class="absolute z-20 mt-1 w-full max-h-[min(55dvh,460px)] overflow-y-auto overscroll-contain touch-pan-y bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl shadow-xl"
          >
            <button
              v-for="(r, i) in resultados"
              :key="r.id"
              type="button"
              class="w-full px-4 py-2.5 text-left flex items-center justify-between gap-3 transition-colors"
              :class="i === indiceResaltado ? 'bg-brand-50 dark:bg-brand-900/30' : 'hover:bg-slate-50 dark:hover:bg-slate-800'"
              @mousedown.prevent
              @click="seleccionarResultado(r)"
              @mouseenter="indiceResaltado = i"
            >
              <div class="min-w-0">
                <p class="text-sm font-medium text-slate-800 dark:text-slate-200 line-clamp-2">{{ r.nombre }}</p>
                <p class="text-[11px] text-slate-500 dark:text-slate-400 font-mono-data truncate">
                  {{ r.codigo_barras }}<span v-if="r.marca"> · {{ r.marca }}</span>
                </p>
              </div>
              <div class="text-right shrink-0">
                <p class="text-xs font-mono-data font-bold text-slate-700 dark:text-slate-300">{{ fc(r.precio_venta || 0) }}</p>
                <p v-if="r.precio_costo" class="text-[10px] font-mono-data text-slate-500 dark:text-slate-400">Costo {{ fc(r.precio_costo) }}</p>
              </div>
            </button>
            <button
              v-if="!resultados.length"
              type="button"
              class="w-full px-4 py-3 text-left flex items-center gap-3 hover:bg-slate-50 dark:hover:bg-slate-800"
              @mousedown.prevent
              @click="crearProductoNuevoDesdeBusqueda"
            >
              <i class="fa-solid fa-plus text-brand-600 dark:text-brand-400"></i>
              <span class="min-w-0">
                <span class="block text-sm font-medium text-slate-800 dark:text-slate-200 break-words">Crear "{{ busqueda.trim() }}"</span>
                <span class="block text-[11px] text-slate-500 dark:text-slate-400">No está en el catálogo: se agrega como producto nuevo</span>
              </span>
            </button>
          </div>
        </div>
      </div>

      <!-- Lista de ítems -->
      <div class="px-4 sm:px-6 pb-4">
        <div v-if="nuevaCompra.items.length" class="flex items-center justify-between mb-2 min-h-[28px]">
          <p class="text-xs font-semibold text-slate-500 dark:text-slate-400">
            {{ nuevaCompra.items.length }} {{ nuevaCompra.items.length === 1 ? 'producto' : 'productos' }}
          </p>
          <button
            v-if="nuevaCompra.items.length > 1"
            type="button"
            class="py-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200 transition"
            :title="`Orden: ${sortActual.label}. Clic para cambiar.`"
            @click="ciclarOrden"
          >
            <i :class="['fa-solid', sortActual.icon]"></i>
            {{ sortActual.label }}
          </button>
        </div>

        <TransitionGroup
          v-if="nuevaCompra.items.length"
          name="item-row"
          tag="div"
          class="space-y-2"
          enter-active-class="transition duration-200 ease-out-expo"
          enter-from-class="opacity-0 -translate-y-1"
          enter-to-class="opacity-100 translate-y-0"
          leave-active-class="transition duration-150 ease-in"
          leave-from-class="opacity-100"
          leave-to-class="opacity-0"
          move-class="transition duration-200 ease-out-expo"
        >
          <div
            v-for="item in itemsOrdenados"
            :key="item._key"
            :data-item-key="item._key"
            class="border rounded-xl transition-colors duration-500"
            :class="itemResaltado === item._key
              ? 'bg-brand-50 border-brand-400 dark:bg-brand-900/30 dark:border-brand-500'
              : 'bg-slate-50 dark:bg-slate-800/50 border-slate-200 dark:border-slate-700'"
            @keydown="onItemKeydown($event)"
          >
            <!-- Celular: nombre arriba y los números de a dos. PC: todo en una fila -->
            <div class="relative p-3 pb-2 grid grid-cols-2 gap-x-3 gap-y-2.5 md:grid-cols-[minmax(0,1fr)_132px_104px_116px_104px_32px] md:gap-x-2 md:items-end">
              <div class="col-span-2 md:col-span-1 min-w-0 pr-10 md:pr-0">
                <template v-if="esNuevoProducto(item)">
                  <span class="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-amber-700 dark:text-amber-300">
                    <BaseBadge variant="warning" size="xs">Nuevo</BaseBadge>
                    <span v-if="item.codigo_barras" class="font-mono-data font-normal truncate">{{ item.codigo_barras }}</span>
                  </span>
                  <span class="flex gap-1.5">
                    <input
                      v-model="item.producto"
                      type="text"
                      aria-label="Nombre del producto nuevo"
                      placeholder="Nombre del producto"
                      :class="[CAMPO, 'min-w-0 border-amber-300 dark:border-amber-700']"
                    >
                    <button
                      v-if="item.codigo_barras && item.codigo_barras.length >= 8"
                      type="button"
                      class="shrink-0 w-10 h-10 md:w-9 md:h-9 rounded-lg border border-amber-300 dark:border-amber-700 text-amber-700 dark:text-amber-300 hover:bg-amber-50 dark:hover:bg-amber-900/30 transition disabled:opacity-50"
                      :disabled="item._lookup"
                      aria-label="Buscar los datos en fuentes externas"
                      title="Buscar los datos en fuentes externas"
                      @click="lookupProducto(item)"
                    >
                      <i :class="['fa-solid text-xs', item._lookup ? 'fa-circle-notch fa-spin' : 'fa-magnifying-glass']"></i>
                    </button>
                  </span>
                </template>
                <template v-else>
                  <p class="text-sm font-semibold text-slate-800 dark:text-slate-200 line-clamp-2 break-words">{{ item.producto }}</p>
                  <p class="text-[11px] text-slate-500 dark:text-slate-400 font-mono-data truncate">
                    {{ item.codigo_barras || 'Sin código' }}<span v-if="item.marca"> · {{ item.marca }}</span>
                  </p>
                </template>
              </div>

              <div>
                <span :class="ETIQUETA">Cantidad</span>
                <div class="flex items-center gap-1">
                  <button type="button" aria-label="Restar uno" :class="PASO" @click="cambiarCantidad(item, -1)">−</button>
                  <input
                    :value="item.cantidad"
                    type="number"
                    inputmode="decimal"
                    min="1"
                    step="any"
                    aria-label="Cantidad"
                    :data-qty-key="item._key"
                    :class="[CAMPO, 'min-w-0 !px-1 text-center font-mono-data font-bold border-slate-200 dark:border-slate-700']"
                    @focus="$event.target.select()"
                    @input="onCantidadInput(item, $event)"
                  >
                  <button type="button" aria-label="Sumar uno" :class="PASO" @click="cambiarCantidad(item, 1)">+</button>
                </div>
              </div>

              <label class="block">
                <span :class="ETIQUETA">Costo unitario</span>
                <input
                  v-model.number="item.precio"
                  type="number"
                  inputmode="decimal"
                  min="0"
                  step="0.01"
                  placeholder="0,00"
                  :data-costo-key="item._key"
                  :class="[CAMPO, 'text-right font-mono-data', item.precio ? 'border-slate-200 dark:border-slate-700' : 'border-amber-400 dark:border-amber-600']"
                  @focus="$event.target.select()"
                  @input="item._modo = 'unitario'"
                >
              </label>

              <label class="block" title="Si escribís el subtotal, el costo unitario se calcula solo">
                <span :class="ETIQUETA">Subtotal</span>
                <input
                  :value="subtotalMostrado(item)"
                  type="number"
                  inputmode="decimal"
                  min="0"
                  step="0.01"
                  placeholder="0,00"
                  :class="[CAMPO, 'text-right font-mono-data font-bold', item._modo === 'subtotal' ? 'border-brand-500' : 'border-slate-200 dark:border-slate-700']"
                  @focus="$event.target.select()"
                  @input="onSubtotalInput(item, $event)"
                >
              </label>

              <label class="block">
                <span :class="ETIQUETA">Precio venta</span>
                <input
                  v-model.number="item.precio_venta"
                  type="number"
                  inputmode="decimal"
                  min="0"
                  step="0.01"
                  placeholder="0,00"
                  :class="[CAMPO, 'text-right font-mono-data', esNuevoProducto(item) ? 'border-amber-300 dark:border-amber-700' : 'border-slate-200 dark:border-slate-700']"
                  @focus="$event.target.select()"
                >
              </label>

              <button
                type="button"
                :aria-label="`Quitar ${item.producto || 'producto'}`"
                class="absolute top-1.5 right-1.5 w-10 h-10 md:static md:w-8 md:h-9 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-900/20 transition"
                @click="quitarItem(item)"
              >
                <i class="fa-solid fa-trash text-xs"></i>
              </button>
            </div>

            <!-- Margen, última compra y acceso al resto de los datos -->
            <div :class="esNuevoProducto(item) ? '' : 'md:flex md:items-center md:pb-2'">
              <div class="px-3 pb-2 md:flex-1 md:min-w-0 flex items-center gap-x-3 gap-y-1 text-[11px] text-slate-500 dark:text-slate-400" :class="esNuevoProducto(item) ? '' : 'md:pb-0'">
                <div class="flex-1 min-w-0 flex flex-wrap items-center gap-x-3 gap-y-1">
                  <span
                    v-if="margenItem(item)"
                    class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md font-mono-data font-bold whitespace-nowrap"
                    :class="margenItem(item).ok
                      ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300'
                      : 'bg-rose-100 text-rose-700 dark:bg-rose-900/30 dark:text-rose-300'"
                    :title="`Costo ${fc(item.precio)} · Venta ${fc(item.precio_venta)} · Ganancia por unidad ${fc(margenItem(item).importe)} · Total ${item.cantidad} u: ${fc(margenItem(item).importe * (Number(item.cantidad) || 0))}`"
                  >
                    <i :class="['fa-solid text-[9px]', margenItem(item).ok ? 'fa-arrow-trend-up' : 'fa-arrow-trend-down']"></i>
                    {{ margenItem(item).pct }}% {{ fcMargen(margenItem(item).importe) }}
                  </span>
                  <span v-if="item._fuente">Datos de {{ item._fuente }}</span>
                  <span v-if="ultimaCompra(item)">
                    Últ. compra <span class="font-mono-data font-semibold">{{ fc(ultimaCompra(item).precio_unitario) }}</span>
                    <span
                      v-if="variacionCosto(item)"
                      class="ml-1 font-bold"
                      :class="variacionCosto(item) > 0 ? 'text-rose-600 dark:text-rose-300' : 'text-emerald-600 dark:text-emerald-300'"
                    >{{ variacionCosto(item) > 0 ? '+' : '−' }}{{ Math.abs(variacionCosto(item)) }}%</span>
                    <span v-if="ultimaCompra(item).proveedor"> · {{ ultimaCompra(item).proveedor }}</span>
                  </span>
                </div>
                <button
                  type="button"
                  class="md:hidden shrink-0 min-h-[36px] flex items-center gap-1.5 text-xs font-semibold text-brand-600 dark:text-brand-300"
                  :aria-expanded="detalleAbierto(item)"
                  @click="item._abierto = !detalleAbierto(item)"
                >
                  {{ resumenExtra(item) }}
                  <i :class="['fa-solid fa-chevron-down text-[10px] transition-transform', detalleAbierto(item) ? 'rotate-180' : '']"></i>
                </button>
              </div>

              <!-- Vencimiento, sector y datos del producto nuevo -->
              <div
                class="px-3 pb-3 grid-cols-2 gap-x-3 gap-y-2.5 md:gap-x-2"
                :class="[detalleAbierto(item) ? 'grid' : 'hidden', esNuevoProducto(item) ? 'md:grid md:grid-cols-4' : 'md:flex md:gap-x-4 md:pb-0']"
              >
                <label class="block min-w-0" :class="esNuevoProducto(item) ? '' : EN_LINEA">
                  <span :class="ETIQUETA">Vencimiento</span>
                  <input v-model="item.vencimiento" type="date" :class="[CAMPO, esNuevoProducto(item) ? '' : 'md:w-36', 'min-w-0 border-slate-200 dark:border-slate-700']">
                </label>
                <label class="block min-w-0" :class="esNuevoProducto(item) ? '' : EN_LINEA">
                  <span :class="ETIQUETA">Sector</span>
                  <select :value="item.sector_id ?? ''" :class="[CAMPO, esNuevoProducto(item) ? '' : 'md:w-40', 'min-w-0 border-slate-200 dark:border-slate-700']" @change="onSectorChange(item, $event)">
                    <option value="">Sin sector</option>
                    <option v-for="s in sectores" :key="s.id" :value="s.id">{{ s.nombre }}</option>
                    <option value="nuevo">+ Crear sector…</option>
                  </select>
                </label>
                <template v-if="esNuevoProducto(item)">
                  <label class="block min-w-0">
                    <span :class="ETIQUETA">Marca</span>
                    <input v-model="item.marca" type="text" placeholder="Opcional" :class="[CAMPO, 'min-w-0 border-amber-300 dark:border-amber-700']">
                  </label>
                  <label class="block min-w-0">
                    <span :class="ETIQUETA">Categoría</span>
                    <select v-model="item.categoria_id" :class="[CAMPO, 'min-w-0 border-amber-300 dark:border-amber-700']">
                      <option :value="null">General</option>
                      <option v-for="cat in categorias" :key="cat.id" :value="cat.id">{{ cat.nombre }}</option>
                    </select>
                  </label>
                </template>
              </div>
            </div>

            <div
              v-if="showSectorQuick && sectorQuickItem === item"
              class="mx-3 mb-3 p-2 bg-brand-50 dark:bg-brand-900/20 border border-brand-200 dark:border-brand-800/40 rounded-xl flex items-center gap-2"
              @keydown.stop
            >
              <BaseInput
                id="nuevo-sector-compra"
                v-model="newSectorNombre"
                placeholder="Nombre del sector"
                class="flex-1"
                @enter="quickCreateSector"
              />
              <BaseButton variant="primary" size="sm" @click="quickCreateSector">Crear</BaseButton>
              <BaseButton variant="ghost" size="sm" aria-label="Cerrar" @click="cerrarSectorQuick">
                <i class="fa-solid fa-xmark"></i>
              </BaseButton>
            </div>
          </div>
        </TransitionGroup>

        <div v-else class="p-8 text-center border border-dashed border-slate-200 dark:border-slate-700 rounded-xl">
          <i class="fa-solid fa-box-open text-2xl text-slate-300 dark:text-slate-600 mb-2"></i>
          <p class="text-sm text-slate-500 dark:text-slate-400">Escaneá un código o buscá un producto para empezar</p>
        </div>
      </div>

      <!-- Escáner de cámara -->
      <BaseModal v-model="scannerOpen" title="Escáner de código de barras" size="md" :closeOnOverlay="false">
        <div class="space-y-3">
          <video
            ref="videoEl"
            class="w-full rounded-xl bg-black aspect-video"
            autoplay
            playsinline
            muted
          ></video>
          <p v-if="scannerError" class="text-xs text-red-500 flex items-center gap-1.5">
            <i class="fa-solid fa-circle-exclamation"></i>{{ scannerError }}
          </p>
          <p v-else class="text-xs text-slate-400 text-center">Apuntá al código de barras</p>
          <BaseButton variant="secondary" block @click="closeCamera">Cancelar</BaseButton>
        </div>
      </BaseModal>

      <template #footer>
        <div class="md:flex md:items-center md:gap-4">
          <div class="flex items-center justify-between gap-3 mb-2.5 md:mb-0 md:flex-1 md:justify-start">
            <p class="text-lg font-bold font-mono-data text-slate-900 dark:text-white whitespace-nowrap">
              <span class="text-xs font-semibold font-sans text-slate-500 dark:text-slate-400 mr-1">Total</span>{{ fc(totalCompra) }}
            </p>
            <button
              v-if="itemsSinCosto.length"
              type="button"
              class="px-2 py-1 rounded-md text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300"
              @click="irAlSinCosto"
            >
              <i class="fa-solid fa-triangle-exclamation mr-1"></i>{{ itemsSinCosto.length }} sin costo
            </button>
            <span
              v-else-if="totalMargen"
              class="text-xs font-mono-data font-bold whitespace-nowrap"
              :class="totalMargen.ok ? 'text-emerald-700 dark:text-emerald-300' : 'text-rose-700 dark:text-rose-300'"
              title="Ganancia bruta de la compra (venta − costo), según los precios de venta cargados"
            >
              Ganancia {{ fcMargen(totalMargen.importe) }} ({{ totalMargen.pct }}%)
            </span>
          </div>
          <div class="flex gap-2">
            <BaseButton variant="ghost" class="hidden md:inline-flex" @click="showModalCompra = false">Cancelar</BaseButton>
            <BaseButton
              variant="secondary"
              class="shrink-0"
              :disabled="saving || !hayContenidoBorrador"
              @click="guardarBorradorYCerrar"
            >
              <i class="fa-solid fa-floppy-disk"></i> Borrador
            </BaseButton>
            <BaseButton
              variant="primary"
              class="flex-1 md:flex-none"
              :disabled="saving || !nuevaCompra.items.length"
              @click="guardarCompra"
            >
              <i :class="saving ? 'fa-solid fa-circle-notch animate-spin' : 'fa-solid fa-boxes-packing'"></i>
              {{ saving ? 'Guardando...' : 'Guardar y Recibir' }}
            </BaseButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <BaseModal v-model="showReceiveModal" :title="'Recibir Mercadería — ' + receiveTarget?.numero_orden" size="2xl">
      <div class="space-y-5">
        <div class="p-3 bg-brand-50 dark:bg-brand-900/20 border border-brand-200 dark:border-brand-800/40 rounded-xl text-xs text-brand-700 dark:text-brand-300 flex items-start gap-2">
          <i class="fa-solid fa-circle-info mt-0.5"></i>
          <span>Cada producto se ingresa como un <strong>lote</strong>. Si tiene vencimiento, completalo para que se aplique el despacho FEFO (los más viejos primero).</span>
        </div>

        <BaseTable
          :columns="[
            { key: 'producto', label: 'Producto' },
            { key: 'cantidad', label: 'Pedido', align: 'center', width: 'w-20' },
            { key: 'cantidad_recibida', label: 'Recibido', align: 'center', width: 'w-20' },
            { key: 'pendiente', label: 'Pendiente', align: 'center', width: 'w-20' },
            { key: 'recibir', label: 'Recibir ahora', align: 'center', width: 'w-28' },
            { key: 'vencimiento', label: 'Vencimiento', align: 'center', width: 'w-44' }
          ]"
          :rows="receiveTarget?.items || []"
          compact
        >
          <template #producto="{ row }">
            <span class="text-xs text-slate-700 font-medium">{{ row.producto }}</span>
          </template>
          <template #cantidad="{ row }">
            <span class="text-xs font-mono-data text-slate-700">{{ row.cantidad }}</span>
          </template>
          <template #cantidad_recibida="{ row }">
            <span class="text-xs font-mono-data text-slate-700">{{ row.cantidad_recibida || 0 }}</span>
          </template>
          <template #pendiente="{ row }">
            <span class="text-xs font-mono-data font-bold text-slate-700">{{ row.cantidad - (row.cantidad_recibida || 0) }}</span>
          </template>
          <template #recibir="{ row }">
            <BaseInput
              :model-value="receiveCantidades[row.id]"
              type="number"
              placeholder="0"
              size="sm"
              input-class="w-20 text-center font-mono-data"
              @update:modelValue="receiveCantidades[row.id] = Number($event)"
            />
          </template>
          <template #vencimiento="{ row }">
            <BaseInput
              :model-value="receiveVencimientos[row.id] || ''"
              type="date"
              size="sm"
              input-class="text-center"
              @update:modelValue="receiveVencimientos[row.id] = $event"
            />
          </template>
        </BaseTable>

        <div class="flex gap-2 pt-2">
          <BaseButton variant="secondary" class="flex-1" @click="showReceiveModal = false">
            Cancelar
          </BaseButton>
          <BaseButton variant="primary" class="flex-1" :disabled="receiving" @click="confirmarRecepcion">
            <i :class="receiving ? 'fa-solid fa-circle-notch animate-spin' : 'fa-solid fa-check'"></i>
            {{ receiving ? 'Confirmando...' : 'Confirmar Recepción' }}
          </BaseButton>
        </div>
      </div>
    </BaseModal>

    <!-- Modal Ver/Agregar Comentarios -->
    <BaseModal v-model="showVerComentario" :title="`Comentarios — ${verComentarioTarget?.numero_orden || ''}`" size="md">
      <div class="space-y-4">
        <div v-if="verComentarioTarget?.notas" class="bg-slate-50 dark:bg-slate-800 rounded-lg p-3 text-xs text-slate-700 dark:text-slate-300 whitespace-pre-wrap max-h-48 overflow-y-auto border border-slate-200 dark:border-slate-700">
          {{ verComentarioTarget.notas }}
        </div>
        <p v-else class="text-sm text-slate-400 text-center py-4">Sin comentarios</p>
        <hr class="border-slate-200 dark:border-slate-700" />
        <div class="space-y-2">
          <label class="text-[10px] uppercase tracking-wider text-slate-400 font-semibold block">Agregar comentario</label>
          <textarea
            v-model="comentarioTexto"
            rows="3"
            placeholder="Escribí un comentario..."
            class="w-full px-3 py-2 text-sm bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none resize-none transition"
          ></textarea>
        </div>
        <div class="flex gap-2">
          <BaseButton variant="secondary" class="flex-1" @click="showVerComentario = false">Cerrar</BaseButton>
          <BaseButton variant="primary" class="flex-1" :disabled="savingComentario || !comentarioTexto.trim()" @click="guardarComentario">
            <i :class="savingComentario ? 'fa-solid fa-circle-notch animate-spin' : 'fa-solid fa-paper-plane'"></i>
            {{ savingComentario ? 'Guardando...' : 'Agregar' }}
          </BaseButton>
        </div>
      </div>
    </BaseModal>

    <!-- Modal Detalle de Compra -->
    <BaseModal v-model="showDetailModal" :title="`Detalle — ${detailCompra?.numero || ''}`" size="3xl">
      <div v-if="loadingDetail" class="flex items-center justify-center py-16">
        <i class="fa-solid fa-circle-notch animate-spin text-2xl text-brand-500"></i>
      </div>
      <div v-else-if="detailCompra" class="space-y-5">
        <!-- Header info -->
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div class="bg-slate-50 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-100 dark:border-slate-800">
            <div class="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-1">Proveedor</div>
            <div class="text-sm font-medium text-slate-900 dark:text-white truncate">{{ detailCompra.proveedor_nombre || '—' }}</div>
          </div>
          <div class="bg-slate-50 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-100 dark:border-slate-800">
            <div class="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-1">Fecha</div>
            <div class="text-sm font-mono-data text-slate-700 dark:text-slate-300">{{ formatFecha(detailCompra.fecha) }}</div>
          </div>
          <div class="bg-slate-50 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-100 dark:border-slate-800">
            <div class="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-1">Estado</div>
            <BaseBadge :variant="estadoBadgeVariant(detailCompra.estado)" size="sm">{{ detailCompra.estado }}</BaseBadge>
          </div>
          <div class="bg-slate-50 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-100 dark:border-slate-800">
            <div class="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-1">Total</div>
            <div class="text-sm font-mono-data font-bold text-brand-600">{{ fc(detailCompra.total) }}</div>
          </div>
        </div>

        <!-- Items -->
        <div>
          <h4 class="text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide mb-2">
            Productos ({{ detailCompra.items?.length || 0 }})
          </h4>
          <div class="overflow-x-auto -mx-5 px-5">
            <table class="w-full text-sm">
              <thead>
                <tr class="text-left text-xs border-b border-slate-200 dark:border-slate-700 text-slate-400">
                  <th class="py-2 pr-3 font-medium">Producto</th>
                  <th class="py-2 px-3 font-medium text-center">Ped.</th>
                  <th class="py-2 px-3 font-medium text-center">Rec.</th>
                  <th class="py-2 px-3 font-medium text-right">$ Unit.</th>
                  <th class="py-2 pl-3 font-medium text-right">Subtotal</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in detailCompra.items" :key="item.id"
                    class="border-b border-slate-100 dark:border-slate-800 last:border-0">
                  <td class="py-2 pr-3 text-slate-900 dark:text-white">{{ item.producto_nombre }}</td>
                  <td class="py-2 px-3 text-center font-mono-data text-slate-600 dark:text-slate-400">{{ item.cantidad }}</td>
                  <td class="py-2 px-3 text-center font-mono-data font-semibold"
                      :class="(item.cantidad_recibida || 0) >= item.cantidad ? 'text-emerald-600' : 'text-amber-600'">
                    {{ item.cantidad_recibida || 0 }}
                  </td>
                  <td class="py-2 px-3 text-right font-mono-data text-slate-600 dark:text-slate-400">{{ fc(item.precio_unitario) }}</td>
                  <td class="py-2 pl-3 text-right font-mono-data font-semibold text-slate-900 dark:text-white">{{ fc(item.subtotal) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Totales -->
        <div class="flex justify-end">
          <div class="bg-slate-50 dark:bg-slate-800/50 rounded-xl p-4 border border-slate-100 dark:border-slate-800 space-y-1.5 min-w-[220px]">
            <div class="flex justify-between text-sm text-slate-500 dark:text-slate-400">
              <span>Subtotal</span>
              <span class="font-mono-data">{{ fc(detailCompra.subtotal) }}</span>
            </div>
            <div class="flex justify-between text-sm text-slate-500 dark:text-slate-400">
              <span>IVA</span>
              <span class="font-mono-data">{{ fc(detailCompra.iva) }}</span>
            </div>
            <div class="flex justify-between text-sm font-bold text-slate-900 dark:text-white pt-1.5 border-t border-slate-200 dark:border-slate-700">
              <span>Total</span>
              <span class="font-mono-data text-brand-600">{{ fc(detailCompra.total) }}</span>
            </div>
          </div>
        </div>

        <!-- Notas -->
        <div v-if="detailCompra.notas" class="bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800/40 rounded-xl p-3">
          <div class="text-[10px] uppercase tracking-wider text-amber-600 dark:text-amber-400 font-semibold mb-1">Notas</div>
          <div class="text-xs text-amber-800 dark:text-amber-300 whitespace-pre-wrap">{{ detailCompra.notas }}</div>
        </div>
      </div>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick, watch, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toasts'
import { useCajaStore } from '@/stores/caja'
import api from '@/services/api'
import { formatCurrency as fc, formatDateShort, formatDateTime } from '@/composables/useUtils'
import { useFeedbackPos } from '@/composables/pos/useFeedbackPos'
import { useBarcodeScanner } from '@/composables/useBarcodeScanner'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseSelect from '@/components/ui/BaseSelect.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseTable from '@/components/ui/BaseTable.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'

const auth = useAuthStore()
const toast = useToastStore()
const cajaStore = useCajaStore()
const route = useRoute()
const router = useRouter()

const proveedores = ref([])
const productosCatalogo = ref([])
const categorias = ref([])
const sectores = ref([])
const showSectorQuick = ref(false)
const newSectorNombre = ref('')
const sectorQuickItem = ref(null)
let _itemCounter = 0

const compras = ref([])
const cargandoCompras = ref(true)
const errorCompras = ref('')

const showModalCompra = ref(false)
const showReceiveModal = ref(false)
const syncing = ref(false)
const receiving = ref(false)
const saving = ref(false)
const receiveTarget = ref(null)
const receiveCantidades = reactive({})
const receiveVencimientos = reactive({})
const showVerComentario = ref(false)
const verComentarioTarget = ref(null)
const comentarioTexto = ref('')
const savingComentario = ref(false)

const showDetailModal = ref(false)
const detailCompra = ref(null)
const loadingDetail = ref(false)

const nuevaCompra = reactive({
  proveedor_id: null,
  notas: '',
  items: [],
  pagar_con_caja: false,
  medio_pago_caja: 'efectivo',
})
const errorProveedor = ref('')

// 16 px en el celular: con menos, iOS hace zoom al tocar el campo.
const CAMPO = 'w-full h-10 md:h-9 px-2.5 md:px-2 text-[16px] md:text-sm bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 border rounded-lg outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition'
const ETIQUETA = 'block mb-1 text-[11px] font-semibold text-slate-500 dark:text-slate-400'
const EN_LINEA = 'md:flex md:items-center md:gap-1.5 md:[&>span]:mb-0'
const PASO = 'shrink-0 w-10 h-10 md:w-8 md:h-9 rounded-lg text-lg md:text-base bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 active:scale-95 transition'

const cabeceraRef = ref(null)
const panelAbierto = ref(null)
const opcionales = computed(() => [
  {
    id: 'pago', icono: 'fa-cash-register', activo: nuevaCompra.pagar_con_caja && cajaAbierta.value,
    texto: nuevaCompra.pagar_con_caja && cajaAbierta.value ? 'Paga la caja' : 'Pago con caja',
  },
  { id: 'ticket', icono: 'fa-receipt', activo: false, texto: 'Ticket IA' },
  { id: 'notas', icono: 'fa-pen', activo: !!nuevaCompra.notas.trim(), texto: 'Notas' },
])

// Alta rápida de proveedor sin salir de la compra: si el proveedor no está en
// la lista, obligar a ir a Proveedores a crearlo pierde la carga a medio hacer.
const showProvQuick = ref(false)
const newProvNombre = ref('')
const newProvCelular = ref('')
const creandoProveedor = ref(false)

const cajaAbierta = computed(() => !!cajaStore.abierta)

const mediosPagoCaja = [
  { value: 'efectivo', label: 'Efectivo (cajón)' },
  { value: 'debito', label: 'Débito' },
  { value: 'credito', label: 'Crédito' },
  { value: 'transferencia', label: 'Transferencia' },
  { value: 'smartpoint', label: 'SmartPoint' },
  { value: 'mercadopago_qr', label: 'QR MercadoPago' },
  { value: 'mercadopago_pos', label: 'POS MercadoPago' },
  { value: 'qr_interop', label: 'QR BCRA' },
]

async function quickCreateProveedor() {
  const nombre = newProvNombre.value.trim()
  if (!nombre) {
    toast.warning('Escribí el nombre del proveedor')
    return
  }
  creandoProveedor.value = true
  try {
    const resp = await api.post('/api/proveedores', {
      nombre,
      telefono: newProvCelular.value.trim() || undefined,
    })
    // El backend devuelve el proveedor creado: se elige solo, que es el motivo
    // por el que se abrió el formulario.
    if (resp?.id) {
      await fetchProveedores()
      nuevaCompra.proveedor_id = resp.id
      errorProveedor.value = ''
    }
    newProvNombre.value = ''
    newProvCelular.value = ''
    showProvQuick.value = false
    toast.success(`Proveedor "${nombre}" creado`)
  } catch (e) {
    toast.error(e?.data?.detail || e?.message || 'No se pudo crear el proveedor')
  } finally {
    creandoProveedor.value = false
  }
}

const BORRADOR_KEY = 'compras_borrador_v1'
const borradorInfo = ref(false)
const borradorRestaurado = ref(false)
const borradorHora = ref('')
const confirmarDescarte = ref(false)
let _borradorTimer = null

const hayContenidoBorrador = computed(() =>
  nuevaCompra.items.length > 0 || !!nuevaCompra.proveedor_id || !!(nuevaCompra.notas || '').trim()
)

function leerBorrador() {
  try {
    const raw = localStorage.getItem(BORRADOR_KEY)
    if (!raw) return null
    const d = JSON.parse(raw)
    if (!d || !Array.isArray(d.items)) return null
    return d
  } catch {
    return null
  }
}

function escribirBorrador() {
  try {
    if (!hayContenidoBorrador.value) {
      localStorage.removeItem(BORRADOR_KEY)
      borradorInfo.value = false
      return
    }
    const guardadoEn = new Date().toISOString()
    localStorage.setItem(BORRADOR_KEY, JSON.stringify({
      proveedor_id: nuevaCompra.proveedor_id,
      notas: nuevaCompra.notas,
      items: nuevaCompra.items.map(i => ({ ...i, _lookup: false })),
      guardadoEn,
    }))
    borradorInfo.value = true
    borradorHora.value = new Date(guardadoEn).toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit' })
  } catch {
    toast.error('No se pudo guardar el borrador en este navegador')
  }
}

function borrarBorrador() {
  clearTimeout(_borradorTimer)
  try { localStorage.removeItem(BORRADOR_KEY) } catch { }
  borradorInfo.value = false
  borradorRestaurado.value = false
  confirmarDescarte.value = false
  borradorHora.value = ''
}

function descartarBorrador() {
  borrarBorrador()
  nuevaCompra.proveedor_id = null
  nuevaCompra.notas = ''
  nuevaCompra.items = []
  nuevaCompra.pagar_con_caja = false
  toast.info('Borrador descartado')
}

function guardarBorradorYCerrar() {
  clearTimeout(_borradorTimer)
  escribirBorrador()
  toast.success(`Borrador guardado (${nuevaCompra.items.length} ítem${nuevaCompra.items.length === 1 ? '' : 's'})`)
  showModalCompra.value = false
}

watch(nuevaCompra, () => {
  if (!showModalCompra.value) return
  clearTimeout(_borradorTimer)
  _borradorTimer = setTimeout(escribirBorrador, 600)
}, { deep: true })

function redondear2(n) {
  return Math.round((Number(n) + Number.EPSILON) * 100) / 100
}

function subtotalMostrado(item) {
  if (item._modo === 'subtotal') return item._subtotal ?? ''
  const t = (Number(item.cantidad) || 0) * (Number(item.precio) || 0)
  return t ? redondear2(t) : ''
}

function recalcularPrecioDesdeSubtotal(item) {
  const cant = Number(item.cantidad) || 0
  const sub = Number(item._subtotal) || 0
  item.precio = cant > 0 ? sub / cant : 0
}

function margenItem(item) {
  const costo = Number(item.precio) || 0
  const venta = Number(item.precio_venta) || 0
  if (costo <= 0 || venta <= 0) return null
  const importe = redondear2(venta - costo)
  return {
    importe,
    pct: Math.round((importe / venta) * 100),
    ok: importe >= 0,
  }
}

function fcMargen(n) {
  return `${n >= 0 ? '+' : '−'}${fc(Math.abs(n))}`
}

const totalMargen = computed(() => {
  let importe = 0
  let venta = 0
  for (const i of nuevaCompra.items) {
    const m = margenItem(i)
    if (!m) continue
    const cant = Number(i.cantidad) || 0
    importe += m.importe * cant
    venta += (Number(i.precio_venta) || 0) * cant
  }
  if (!venta) return null
  return { importe: redondear2(importe), pct: Math.round((importe / venta) * 100), ok: importe >= 0 }
})

function onSubtotalInput(item, e) {
  const v = e.target.value
  item._modo = 'subtotal'
  item._subtotal = v === '' ? '' : Number(v)
  recalcularPrecioDesdeSubtotal(item)
}

function onCantidadInput(item, e) {
  item.cantidad = Number(e.target.value) || 0
  if (item._modo === 'subtotal') recalcularPrecioDesdeSubtotal(item)
}

// --- Pegar ticket de proveedor y parsear con IA ---
const ticketTexto = ref('')
const ticketParsing = ref(false)
const ticketNoReconocidos = ref([])

async function parsearTicket() {
  const texto = ticketTexto.value.trim()
  if (!texto) {
    toast.warning('Pegá el texto del ticket primero')
    return
  }
  ticketParsing.value = true
  ticketNoReconocidos.value = []
  try {
    const res = await api.post('/api/ia/parsear-ticket', { texto })
    const items = res?.items || res?.data?.items || []
    const noRec = res?.no_reconocidos || res?.data?.no_reconocidos || []
    ticketNoReconocidos.value = noRec
    let agregados = 0
    for (const it of items) {
      const existente = nuevaCompra.items.find(
        (x) => it.codigo_barras && x.codigo_barras === it.codigo_barras
      )
      if (existente) {
        existente.cantidad = it.cantidad || existente.cantidad
        existente.precio = it.precio_unitario || existente.precio
      } else {
        const prod = productosCatalogo.value.find(
          (p) => it.codigo_barras && p.codigo_barras === it.codigo_barras
        )
        if (prod) {
          agregarItemDesdeProducto(prod)
          const ultimo = nuevaCompra.items[nuevaCompra.items.length - 1]
          if (ultimo) {
            ultimo.cantidad = it.cantidad || ultimo.cantidad
            ultimo.precio = it.precio_unitario || ultimo.precio
          }
        } else {
          const item = _nuevoItem(it.nombre || '', it.codigo_barras || '', it.cantidad || 1, it.precio_unitario || 0)
          nuevaCompra.items.push(item)
        }
      }
      agregados++
    }
    if (agregados) toast.success(`${agregados} artículo(s) detectado(s)`)
    else toast.info('No se detectaron artículos')
  } catch (e) {
    toast.error(e?.response?.data?.detail || e?.message || 'No se pudo analizar el ticket')
  } finally {
    ticketParsing.value = false
  }
}

// --- Búsqueda de productos ---
const busqueda = ref('')
const resultados = ref([])
const dropdownAbierto = ref(false)
const busquedaWrapRef = ref(null)
const indiceResaltado = ref(0)
const busquedaInputRef = ref(null)
let _debounceTimer = null

// --- Escáner de cámara ---
const feedback = useFeedbackPos()
const { scannerOpen, scannerError, videoEl, openScanner, closeCamera } = useBarcodeScanner({
  continuous: false,
  onDetect: async (raw) => {
    const local = productosCatalogo.value.find(p => p.codigo_barras === raw)
    if (local) {
      feedback.avisarAgregado()
      mostrarItem(agregarItemDesdeProducto(local))
      toast.success(`Agregado: ${local.nombre}`)
    } else {
      feedback.avisarFalta()
      busqueda.value = raw
      buscarProductos(raw)
      if (!resultados.value.length) {
        crearProductoNuevoDesdeBusqueda()
        toast.warning('Código no encontrado. Completá los datos del producto nuevo.')
      }
    }
    enfocarBuscador()
  },
})

// El sonido solo se habilita dentro de un toque del usuario.
function abrirEscaner() {
  feedback.prepararSonido()
  openScanner()
}

function _nuevoItem(producto = '', codigo_barras = '', cantidad = 1, precio = 0) {
  _itemCounter++
  return {
    _key: `item-${_itemCounter}-${Date.now()}`,
    _productoId: null,
    _lookup: false,
    _fuente: null,
    producto,
    codigo_barras,
    cantidad,
    precio,
    _modo: 'unitario',
    _subtotal: '',
    marca: '',
    precio_venta: 0,
    vencimiento: '',
    categoria_id: null,
    sector_id: null,
  }
}

function esNuevoProducto(item) {
  if (!item) return false
  const nombre = (item.producto || '').trim().toLowerCase()
  const code = (item.codigo_barras || '').trim()
  const existe = productosCatalogo.value.some(p =>
    (code && p.codigo_barras === code) ||
    (nombre && p.nombre && p.nombre.toLowerCase() === nombre)
  )
  return !existe && (!!nombre || !!code)
}

const totalCompra = computed(() =>
  nuevaCompra.items.reduce((sum, i) => sum + ((Number(i.cantidad) || 0) * (Number(i.precio) || 0)), 0)
)

// --- Ordenamiento de ítems ---
const sortMode = ref('nuevos')
const sortOptions = [
  { key: 'nuevos', label: 'Últimos cargados', icon: 'fa-arrow-down-short-wide' },
  { key: 'antiguos', label: 'Primeros cargados', icon: 'fa-arrow-up-short-wide' },
  { key: 'az', label: 'Alfabético A-Z', icon: 'fa-arrow-down-a-z' },
  { key: 'za', label: 'Alfabético Z-A', icon: 'fa-arrow-up-z-a' },
  { key: 'precio', label: 'Precio', icon: 'fa-dollar-sign' },
]
const sortActual = computed(() => sortOptions.find(o => o.key === sortMode.value) || sortOptions[0])

const itemsOrdenados = computed(() => {
  const arr = [...nuevaCompra.items]
  switch (sortMode.value) {
    case 'antiguos': return arr
    case 'az': return arr.sort((a, b) => (a.producto || '').localeCompare(b.producto || '', 'es'))
    case 'za': return arr.sort((a, b) => (b.producto || '').localeCompare(a.producto || '', 'es'))
    case 'precio': return arr.sort((a, b) => (Number(b.precio) || 0) - (Number(a.precio) || 0))
    case 'nuevos':
    default: return arr.reverse()
  }
})

function ciclarOrden() {
  const i = sortOptions.findIndex(o => o.key === sortMode.value)
  sortMode.value = sortOptions[(i + 1) % sortOptions.length].key
}

onMounted(async () => {
  document.addEventListener('pointerdown', onPointerDownFueraBusqueda, true)
  borradorInfo.value = !!leerBorrador()
  await Promise.all([fetchCompras(), fetchProveedores(), fetchProductosCatalogo(), fetchCategorias(), fetchSectores()])
  // Saber si la caja está abierta antes de ofrecer pagar la mercadería con ella.
  await cajaStore.fetchEstado()
  const detalleId = route.query.detalle
  if (detalleId) {
    const compra = compras.value.find(c => c.id === Number(detalleId))
    if (compra) openDetailModal(compra)
    router.replace({ query: {} })
  }
})

onUnmounted(() => {
  document.removeEventListener('pointerdown', onPointerDownFueraBusqueda, true)
  clearTimeout(_debounceTimer)
  clearTimeout(_borradorTimer)
  clearTimeout(_resaltadoTimer)
  closeCamera()
})

async function fetchCompras() {
  cargandoCompras.value = true
  errorCompras.value = ''
  try {
    const data = await api.get('/api/compras')
    if (data && data.length) {
      compras.value = data.map(c => {
        const items = (c.items || []).map(i => ({
          id: i.id,
          producto: i.producto_nombre || '',
          cantidad: i.cantidad || 0,
          cantidad_recibida: i.cantidad_recibida || 0,
          precio: i.precio_unitario || 0,
          subtotal: i.subtotal || 0,
        }))
        const total_cantidad = items.reduce((s, i) => s + i.cantidad, 0)
        const total_pendiente = items.reduce((s, i) => s + Math.max(0, i.cantidad - (i.cantidad_recibida || 0)), 0)
        return {
          id: c.id,
          numero_orden: c.numero,
          proveedor: c.proveedor_nombre || '',
          proveedor_telefono: c.proveedor_telefono || '',
          total: c.total || 0,
          estado: c.estado || '',
          fecha: c.fecha ? formatDateShort(c.fecha) : '',
          fecha_hora: c.fecha ? formatDateTime(c.fecha) : '',
          notas: c.notas || '',
          total_cantidad,
          total_pendiente,
          items,
        }
      })
    }
  } catch {
    errorCompras.value = 'No se pudieron traer las órdenes de compra.'
  }
  cargandoCompras.value = false
}

async function fetchProveedores() {
  try {
    const data = await api.get('/api/proveedores?page_size=200')
    if (data && data.length) proveedores.value = data
  } catch { /* fallback to mock */ }
}

async function fetchProductosCatalogo() {
  try {
    const data = await api.get('/api/productos?page_size=100000')
    if (data && data.length) productosCatalogo.value = data
  } catch { /* fallback to mock */ }
}

async function fetchCategorias() {
  try {
    const data = await api.get('/api/categorias')
    if (data && data.length) categorias.value = data
  } catch { /* fallback to mock */ }
}

async function fetchSectores() {
  try {
    const data = await api.get('/api/sectores')
    if (Array.isArray(data)) sectores.value = data
  } catch { /* sin red: se queda con lo cargado */ }
}

async function quickCreateSector() {
  const nombre = newSectorNombre.value.trim()
  if (!nombre) return
  try {
    const resp = await api.post('/api/sectores', { nombre })
    if (resp && resp.id) {
      const ya_esta = sectores.value.some(s => s.id === resp.id)
      if (!ya_esta) sectores.value = [...sectores.value, resp]
      const destino = sectorQuickItem.value
      if (destino && nuevaCompra.items.includes(destino)) destino.sector_id = resp.id
      toast.success(`Sector "${resp.nombre}" creado`)
    }
  } catch (e) {
    toast.error(e.message || 'Error al crear sector')
  }
  cerrarSectorQuick()
}

function onSectorChange(item, e) {
  if (e.target.value === 'nuevo') {
    e.target.value = item.sector_id ?? ''
    abrirSectorQuick(item)
    return
  }
  item.sector_id = Number(e.target.value) || null
}

function abrirSectorQuick(item) {
  sectorQuickItem.value = item
  showSectorQuick.value = true
  nextTick(() => document.getElementById('nuevo-sector-compra')?.focus())
}

function cerrarSectorQuick() {
  showSectorQuick.value = false
  sectorQuickItem.value = null
  newSectorNombre.value = ''
}

async function syncData() {
  syncing.value = true
  try {
  await Promise.all([fetchCompras(), fetchProveedores(), fetchProductosCatalogo(), fetchCategorias(), fetchSectores()])
    toast.success('Datos sincronizados')
  } catch {
    toast.warning('Error al sincronizar')
  } finally {
    syncing.value = false
  }
}

function estadoCompraClass(estado) {
  const map = {
    'pendiente': 'bg-amber-50 text-amber-700',
    'parcial': 'bg-blue-50 text-blue-700',
    'recibida': 'bg-emerald-50 text-emerald-700',
    'anulada': 'bg-rose-50 text-rose-700',
  }
  return map[estado] || 'bg-slate-50 text-slate-600'
}

function estadoBadgeVariant(estado) {
  const map = {
    'pendiente': 'warning',
    'parcial': 'info',
    'recibida': 'success',
    'anulada': 'danger',
  }
  return map[estado] || 'default'
}

function formatFecha(fechaStr) {
  return formatDateShort(fechaStr)
}

async function openDetailModal(compra) {
  loadingDetail.value = true
  detailCompra.value = null
  showDetailModal.value = true
  try {
    const data = await api.get(`/api/compras/${compra.id}`)
    if (data) detailCompra.value = data
  } catch (e) {
    toast.error('Error al cargar el detalle: ' + (e?.message || ''))
    showDetailModal.value = false
  } finally {
    loadingDetail.value = false
  }
}

function abrirModalNuevaCompra() {
  const borrador = leerBorrador()
  nuevaCompra.proveedor_id = borrador?.proveedor_id || null
  nuevaCompra.notas = borrador?.notas || ''
  nuevaCompra.items = borrador ? borrador.items.map(i => ({ ...i, _lookup: false })) : []
  borradorRestaurado.value = !!borrador
  confirmarDescarte.value = false
  borradorHora.value = borrador?.guardadoEn
    ? new Date(borrador.guardadoEn).toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit' })
    : ''
  errorProveedor.value = ''
  busqueda.value = ''
  resultados.value = []
  dropdownAbierto.value = false
  panelAbierto.value = null
  showProvQuick.value = false
  cerrarSectorQuick()
  nuevaCompra.items.forEach(fetchUltimoCompra)
  showModalCompra.value = true
  // BaseModal enfoca su primer botón al abrir; el buscador va después.
  nextTick(enfocarBuscador)
}

function onProveedorChange(val) {
  nuevaCompra.proveedor_id = Number(val)
  if (nuevaCompra.proveedor_id) errorProveedor.value = ''
}

// --- Búsqueda de productos ---
function onBusquedaInput() {
  clearTimeout(_debounceTimer)
  if (busqueda.value.trim().length < 2) {
    resultados.value = []
    dropdownAbierto.value = false
    return
  }
  _debounceTimer = setTimeout(() => buscarProductos(busqueda.value), 150)
}

const norm = (s) => (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

function buscarProductos(q) {
  const query = norm(q.trim())
  if (!query) { resultados.value = []; dropdownAbierto.value = false; return }
  const scored = []
  for (const p of productosCatalogo.value) {
    const nombre = norm(p.nombre)
    const barcode = norm(p.codigo_barras)
    let score = -1
    if (barcode === query) score = 0
    else if (nombre === query) score = 1
    else if (nombre.startsWith(query)) score = 2
    else if (nombre.includes(query) || barcode.includes(query)) score = 3
    if (score >= 0) scored.push({ p, score })
  }
  scored.sort((a, b) => a.score - b.score || a.p.nombre.localeCompare(b.p.nombre))
  resultados.value = scored.slice(0, 20).map(s => s.p)
  indiceResaltado.value = 0
  dropdownAbierto.value = true
}

function onBusquedaFocus() {
  if (busqueda.value.trim().length >= 2) buscarProductos(busqueda.value)
}

// Cierra las sugerencias solo si el clic/tap fue fuera del buscador y su lista.
// Antes se cerraba con el blur del input: al tocar la lista para deslizarla el
// input perdía foco y el desplegable desaparecía antes de llegar al final.
function onPointerDownFueraBusqueda(e) {
  if (!dropdownAbierto.value) return
  if (busquedaWrapRef.value?.contains(e.target)) return
  dropdownAbierto.value = false
}

function onBusquedaKeydown(e) {
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    indiceResaltado.value = Math.min(indiceResaltado.value + 1, resultados.value.length - 1)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    indiceResaltado.value = Math.max(indiceResaltado.value - 1, 0)
  } else if (e.key === 'Enter') {
    e.preventDefault()
    // Búsqueda síncrona: el escáner USB escribe y da Enter más rápido
    // que el debounce, así que forzamos la búsqueda antes de decidir.
    if (busqueda.value.trim().length >= 2) {
      buscarProductos(busqueda.value)
    }
    if (resultados.value.length) {
      seleccionarResultado(resultados.value[indiceResaltado.value])
    } else if (busqueda.value.trim()) {
      crearProductoNuevoDesdeBusqueda()
    }
  } else if (e.key === 'Escape') {
    dropdownAbierto.value = false
  }
}

function seleccionarResultado(prod) {
  const item = agregarItemDesdeProducto(prod)
  busqueda.value = ''
  resultados.value = []
  dropdownAbierto.value = false
  if (item) {
    mostrarItem(item)
    focoEnProducto(item)
  }
}

function crearProductoNuevoDesdeBusqueda() {
  const texto = busqueda.value.trim()
  if (!texto) return
  const esCodigo = /^\d{8,14}$/.test(texto)
  const item = _nuevoItem(esCodigo ? texto : texto, esCodigo ? texto : '')
  nuevaCompra.items.push(item)
  busqueda.value = ''
  resultados.value = []
  dropdownAbierto.value = false
  if (esCodigo) {
    // Producto nuevo con código: lookup en background, foco vuelve al
    // buscador para seguir escaneando mientras busca.
    lookupProducto(item)
    mostrarItem(item)
    enfocarBuscador()
  } else {
    // Sin código (nombre tipeado): entra al producto para completar datos.
    focoEnProducto(item)
  }
}

function limpiarBusqueda() {
  busqueda.value = ''
  resultados.value = []
  dropdownAbierto.value = false
}

// En PC el lector USB escribe donde esté el foco. En el celular enfocar abre el
// teclado y tapa media pantalla, así que ahí se cierra.
function enfocarBuscador() {
  nextTick(() => {
    if (window.matchMedia('(pointer: coarse) and (max-width: 767px)').matches) document.activeElement?.blur()
    else busquedaInputRef.value?.focus()
  })
}

const itemResaltado = ref(null)
let _resaltadoTimer = null

function mostrarItem(item) {
  if (!item) return
  itemResaltado.value = item._key
  clearTimeout(_resaltadoTimer)
  _resaltadoTimer = setTimeout(() => { itemResaltado.value = null }, 1200)
  nextTick(() => document.querySelector(`[data-item-key="${item._key}"]`)?.scrollIntoView({ block: 'center' }))
}

const itemsSinCosto = computed(() => itemsOrdenados.value.filter(i => !Number(i.precio)))

function irAlSinCosto() {
  const item = itemsSinCosto.value[0]
  mostrarItem(item)
  nextTick(() => document.querySelector(`[data-costo-key="${item._key}"]`)?.focus({ preventScroll: true }))
}

function detalleAbierto(item) {
  return item._abierto ?? esNuevoProducto(item)
}

function resumenExtra(item) {
  const partes = []
  if (item.vencimiento) partes.push(`Vence ${item.vencimiento.split('-').reverse().slice(0, 2).join('/')}`)
  const sector = sectores.value.find(s => s.id === item.sector_id)
  if (sector) partes.push(sector.nombre)
  return partes.join(' · ') || (esNuevoProducto(item) ? 'Más datos' : 'Vencimiento y sector')
}

function focoEnProducto(item) {
  nextTick(() => {
    const el = document.querySelector(`[data-qty-key="${item._key}"]`)
    el?.focus({ preventScroll: true })
    el?.select()
  })
}

// --- Items ---
function agregarItemDesdeProducto(prod) {
  const existente = nuevaCompra.items.find(i => i.codigo_barras && i.codigo_barras === prod.codigo_barras)
  if (existente) {
    existente.cantidad = (Number(existente.cantidad) || 0) + 1
    return existente
  }
  const item = _nuevoItem(prod.nombre, prod.codigo_barras || '')
  item._productoId = prod.id || null
  item.precio = prod.precio_costo || prod.precio_referencia || 0
  item.precio_venta = prod.precio_venta || 0
  item.marca = prod.marca || ''
  item.sector_id = prod.sector_id || null
  nuevaCompra.items.push(item)
  if (item._productoId) fetchUltimoCompra(item)
  return item
}

function cambiarCantidad(item, delta) {
  item.cantidad = Math.max(1, (Number(item.cantidad) || 0) + delta)
  if (item._modo === 'subtotal') recalcularPrecioDesdeSubtotal(item)
}

// --- Última compra (bajo demanda al expandir fila) ---
const ultimoCompraCache = reactive({})

function ultimaCompra(item) {
  return item._productoId ? ultimoCompraCache[item._productoId] : null
}

function variacionCosto(item) {
  const antes = Number(ultimaCompra(item)?.precio_unitario) || 0
  const ahora = Number(item.precio) || 0
  return antes && ahora ? Math.round((ahora / antes - 1) * 100) : 0
}

async function fetchUltimoCompra(item) {
  if (!item._productoId || ultimoCompraCache[item._productoId] !== undefined) return
  ultimoCompraCache[item._productoId] = null
  try {
    const data = await api.get(`/api/productos/${item._productoId}/info-detallada`)
    if (data) {
      const ult = data.historial_compras?.[0] || null
      ultimoCompraCache[item._productoId] = ult
        ? { precio_unitario: ult.precio_unitario, proveedor: ult.proveedor, fecha: ult.fecha }
        : null
    }
  } catch { /* se queda en null */ }
}

async function lookupProducto(rawItem) {
  const code = (rawItem.codigo_barras || '').trim()
  if (!code || code.length < 8 || rawItem._lookup) return
  // Resolver el proxy reactivo: el objeto raw no dispara re-render.
  const item = nuevaCompra.items.find(i => i._key === rawItem._key) || rawItem
  item._lookup = true
  toast.info(`Buscando información de ${item.producto || code}...`)
  try {
    const resp = await api.post('/api/productos/lookup', { barcode: code })
    if (resp) {
      if (resp.nombre) item.producto = resp.nombre
      if (resp.marca) item.marca = resp.marca
      if (resp.precio_referencia) item.precio = resp.precio_referencia
      if (resp.precio_venta) item.precio_venta = resp.precio_venta
      if (resp.categoria) {
        const cat = categorias.value.find(c => c.nombre === resp.categoria)
        if (cat) item.categoria_id = cat.id
      }
      item._fuente = resp.fuente || 'externa'
      toast.success(`✓ ${resp.nombre || code} — encontrado en ${resp.fuente || 'fuente externa'}`)
    } else {
      item._fuente = null
      toast.info(`${code}: no encontrado en fuentes externas`)
    }
  } catch {
    item._fuente = null
    toast.info(`${code}: búsqueda sin resultados`)
  }
  item._lookup = false
}

function onItemKeydown(e) {
  if (e.key === 'Enter') {
    if (e.target.tagName === 'BUTTON') return
    e.preventDefault()
    busqueda.value = ''
    resultados.value = []
    dropdownAbierto.value = false
    enfocarBuscador()
    return
  }
  if (e.key === 'Tab') {
    const row = e.currentTarget
    const fields = Array.from(row.querySelectorAll('input, select')).filter(c => c.offsetParent)
    if (fields.length < 2) return
    e.preventDefault()
    const current = fields.indexOf(document.activeElement)
    let next
    if (e.shiftKey) {
      next = current <= 0 ? fields.length - 1 : current - 1
    } else {
      next = current >= fields.length - 1 ? 0 : current + 1
    }
    fields[next].focus()
  }
}

function quitarItem(item) {
  const i = nuevaCompra.items.findIndex(x => x._key === item._key)
  if (i !== -1) nuevaCompra.items.splice(i, 1)
}

async function guardarCompra() {
  errorProveedor.value = ''
  if (!nuevaCompra.proveedor_id) {
    errorProveedor.value = 'Seleccioná un proveedor'
    cabeceraRef.value?.scrollIntoView({ block: 'start' })
    return
  }
  if (!nuevaCompra.items.length) {
    toast.warning('Agregá al menos un ítem')
    return
  }
  const sinPrecio = nuevaCompra.items.filter(i => !i.precio)
  if (sinPrecio.length) {
    toast.warning(`Ítems sin precio: ${sinPrecio.map(i => i.producto).join(', ')}`)
  }
  saving.value = true
  try {
    const payload = {
      proveedor_id: nuevaCompra.proveedor_id,
      notas: nuevaCompra.notas,
      recibir_directo: true,
      pagar_con_caja: !!nuevaCompra.pagar_con_caja && cajaAbierta.value,
      medio_pago_caja: nuevaCompra.medio_pago_caja || 'efectivo',
      items: nuevaCompra.items.map(i => ({
        producto: i.producto,
        codigo_barras: i.codigo_barras || '',
        cantidad: i.cantidad || 1,
        precio: i.precio || 0,
        marca: i.marca || '',
        precio_venta: i.precio_venta || 0,
        categoria_id: i.categoria_id || null,
        sector_id: i.sector_id || null,
        vencimiento: i.vencimiento || null,
      })),
    }
    const resp = await api.post('/api/compras', payload)
    if (resp && resp.id) {
      toast.success(resp.message || `Compra ${resp.numero || ''} recibida`)
    } else {
      toast.success('Mercadería cargada y recibida')
    }
    borrarBorrador()
    Object.keys(ultimoCompraCache).forEach(k => delete ultimoCompraCache[k])
    showModalCompra.value = false
    await fetchCompras()
    await fetchProductosCatalogo()
    // Si se pagó con la caja, el saldo cambió: refrescarlo sin recargar.
    if (payload.pagar_con_caja) await cajaStore.fetchEstado()
  } catch (e) {
    toast.error(e.message || 'Error al guardar compra')
  } finally {
    saving.value = false
  }
}

function openReceiveModal(compra) {
  receiveTarget.value = compra
  Object.keys(receiveCantidades).forEach(k => delete receiveCantidades[k])
  Object.keys(receiveVencimientos).forEach(k => delete receiveVencimientos[k])
  compra.items.forEach(item => {
    receiveCantidades[item.id] = item.cantidad - (item.cantidad_recibida || 0)
  })
  showReceiveModal.value = true
}

async function confirmarRecepcion() {
  if (!receiveTarget.value) return
  const tieneCantidad = Object.values(receiveCantidades).some(v => v > 0)
  if (!tieneCantidad) {
    toast.warning('Ingresá al menos una cantidad a recibir')
    return
  }
  receiving.value = true
  try {
    const payload = {
      cantidades: { ...receiveCantidades },
      vencimientos: { ...receiveVencimientos },
    }
    await api.put(`/api/compras/${receiveTarget.value.id}/recibir`, payload)

    const totalRecibido = Object.values(payload.cantidades).reduce((sum, v) => sum + (Number(v) || 0), 0)
    const totalPedido = receiveTarget.value.items.reduce((sum, i) => sum + i.cantidad, 0)
    let totalPrevio = 0
    receiveTarget.value.items.forEach(item => {
      const recibidoAhora = Number(receiveCantidades[item.id]) || 0
      const recibidoPrevio = item.cantidad_recibida || 0
      totalPrevio += recibidoPrevio
      item.cantidad_recibida = (recibidoPrevio + recibidoAhora)
    })
    const totalAcumulado = totalPrevio + totalRecibido

    if (totalAcumulado >= totalPedido) {
      receiveTarget.value.estado = 'recibida'
      toast.success(`${receiveTarget.value.numero_orden} recibida completamente`)
    } else {
      receiveTarget.value.estado = 'parcial'
      toast.success(`Recepción parcial de ${receiveTarget.value.numero_orden} registrada`)
    }

    showReceiveModal.value = false
    await fetchCompras()
  } catch {
    toast.error('Error al confirmar recepción')
  } finally {
    receiving.value = false
  }
}

function openVerComentario(row) {
  verComentarioTarget.value = row
  comentarioTexto.value = ''
  showVerComentario.value = true
}

async function guardarComentario() {
  if (!comentarioTexto.value.trim() || !verComentarioTarget.value) return
  savingComentario.value = true
  try {
    const resp = await api.post(`/api/compras/${verComentarioTarget.value.id}/comentario`, { texto: comentarioTexto.value.trim() })
    if (resp && resp.notas) {
      verComentarioTarget.value.notas = resp.notas
      const compra = compras.value.find(c => c.id === verComentarioTarget.value.id)
      if (compra) compra.notas = resp.notas
    }
    comentarioTexto.value = ''
    toast.success('Comentario agregado')
  } catch {
    toast.error('Error al guardar comentario')
  } finally {
    savingComentario.value = false
  }
}
</script>
