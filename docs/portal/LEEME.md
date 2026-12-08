# Portal de Piezta (SCRUM-73, SCRUM-77 y SCRUM-78)

Piezta es una importadora de repuestos ficticia. Hasta el 28-11-2026 el portal usó la marca y el sitio de MULTIPARTES;
las reglas de la marca nueva y del estilo compartido están en `docs/piezta/REGLAS.md`.

El portal es la misma app del simulador, servida desde un servidor con base de datos. Con eso puede guardar lo que la
app sola no guarda: cotizaciones, repuestos cargados y clientes dados de alta. Cada usuario ve lo que le corresponde.

Encuadre (decisión de Sam del 13-11-2026): el portal es una **fuente de datos de demanda** para la decisión de compra.
Una cotización guardada dice qué pidió un cliente aunque no haya comprado. Las que no se convierten en venta son
demanda que no se cerró, y las que sí se convierten alimentan el tablero de clientes (SCRUM-76).

## Dos entradas: la tienda y el área de la empresa (mejora v2, 14-11-2026)

| Dirección | Para quién | Qué es |
|---|---|---|
| `/` | Clientes, sin cuenta | Tienda pública de Piezta |
| `/empresa` | Importador y proveedor, con usuario | La app del simulador y del portal; sin sesión solo muestra la pantalla de entrada |

La tienda (`src/tienda/`, generada en `reports/tienda/MULTIPARTES_Tienda.html`; el nombre del archivo no cambió) tiene:

- una barra fija con el logotipo de Piezta y el menú;
- la portada con la cotización rápida;
- las marcas de vehículos, sacadas de la tabla de compatibilidades de demostración (D9);
- «¿Por qué Piezta?»;
- las categorías del catálogo, con sus fotos de licencia libre;
- el catálogo con precio y stock;
- el cotizador;
- «Quiénes somos» y el contacto;
- el acceso a la empresa.

Piezta no existe, así que la tienda no tiene dirección, teléfonos, correo ni horario. Esos datos van como marcadores
entre corchetes, por ejemplo `[Dirección de la tienda]`; no se inventan datos que parezcan reales.

Hasta el 28-11-2026 la tienda era una mejora del sitio de MULTIPARTES y mostraba sus textos, sucursales, rubros,
fotos de rubros, distribuidores, WhatsApp, redes, logotipo y catálogos PDF. Nada de eso se publica ya:

- `generar_tienda.py` no lee `data/raw/tienda/`, que queda en el repositorio como historia;
- el servidor responde 404 en `/catalogos/…`;
- `armar_portal.py` ya no copia los PDF.

La tienda dice siempre, en una franja fija arriba, que es un prototipo académico y que Piezta es una marca ficticia
con datos de demostración. Además pide no ser indexada (`<meta name="robots">` y la cabecera `X-Robots-Tag` en las
dos páginas).

## Quién ve qué

| Rol | Cómo entra | Qué ve |
|---|---|---|
| Cliente | Sin cuenta, en la tienda (`/`) | Catálogo y cotizador; cada cotización que emite queda guardada |
| Importador | Usuario `importador` | Todo el simulador, más cotizaciones guardadas y carga de repuestos y clientes |
| Proveedor | Usuario `proveedor` | Solo sus repuestos: estado, stock y cuánto se le pediría |

Los usuarios son de **DEMOSTRACIÓN** (`importador` / `demo-importador`, `proveedor` / `demo-proveedor`) y la pantalla de
entrada los muestra. El rol se controla en dos lugares:
- la app oculta las pantallas que no corresponden y, si se escribe la dirección a mano, lleva a la del rol;
- la API rechaza con 401 (sin sesión) o 403 (otro rol) cualquier pedido que no corresponda, y eso es lo que protege
  los datos guardados.

Un límite: los datos del simulador (ventas de carparts, proveedores y clientes SINTÉTICOS) van dentro de la página,
como en el archivo que se abre con doble clic, y además están publicados en este repositorio. El control por rol
protege lo que se guarda en la base, no esos datos de ejemplo.

## Cómo está hecho

