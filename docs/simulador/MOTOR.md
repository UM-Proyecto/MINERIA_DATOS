# Motor del simulador de compras de MULTIPARTES

Historias de Jira: SCRUM-53, SCRUM-56 a SCRUM-63, SCRUM-66, SCRUM-67, SCRUM-69 y SCRUM-70 (la parte de cálculo).

El motor es el archivo `src/simulador/motor.js`. Hace todas las cuentas de la app: costo puesto, pronóstico, simulación de una compra, dólar de quiebre, sensibilidad, alertas, plan con presupuesto, comparación de proveedores y «¿Qué hubiera pasado?». No dibuja nada en pantalla: recibe datos y devuelve números. La misma copia corre en el navegador (la app la incrusta) y en Node (las pruebas).

`src/simulador/motor_ref.py` repite las mismas cuentas en Python. La app no lo usa. Sirve para comprobar, en las pruebas, que el cálculo da lo mismo escrito de dos formas distintas.

## Qué calcula cada función

Todas reciben el objeto de datos de la app (`datos_app.json`): repuestos, proveedores, ventas mensuales, la serie del dólar oficial y los parámetros.

### `costoPuesto(repuesto, proveedor, dolar)`

Cuánto cuesta una unidad del repuesto puesta en Santa Cruz, en bolivianos, separada en tres partes:

- **fábrica**: el precio del proveedor en dólares por el dólar elegido;
- **flete**: el porcentaje de flete del proveedor sobre el precio de fábrica. Si el proveedor vende CIF, el flete ya viene dentro del precio: aquí vale 0 y el resultado dice `flete_incluido`;
- **gastos de importación**: el porcentaje de gastos sobre fábrica más flete.

Primero se calcula el costo puesto en dólares y se redondea a centavos, y después se pasa a bolivianos, igual que en SCRUM-55. Con el proveedor asignado y 11,75 Bs/USD da exactamente el `costo_puesto_bs` de `repuestos.csv` en los 30 repuestos.

### `pronostico(ventas, tipo)`

Cuántas unidades se espera vender por mes.

- Para los repuestos de venta **intermitente** o **irregular** (los 30 del simulador) usa **SBA**, el método de Croston corregido: sigue por separado el tamaño de cada venta y cada cuántos meses ocurre, con un suavizado de 0,1, y divide uno entre otro con la corrección de Syntetos y Boylan.
- Para el resto usa la media de los últimos 12 meses.

El tipo es opcional. Si no se da, el motor lo deduce de la serie: si se vende en menos de uno de cada 1,32 meses, la trata como intermitente.

### `simular(datos, repuesto, proveedor, supuestos, opciones)`

Responde: «si pido hoy, ¿cuánto me conviene pedir?». Compara cuatro alternativas:

| Alternativa | Cantidad |
|---|---|
| A, «lo justo» | La misma cantidad que «¿Qué tengo que comprar?» (`reposicion`, función `cantidadRepo`): la venta diaria de los últimos 12 meses con la temporada, por el plazo del proveedor elegido más el atraso supuesto, la reserva y los días de cobertura (180), contada desde el día del pedido, menos lo que hay en stock y en camino. Si todavía no hace falta pedir (estado «bien») o el repuesto no se vendió en 12 meses, es 0. La opción `hoy` fija la fecha (por omisión, `datos.corte`). |
| B | A más 30 días de esa venta diaria. |
| C | A más 60 días de esa venta diaria. |
| D | La misma cantidad que C, pero en dos pedidos: la mitad hoy y la otra mitad a los 30 días. Paga el costo de pedido dos veces. |

La reserva es el stock de seguridad de SCRUM-55: z por el desvío de la venta mensual de los últimos 24 meses, ajustado al plazo (z = 1,65 para clase A, 1,28 para B y 0,84 para C). Todas las cantidades se redondean hacia arriba a unidades enteras.

Después prueba las cuatro alternativas en muchos futuros posibles de 90 días (1.500 por omisión). En cada futuro cambian tres cosas:

- **la venta**: cada mes se toma al azar uno de los últimos 24 meses reales del repuesto, multiplicado por el cambio de venta que eligió el usuario;
- **el plazo del proveedor**: el plazo normal, más el atraso supuesto, más un desvío al azar del tamaño del desvío del proveedor; y, con la probabilidad de que el proveedor no cumpla (100 menos su porcentaje de entregas a tiempo), un atraso extra de 5 a 20 días;
- **el dólar a 90 días**: alrededor del dólar que eligió el usuario para dentro de 90 días, con la variación que tuvo de verdad el dólar oficial del BCB desde el 27-06-2026.