| Pieza | Qué hace |
|---|---|
| `src/portal/worker_api.js` | Rutas de la API y la página. Corre en Cloudflare Pages (modo avanzado, `_worker.js`) con una base D1 |
| `src/portal/armar_portal.py` | Arma `build/portal/_worker.js`: motor del simulador + `datos_app.json` + la app + la API |
| `src/portal/servir_local.mjs` | Sirve el portal en `http://localhost:8788` con una base SQLite en memoria, para probar sin Cloudflare |
| `tests/test_portal.py` y `tests/_portal_runner.mjs` | Pruebas de la API contra una D1 simulada |

El servidor recalcula cada cotización con el mismo motor de la app (`Motor.cotizar`) y con el dólar oficial del día.
No usa el precio que manda el navegador. El dólar lo lee del CSV de SCRUM-54 publicado en este repositorio, que la
tarea diaria de SCRUM-71 actualiza; si no lo puede leer, usa el valor que trae incorporado y dice su fecha.

### Base de datos

Las tablas se crean solas en el primer pedido (`CREATE TABLE IF NOT EXISTS`):
- `cotizaciones`: número correlativo, fecha (UTC), cliente, repuesto, cantidad, dólar y su fecha, precio de lista,
  descuento, total, si se convirtió en venta, y el correo al que se «envió» con su hora (`correo`, `correo_enviado`,
  SCRUM-83). Estas dos columnas se agregaron después de publicar el portal: la primera vez que el servidor arranca
  con una base vieja, revisa `PRAGMA table_info` y las agrega con `ALTER TABLE … ADD COLUMN`, sin tocar las filas.
- `clientes`: los dados de alta en el portal (`CLI-N001`, …);
- `repuestos`: los cargados en el portal (`REP-N001`, …);
- `secuencias`: el último número entregado de cada código correlativo (`clientes`, `repuestos`). Antes el código se
  calculaba con `COUNT(*) + 1` y un borrado hacía repetir un código existente. Ahora cada alta toma el mayor entre el
  último entregado y el máximo numérico que ya existe en la tabla, más uno, así que una base anterior a este cambio
  sigue desde su máximo;
- `movimientos_stock` (D6, decisión de Sam del 24-11-2026): cada salida o entrada de stock, con el repuesto, la
  cantidad con signo, el motivo, el número de cotización en las ventas, el pedido en las entradas, la fecha (UTC) y
  el usuario.
  - Motivos: `venta`, `ajuste` o `entrada`. `entrada` es un pedido a un proveedor que se recibió (Piezta 3A).
  - Dos índices únicos impiden que una cotización descuente dos veces y que un pedido entre dos veces;
- `pedidos` (Piezta 3A): pedidos a proveedores. Cada uno guarda:
  - número correlativo (`PED-001`, …), repuesto, proveedor, cantidad y costo en Bs (lo calcula el servidor con el
    motor y el dólar del día);
  - fecha del pedido (hoy en Bolivia) y llegada estimada (fecha del pedido más el plazo del proveedor);
  - estado (`en_camino`, `recibido` o `cancelado`), fecha y cantidad recibidas, fecha de cancelación y usuario.

  Mientras están `en_camino` se suman a lo que viene en camino que recibe el motor;
- `ajustes_repuestos` (D8): los cambios del importador a los 30 repuestos del dataset (nombre, categoría, descripción,
  costo, margen y proveedor), con la fecha y el usuario de la última modificación. Cada columna no nula se pone
  encima del dato del dataset, que no se toca. El stock no está aquí: se ajusta con un movimiento.

- `marca` (D7): una fila, `cambios`, con un contador y la fecha del último cambio. Toda escritura del portal (venta,
  alta de cliente o de repuesto, edición, CSV, pedidos y, con ellas, los movimientos de stock) le suma 1 en la misma
  `db.batch`. Las cotizaciones nuevas no la tocan, porque ya cambian `MAX(numero)`.

**Migración de Piezta 3A (automática).** La `movimientos_stock` publicada no admite el motivo `entrada` ni tiene la
columna `pedido`, y SQLite no permite cambiar un `CHECK`. La primera vez que el servidor nuevo arranca hace lo
siguiente, en una sola transacción (`db.batch`):

1. mira en `sqlite_master` si la tabla ya admite `entrada`;
2. si no, crea `movimientos_stock_v2`, copia las filas con los mismos `id`, borra la vieja y renombra la nueva;
3. vuelve a crear los índices `movimientos_por_repuesto` y `una_venta_por_cotizacion`;
4. crea `una_entrada_por_pedido`.

La tabla `pedidos` se crea sola, como las demás. No hace falta correr nada a mano en D1. Para hacerlo a mano igual
(por ejemplo, para probarlo antes en una copia), las sentencias están en `MOV_V2` y `UNA_ENTRADA` de
`src/portal/worker_api.js`.

Columnas agregadas a tablas existentes, con `ALTER TABLE … ADD COLUMN` la primera vez que el servidor arranca con
una base vieja (revisa `PRAGMA table_info` y no toca las filas): `cotizaciones.correo` y `correo_enviado`
(SCRUM-83), y `repuestos.modificado` y `repuestos.usuario` (D8).

### Stock vigente (D6)

El stock vigente de un repuesto es su **stock base** más la suma de sus movimientos. El stock base es el del dataset
al 10-11-2026 (`stock_al_2026_11_10`) para `REP-0001`…`REP-0030` y la columna `stock` del alta para los cargados.

- **Cotizar no descuenta ni reserva.** Dos cotizaciones seguidas ven las mismas unidades.
- **Marcar la venta descuenta** la cantidad cotizada. La marca de venta y el movimiento se escriben en una misma
  `db.batch`, que D1 ejecuta como una transacción; las dos sentencias repiten las condiciones (cotización sin vender
  y stock suficiente), así que si otra venta se cuela entre la lectura y la escritura no se escribe nada.
- Si la venta deja el stock en negativo, el servidor responde **409** con el stock que hay y cuánto quedaría. El
  importador puede confirmarla de todos modos (la pantalla lo pregunta y reenvía con `{"forzar": true}`), por ejemplo
  si las unidades sí salieron del almacén y el conteo estaba atrasado.
- Un stock negativo se ve con su signo en `/api/stock` y en el historial. Al motor (cotizador, alertas, vista del
  proveedor) le llega como 0, porque el motor toma un número negativo por dato inválido.
- Las ventas marcadas **antes** de este cambio no descuentan: no tienen movimiento y el stock base no se tocó.
- La tienda, el catálogo y el cotizador del área de la empresa, las alertas y el plan leen el stock vigente de
  `/api/stock` al cargar la página y después de cada venta o alta. La vista del proveedor lo calcula en el servidor.

### Datos en vivo (D7)

Decisión de Sam del 24-11-2026: botón «Actualizar» y consulta automática cada 30 segundos. El servidor ya servía
fresco lo guardado en D1; el retraso estaba en el navegador.

- **Área de la empresa**: botón «Actualizar» en la barra de sesión, con «Actualizado hace …» al lado. Vuelve a pedir
  repuestos, stock, ajustes, clientes y ventas y pinta la vista actual con los mismos filtros y en la misma posición.
- **Consulta automática**: con sesión y con la pestaña visible, cada 30 s el navegador pide `GET /api/version`, que
  lee dos filas. Si la versión cambió, vuelve a pedir todo. Con la pestaña oculta el temporizador se apaga y no sale
  ningún pedido; al volver a la pestaña, y al entrar a una vista con datos guardados, se consulta la versión enseguida.
- **Tienda**: botón «Actualizar precios y stock» y consulta de la versión al volver a la pestaña. No consulta sola cada
  30 s: es pública y anónima, y cada pestaña abierta sumaría pedidos al plan gratuito.

### Edición de repuestos y carga masiva por CSV (D8)

Decisión de Sam del 24-11-2026: se pueden editar **todos** los repuestos, los cargados y los 30 del dataset, y se
suma una carga masiva por CSV. Solo el importador (401 sin sesión, 403 con otro rol).

- **Qué se edita**: nombre, categoría, descripción, costo de fábrica en USD, margen, proveedor y stock. El precio de
  venta no se escribe: se recalcula. En los 30 del dataset, si cambia el costo, el margen o el proveedor, el servidor
  recalcula el costo puesto (flete y gastos del proveedor) y el precio, como SCRUM-55; si no cambian, quedan los del
  dataset centavo por centavo. En los cargados el precio sigue siendo costo × (1 + margen), como en el alta.
- **Categoría de una lista cerrada**: las ocho del catálogo del dataset. Vale también para el alta (`POST
  /api/repuestos`), que antes aceptaba texto libre.