Día a día, el repuesto se vende de lo que hay en stock; si no hay, la venta se pierde. Lo que estaba en camino llega a la mitad del plazo normal del proveedor asignado; el pedido nuevo llega cuando dice el plazo sorteado.

La **ganancia** de cada alternativa en cada futuro es:

> ventas atendidas × precio − lo que se pagó por el pedido − costo por pedido × número de pedidos − costo del capital + lo que vale lo que sobró del pedido.

- El pedido de hoy se paga con el dólar de hoy. La segunda mitad de D se paga con el dólar del día 30 (a mitad de camino entre el de hoy y el sorteado para el día 90).
- Si se marca que el precio sigue al dólar, el precio en bolivianos sube o baja en la misma proporción que el dólar de cada día respecto al de hoy.
- El costo del capital es el dinero puesto en el pedido y todavía no recuperada en ventas, día por día, por la tasa mensual.
- Lo que sobra del pedido al día 90 (en el almacén o todavía en camino) vale lo que costaría reponerlo con el dólar de ese día.

Para cada alternativa devuelve: la cantidad (y cuánto se pide hoy y cuánto a los 30 días), el costo desglosado, los **días de margen** (cuántos días de venta quedan cuando llega el pedido), el **riesgo de quiebre** (en cuántos futuros de cada 100 se pierde alguna venta), las unidades perdidas en promedio, el **capital inmovilizado** (promedio diario del dinero puesto en el pedido sin recuperar), los días de venta que representa ese capital, la ganancia media, la ganancia del 10 % de los peores futuros y el **puntaje**: en cuántos futuros de cada 100 esa alternativa dejó más ganancia que las otras tres. `mejor` es la alternativa que gana en más futuros.

### `quiebreDolar(datos, repuesto, proveedor, supuestos, opciones)`

Busca el dólar a 90 días a partir del cual conviene otra alternativa. Prueba valores entre 9 y 15 Bs, de 0,05 en 0,05, por bisección (unas 9 simulaciones en vez de 121). Devuelve `{valor, antes, despues}`: con un dólar de `valor − 0,05` gana `antes` y con `valor` gana `despues`. Si gana la misma alternativa con 9 y con 15 Bs, devuelve `null`. Todas las simulaciones usan la misma semilla, así lo único que cambia entre una y otra es el dólar.

### `sensibilidad(datos, repuesto, proveedor, supuestos, opciones)`

Toma la mejor alternativa con los supuestos del usuario y mide cuánto cambia su ganancia media al llevar un supuesto de un extremo al otro, dejando los demás quietos: el dólar de 9 a 15 Bs, la venta de −30 % a +30 % y el atraso de 0 a 30 días. Devuelve los tres ordenados del que más mueve la ganancia al que menos.

### `alertas(datos, dolar)`

Una fila por repuesto con su estado de reposición, usando el proveedor asignado y la venta pronosticada:

- **Pedir ya** (0): stock más lo que viene en camino ya está en el punto de pedido o por debajo.
- **Vigilar** (1): todavía no llegó, pero a la venta pronosticada llega antes de lo que tarda el proveedor.
- **Cubierto** (2): el resto.

La cantidad sugerida es la que lleva el stock al nivel máximo de SCRUM-55 (nivel máximo menos stock y en camino), con un mínimo de 1 si el estado es «Pedir ya» o «Vigilar». Las filas salen ordenadas por estado y, dentro de cada estado, por los días que faltan para el punto de pedido.

La pantalla de alertas ya no usa esta función: desde Piezta 3A usa `reposicion`. `alertas` queda igual, como **regla clásica**, en el «Detalle técnico» de la pantalla y en la exportación de HU-09.

### `reposicion(datos, dolar, hoy)` — regla «pide antes del…» (Piezta 3A)

La regla que usan las pantallas de negocio (alertas, plan con presupuesto, insignia del menú y vista del proveedor). Por repuesto:

- **venta diaria** = unidades de los últimos 12 meses ÷ 365 × el índice estacional **general** (`temporadas(datos).total.indice`) promediado día por día sobre los días que tarda el proveedor desde `hoy`. La ventana de 12 meses termina en el último mes del histórico del repuesto. Las ventas registradas en el portal (`datos.ventas_registradas`, `[[mes, repuesto, unidades], …]`) se suman a sus meses, y también las posteriores al histórico. El CSV de carparts no se toca.
- **posición** = stock vigente + en camino (en el portal: el del dataset más los pedidos a proveedores todavía en camino).
- **días que alcanza** = posición ÷ venta diaria; **semanas que alcanza** = días ÷ 7.
- **días para pedir** = días que alcanza − (plazo del proveedor + reserva); **fecha límite** = hoy + días para pedir, redondeados hacia abajo (hoy, si ya pasó).
- **estado:**
  - `pedir_ya`: días para pedir ≤ 0;
  - `pronto`: días para pedir ≤ el umbral;
  - `bien`: el resto;
  - `sin_ventas`: no vendió nada en 12 meses (**nunca** se sugiere pedirlo);
  - `sin_datos`: falta el stock o el plazo.
- **cantidad sugerida** = lo que cubre plazo + reserva + cobertura, menos la posición que quedará el día de la fecha límite (posición − venta diaria × días para pedir), redondeado hacia arriba. Al menos 1 en `pedir_ya` y `pronto`; 0 en los demás estados. Su costo sale de `costoPuesto`.
- **texto**, armado con las mismas cifras: «Pide antes del 25 de diciembre: lo que tienes alcanza para 12 semanas y el proveedor tarda 42 días.», «Pide ya: …» o «No se vendió en los últimos 12 meses: no hace falta pedir.».

Las filas salen ordenadas por estado y, dentro de cada estado, por los días para pedir. Los parámetros están en `datos.parametros` (los pone `preparar_datos.py`); si falta alguno, la función avisa en vez de suponerlo:

| Parámetro | Valor | Qué es |
|---|---|---|
| `reserva_dias` | 15 | días de venta de reserva, además del plazo del proveedor |
| `cobertura_dias` | 180 | días de venta que cubre cada pedido, además del plazo y la reserva. Con 30, cada importación traía 1 o 2 unidades; el lote económico con los costos del set (Bs 350 por pedido, 1,5 % al mes) da 212 días o más en todos los repuestos que se venden |
| `umbral_pronto_dias` | 30 | con esa cantidad de días para pedir o menos, el repuesto está «pronto» |

Las fechas se calculan con un calendario de enteros propio (`fechaMas`), igual en JavaScript y en Python, sin `Date` ni husos horarios.

**Por qué reemplaza a la clásica.** La clásica (punto de pedido s y nivel máximo S de SCRUM-55, con el pronóstico SBA de alfa 0,1) daba resultados que una persona no entiende:

- REP-0030 (disco ventilado delantero) salía «Pedir ya» aunque vendió 1 unidad en 12 meses;
- REP-0023 y REP-0029 salían «Vigilar» sin ninguna venta en 12 meses;
- REP-0022 (bujía de iridio) vendió 27 en 12 meses y el SBA estimaba 0,45 por mes.

**Índice estacional: el general, no el de cada repuesto** (decisión del equipo del 28-11-2026). El de cada repuesto tiene 4 o 5 datos por mes y va de 0 a 5,6, así que la fecha saltaría con cada venta suelta. El general (los 30 juntos) va de 0,7 a 1,4. Con él REP-0022 sale «Pedir ya» al 27-11-2026, porque noviembre a enero venden cerca de un 20 % más que un mes normal; sin temporada saldría «pronto», unos 6 días después.

Con los datos al 27-11-2026 (dólar de 11,85 Bs), 9 de los 30 repuestos cambian de estado (la clásica «Vigilar» equivale a «Pronto» y «Cubierto» a «Bien»):

| Repuesto | Nombre | Vendió en 12 meses | Regla clásica | Regla nueva | Días para pedir |
|---|---|---|---|---|---|
| REP-0028 | Disco de freno sólido, trasero | 13 | Cubierto | Pronto | 29 |
| REP-0020 | Bujía de encendido de cobre | 25 | Pedir ya | Bien | 123 |
| REP-0019 | Correa de distribución para motor diésel 2.5 | 11 | Vigilar | Bien | 236 |
| REP-0003 | Filtro de aceite de alto caudal | 4 | Vigilar | Bien | 377 |
| REP-0030 | Disco de freno ventilado, delantero | 1 | Pedir ya | Bien | 494 |
| REP-0008 | Pastillas de freno delanteras, cerámicas | 0 | Cubierto | Sin ventas | — |
| REP-0023 | Bujía de encendido de níquel | 0 | Vigilar | Sin ventas | — |
| REP-0025 | Correa de distribución para motor 1.4 | 0 | Cubierto | Sin ventas | — |
| REP-0029 | Disco de freno ventilado, para camioneta | 0 | Vigilar | Sin ventas | — |