- **Stock**: se escribe el stock vigente que se quiere tener. No se pisa la base: se registra un movimiento
  «ajuste» por la diferencia, calculada dentro de la misma sentencia para que una venta que llegue en el medio no
  se pierda.
- Un nombre o una descripción que empiezan con `=`, `+`, `-` o `@` se rechazan, porque Excel los tomaría como
  fórmula al abrir un CSV exportado.
- En la pantalla: botón «Editar» en cada ficha del Catálogo del área de la empresa (solo con el usuario
  importador). Se envían solo los campos que cambiaron.

**Carga masiva por CSV** (pantalla «Registrar repuestos y clientes»):

- La plantilla (`GET /api/repuestos/plantilla.csv`) trae todos los repuestos actuales con el stock vacío: una celda
  vacía no cambia nada, y así una plantilla bajada hace días no deshace las ventas registradas después.
- Encabezado exacto `repuesto_id,nombre,categoria,descripcion,costo_unitario_usd,margen_pct,stock,proveedor_id,fecha_ingreso`.
  El separador se decide una vez, por el encabezado: coma (con punto decimal) o punto y coma (con coma decimal, como
  guarda Excel en español).
- Fila con `repuesto_id` vacío = alta, con todos los datos y la fecha de ingreso. Fila con código = edición de ese
  repuesto. Se rechazan: un código que no existe, el mismo código dos veces, una fecha en una edición, un alta con
  el mismo nombre y proveedor que un repuesto existente o que otra fila, y cualquier dato fuera de las reglas del alta.
- Primero se revisa (`POST /api/repuestos/csv`): el servidor devuelve qué hará cada fila y sus errores, sin escribir.
  Con `?aplicar=1` vuelve a revisar todo y, solo si no hay ningún error, escribe todas las filas en una `db.batch`
  (todo o nada); si hay errores responde 422 y no escribe nada.
- Topes: 500 filas y 256 KB por archivo. Es la única ruta con un cuerpo mayor que `MAX_CUERPO` (8 KB). Cada fila son
  hasta dos escrituras en D1, así que 500 filas quedan muy por debajo de las 100 000 escrituras diarias del plan
  gratuito, y la `db.batch` cuenta como una sola consulta para el límite de consultas por invocación.

Un repuesto cargado no tiene historial de venta. Aparece en el catálogo, el cotizador, las alertas (como «Sin datos»,
con el motivo) y el plan, pero no en las vistas que necesitan historial: simulador, temporadas y predicciones. En rotación aparece como «Sin datos».

### API

| Método y ruta | Quién | Qué hace |
|---|---|---|
| `GET /api/version` | Todos | Versión de lo guardado: `{"v": "<máx. cotización>.<cambios>", "cotizaciones", "cambios", "fecha"}` |
| `GET /api/tc` | Todos | Dólar oficial del día, con su fecha y de dónde salió |
| `POST /api/entrar` | Todos | Devuelve un token de sesión de 8 horas, firmado con HMAC-SHA256 |
| `GET /api/repuestos` | Todos | Repuestos cargados (para el catálogo), con el stock vigente |
| `GET /api/ajustes` | Todos | Cambios del importador a los 30 del dataset, ya aplicados (nombre, categoría, descripción, costo, margen, costo puesto, precio y proveedor) |
| `GET /api/stock` | Todos | Stock vigente y en camino de todos los repuestos: `{"base": "2026-11-10", "repuestos": [{"repuesto_id", "stock", "en_camino", "llega"}]}`. «llega» es la fecha estimada del pedido en camino más cercano (null si no hay). En camino = el del dataset más los pedidos en camino. Sin datos internos |
| `GET /api/movimientos` | Importador | Historial de movimientos de stock, del más nuevo al más viejo; filtro `repuesto` |
| `POST /api/cotizaciones` | Todos | Emite y guarda una cotización Piezta tienda: también `{"lineas": [{"repuesto_id", "cantidad"}], "cliente_nombre"?, "correo"?}` con hasta 30 repuestos (uno repetido se suma); la respuesta trae `lineas` y el `total_bs` de todas. |
| `GET /api/cotizaciones` | Importador | Lista con filtros `cliente`, `repuesto` y `mes`; con `formato=csv`, exporta |
| `POST /api/cotizaciones/{n}/venta` | Importador | Marca la cotización como venta y descuenta el stock en la misma transacción. 409 si deja el stock negativo, salvo `{"forzar": true}`. La respuesta trae `reposicion` (estado, fecha límite y texto de la regla «pide antes del…» después de la venta) y `cambio_estado` (ver abajo) |
| `GET /api/ventas-clientes` | Importador | Ventas salidas de cotizaciones, para el tablero de clientes |
| `GET` y `POST /api/clientes` | Importador | Lista y alta de clientes |
| `POST /api/repuestos` | Importador | Carga de un repuesto (categoría de la lista cerrada) |
| `PATCH /api/repuestos/{id}` | Importador | Edita un repuesto del dataset o cargado; el stock se ajusta con un movimiento |
| `GET /api/repuestos/plantilla.csv` | Importador | Plantilla CSV con los repuestos actuales |
| `POST /api/repuestos/csv` | Importador | Revisa un CSV fila por fila; con `?aplicar=1`, lo aplica entero o nada |
| `GET /api/proveedor` | Proveedor | Sus repuestos con el estado de la regla «pide antes del…» y los pedidos que se le hicieron (solo los suyos) |
| `POST /api/solicitudes` | Todos | «Pídenos el repuesto» de la tienda: `{"auto", "repuesto", "correo"}`, los tres obligatorios (auto hasta 80 caracteres, repuesto hasta 120, correo con forma válida). Se guarda en la tabla `solicitudes` (estado `nueva`, origen `tienda`). Responde 201 con `{"id", "fecha", "auto", "repuesto", "correo"}` |
| `GET /api/solicitudes` | Importador | Las solicitudes de la tienda, de la más nueva a la más vieja |
| `POST /api/solicitudes/{id}/respondida` | Importador | Marca la solicitud como respondida |
| `POST /api/demanda` | Todos | Demanda no atendida, sin datos personales: `{"tipo", "texto"?, "auto"?, "marca"?, "modelo"?, "anio"?, "repuesto_id"?}`. Tipos: `busqueda` (con texto), `auto_sin_repuestos` y `auto_no_esta` (con marca o auto), `agotado` (con repuesto). Un correo o teléfono en el texto se guarda tachado. Las solicitudes entran solas desde `/api/solicitudes`, sin el correo |
| `GET /api/demanda` | Importador | `{"eventos", "solicitudes", "cotizaciones"}`: la demanda registrada, los pedidos de «Pídenos el repuesto» con su estado y las cotizaciones (número, fecha, total, si se vendió) |
| `POST /api/pedidos` | Importador | Crea un pedido `en_camino`: `{"repuesto_id", "cantidad", "proveedor_id"?}`. Sin proveedor, va el asignado al repuesto. Costo y llegada estimada los calcula el servidor. 201 con el pedido |
| `GET /api/pedidos` | Importador | Lista de pedidos, del más nuevo al más viejo; filtro `estado` (`en_camino`, `recibido` o `cancelado`) |
| `POST /api/pedidos/{id}/recibir` | Importador | Registra la llegada: `{"cantidad_recibida"?}` (de 1 a la cantidad pedida; sin ella, todo lo pedido). Suma un movimiento `entrada` al stock y marca el pedido `recibido`, en una transacción. Si llegó menos, queda anotado (`incompleto: true`). 409 si ya estaba recibido o cancelado: recibir dos veces no suma dos veces |
| `POST /api/pedidos/{id}/cancelar` | Importador | Marca el pedido `cancelado`; deja de contar como en camino. 409 si ya no estaba en camino |
| `POST /api/conteo` | Importador | Conteo físico (Piezta 3B, como la HU-18): `{"conteos": [{"repuesto_id", "contado", "motivo"?, "detalle"?}]}`. Cada diferencia con el sistema necesita un motivo (`danado`, `perdido`, `error_registro` u `otro`); si falta alguno, 400 con `sin_motivo` y no se guarda nada. Cada diferencia queda como un movimiento `ajuste` con el motivo en `nota`, el usuario y la fecha, todo en una transacción |
| `GET /api/historial/{repuesto}` | Importador | Historial del repuesto, del más nuevo al más viejo: ventas, pedidos, recepciones, cancelaciones, ajustes y anulaciones, con fecha, cantidad, usuario, motivo y referencia |
| `POST /api/anular` | Importador | Anula (nunca borra) una operación de prueba: `{"tipo", "id", "motivo"}`. Tipos: `cotizacion` (número; si estaba vendida deja de contar como venta y vuelve al stock lo que descontó cada línea), `pedido` (id; en camino pasa a cancelado, recibido quita del stock lo que entró), `movimiento` (id de un ajuste o conteo, que se revierte), `demanda` y `solicitud` (id; dejan de contar). Cada reversión es un movimiento `ajuste` con `anula` = el movimiento original y la nota «Anulación (motivo): …». La fila queda con `anulada` (fecha), `anulada_por` y `anulada_motivo`, todo en una transacción. 409 si ya estaba anulada; 400 para una venta o una reversión sueltas. Ver `src/portal/limpiar_pruebas.py` |
| `GET /api/anulaciones` | Importador | Lo que se anuló: fecha, usuario, tipo, referencia, motivo y el detalle del stock revertido |
| `POST /api/asistente` | Importador | «Pregúntale a Piezta»: `{"texto"}` de 1 a 500 caracteres; responde `{respuesta, traza, aviso, verificada, quedan}`. Solo lee. 503 sin el binding `AI` de Workers AI, con las preguntas del día agotadas (15, o `ASISTENTE_LIMITE`; tabla `asistente_uso`) o con la cuota de Workers AI agotada. Ver [`docs/asistente/LEEME.md`](../asistente/LEEME.md) |