REP-0022 sale «Pedir ya» con las dos reglas, pero con la nueva por la venta real: le quedan −6 días para pedir.

### `planPresupuesto(filasReposicion, presupuesto)`

Toma las filas de `reposicion` que tienen cantidad sugerida (solo `pedir_ya` y `pronto`: los `sin_ventas` nunca entran) y las ordena por estado y por fecha límite. Después va sumando el costo. Marca `alcanza` mientras el acumulado no pase el presupuesto. Desde el primer pedido que lo pasa, todos los siguientes quedan como «no alcanza», aunque alguno más barato entrara: el plan respeta el orden de urgencia. Hasta Piezta 3A recibía las filas de `alertas` y ordenaba por estado, clase y días.

### `queComprar(datos, dolar, hoy, fechaDolar, pedidos)` — la pantalla «¿Qué tengo que comprar?»

Todo lo que muestra la pantalla, sobre las filas de `reposicion`. `pedidos` son los pedidos a proveedores del servidor (`GET /api/pedidos?estado=en_camino`).

- **«Pedir hoy»:** los `pedir_ya`, del más urgente al menos urgente (el orden de `reposicion`). Cada tarjeta trae «Quedan X y vienen Y», el proveedor, «Llega en unos N días», «Pide Q · Bs X» y una barra que compara los días que alcanza lo que hay con el plazo del proveedor más la reserva.
- **Pedidos de hoy:** un repuesto con un pedido en camino hecho hoy queda en «Pedir hoy» como «Pedido el … · llega el …». Pasa aunque, con lo que viene en camino, ya no haga falta pedirlo, y no se cuenta en la frase.
- **Las frases:**
  - arriba, «Hoy hay que pedir N repuestos. Cuesta Bs X.»;
  - si no hay nada que pedir hoy, «Hoy no hay nada urgente. El próximo pedido es el <fecha>: <repuesto>.»;
  - si lo de hoy ya se pidió, «Ya pediste lo urgente de hoy.» con la misma fecha del próximo pedido.
- **Las otras partes:** la frase gris, los próximos días (los `pronto`, con su fecha límite y su costo), «Los otros N repuestos están bien» (los `bien` y los `sin_ventas`), «¿Cómo lo sabe Piezta?» y el pie con la fecha de los datos y del dólar.
- **Los repuestos sin ventas** nunca aparecen para pedir.

### `alcanzaPara(Q, presupuesto)`

Recibe lo que devuelve `queComprar`. Recorre lo que falta pedir hoy en el orden de las tarjetas y va sumando el costo. Mientras el acumulado no pase el presupuesto, el repuesto entra; desde el primero que lo pasa, quedan todos fuera, igual que en `planPresupuesto`. Si el monto está vacío, es negativo o no es un número, no responde.

Las frases son:
- «Te alcanza para los N y te sobran Bs X.»;
- «Te alcanza para los primeros K. Quedan fuera M: les faltan Bs X.»;
- «No te alcanza ni para el primero: cuesta Bs X.»

También trae la barra (dónde empieza y cuánto mide cada repuesto, y si entra) y su `aria-label`.

### `pedidoPorProveedor(datos, Q, ids, dolar)`

Arma «Descargar pedido» con los repuestos elegidos (`ids`, de «Pedir hoy» o de los próximos días):
- agrupa por proveedor (por nombre) y, dentro de cada uno, ordena por código;
- da la cantidad, el costo por unidad y el costo de cada repuesto, el subtotal de cada proveedor y el total;
- trae el CSV para Excel, separado con «;», con coma decimal y una fila de subtotal por proveedor más la del total;
- omite los códigos que no están y los repuestos ya pedidos.

### `compararProveedores(datos, repuesto, dolar)`

El costo puesto del repuesto con cada uno de los diez proveedores, con el mismo precio de fábrica para todos, ordenado del más barato al más caro. Incluye el plazo, el desvío y el porcentaje de entregas a tiempo de cada uno, para que se vea que el más barato puede ser el más lento.

### `pasado(datos, politica)`

Repite noviembre de 2025 a octubre de 2026 con las ventas reales y el dólar oficial real, aplicando una forma de comprar a los 30 repuestos:

- `lo_justo`: pedir la cantidad A;
- `cubrir_60`: pedir la cantidad C (60 días más);
- `dos_pedidos`: la cantidad C en dos mitades, la segunda 30 días después.

El primer día de cada mes se revisa cada repuesto con el pronóstico hecho solo con los meses anteriores. Si la cantidad A es mayor que cero, se pide según la política; si no, no se pide. El pedido llega exactamente en el plazo normal del proveedor (sin azar). Se paga con el dólar del día de la orden: 6,96 Bs antes del 27-06-2026 y el TCO diario del BCB desde esa fecha. Devuelve las ventas perdidas, las ventas atendidas, el capital promedio, el número de pedidos, la ganancia y la lista de órdenes, sumando los 30 repuestos.

### `comoFunciona(datos, dolar, hoy, fechaDolar, conSimulacion)` — «Cómo funciona por dentro» (Piezta 9)

Las cifras de la única pantalla con términos técnicos. El ejemplo es REP-0022 (`CF_EJEMPLO`). Devuelve una parte por
sección, todas sacadas de otras funciones del motor o de `datos_app.json`:

- `datos`: ventas (repuestos, meses, desde y hasta), dólar (días de la serie del BCB), flete por origen (real del INE o
  supuesto, con el período de la fuente real), gastos de importación y lo de demostración (clientes, proveedores,
  fecha del stock, corte). Las marcas internas de las fuentes no se pasan a la pantalla.
- `clasificacion`: Pareto de `rotacion` (los dos primeros, cuántos A, B y C y cuánto suman los A), la clase por
  unidades y el tipo de demanda del ejemplo con `ADI_CORTE` (1,32) y `CV2_CORTE` (0,49). Desde esta fase,
  `pronostico` usa `ADI_CORTE` en lugar del 1,32 escrito.
- `pronostico`: el SBA paso a paso (z, p, factor y resultado), los últimos 12 meses y la venta diaria con temporada de
  `reposicion`.
- `reposicion`: la regla clásica (s, S, posición y estado de `alertas`), la nueva (`reposicion`) y la tabla de
  REP-0022, REP-0023, REP-0029 y REP-0030, más cuántos de los 30 cambian de estado.
- `montecarlo`: con `conSimulacion` distinto de `false`, `simular`, `quiebreDolar` y `sensibilidad` del ejemplo con su
  proveedor asignado y los supuestos de base. La página lo pide después de mostrarse, porque tarda.
- `logistica`: cada término de la regresión (x, media, desvío, estandarizada, peso y aporte), z, p, la probabilidad del
  portal y la validación de `prediccion.json` (AUC, Brier, matrices, corte de Youden y calibración).
- `calidad`: la lista de funciones del motor con copia en Python (`FUNCIONES_MOTOR`) y la serie del dólar.

`como_funciona` de `motor_ref.py` es la copia en Python; `tests/test_como_funciona.py` compara las dos con la
simulación y sin ella, y comprueba que `FUNCIONES_MOTOR` sea lo que exporta el motor.

### `quienMeCompra(datos, dolar, fechaDolar)` — la pantalla «¿Quién me compra?» (Piezta 8)

Usa `dashboard` (compras por cliente, `ult6_bs` y `prev6_bs`, `tendencia`, `ultima_compra`, trimestres) y
`tableroClientes` (tipo, zona y los 3 repuestos más comprados de cada cliente). Devuelve:

- `frase`: «La mitad de tus ventas viene de N clientes.» N es cuántos clientes, de mayor a menor, hacen falta para
  llegar al 50 % de lo vendido. `sub` da el % real de los 5 primeros (`top5_pct`).
- `dona`: de `donaTipos`, la misma función que arma la dona de `comoVamos` (5 porciones como máximo, «Otros»).
- `mejores`: los 5 primeros, con el ancho de su barra, el chip («Compra más», «Compra menos», «Igual», «Cliente
  nuevo» o «Sin compras», según `tendencia`), la «i» con las dos cifras y la última compra.
- `bajan`: los que bajaron 30 % o más (`variacion_pct` ≤ −30), del que más bajó al que menos, con «Llámale: compró X %
  menos que antes.» o «Llámale: no te compró nada en los últimos 6 meses.».
- `fichas`: por cliente, los trimestres («jul–sep 2022») con su alto relativo, el texto para lectores de pantalla y
  sus 3 repuestos más comprados.
- `nota` (clientes de demostración) y `pie`.