**Lo anulado no cuenta.** Las ventas anuladas salen de `/api/ventas-clientes` y de las ventas registradas del motor;
las cotizaciones, pedidos, solicitudes y demanda anulados salen de sus listas (`/api/cotizaciones`, `/api/pedidos` y
`/api/solicitudes` las muestran con `?anuladas=1`). Una cotización anulada no se puede marcar como venta. Las columnas
`anulada`, `anulada_por`, `anulada_motivo` (y `anula` en `movimientos_stock`) y la tabla `anulaciones` se crean solas
la primera vez que arranca el servidor, sin tocar las filas.

**Limpiar los datos de prueba (`src/portal/limpiar_pruebas.py`).** Tres pasos, de menos a más:

```
python src/portal/limpiar_pruebas.py --url https://piezta-univalle.pages.dev                       # lista, solo lee
python src/portal/limpiar_pruebas.py --url … --anular cotizacion:10,11,14 --anular pedido:PED-001   # simula, solo lee
python src/portal/limpiar_pruebas.py --url … --anular … --motivo "Venta de prueba" --confirmar       # anula
```

El listado agrupa por origen probable (prueba automática, prueba manual, real) y tapa los correos. Con `--confirmar`
pide escribir el nombre del sitio antes de anular. `/api/anular` existe desde esta versión del servidor: hay que
publicarla antes de anular en el sitio.

**Aviso al vender (Piezta 3B).** `cambio_estado` trae también `aviso`, la frase que muestra la app («Vendiste 2 unidades de … Ahora hay que pedirlo antes del …»), armada por `Motor.avisoVenta`.

**Columnas nuevas de Piezta 3B (automáticas):** `movimientos_stock.nota` (el motivo de cada ajuste del conteo) y `pedidos.creado` (fecha y hora en que se hizo el pedido). La primera vez que arranca, el servidor las agrega con `ALTER TABLE … ADD COLUMN` si faltan, sin tocar las filas.

**Cambio de estado al vender (Piezta 3A).** Al marcar una venta, el servidor calcula la regla «pide antes del…» del
repuesto antes y después de la venta, con la venta ya sumada a las ventas registradas. Si el estado cambia (por
ejemplo, de `bien` a `pronto` o de `pronto` a `pedir_ya`), la respuesta trae `cambio_estado`: `{"repuesto_id",
"estado_anterior", "estado_nuevo", "etiqueta_nueva", "fecha_limite", "texto"}`. Si no cambia, `cambio_estado` es
`null`. La fase 3B lo usa para mostrar el aviso. La fecha de «hoy» del servidor es la de Bolivia (UTC−4).

### Cotización por correo y cotización imprimible (SCRUM-83)