`quien_me_compra` y `dona_tipos` de `motor_ref.py` son la copia en Python; `tests/test_quien_me_compra.py` compara las
dos en 4 casos (otro dólar, más de 5 tipos de cliente y sin compras) y comprueba que `comoVamos` siga igual.

### `queSeVende(datos, dolar, hoy, fechaDolar)` — la pantalla «¿Qué se vende más?» (Piezta 7)

Devuelve todo lo que muestra la pantalla, ya armado:

- `frase`: «N repuestos no pueden faltar: dejan el X % de tus ventas.» N es la cantidad de repuestos de clase A de
  `rotacion` y X la suma de su `pct_valor`.
- `clases`: A, B y C con los nombres de REGLAS.md («Imprescindibles», «Importantes», «Ocasionales»), cuántos son, su
  parte de las ventas y la lista de repuestos; `barra_aria` los resume para lectores de pantalla.
- `acumulan`: la `acumulacion` y el `valor_acumulado_bs` de `rotacion`, con su frase.
- `temporada`: los 12 meses del índice general de `temporadas` (`alto_pct` respecto del mes más alto, `alta` si el
  índice es 1,1 o más, `vs_normal` como «+40 %»), la frase del mes pico y la nota de que viene de carparts.
- `prediccion`: la lista de `datos.prediccion` ordenada de más a menos probable, con el chip según el nivel del modelo
  (alta → «Muy probable», media → «Posible», baja → «Poco probable»), «En X de cada 100 casos…» para la «i» y la
  acción de `accionVenta`, que combina el nivel con el estado de `reposicion` (pedir ya, pronto, bien, sin ventas,
  sin datos). También el resumen («2 muy probables, 6 posibles y 22 poco probables») y «Ver los 30».
- `pie`: de `pieTexto`, el mismo pie de «¿Cómo vamos?».

`que_se_vende` y `accion_venta` de `motor_ref.py` son la copia en Python; `tests/test_que_se_vende.py` compara las dos
en 4 casos (con los niveles cruzados para pasar por todas las acciones, otra fecha y otro dólar, y sin predicción).

### `comoVamos(datos, dolar, hoy, periodo, fechaDolar)` — la pantalla «¿Cómo vamos?» (Piezta 5)

Devuelve todo lo que muestra la pantalla, ya armado; la página no suma ni calcula porcentajes. `periodo` es `"12m"`
(los 12 meses que terminan en el último mes con datos, contra los 12 anteriores) o `"todo"` (desde el primer mes):

- `frase`: «Este año vendiste Bs X, un Y % más/menos que el año pasado.» (con `"todo"`: «Desde agosto de 2022
  vendiste Bs X en N meses.»). Si la diferencia redondeada es 0 %, dice «lo mismo que el año pasado».
- `piezas`: unidades del período y su variación contra el año anterior (solo con `"12m"`).
- `comprar`: cuántos repuestos están en «pedir ya» (`reposicion`) y la suma de su `costo_bs`.
- `parado`: el dinero parado de `almacen` (`sin_ventas`). `comprar` y `parado` son de hoy: no cambian con el período.
- `meses`: una barra por mes con su alto en % del mes más alto (empate: el más reciente), el promedio, el título
  («Diciembre fue tu mejor mes») y el texto para lectores de pantalla.
- `temporada`: el mes con el índice de `temporadas` más alto, si pasa de 1,1, y el plazo más largo de los
  proveedores.
- `clientes`: dona por tipo de cliente, 5 porciones como máximo (de la quinta en adelante se juntan en «Otros»).
- `tipos`: ventas por tipo de repuesto (categoría del catálogo), con el ancho de cada barra en % de la primera.
- `pie`: hasta qué mes hay ventas y la fecha y el valor del dólar.

Los títulos usan `pluralNombre`: el plural de las palabras antes de « de » («Taller mecánico» → «los talleres
mecánicos», «Kit de embrague» → «los kits de embrague»). `filasVenta` es la lista de compras por cliente valoradas
que comparten `dashboard` y `comoVamos`. La frase de «¿Cómo vamos?» en `respuestasMenu` es la misma `frase`.
`como_vamos` de `motor_ref.py` es la copia en Python; `tests/test_como_vamos.py` compara las dos en 6 casos (los dos
períodos, otro dólar y otra fecha, más de 5 tipos de cliente, sin ventas y un año igual al anterior).

### `respuestasMenu(datos, dolar, hoy)` — la frase bajo cada pregunta del menú (Piezta 4)

Devuelve un objeto con una frase por pregunta del menú (`como-vamos`, `comprar`, `almacen`, `cuanto-y-a-quien`,
`que-se-vende`, `quien-me-compra`, `cotizar`, `como-funciona`). La página la muestra debajo del título y no calcula nada:

- **¿Cómo vamos?** La `frase` de `comoVamos` con los últimos 12 meses (desde la fase 5).
- **¿Qué tengo que comprar?** Cuántos repuestos están en «pedir ya» y en «pronto» (de `almacen`, que usa `reposicion`).
- **¿Qué tengo en el almacén?** Las dos frases del resumen de `almacen` (piezas guardadas, en camino y su valor).
- **¿Cuánto pido y a quién?** Para el repuesto más urgente (el primero con fecha límite), el proveedor más barato
  (`compararProveedores`) y el más rápido (menor plazo; empate: el más barato, después el código).
- **¿Qué se vende más?** El repuesto con más unidades en 12 meses (empate: el código menor).
- **¿Quién me compra?** El cliente con más compras y su porcentaje del total (de `dashboard`).
- **Cotizar y vender** el dólar oficial del día con dos decimales; **Cómo funciona por dentro**, una frase fija.

Los nombres de clientes y proveedores salen sin la marca «(ficticio)»: la nota única al pie ya dice que son datos de
demostración. `respuestas_menu` de `motor_ref.py` es la copia en Python; `tests/test_menu_preguntas.py` comprueba que
den lo mismo en tres casos y que las frases no tengan términos técnicos.

## Supuestos SINTÉTICOS

Estos valores no salen de MULTIPARTES ni de una fuente pública. Son supuestos del equipo para que el simulador funcione, y la app los muestra como tales.

| Supuesto | Valor | Dónde está |
|---|---|---|
| Costo por pedido (trámites y despacho) | 350 Bs por pedido | `parametros.costo_pedido_bs` |
| Costo del capital | 1,5 % al mes | `parametros.costo_capital_mensual` |
| Atraso extra cuando el proveedor no cumple | uniforme de 5 a 20 días | constante en `motor.js` |
| Reserva, cobertura y umbral de la regla «pide antes del…» | 15, 180 y 30 días | `parametros.reserva_dias`, `parametros.cobertura_dias`, `parametros.umbral_pronto_dias` |
| Llegada de lo que ya está en camino | a la mitad del plazo normal del proveedor asignado | constante en `motor.js` |
| Proveedores, plazos, costos en USD, precios, stock, punto de pedido y nivel máximo | ver `docs/datos/carparts.md` | `repuestos.csv`, `proveedores.csv` |

La **volatilidad del dólar** sí sale de datos reales: es el desvío de los cambios diarios del TCO del BCB desde el 27-06-2026, llevado a 90 días (por la raíz de 90). Con la serie al 12-11-2026 (139 días, último valor 11,70 Bs) da 15,0 % a 90 días. Es alta porque la serie incluye el salto de 9,73 a casi 12 Bs; si el dólar se calma, el número baja solo al regenerar los datos.

## Decisiones tomadas donde el contrato no alcanzaba

El contrato de la app dejaba algunos puntos abiertos o con resultados absurdos. Se decidieron de la forma más simple, y quedan anotados aquí:

1. **«Lo justo» es al menos 1 unidad.** El contrato decía mínimo 0. Con el stock actual, los 30 repuestos tienen A = 0 (stock y en camino cubren el plazo), y entonces A ganaba siempre porque no pagaba el costo de pedido de 350 Bs y las otras sí: puntaje 100 para A en los 30 repuestos y ningún dólar de quiebre. El simulador responde a «si pido hoy, ¿cuánto pido?»; si conviene o no pedir lo dice la vista de alertas.
2. **Lo que sobra al día 90 tiene valor.** La fórmula del contrato no lo contaba, y así cualquier unidad que no se vendiera en 90 días se contaba como dinero perdido. Ahora vale lo que costaría reponerla con el dólar de ese día. Es lo que hace que el dólar importe: si se espera que suba, comprar más hoy deja unidades que valen más mañana.
3. **El puntaje suma siempre 100.** Se cuentan los futuros que gana cada alternativa (los empates van a la primera, en el orden A, B, C, D) y se reparten los 100 puntos por el método del resto mayor, para que el redondeo no deje 99 o 101.
4. **`mejor`** es la alternativa que gana en más futuros, la misma que tiene el puntaje más alto.
5. **La normal y la exponencial se calculan a mano.** La normal es la suma de 12 números al azar menos 6, y la exponencial sale de una serie. Así JavaScript y Python dan el mismo resultado hasta el último decimal, cosa que no se puede asegurar con `Math.exp` y `math.exp`.
6. **Dólar de quiebre y sensibilidad usan los mismos 1.500 futuros que la recomendación.** Hasta el 24-11-2026 usaban 400 para responder más rápido, y eso daba un quiebre entre 0,15 y 0,25 Bs más alto que el de la recomendación en los 30 repuestos: con el dólar entre los dos valores, la pantalla recomendaba otra alternativa mientras la tarjeta decía que el quiebre no se había alcanzado. Con 1.500 la bisección tarda entre 60 y 120 ms por repuesto en Node. El motor conserva 400 como valor por defecto cuando no se le pasa `n`; la app y la guía le pasan siempre `n`.
7. **«¿Qué hubiera pasado?» arranca con el stock en el nivel máximo** al 1-11-2025, el mismo supuesto que usa SCRUM-55 para el arranque de 2022. Las tres políticas parten igual. Si la segunda mitad de `dos_pedidos` cae después del 31-10-2026, no se pide. El precio de venta sigue al dólar oficial del día (precio de `repuestos.csv` × dólar del día ÷ 11,75), y el stock se valora al dólar del día, de modo que todo queda en bolivianos de cada fecha.
8. **Días de margen y días de venta del capital** se redondean a días enteros. En las alertas, los días que faltan para el punto de pedido se redondean hacia abajo (días completos).

## Lo que muestra con los datos actuales

Con los supuestos de base (dólar de hoy y a 90 días = 11,75 Bs, sin cambio de venta, sin atraso, precio fijo en bolivianos), 1.500 futuros y la semilla 20261112, con el TCO al 12-11-2026:

- La mejor alternativa es A en los 30 repuestos, con un puntaje de 55 a 62. El stock actual alcanza para casi todos, así que comprar de más solo conviene si el dólar sube lo suficiente para pagar el costo del capital.
- Los 30 repuestos tienen dólar de quiebre: entre 12,30 y 12,55 Bs. En 18 cambia de A a B y en 12 de A a C. La app parte del oficial más reciente (11,70 Bs al 12-11-2026); con esa base el quiebre cae entre 12,25 y 12,50 Bs, con el mismo reparto. D no gana en ningún repuesto: con pedidos de una a cinco unidades, pagar dos veces los 350 Bs del pedido cuesta más de lo que ahorra repartir la compra.
- «¿Qué hubiera pasado?» (los 30 repuestos, noviembre de 2025 a octubre de 2026):

| Política | Ventas perdidas (unidades) | Capital promedio | Pedidos | Ganancia |
|---|---|---|---|---|
| Lo justo | 27,3 | Bs 32.634 | 38 | Bs 18.642 |
| Cubrir 60 días | 25,3 | Bs 35.742 | 25 | Bs 25.806 |
| Dos pedidos | 25,7 | Bs 34.526 | 50 | Bs 15.948 |

Con proveedores lentos y venta intermitente, comprar para 60 días perdió menos ventas, hizo menos pedidos y dejó más ganancia, además de comprar antes de la subida del dólar de junio de 2026.

## Cómo se corre la prueba

Hace falta Python 3.8 o superior y, para comparar con `motor.js`, Node.js (probado con la versión 22). Desde la raíz del repositorio:

```bash
python3 -m unittest tests.test_simulador_motor -v
```

La prueba arma los datos con `tests/_datos_motor.py` directamente desde los CSV de `data/processed/` (repuestos, proveedores, ventas, clasificación y tipo de cambio), con las mismas claves que `datos_app.json`. Comprueba:

- que `motor.js` y `motor_ref.py` dan lo mismo en 20 casos fijos (tolerancia 1e-9 en números; igualdad exacta en enteros y textos) y que el generador de azar da exactamente los mismos números;
- que la comparación falla si un lado usa otro costo por pedido u otro costo del capital (control negativo);
- que el costo puesto reproduce `repuestos.csv`;
- que los puntajes suman 100, el riesgo está entre 0 y 100, y `simular` con 1.500 futuros tarda menos de 300 ms por repuesto;
- que el dólar de quiebre separa bien las dos alternativas en al menos 10 repuestos;
- el orden y la regla de las alertas, el acumulado del plan con presupuesto y «¿Qué hubiera pasado?».

Si `node` no está instalado, las pruebas que lo necesitan se saltan con el mensaje «node no está instalado».