En la tienda, la cotización pide un correo. El navegador y el servidor validan que tenga la forma `nombre@dominio.xx`:
el campo vacío o un correo mal escrito no se envía, y la pantalla dice por qué.

Al enviar, **no sale ningún correo**: el envío es de demostración. El servidor guarda la dirección y la hora junto a
la cotización. La pantalla confirma «Cotización N° … enviada a …» y muestra cómo llegaría el correo: para, de,
asunto, cuerpo y el adjunto `Cotizacion_Piezta_NNNNNN.pdf`. Una etiqueta y una frase dicen que es una
demostración, para que nadie espere un correo de verdad.

El adjunto es la cotización imprimible. La arma `src/portal/cotizacion_doc.js`, el mismo código en la tienda y en el
área de la empresa (los dos generadores lo incrustan después del motor). Lleva:

- el logotipo de Piezta (SVG, el mismo de `src/estilo/logo.svg`) sobre su azul #3451C7;
- la franja de prototipo académico;
- número, fecha y validez de 7 días;
- el cliente y su correo;
- el repuesto con precio de lista, descuento, precio por unidad e importe;
- subtotal, descuento y total;
- el dólar oficial con su fecha y los tramos de descuento, con el aplicado resaltado;
- las condiciones y la nota sobre el origen de los datos.

Se abre en una pestaña y se imprime o se guarda en PDF con el diálogo del navegador. No calcula precios: presenta
los que guardó el servidor.

En Cotizaciones guardadas, la columna «Enviada a» muestra el correo y la hora, y «Ver PDF» abre la misma cotización.

### Origen de los datos

La nota al pie del menú y de la tienda enlaza la base de datos de ventas: carparts, de Hyndman, Koehler, Ord y
Snyder (2008), en <https://robjhyndman.com/expsmooth/>. Qué es cada dato y de dónde sale está en
`docs/GUIA_ESTUDIO_PORTAL.md` y en `docs/datos/carparts.md`.

## Probarlo en la computadora

```bash
python3 src/simulador/preparar_datos.py
python3 src/simulador/generar_app.py
python3 src/portal/armar_portal.py
node src/portal/servir_local.mjs        # http://localhost:8788
python3 -m unittest tests.test_portal -v
```

Necesita Node 22 o superior (usa `node:sqlite`).

## Publicarlo

Dónde vive: Cloudflare Pages, plan gratuito, proyecto `piezta-univalle` (https://piezta-univalle.pages.dev/#inicio),
con la base D1 `multipartes-portal-db` enlazada como `DB`. El proyecto tiene dos variables:
- `SECRETO`: la clave de sesión, 64 caracteres al azar generados dentro de Cloudflare. Es secreta y no está en el
  repositorio;
- `FUENTE_REF`: la rama o el commit de donde el servidor lee los datos y la app. Mientras el PR no esté unido vale
  `feature/temporadas-cotizador`; después de unirlo hay que cambiarla a `main`.

Lo que se publica es la versión liviana del servidor (`armar_portal.py --liviano`, unos 52 KB): motor y API. Los datos
y la app los lee del repositorio y los guarda 10 minutos en memoria. Por eso el dólar diario de SCRUM-71 entra al
portal sin volver a publicar, y hace falta publicar de nuevo solo cuando cambia el código del servidor o del motor.

La publicación la hace `.github/workflows/portal-deploy.yml` en cada push que toque ese código, o a mano desde la
pestaña Actions. Corre las pruebas, arma el servidor, lo sube con Wrangler y comprueba que responde. Necesita:
- la variable del repositorio `CLOUDFLARE_ACCOUNT_ID` (ya cargada);
- el secreto del repositorio `CLOUDFLARE_API_TOKEN`: un token de Cloudflare con el permiso «Account · Cloudflare
  Pages · Edit» sobre la cuenta. Lo crea el dueño de la cuenta en el panel de Cloudflare (My Profile › API Tokens) y
  lo guarda con `gh secret set CLOUDFLARE_API_TOKEN --repo UM-Proyecto/MINERIA_DATOS`. Sin ese secreto la tarea avisa
  y no publica.

Para publicar a mano desde una computadora con Wrangler:

```bash
python3 src/portal/armar_portal.py --liviano
npx wrangler pages deploy build/portal --project-name piezta-univalle --branch main
```
