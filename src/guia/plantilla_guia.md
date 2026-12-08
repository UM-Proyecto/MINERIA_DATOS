# Guía de estudio de Piezta

Esta guía es para que el equipo (Samuel, Sabrina y Fiorella) pueda explicar cada parte del portal sin ayuda: qué
muestra cada pregunta del menú, de dónde sale cada dato, cómo se calcula cada cifra y qué es real y qué es de
demostración.

> **Cómo se armó esta guía.** Ninguna cifra está escrita a mano. El script `src/guia/hechos.js` calcula cada número
> con el mismo motor y los mismos datos que usa el portal, y `src/guia/generar_guia.py` los pone en este texto. La
> prueba `tests/test_guia.py` vuelve a generar la guía y la compara con esta versión: si alguien cambia un número a
> mano, la prueba falla. Los datos usados son los del {{generado}}, con el dólar oficial de **{{tc}} Bs** del
> {{tc_fecha}}; si el dólar cambia, las cifras en bolivianos de los ejemplos cambian con él.

Contenido:

1. Piezta en una página
2. De dónde salen los datos
3. Cómo funciona por detrás
4. Pregunta por pregunta
5. Los cálculos, uno por uno, con un ejemplo
6. Qué es real y qué es de demostración
7. Preguntas probables del docente
8. Glosario

---

## 1. Piezta en una página

**Piezta** es una importadora de repuestos de auto **ficticia** de Santa Cruz de la Sierra, creada para el proyecto
integrador de Minería de Datos (Univalle). Su portal responde a una pregunta de negocio: **qué repuestos comprar,
cuántos, a quién y cuándo**, con la demanda real, el dólar del día y el plazo de los proveedores.

- **Sitio:** <https://piezta-univalle.pages.dev/#inicio>.
- **Tienda** (`/`): catálogo con precios en bolivianos y cotización sin cuenta.
- **Área de la empresa** (`/empresa`), con dos usuarios de demostración:
  - `importador` / `demo-importador`: el personal de compras, con el menú de siete preguntas;
  - `proveedor` / `demo-proveedor`: cada proveedor ve solo sus repuestos («Mis repuestos»).
- **Antes se llamó MULTIPARTES.** Hasta el 28 de noviembre de 2026 el proyecto usó la marca y el sitio de MULTIPARTES,
  una importadora real. Desde esa fecha no lleva nada tomado de su sitio (`docs/piezta/REGLAS.md`).

El menú son siete preguntas, sin grupos. Cada una abre con una frase-respuesta calculada desde los datos; al pie,
en chico, está «Cómo funciona por dentro», la única pantalla con términos técnicos.

| Pregunta | Dirección | Qué responde | Historias |
|---|---|---|---|
| ¿Cómo vamos? | `#como-vamos` | Ventas de los últimos 12 meses completos contra los 12 anteriores, qué hay que comprar hoy, dinero parado, meses, clientes y tipos de repuesto | SCRUM-79, Piezta 5 |
| ¿Qué tengo que comprar? | `#comprar` | Qué pedir y hasta cuándo («pide antes del…») y el plan con presupuesto | SCRUM-66 (HU-09), SCRUM-67 a 70, Piezta 3A |
| ¿Qué tengo en el almacén? | `#almacen` | Stock, próximos pedidos, cuánto dura cada repuesto, recibir y contar | Piezta 3B (HU-18) |
| ¿Cuánto pido y a quién? | `#cuanto-y-a-quien` | Proveedor más conveniente, cuánto pedir, qué pasa si cambia el dólar | SCRUM-53 a 64, 67 a 70, Piezta 6 |
| ¿Qué se vende más? | `#que-se-vende` | Imprescindibles, importantes y ocasionales; temporadas; el próximo mes | SCRUM-75, 80 y 81, Piezta 7 |
| ¿Quién me compra? | `#quien-me-compra` | De quién dependen las ventas y quién compra menos | SCRUM-76 y 79, Piezta 8 |
| Cotizar y vender | `#cotizar` | Cotizar por cantidad, catálogo, cotizaciones guardadas, registrar datos | SCRUM-72, 73, 74, 77 y 83 |
| Cómo funciona por dentro (al pie) | `#como-funciona` | Las técnicas, con fórmula y ejemplo | Proyecto integrador, Piezta 9 |

Las direcciones de antes (`#dashboard`, `#alertas`, `#simulador`, `#rotacion`, `#clientes`, `#mineria`, …) siguen
funcionando: llevan a su pregunta. En el celular el menú va arriba y se abre con «Menú». Dónde está el código de cada
historia se ve en el README.

---

## 2. De dónde salen los datos

### 2.1 Las ventas: el conjunto carparts (dato real)

- **Qué es.** `carparts` es un conjunto público de datos publicado con el libro *Forecasting with Exponential
  Smoothing* (Hyndman, Koehler, Ord y Snyder, 2008, editorial Springer). Tiene las ventas mensuales de
  {{n_series_carparts}} repuestos de auto, de enero de 1998 a marzo de 2002: 51 meses por repuesto.
- **Dónde está.**
  - Página del libro y de los datos: <https://robjhyndman.com/expsmooth/>
  - Descarga: <https://robjhyndman.com/expsmooth/expsmooth_data.zip>
  - Paquete R `expsmooth`, licencia GPL: <https://cran.r-project.org/package=expsmooth>
  - La copia que usamos está en `data/raw/datos/carparts/expsmooth_data.zip`, con su huella sha256 para comprobar que no
    cambió.
- **Por qué se eligió.** La empresa real que inspiró el proyecto no nos entregó sus ventas. carparts es la referencia
  académica para pronosticar demanda de repuestos, porque la mayoría de los meses no hay venta, como pasa con los
  repuestos reales: de las {{n_series_carparts}} series, {{n_intermitentes_carparts}} son de venta intermitente y
  {{n_irregulares_carparts}} irregular.
- **Qué se le hizo (SCRUM-55, `src/datos/carparts/adaptar_carparts.py`).**
  - Se eligieron {{n_repuestos}} repuestos con una regla escrita: 6 de cada combinación de tipo de demanda y clase
    ABC, entre las series completas con al menos 6 meses con venta.
  - Recibieron los códigos REP-0001 a REP-0030; el código original queda en la columna `codigo_carparts`.
  - **Las cantidades no se tocaron.** Solo se trasladaron las fechas: enero de 1998 pasa a ser {{mes_ini}} y marzo de
    2002, {{mes_fin}}. Así se pueden cruzar con el dólar de 2026. Es un supuesto: esas ventas no ocurrieron en esas
    fechas ni en Santa Cruz.
- **Archivo:** `data/processed/datos/carparts/ventas_mensuales.csv` (un repuesto por mes, con el mes nuevo, el mes original
  y las unidades).

### 2.2 El dólar oficial: Banco Central de Bolivia (dato real)

- **Qué es.** El tipo de cambio oficial: cuántos bolivianos cuesta un dólar según el Banco Central de Bolivia (BCB).
  Hoy: **{{tc}} Bs** por dólar, vigente el {{tc_fecha}}.
- **Cómo se trae (SCRUM-54).** El script `src/tipo_cambio/diario/obtener_tco_bcb.py`:
  1. lee la página pública <https://www.bcb.gob.bo/bcb_tco_publico_ultima_cotizacion.php>;
  2. quita el HTML, lee la tabla «Tipo de cambio oficial, diario» y comprueba que no falten días;
  3. guarda la página original con su huella sha256 en `data/raw/tipo_cambio/diario/`;
  4. guarda la serie limpia en `data/processed/tipo_cambio/diario/tco_bcb_diario.csv`.
- **Se actualiza solo (SCRUM-71).** GitHub Actions corre ese script dos veces al día (09:30 y 18:00 de Bolivia), con
  `.github/workflows/tco-diario.yml`. Si hay un valor nuevo, regenera los datos, la empresa, la tienda y esta guía,
  corre las pruebas y lo guarda en el repositorio.
- **Serie:** {{tc_serie_n}} días, desde el {{tc_serie_ini}} ({{tc_serie_ini_valor}} Bs). Antes de esa fecha el dólar
  oficial fue fijo, de 6,96 Bs.

### 2.3 Otros datos públicos

- **Flete desde China (INE, dato real, HU-31).** El Instituto Nacional de Estadística publica el valor CIF y FOB de
  las importaciones. La diferencia entre los dos es el flete y el seguro: desde China da **{{flete_china_pct}} %** del
  valor FOB. Está en `data/processed/datos/historico/hu31_costos_importacion.csv`.
- **Dólar paralelo (fuente privada, solo referencia).** {{tc_paralelo}} Bs al {{tc_paralelo_fecha}}: promedio de
  venta en plataformas de compraventa entre personas (P2P), leído una vez al día de dolarbolivia.net o, si no
  responde, de Binance P2P (`src/tipo_cambio/diario/obtener_paralelo.py`). **No entra en ningún cálculo.**

### 2.4 Lo que es de demostración y con qué regla se generó

La empresa real que inspiró el proyecto no nos dio sus proveedores, precios, stock ni clientes. Para que el portal
funcione, el equipo los generó con reglas escritas y una semilla fija: con la misma semilla, el resultado sale idéntico
cada vez.

| Dato | Regla | Archivo |
|---|---|---|
| {{n_prov}} proveedores | 3 de Brasil, 4 de China y 3 de EE. UU., cada uno con su Incoterm, plazo, variación del plazo y puntualidad; a cada repuesto se le sortea uno | `data/processed/datos/carparts/proveedores.csv` |
| Costo de fábrica en USD | Sorteado en un rango según la clase ABC: A de 5 a 35 USD, B de 15 a 70, C de 30 a 150 | `repuestos.csv`, columna `costo_unitario_usd` |
| Flete de Brasil y EE. UU. | Supuesto del equipo: no hay dato público en el repositorio | `proveedores.csv`, columna `flete_fuente` |
| Gastos de importación ({{ej_gastos_pct}} %) | Seguro, nacionalización y agente aduanero y comisión de gestión (HU-31) | `proveedores.csv`, columna `gastos_pct_cif` |
| Precio de venta | Costo final en Santa Cruz más un margen según la clase (35 %, 45 % o 60 %) | `repuestos.csv`, columnas `margen_pct` y `precio_venta_bs` |
| Stock y pedidos en camino | Se reprodujeron las ventas reales día por día desde agosto de 2022 con la regla (s, S), ver 5.6 | `repuestos.csv`, `compras_historicas.csv` |
| Nombres y categorías de los repuestos | carparts solo trae un código; el nombre se asignó por costo (SCRUM-74) | `data/processed/datos/catalogo/catalogo.csv` |
| {{cli_n}} clientes | Cada unidad vendida (real) se asignó a un cliente según su tamaño y su preferencia por la categoría (SCRUM-76) | `data/processed/datos/clientes/` |
| Tramos de descuento | {{tramo1}} a {{tramo2}}−1 unidades: {{tramo1_pct}} %; {{tramo2}} o más: {{tramo2_pct}} % | `src/simulador/motor.js`, `TRAMOS_EJEMPLO` |
| Costo por pedido y del dinero | {{costo_pedido}} por pedido y {{costo_capital}} al mes | `datos_app.json`, `parametros` |

En pantalla esto se dice una sola vez, en la nota fija del menú y de la tienda: «Ventas: base pública carparts.
Clientes, proveedores, precios y stock: datos de demostración.»

---

## 3. Cómo funciona por detrás

```
  DATOS ORIGINALES                 PREPARACIÓN (Python)                      PÁGINAS
  carparts (zip)  ──► carparts ──► ventas, proveedores, stock ─┐
  BCB (página)    ──► diario ────► tco_bcb_diario.csv ─────────┤
  catálogo        ──► catalogo ──► catalogo.csv ───────────────┼──► preparar_datos.py ──► datos_app.json
  clientes        ──► clientes ──► ventas por cliente ─────────┤                              │
  predicción      ──► predecir ──► prediccion.json ────────────┘                              ▼
                                                    generar_app.py + motor.js ──► área de la empresa
                                                    generar_tienda.py + motor.js ──► tienda

  EN INTERNET
  GitHub (rama main) ──► el servidor lee de ahí los datos y las dos páginas
  Cloudflare Pages   ──► servidor del portal (worker_api.js) + base D1 (cotizaciones, pedidos, movimientos, clientes)
  GitHub Actions     ──► dólar diario (tco-diario.yml) y publicación del servidor (portal-deploy.yml)
```

- **El motor (`src/simulador/motor.js`).** Hace todos los cálculos y arma todas las frases de las pantallas: costo
  final, pronóstico, regla «pide antes del…», almacén, simulación, cotización, tablero, rotación y las respuestas de
  cada pregunta. Está en JavaScript para que corra dentro de la página. Tiene una copia en Python (`motor_ref.py`) que
  solo sirve para probarlo: las dos versiones deben dar el mismo resultado. **Las páginas no calculan:** solo
  muestran lo que devuelve el motor o el servidor.
- **Los generadores.** `generar_app.py` y `generar_tienda.py` arman cada página en un solo archivo HTML, con los
  datos, el motor, el estilo y las fotos adentro. Por eso también abren sin internet desde `reports/`.
- **El estilo (`src/estilo/piezta.css`).** El sistema visual de Piezta, compartido por las dos páginas: colores,
  letra del sistema, tarjetas, botones de 44 px, menú translúcido, movimiento y las preferencias del sistema (menos
  movimiento, menos transparencia, más contraste). Sus reglas están en `docs/piezta/REGLAS.md`.
- **El servidor (`src/portal/worker_api.js`).** Corre en Cloudflare.
  - Entrega la tienda en `/` y el área de la empresa en `/empresa`.
  - Controla quién entra (sesión firmada, con un rol por usuario).
  - Guarda en la base D1 cotizaciones, ventas, pedidos a proveedores, recepciones, conteos y clientes nuevos.
  - **Recalcula cada precio con el motor.** No confía en el precio que manda el navegador.
  - Lee los datos y las páginas desde la rama `main` de GitHub, así que un cambio en `main` se ve en el sitio en unos
    minutos, sin volver a publicar.
- **Las pruebas (`tests/`).** {{n_pruebas}} pruebas automáticas en {{n_archivos_prueba}} archivos, con
  `python -m unittest discover -s tests`, y {{n_e2e}} pruebas en el navegador (`tests/e2e`). Entre otras cosas
  comprueban que el motor en JavaScript y su copia en Python den lo mismo, que la predicción no use datos del futuro,
  que cada precio del servidor coincida con el motor, que ninguna pantalla de negocio muestre términos técnicos, que
  las frases cambien con los datos y que esta guía no tenga números escritos a mano.

---

## 4. Pregunta por pregunta

Cada pregunta abre con su frase-respuesta, calculada por el motor. Los íconos «i» explican cada indicador en una
frase, y al pie de cada pantalla van la fecha de los datos y la del dólar.

### 4.1 Tienda (`/`) — SCRUM-72, 74 y 78

- **Qué muestra:**
  - **Encabezado fijo y translúcido:** las secciones, un buscador, el chip «mi auto», «Mi cotización» con el número de
    productos y un enlace discreto a «Acceso empresa».
  - **Portada:** el dólar oficial de hoy, «El repuesto de tu auto, con su precio al instante.», cuatro etiquetas de
    colores (la del descuento sale de los tramos del motor) y «¿Qué auto tienes?»: marca, modelo y año de la tabla de
    aplicaciones. «Mi auto» filtra el catálogo y se guarda en el navegador (`localStorage`), así que sigue al volver.
  - **¿Qué estás buscando?:** el dibujo del auto aprobado por el equipo, con un punto de color por categoría que filtra
    el catálogo, y debajo las 8 categorías con su color, su ícono y cuántas opciones tienen. Cada categoría tiene su
    color en `src/estilo/piezta.css` (REGLAS.md).
  - **Catálogo:** cada tarjeta tiene la foto sobre el color de su categoría, el sello «Le sirve a tu …» (verde) o
    «Confírmalo con nosotros» (ámbar) según el auto elegido y la tabla de aplicaciones, qué es en una línea, el stock en
    palabras (`Motor.stockTienda`: «Hay 10 en almacén», «Queda 1 · llegan 5 hacia el …», «Agotado · llega el …», con
    la fecha del pedido en camino más cercano que da `/api/stock`), el precio, WhatsApp y «Agregar». Los filtros son
    botones: Todos, Hay en almacén y Menor precio. Con un auto elegido, el título dice «Para tu …».
  - **Ficha del repuesto:** sale de la tarjeta, con qué es, cuándo cambiarlo, los autos compatibles (de demostración),
    los descuentos por cantidad, la disponibilidad, «Agregar» y «Consultar por WhatsApp».
  - **Buscador que perdona errores** (`Motor.buscarRepuestos`): por nombre, categoría y código, sin importar tildes,
    mayúsculas ni pequeños errores de tipeo («bujia», «pastilla», «filtro aseite»). Si no encuentra nada: «No
    encontramos ‘…’» con las tres salidas de la ayuda.
  - **WhatsApp** (`Motor.enlaceWhatsapp`): «Hola Piezta, busco … para mi …. ¿Lo tienen?» en un enlace `wa.me`. El
    número es un parámetro de `generar_tienda.py`; mientras no haya uno real, el botón muestra el mensaje y avisa que es
    de demostración.
  - **«Mi cotización» como carrito** (`Motor.cotizarCarrito`): «Agregar» suma el repuesto (una miniatura vuela hasta el
    botón). En el panel, cada repuesto tiene − y +, su subtotal y el aviso «Agrega 7 unidades más y obtienes 5 % de
    descuento»; el total se actualiza al instante. Se pide solo el correo (el nombre es opcional) y al enviar llega la
    confirmación con el número y el PDF de todos los repuestos juntos. Lo que se va armando queda en el navegador
    (`localStorage`). En el celular, una barra fija abajo dice «Mi cotización · N · Bs total». El servidor guarda la
    cotización con sus líneas (`cotizacion_lineas`) y «Marcar como venta» descuenta el stock de cada una.
  - **Demanda no atendida, sin datos personales:** la tienda registra en D1 las búsquedas sin resultado, los autos sin
    repuestos, «mi auto no está» (con el auto escrito), las consultas de repuestos agotados y los pedidos de «Pídenos el
    repuesto» (su correo va aparte, solo para responder). Un correo o teléfono escrito en el texto se tacha. La tienda lo
    avisa en la ayuda y en el pie.
  - **¿No encuentras tu auto o el repuesto?:** «Mi auto no está en la lista», al final de marcas y modelos, muestra todo
    el catálogo con un aviso; un auto sin repuestos registrados lo dice («Todavía no tenemos repuestos registrados para
    tu …»), nunca una página vacía. Tres salidas: «Pídenos el repuesto» (formulario corto que valida en línea y se guarda
    en el servidor como solicitud, `POST /api/solicitudes`: «Te escribimos en 24 horas»), «Escribir por WhatsApp» y «Ver
    todos los repuestos».
  - **El resto:** «¿No encuentras tu auto o el repuesto?», quiénes somos y contacto, con marcadores entre corchetes
    (por ejemplo `[Dirección de la tienda]`), porque Piezta no existe; y el acceso al área de la empresa, en azul
    profundo como el pie. El negro va solo en texto.
- **Para qué:** que el cliente vea precios y cotice sin llamar. Cada cotización queda guardada y es un dato de demanda,
  aunque el cliente no compre.
- **Datos:** catálogo (`data/processed/datos/catalogo/catalogo.csv`), precio de lista por el dólar del día y stock.
- **Ejemplo:** {{cot_nombre}} ({{cot_id}}), 12 unidades → {{cot_total}}. El cálculo está en 5.8.
- **Cotización por correo (SCRUM-83):** al cotizar se pide un correo y se valida su forma. Al «enviar», la pantalla
  muestra cómo llegaría el correo, con la cotización en PDF adjunta. **El envío es de demostración:** no sale ningún
  correo; el servidor guarda la dirección y la hora junto a la cotización. La cotización imprimible la arma
  `src/portal/cotizacion_doc.js`, el mismo código en la tienda y en la empresa.

### 4.2 Entrada (`/empresa`)

Pantalla de usuario y clave. Los usuarios son de demostración y están escritos en el servidor; la sesión dura unas
horas y va firmada con una clave secreta guardada en Cloudflare.

### 4.3 ¿Cómo vamos? — SCRUM-79 y Piezta 5

Es la primera pantalla. Todas sus cifras y frases las arma `Motor.comoVamos`.

- **Arriba (datos al {{rp_hoy}}):** «{{cv_frase}}» El control «Últimos 12 meses / Desde 2022» cambia todas las cifras;
  con «Desde 2022» la frase es «{{cv_frase_todo}}».
- **Tres tarjetas:** piezas vendidas, {{cv_piezas}} ({{cv_piezas_txt}}); «Para comprar hoy», {{cv_comprar}}
  ({{cv_comprar_bs}}, con enlace a «¿Qué tengo que comprar?»); «Dinero parado en el almacén», {{cv_parado}}
  {{cv_parado_txt}}. Estas dos son de hoy y no cambian con el período.
- **Ventas de cada mes:** columnas en bolivianos, el mes más alto en azul fuerte y una línea punteada con el promedio.
  El título es la conclusión: «{{cv_mes_tit}}». Debajo, el aviso de temporada: «{{cv_temporada}}».
- **Quién te compra:** dona por tipo de cliente, con 5 porciones como máximo: «{{cv_cli_tit}}» ({{cv_cli}}).
- **¿Qué vendes más?:** barras por tipo de repuesto y «Ver los {{cv_tipos_n}} tipos»: «{{cv_tip_tit}}».
- **Ver detalle en tablas:** ventas de cada mes, por año y por repuesto.
- **Cómo se calcula:** unidades de las compras por cliente (`data/processed/datos/clientes/ventas_por_cliente.csv`) ×
  precio de lista de hoy, con el dólar del día (el mismo precio para todos los meses, para poder compararlos). «Los
  últimos 12 meses completos» son los que terminan en {{db_ult_mes}}. El mes en curso no cuenta para la frase, el mejor
  mes, el promedio ni la comparación: aparece al final del gráfico, en un tono más claro y con «(en curso)» (ver la
  pregunta 35 del capítulo 7). En total: {{db_total}} ({{db_unidades}} unidades de {{mes_ini}}
  a {{mes_fin}}); los 5 mejores clientes suman el {{db_top5}}.

### 4.4 ¿Qué tengo que comprar? — SCRUM-66 (HU-09), SCRUM-67 a 70 y Piezta 3A

Todas sus cifras y frases las arma `Motor.queComprar`, sobre la regla «pide antes del…» (5.13, `Motor.reposicion`).
Con los datos al {{rp_hoy}}, los {{n_repuestos}} repuestos quedan en {{rp_pedir}} «Pedir ya», {{rp_pronto}} «Pronto»,
{{rp_bien}} «Bien» y {{rp_sin_ventas}} «Sin ventas».

- **Arriba:** «{{qc_frase}}» Debajo, en gris: «{{qc_sub}}» La insignia roja del menú cuenta lo mismo.
- **¿Cuánto tienes para comprar?** (`Motor.alcanzaPara`): se escribe un monto y responde al instante, del más urgente
  al menos urgente. Con {{qc_presu_mitad}}: «{{qc_alc_mitad}}» Con todo lo necesario y Bs 1.000 más: «{{qc_alc_todo}}»
  Una barra muestra lo que cuesta cada repuesto y hasta dónde llega el dinero; las tarjetas que no entran dicen «No
  alcanza».
- **Pedir hoy** (punto rojo): una tarjeta por repuesto. {{qc_card1}}. «Pedir» crea el pedido con la API de pedidos
  (`POST /api/pedidos`) y la tarjeta pasa a «Pedido el … · llega el …».
- **{{qc_prox_tit}}** (punto ámbar): los «Pronto», con su fecha límite, el repuesto y el costo. Hoy: {{qc_prox_n}}.
- **Abajo:** «{{qc_bien_tit}}» ({{qc_bien_txt}}) y «¿Cómo lo sabe Piezta?»: «{{qc_como}}»
- **Descargar pedido** (`Motor.pedidoPorProveedor`): lo marcado, agrupado por proveedor, en CSV para Excel (separado
  con «;» y coma decimal) o en una página para imprimir o guardar como PDF. Con lo de hoy: {{qc_desc}}.
- **Cada tarjeta** tiene «Ver en detalle cuánto y a quién →», que abre «¿Cuánto pido y a quién?» con ese repuesto.
- **Ver detalle de los repuestos:** los {{n_repuestos}} con su estado y qué hacer, por ejemplo «{{rp22_texto}}».
- **Lo que te piden y no tienes** (`Motor.resumenDemanda`): frases del mes armadas con la demanda no atendida de la
  tienda («3 clientes buscaron repuestos para MAZDA BT-50 este mes», ««Filtro de aire»: 2 búsquedas sin resultado») y la
  lista de pedidos de clientes con su estado (nueva o respondida) y «Marcar respondida». Solo en el portal.
- **Las pantallas de antes** («Alertas de reposición» y «Plan de compra con presupuesto», `Motor.planPresupuesto`)
  quedan en «Cómo funciona por dentro». La regla clásica (punto de pedido y nivel máximo, 5.6, `Motor.alertas`) daría
  {{al_pedir}} «Pedir ya», {{al_vigilar}} en vigilancia y {{al_cubierto}} cubiertos. Por qué se cambió: 7.2.

### 4.5 ¿Qué tengo en el almacén? — Piezta 3B

- **Arriba:** «{{alm_frase}}», «{{alm_valor}}» y «{{alm_estado}}», con los botones «Recibir mercadería» y «Contar el
  almacén».
- **Tus próximos pedidos:** los {{alm_prox_n}} repuestos con fecha límite, del más cercano al más lejano. El primero:
  «{{alm_prox1}}». Los urgentes tienen «Pedir ahora», que crea el pedido con la cantidad sugerida. Debajo, el aviso de
  temporada: {{alm_temporada}}.
- **¿Cuánto te dura cada repuesto?:** barras en semanas, roja si hay que pedir ya, ámbar si es pronto y verde si
  alcanza. El primero: «{{alm_dura1}}».
- **{{alm_sv_tit}}:** «{{alm_sv_parado}}» No vuelvas a pedirlos hasta que un cliente los busque.
- **Recibir mercadería:** cada pedido en camino se marca «Recibido completo» o «Llegó menos»; sube el stock y las
  fechas se recalculan sin recargar.
- **Contar el almacén** (como la HU-18): elegir los repuestos, escribir lo contado sin ver lo que dice el sistema y
  explicar cada diferencia con un motivo obligatorio (dañado, perdido, error de registro u otro). Cada diferencia queda
  como un ajuste con su motivo, el usuario y la fecha.
- **Historial:** al tocar un repuesto, sus ventas, pedidos, recepciones y ajustes.
- **Aviso al vender:** si al marcar una venta el repuesto cambia de estado, aparece «Vendiste 2 unidades de … Ahora
  hay que pedirlo antes del …», con «Ver pedido →».
- **Funciones:** `Motor.almacen` y `Motor.avisoVenta`.

### 4.6 ¿Cuánto pido y a quién? — SCRUM-53 a 64, 67 a 70 y Piezta 6

Junta la comparación de proveedores y el simulador de compra. Usa `Motor.compararProveedores`, `simular`,
`quiebreDolar` y `sensibilidad`. `#cuanto-y-a-quien/REP-0022` abre ese repuesto.

- **Ejemplo:** {{cu_id}} ({{cu_nombre}}), con los supuestos de base.
- **Arriba:** «Te conviene pedir {{cu_rec_q}} a {{cu_prov}}.» y qué hacer si cambia el dólar: {{cu_quiebre}}.
- **Paso 1, «¿A quién?»:** los {{cu_n_prov}} proveedores con el costo final de una unidad en Santa Cruz (con flete y
  aduana). El más conveniente es {{cu_prov}}: {{cu_prov_bs}}, llega en {{cu_prov_plazo}} días y cumple a tiempo
  {{cu_prov_cumple}} de cada 10 veces. Elegir otro recalcula todo.
- **Paso 2, «¿Cuánto?»:** «Lo justo», «Para 1 mes más», «Para 2 meses más» y «En dos partes», cada una con cantidad,
  costo final, «X de cada 10 veces te quedarías sin stock» y ganancia esperada. La recomendada es «{{cu_rec}}»: gana
  en {{cu_rec_gana}} de cada 100 futuros, te quedarías sin stock {{cu_rec_sin}} de cada 10 veces y deja
  {{cu_rec_gan}} en promedio.
- **«¿Y si cambia algo?»:** el dólar en 90 días, las ventas y el atraso del proveedor recalculan al instante. «Lo que
  más cambia tu ganancia es {{cu_sens}}».
- **«Pedir esta opción»** crea el pedido; **«Cómo lo calculamos»** explica los {{simulaciones}} futuros posibles y
  lleva a «Cómo funciona por dentro».

### 4.7 ¿Qué se vende más? — SCRUM-75, 80 y 81, Piezta 7

Todas sus cifras y frases las arma `Motor.queSeVende`.

- **Arriba (datos al {{rp_hoy}}):** «{{qv_frase}}»
- **Imprescindibles, importantes y ocasionales** (la clase ABC con nombres simples, 5.1): {{qv_barra}} Al lado:
  «{{qv_acu}}», con enlace al almacén.
- **¿En qué meses se vende más?** (índice estacional, 5.11): temporada alta en {{qv_altas}}. «{{qv_mes_frase}}» El
  calendario viene de carparts.
- **¿Qué se venderá el próximo mes?** (regresión logística, 5.9): «{{qv_resumen}}» Cada repuesto lleva «Muy
  probable», «Posible» o «Poco probable»; el porcentaje va en el ícono «i». La acción combina el chip con el estado de
  reposición. Por ejemplo: {{qv_p0}}.

### 4.8 ¿Quién me compra? — SCRUM-76 y 79, Piezta 8

Todas sus cifras y frases las arma `Motor.quienMeCompra`.

- **Arriba:** «{{qm_frase}}» Debajo: «{{qm_sub}}» Nota fija: «{{qm_nota}}»
- **Dona por tipo de cliente:** {{qm_dona}}.
- **Tus 5 mejores clientes:** barras en bolivianos con un chip «Compra más», «Compra menos» o «Igual» (últimos 6
  meses contra los 6 anteriores) y su última compra. El primero: {{qm_m0}}.
- **Clientes que compran menos:** {{qm_bajan}}, cada uno con «Llámale: compró X % menos que antes». El que más bajó:
  {{qm_b0}}.
- **Al tocar un cliente:** panel con sus compras de los {{qm_f_n}} trimestres y sus 3 repuestos más comprados. Para el
  primero: {{qm_f_top}}.
- **Cotizaciones que no se cerraron** (`Motor.resumenDemanda`): cuántas cotizaciones de este mes no se marcaron como
  venta y su monto, con un enlace a la lista. Solo en el portal.

### 4.9 Cotizar y vender — SCRUM-72, 73, 74, 77 y 83

Una sola pantalla que junta el catálogo, el cotizador, las cotizaciones guardadas y el registro de repuestos y
clientes. Sus cifras y frases salen de `Motor.vitrina`, `Motor.panelCotizar` (sobre `cotizar`, 5.8) y
`Motor.resumenCotizaciones`; lo guardado, de la API del portal.

- **Arriba:** «{{vv_frase}}» Debajo: «{{vv_sub}}»
- **¿Qué repuesto buscas?:** buscador grande y {{vv_tipos}} tipos para filtrar (y, plegado, el filtro por vehículo).
  Cada resultado es una tarjeta con foto, precio en Bs del día, si hay y «Cotizar». Por ejemplo, {{vv_card}}. Las fotos
  tienen licencia libre; sus créditos están al pie del buscador.
- **Cotizar** se abre como panel desde la tarjeta: cantidad (con − y +), los tramos de descuento con el que
  corresponde marcado, el total y el stock. Con 12 unidades de {{cot_nombre}}: total {{vv_total}}; «{{vv_desc}}»
  «{{vv_ahorro}}» «{{vv_sig}}» «{{vv_stock}}»
- **Cliente:** se busca por nombre o se registra ahí mismo. «Guardar cotización» la guarda con su número y «Enviar por
  correo» además muestra el correo de demostración, como la tienda (no sale ningún correo).
- **Cotizaciones:** la lista con «Todas», «Sin vender» y «Vendidas», «Ver PDF», «Marcar como venta» (descuenta el
  stock, pide confirmación y, si el repuesto cambia de estado, muestra el aviso de 4.5) y «Descargar en Excel». La
  frase de arriba de la lista, por ejemplo: «{{vv_cz_frase}}»
- **Agregar repuesto** (uno por uno o varios con un archivo CSV) y **Agregar cliente:** formularios con validación en
  línea; el servidor vuelve a validar y guarda en D1. Lo nuevo aparece enseguida en el buscador.
- **Editar** (en cada tarjeta, solo el importador): cambia nombre, tipo, proveedor, costo, margen o stock.
- **Las direcciones de antes** (`#catalogo`, `#cotizaciones`, `#cargar`) llevan aquí.

### 4.10 Vista del proveedor — SCRUM-78

El proveedor ve solo «Mis repuestos»: su estado, cuánto se le pediría, el monto estimado y su puntualidad. Lo que no
es suyo no se lo entrega el servidor, y las direcciones de la empresa no le muestran nada.

### 4.11 Cómo funciona por dentro — Piezta 9

La única pantalla con términos técnicos: es para el docente y la defensa. Una página con índice fijo y una sección por
técnica, cada una con qué pregunta responde, su fórmula, un ejemplo con {{ej_id}} calculado por `Motor.comoFunciona`
y dónde se usa:

1. **Datos:** lo real (carparts, BCB, flete del INE desde {{cf_flete_real}}) y lo de demostración (flete desde
   {{cf_flete_sup}}, clientes, proveedores, precios, stock), con fechas.
2. **Clasificación de la demanda:** {{cf_a}} repuestos de clase A suman el {{cf_a_pct}}; tipo de demanda con ADI y
   CV² (5.1 y 5.2).
3. **Pronóstico:** el SBA da {{cf_sba}} por mes para {{ej_id}}, el promedio de 12 meses {{cf_prom12}} y la regla
   nueva {{cf_nueva_mes}} (5.4 y 5.13).
4. **Regla de reposición:** la clásica y la nueva, con la tabla de REP-0022, REP-0023, REP-0029 y REP-0030
   ({{cf_cambian}} de los {{n_repuestos}} cambian de estado).
5. **Simulación de Monte Carlo:** puntaje, dólar de quiebre y sensibilidad (5.7).
6. **Regresión logística:** el cálculo de {{ej_id}} término por término (p = {{cf_p}}; el portal muestra {{cf_p_portal}}
   porque los coeficientes publicados están redondeados), la validación, las matrices de confusión y la calibración
   (5.9).
7. **Calidad:** las pruebas y la equivalencia JavaScript/Python de las {{cf_n_fun}} funciones del motor.
8. **Demanda no atendida:** cómo se registra lo que piden y no hay (sin nombre ni correo) y por qué es un dato propio
   para minería de datos: las ventas muestran lo que se vendió; este registro, lo que se pidió y no se pudo vender
   (demanda censurada).

Un anexo trae los ingresos y gastos del servicio. Cada sección tiene «Ver la pantalla técnica completa», donde se
abren las pantallas de antes:

#### Simulador de compra — SCRUM-53 a SCRUM-64

Cuatro alternativas (A: lo justo, la misma cantidad que «¿Qué tengo que comprar?», que cubre el plazo, la reserva y
{{rp_cobertura}} días de venta; B: 30 días más; C: 60 días más; D: la cantidad de C en dos pedidos) evaluadas en
{{simulaciones}} escenarios de 90 días. Para {{ej_id}} con {{ej_prov}}, sin mover los supuestos:

| Alternativa | Cantidad | Puntaje (de 100) | Riesgo de quedarse sin stock | Ganancia media | Escenario desfavorable |
|---|---|---|---|---|---|
| A | {{mc_A_cant}} | {{mc_A_puntaje}} | {{mc_A_riesgo}} de 100 | {{mc_A_gan}} | {{mc_A_p10}} |
| B | {{mc_B_cant}} | {{mc_B_puntaje}} | {{mc_B_riesgo}} de 100 | {{mc_B_gan}} | {{mc_B_p10}} |
| C | {{mc_C_cant}} | {{mc_C_puntaje}} | {{mc_C_riesgo}} de 100 | {{mc_C_gan}} | {{mc_C_p10}} |
| D | {{mc_D_cant}} | {{mc_D_puntaje}} | {{mc_D_riesgo}} de 100 | {{mc_D_gan}} | {{mc_D_p10}} |

Gana la alternativa {{mc_mejor}}. Si el dólar pasa de **{{mc_quiebre}} Bs** en 90 días, la mejor deja de ser
{{mc_quiebre_antes}} y pasa a ser {{mc_quiebre_despues}}. El supuesto que más pesa es {{sens_1}} ({{sens_1_bs}}); el
que menos, {{sens_3_bs}}.

#### Predicción de ventas — SCRUM-80

La probabilidad de vender al menos una unidad en {{pr_mes}}: {{pr_alta}} repuestos «probables» (50 % o más),
{{pr_media}} «posibles» (entre {{pr_youden}} y 50 %) y {{pr_baja}} «poco probables». El más probable es
{{ej_nombre}} ({{ej_id}}), con {{pr_p}}. AUC {{pr_auc}} contra {{pr_auc_regla}} de la regla simple; Brier {{pr_brier}}
contra {{pr_brier_base}}. Resultado en `data/processed/analisis/prediccion_venta/prediccion.json`, calculado por
`src/analisis/prediccion_venta/predecir_venta.py`.

#### Importancia y rotación (ABC) — SCRUM-81

{{rt_A}} repuestos de clase A concentran el {{rt_A_pct}} de {{rt_total12}}. Acumulación en {{rt_acum}} repuestos
({{rt_acum_bs}} parados) y baja rotación en {{rt_baja}}. {{rt_A_alta}} son A de rotación alta («no pueden faltar») y
{{rt_C_baja}} C de rotación baja («no reponer»). Función `Motor.rotacion`.

#### Temporadas de venta — SCRUM-75

El mes de mayor venta es {{tm_pico}} ({{tm_pico_i}} veces el promedio) y el de menor, {{tm_flojo}}
({{tm_flojo_i}}). Los meses de temporada alta son {{tm_n_fuertes}}: {{tm_fuertes}}. Como las fechas se trasladaron, el
calendario es el de carparts, no el de Santa Cruz.

#### Clientes que más compran — SCRUM-76

Los {{cli_n}} clientes ordenados por compras, en temporada alta y fuera de ella. El tipo que más compra es
{{cli_tipo_top}}, con {{cli_tipo_top_pct}}. Función `Motor.tableroClientes`.

#### Comparar proveedores y plan de compra — SCRUM-67 a 70

El costo final en Santa Cruz con cada proveedor (`Motor.compararProveedores`, ejemplo en 5.5) y el plan con
presupuesto (`Motor.planPresupuesto`). Hoy son el paso 1 de 4.6 y, en palabras simples, «¿Cuánto tienes para
comprar?» de 4.4. Las «Alertas de reposición» y el plan siguen completos en la sección 4, «Regla de reposición».

---

## 5. Los cálculos, uno por uno, con un ejemplo

### 5.1 Clase ABC y principio de Pareto

- **Idea:** pocos repuestos explican la mayor parte de las ventas (principio de Pareto, también llamado «80/20»).
- **Regla:**
  1. Se ordenan los repuestos de mayor a menor valor vendido.
  2. Se suma el porcentaje acumulado.
  3. Los que llegan hasta el 80 % son clase A, hasta el 95 % clase B y el resto clase C.
- **Ejemplo (12 meses):** el primero es {{rt_1_id}}, con {{rt_1_bs}}, que es el {{rt_1_pct}} del total; con el
  segundo, {{rt_2_id}} ({{rt_2_bs}}), el acumulado llega a {{rt_2_pct}}. Siguiendo así, {{rt_A}} repuestos llegan al
  {{rt_A_pct}}: esos son los de clase A.
- **Ojo, hay dos clases ABC:**
  - la de la pantalla de rotación es por dinero de los últimos 12 meses;
  - la de SCRUM-55 (alertas, simulador) es por unidades sobre las {{n_series_carparts}} series de carparts.

### 5.2 Tipo de demanda: ADI y CV² (Syntetos y Boylan)

- **ADI**, intervalo medio entre ventas: meses con dato ÷ meses con venta.
- **CV²:** el cuadrado de (desvío ÷ media) de las cantidades, contando solo los meses con venta. Mide qué tan
  distinto es el tamaño de cada venta.
- **Clasificación:**

  | | CV² ≤ 0,49 | CV² > 0,49 |
  |---|---|---|
  | **ADI ≤ 1,32** | suave | errática |
  | **ADI > 1,32** | intermitente | irregular |

- **Ejemplo:** {{ej_id}} vendió en {{ej_meses_venta}} de 51 meses, así que ADI = {{ej_adi}}; CV² = {{ej_cv2}}. Por
  eso es «{{ej_tipo}}».

### 5.3 Promedio móvil

- **Qué es:** el promedio de los últimos 12 meses, recalculado mes a mes. Suaviza los altibajos para ver la
  tendencia.
- **Ejemplo:** en los 12 meses hasta {{db_ult_mes}} se vendieron {{db_ult12_u}} unidades; ÷ 12 = {{db_pm_ult}} por
  mes. Un año antes el promedio era {{db_pm_prev}}.

### 5.4 Pronóstico: método SBA (Croston corregido)

- **El problema:** con venta ocasional, un promedio simple se equivoca, porque mezcla los meses sin venta con los
  meses con venta.
- **El método de Croston** separa dos cosas y las suaviza con α = 0,1:
  - **z**: el tamaño típico de una venta, cuando la hay;
  - **p**: cada cuántos meses hay una venta.
- **La corrección SBA** (Syntetos y Boylan) multiplica por (1 − α/2) para no sobreestimar.
- **Fórmula:** pronóstico mensual = (1 − α/2) × z ÷ p.
- **Ejemplo con {{ej_id}}** (últimos 12 meses: {{ej_ultimos12}}):
  - después de recorrer los 51 meses, z = {{sba_z}} unidades y p = {{sba_p}} meses;
  - pronóstico = 0,95 × {{sba_z}} ÷ {{sba_p}} = **{{sba_mes}} unidades por mes** ({{sba_dia}} por día);
  - el promedio simple de los 51 meses da {{ej_promedio_simple}}.
- **Repuestos de venta regular:** se usa el promedio de los últimos 12 meses.
- **Función:** `Motor.pronostico`.

### 5.5 Costo puesto en Santa Cruz, Incoterm y aduana

- **Costo puesto:** lo que cuesta tener una unidad en el almacén de Santa Cruz.
- **Fórmula:** costo puesto = precio de fábrica × (1 + flete %) × (1 + gastos %), en dólares; después se multiplica
  por el dólar del día.
- **El Incoterm** (regla internacional de comercio) dice qué gastos de envío ya incluye el precio:
  - **EXW:** se retira en la fábrica, y se suman 3 puntos de traslado al flete;
  - **FOB:** puesto en el barco de origen, se suma el flete;
  - **CIF:** incluye flete y seguro hasta destino, no se suma flete.
- **Ejemplo:** {{ej_id}} cuesta {{ej_usd}} USD en fábrica.
  - Con {{ej_prov}} (CIF): fábrica {{ej_fabrica_bs}} + gastos {{ej_gastos_bs}} = **{{ej_costo_puesto}}**.
  - Con {{fob_prov}} (FOB): fábrica {{fob_fabrica}} + flete {{fob_flete}} ({{fob_flete_pct}} %) + gastos {{fob_gastos}}
    = **{{fob_total}}**.
- **Función:** `Motor.costoPuesto`.

### 5.6 Política de reposición (s, S) y stock de seguridad

- **Regla:** cuando el stock más lo que viene en camino baja hasta **s** (punto de pedido), se pide hasta llegar a
  **S** (nivel máximo).
- **s** = venta media × (plazo + 30 días) ÷ 30, más un **stock de seguridad**: z desvíos de la venta.
  - z = 1,65 para A, 1,28 para B y 0,84 para C, que cubren cerca del 95 %, 90 % y 80 % de los casos.
- **S** = s + 1, 2 o 3 meses de venta (A, B o C).
- **Ejemplo:** {{ej_id}}, s = {{ej_s}}, S = {{ej_S}}; stock {{ej_stock}} + en camino {{ej_camino}} = {{ej_posicion}}, que {{ej_posicion_vs_s}}.
- **La misma regla generó el stock histórico de demostración (SCRUM-55):** desde agosto de 2022 se reprodujeron las
  ventas reales día por día y, una vez al mes, se aplicó esta regla.

### 5.7 Simulación de Monte Carlo

- **Idea:** el futuro es incierto, así que en vez de calcular un solo resultado se generan {{simulaciones}}
  escenarios posibles al azar y se ve qué pasa en cada uno.
- **En cada escenario se sortea:**
  - la venta de cada mes (un mes real de los últimos 24, ajustado por el supuesto de venta);
  - el plazo de entrega del proveedor (su plazo normal ± su variación, con atrasos extra según su puntualidad);
  - el dólar a 90 días, con la volatilidad medida en la serie del BCB.
- **Para cada alternativa** se simulan los 90 días: llegan los pedidos, se vende lo que haya, se cuentan las ventas
  perdidas, el dinero inmovilizado y la ganancia.
- **Puntaje:** de cada 100 escenarios, en cuántos esa alternativa dejó más ganancia que las otras tres.
- **Semilla fija ({{semilla}}):** el resultado se puede repetir exactamente.
- **Dólar de quiebre:** se repite la simulación con dólares de 9 a 15 Bs (cada 5 centavos) y se busca dónde cambia
  la alternativa ganadora: {{mc_quiebre}} Bs en el ejemplo.
- **Sensibilidad:** se lleva cada supuesto de un extremo al otro, sin tocar los demás, y se mide cuánto cambia la
  ganancia.
- **Funciones:** `Motor.simular`, `Motor.quiebreDolar` y `Motor.sensibilidad`.

### 5.8 Cotización con tramos de descuento

- **Regla:** precio por unidad = precio de lista × (1 − descuento del tramo). El descuento nunca deja el precio por
  debajo del costo puesto.
- **Ejemplo:** {{cot_nombre}}, 12 unidades:
  - precio de lista {{cot_lista}}; 12 unidades están en el tramo de {{tramo1}} a {{tramo2}}−1, con {{cot_pct}} %;
  - precio por unidad {{cot_unit}};
  - subtotal {{cot_sub}} − descuento {{cot_desc}} = **{{cot_total}}**.
- **El servidor recalcula este precio con el motor** antes de guardarlo.
- **Función:** `Motor.cotizar`.

### 5.9 Predicción: regresión logística, AUC, Brier y Youden

- **Pregunta:** ¿se vende al menos una unidad el mes que viene? Es una clasificación con dos clases: «se vende» o
  «no se vende».
- **Variables**, calculadas solo con meses anteriores al que se predice:
  - vendió el mes anterior;
  - unidades de los últimos 3 meses;
  - meses con venta en los últimos 12;
  - vendió el mismo mes del año pasado;
  - meses seguidos sin vender.
- **Regresión logística:** suma las variables estandarizadas, cada una con su peso, más una constante (z), y la
  convierte en probabilidad con p = 1 ÷ (1 + e^(−z)). La variable que más pesa es «{{pr_var_fuerte}}».
- **Ejemplo con {{ej_id}}:**
  - variables: {{pr_x0}}, {{pr_x1}}, {{pr_x2}}, {{pr_x3}} y {{pr_x4}};
  - estandarizadas: {{pr_s0}}, {{pr_s1}}, {{pr_s2}}, {{pr_s3}} y {{pr_s4}};
  - pesos: {{pr_b0}}, {{pr_b1}}, {{pr_b2}}, {{pr_b3}} y {{pr_b4}}; constante {{pr_const}};
  - z = {{pr_z}} y p = 1 ÷ (1 + e^(−{{pr_z}})) = **{{pr_p_calc}}**, la misma probabilidad que muestra el portal.
- **Penalización L2 (λ = {{pr_lambda}}):** achica los pesos para que el modelo no se ajuste de más a los datos de
  aprendizaje.
- **Validación temporal:**
  - aprende con {{pr_entreno}} casos (repuesto y mes) de {{pr_entreno_desde}} a {{pr_entreno_hasta}};
  - se prueba con {{pr_prueba}} casos de {{pr_prueba_desde}} a {{pr_prueba_hasta}}, que no vio; en ellos hubo
    {{pr_prueba_pos}} ventas.
- **AUC (área bajo la curva ROC):** probabilidad de que el modelo dé más puntaje a un caso con venta que a uno sin
  venta.
  - 0,5 es azar y 1 es perfecto.
  - Modelo {{pr_auc}}, regla simple {{pr_auc_regla}}: el modelo ordena mejor.
- **Puntaje de Brier:** el promedio de (probabilidad − resultado)², donde el resultado vale 1 si hubo venta y 0 si
  no. Mientras más bajo, mejor.
  - Modelo {{pr_brier}}.
  - Decir siempre {{pr_tasa_base}} da {{pr_brier_base}}.
  - La regla simple da {{pr_brier_regla}}.
- **Matriz de confusión (corte 50 %):**
  - {{pr_vp}} ventas previstas que ocurrieron;
  - {{pr_fn}} ventas no previstas;
  - {{pr_fp}} ventas previstas que no ocurrieron;
  - {{pr_vn}} meses sin venta bien previstos.
- **Medidas con el corte de 50 %:** exactitud {{pr_exact50}}, sensibilidad {{pr_sens50}}, especificidad
  {{pr_esp50}}. Acierta mucho en total, pero anticipa pocas ventas, porque las ventas son minoría.
- **Índice de Youden** (sensibilidad + especificidad − 1): elige el corte que mejor equilibra las dos medidas, usando
  solo los datos de aprendizaje: {{pr_youden}}.
  - Con ese corte la sensibilidad sube a {{pr_sensY}}, con especificidad {{pr_espY}} y exactitud {{pr_exactY}}.
- **Calibración:** se agrupan los casos por la probabilidad dada y se compara con la parte que realmente se vendió.
  Si coinciden, la probabilidad es confiable.

### 5.10 Rotación, cobertura y alertas de acumulación

- **Rotación anual:** venta de 12 meses ÷ stock. Menos de 1 vez al año es baja rotación.
- **Cobertura:** stock ÷ venta mensual = meses que dura el stock.
  - Alta: 3 meses o menos.
  - Media: hasta 12 meses.
  - Baja: más de 12 meses, o sin ventas.
- **Acumulación:** stock + camino por encima del nivel máximo S, más de 24 meses de cobertura, o stock sin ventas en
  12 meses.
- **Ejemplo:** {{ej_id}} vendió {{rt_ej_u12}} unidades en 12 meses con {{ej_stock}} en stock: cobertura
  {{rt_ej_cob}} meses, rotación {{rt_ej_rot}} veces al año.

### 5.11 Índice estacional

- **Fórmula:** índice del mes = venta promedio de ese mes ÷ promedio de los 12 meses. 1,0 es un mes normal.
- **Ejemplo (30 repuestos juntos):** el promedio es {{tm_media}} unidades por mes y {{tm_pico}} promedia
  {{tm_pico_prom}}, así que su índice es {{tm_pico_i}}.

### 5.12 El dólar en los cálculos

- **Dólar oficial ({{tc}} Bs):** con él se convierte a bolivianos todo costo y precio del día.
- **Dólar a 90 días:** es un supuesto que mueve quien decide.
- **Dólar paralelo:** se muestra, pero no se usa en los cálculos.
- **Pedidos de demostración del pasado:** se convirtieron con el dólar oficial del día de la orden.

### 5.13 Regla «pide antes del…» (Piezta 3A)

- **Qué es:** la regla que usan las pantallas de negocio para decidir qué pedir y hasta cuándo. Reemplaza a la
  clásica (5.6) porque la clásica daba resultados que una persona no entiende.
- **Cálculo, por repuesto:**
  - venta diaria = unidades de los últimos 12 meses ÷ 365, multiplicada por el índice estacional general (5.11)
    promedio de los días que tarda el proveedor desde hoy;
  - días que alcanza = (stock + en camino) ÷ venta diaria;
  - días para pedir = días que alcanza − (plazo del proveedor + {{rp_reserva}} días de reserva); la fecha límite es hoy
    más esos días;
  - estado: «Pedir ya» si los días para pedir son 0 o menos; «Pronto» si son {{rp_umbral}} o menos; «Bien» si son
    más; «Sin ventas» si no vendió nada en 12 meses (nunca se sugiere pedirlo);
  - cantidad: lo que cubre el plazo, la reserva y {{rp_cobertura}} días más de venta (unos 6 meses), menos lo que
    quede el día en que se hace el pedido, redondeado
    hacia arriba.
- **Las ventas del portal cuentan:** las cotizaciones marcadas como venta se suman a las del mes en que se vendieron,
  sin tocar el histórico de carparts. Los pedidos a proveedores todavía en camino se suman a lo que viene en camino.
- **Por qué reemplaza a la clásica (datos al {{rp_hoy}}):**
  - REP-0030 vendió {{rp30_u12}} unidad en 12 meses: la clásica lo daba «{{rp30_clasica}}», la nueva «{{rp30_estado}}».
  - REP-0023 y REP-0029 no vendieron nada en 12 meses ({{rp23_u12}} y {{rp29_u12}} unidades): la clásica los daba
    «{{rp23_clasica}}» y «{{rp29_clasica}}»; la nueva, «{{rp23_estado}}».
  - REP-0022 vendió {{rp22_u12}} unidades, pero el pronóstico de la clásica estimaba {{rp22_sba}} por mes. La nueva
    usa la venta real y la temporada (índice {{rp22_indice}} en su plazo): sale «{{rp22_estado}}», con
    {{rp22_dias}} días para pedir. Sin temporada serían {{rp22_sin_temporada}} días: la temporada adelanta la fecha.
  - En total, {{rp_cambian}} de los 30 repuestos cambian de estado de una regla a la otra.

### 5.14 La frase bajo cada pregunta del menú (Piezta 4)

- **Qué es:** debajo del título de cada pregunta, una frase con la respuesta corta. La calcula el motor
  (`Motor.respuestasMenu`, copia en `motor_ref.py`); la página solo la muestra.
- **De dónde sale cada una:** «¿Cómo vamos?» compara los Bs vendidos en los últimos 12 meses con los 12 anteriores
  (4.3); «¿Qué tengo que comprar?» cuenta los «pedir ya» y «pronto» de la regla 5.13; «¿Qué tengo en el
  almacén?» repite el resumen del almacén (4.5); «¿Cuánto pido y a quién?» toma el repuesto más urgente y dice qué
  proveedor es el más barato y cuál el más rápido (4.6); «¿Qué se vende más?» da el repuesto con más unidades en 12
  meses; «¿Quién me compra?», el cliente con mayor parte de lo vendido (4.8); «Cotizar y vender», el dólar del día.
- **Con los datos al {{rp_hoy}}:**
  - ¿Cómo vamos? «{{rm_como_vamos}}»
  - ¿Qué tengo que comprar? «{{rm_comprar}}»
  - ¿Qué tengo en el almacén? «{{rm_almacen}}»
  - ¿Cuánto pido y a quién? «{{rm_cuanto_y_a_quien}}»
  - ¿Qué se vende más? «{{rm_que_se_vende}}»
  - ¿Quién me compra? «{{rm_quien_me_compra}}»
  - Cotizar y vender: «{{rm_cotizar}}»

---

## 6. Qué es real y qué es de demostración, y por qué

| Real | De demostración |
|---|---|
| Unidades vendidas por repuesto y mes (carparts, con las fechas trasladadas) | Proveedores, plazos y puntualidad |
| Dólar oficial diario del BCB | Costos de fábrica, márgenes y precios |
| Flete desde China (INE) | Flete desde Brasil y EE. UU. y gastos de importación |
| Fotos de categorías (licencia libre) | Stock y pedidos en camino |
| Cotizaciones, ventas, pedidos, recepciones y conteos que se registran en el portal | Clientes y a quién se vendió cada unidad |
| — | La marca Piezta: es ficticia, sin dirección ni teléfonos |
| — | Nombres y categorías de los repuestos |
| — | Tramos de descuento, costo por pedido y costo del dinero |

**Por qué:** la empresa real que inspiró el proyecto no entregó sus datos internos. Se eligió una base real y pública
para la demanda, que es lo que se pronostica y se mide, y una capa de demostración, con reglas escritas y semilla fija,
para lo demás.

- Así cada cálculo es real en su método.
- Si una importadora real entrega sus datos, basta con reemplazar los archivos de `data/processed/datos/carparts/` y
  regenerar: el motor y las pantallas no cambian.
- En pantalla se avisa siempre: la nota fija dice qué es de demostración, y cada pie lleva la fecha de los datos y la
  del dólar.

---

## 7. Preguntas probables del docente

### 7.1 Los datos

1. **¿Los datos son reales?** Las ventas, sí: carparts (Hyndman y otros, 2008), {{n_series_carparts}} repuestos con
   51 meses. El dólar también, del BCB, y el flete desde China, del INE. Proveedores, precios, stock y clientes son de
   demostración, con reglas escritas.
2. **¿Por qué carparts y no datos de una importadora real?** Porque la empresa que inspiró el proyecto no entregó sus
   ventas, y carparts es la referencia académica para demanda intermitente de repuestos.
3. **¿Las ventas son de Santa Cruz?** No. Son de 1998 a 2002 y se trasladaron a {{mes_ini}} a {{mes_fin}} sin
   cambiar las cantidades.
4. **¿Cómo se actualiza el dólar?** Un script lee la página del BCB dos veces al día con GitHub Actions, valida la
   serie y regenera el portal.
5. **¿Por qué el dólar oficial y no el paralelo?** El oficial tiene fuente pública y fecha. El paralelo
   ({{tc_paralelo}} Bs) es de fuente privada y solo se muestra como referencia.
6. **¿Por qué se llama Piezta y antes MULTIPARTES?** Hasta el 28 de noviembre de 2026 el proyecto usaba la marca y el
   sitio de una importadora real. Para no hacerse pasar por una empresa real, el equipo creó Piezta, una marca
   ficticia, y quitó todo lo tomado de su sitio. La dirección del sitio conserva el nombre anterior.

### 7.2 La regla de reposición

7. **¿Por qué cambiaron la regla de reposición?** Porque la clásica (punto de pedido y nivel máximo con el pronóstico
   SBA) daba resultados que una persona no entiende, con los datos al {{rp_hoy}}:
   - REP-0030 vendió {{rp30_u12}} unidad en 12 meses y la clásica lo daba «{{rp30_clasica}}»; la nueva, «{{rp30_estado}}»;
   - REP-0023 y REP-0029 no vendieron nada en 12 meses y la clásica los daba «{{rp23_clasica}}»; la nueva, «{{rp23_estado}}»;
   - REP-0022 vendió {{rp22_u12}} unidades, pero el SBA estimaba {{rp22_sba}} por mes: reacciona lento cuando la venta
     sube.

   La regla nueva, «pide antes del…», usa la venta real de los últimos 12 meses ajustada por la temporada, y responde
   con una fecha. {{rp_cambian}} de los {{n_repuestos}} repuestos cambian de estado. La clásica sigue en el «Detalle
   técnico» y en «Cómo funciona por dentro», para compararlas.
8. **¿Cómo se anticipa un pedido?** Con la fecha límite: días que alcanza lo que hay y lo que viene en camino, menos el
   plazo del proveedor y la reserva. Para REP-0022 quedan {{rp22_dias}} días: «{{rp22_texto}}». La temporada (índice
   {{rp22_indice}} en su plazo) adelanta la fecha: sin ella serían {{rp22_sin_temporada}} días. El portal lo avisa de
   cuatro formas: la insignia roja del menú, «Tus próximos pedidos» en el almacén ({{alm_prox_n}} con fecha, el primero
   «{{alm_prox1}}»), el aviso de temporada y el aviso al vender, si una venta cambia el estado de un repuesto.
9. **¿Qué es (s, S)?** Pedir cuando el stock y lo que viene en camino bajan a s, hasta llegar a S. Para {{ej_id}},
   s = {{ej_s}} y S = {{ej_S}}. Generó el stock histórico de demostración.
10. **¿Qué pasa con los repuestos que no se venden?** Nunca se sugiere pedirlos («Sin ventas») y el almacén muestra
    cuánto dinero está parado en ellos.

### 7.3 Las técnicas

11. **¿Qué técnicas de minería de datos usan?**
    - Clasificación supervisada (regresión logística) para el próximo mes, en «¿Qué se vende más?».
    - Segmentación ABC (Pareto) en «¿Qué se vende más?».
    - Pronóstico de series (SBA) y simulación de Monte Carlo en «¿Cuánto pido y a quién?».
    - Índice estacional en la regla de reposición y en las temporadas.
    Todas se explican con fórmula y ejemplo en «Cómo funciona por dentro».
12. **¿Qué es la clase ABC?** Ordenar por valor vendido y cortar en 80 % y 95 %. Aquí {{rt_A}} repuestos concentran
    el {{rt_A_pct}}. En pantalla se llaman imprescindibles, importantes y ocasionales.
13. **¿Por qué SBA y no un promedio?** Porque la venta es ocasional. Para {{ej_id}}, SBA da {{sba_mes}} unidades por
    mes y el promedio simple {{ej_promedio_simple}}.
14. **¿Qué significa un AUC de {{pr_auc}}?** Que el modelo ordena mejor que el azar (0,5) y que la regla simple
    ({{pr_auc_regla}}), aunque no es perfecto.
15. **¿Y el Brier?** Es el error promedio de la probabilidad: {{pr_brier}}, mejor que {{pr_brier_base}} de decir
    siempre la tasa base.
16. **¿Por qué la exactitud es {{pr_exact50}} pero la sensibilidad solo {{pr_sens50}}?** Porque la mayoría de los
    meses no hay venta: el modelo acierta diciendo «no se vende». Por eso se ofrece el corte de Youden ({{pr_youden}}).
17. **¿Cómo evitaron usar datos del futuro?** Las variables solo usan meses anteriores al predicho, y la prueba son
    12 meses posteriores a los de aprendizaje. Una prueba automática lo comprueba.
18. **¿Qué es el índice de Youden?** Sensibilidad + especificidad − 1. Se elige el corte que lo maximiza en los datos
    de aprendizaje.
19. **¿Qué es Monte Carlo aquí?** Evaluar cada forma de pedir en {{simulaciones}} futuros sorteados de venta, plazo y
    dólar, y ver cuál deja más ganancia más veces.
20. **¿Por qué el puntaje no es una probabilidad de acierto?** Porque compara las opciones entre sí: dice en cuántos
    futuros de cada 100 una dejó más ganancia que las otras.
21. **¿Qué es el dólar de quiebre?** El dólar a 90 días desde el que conviene comprar más hoy. Para {{ej_id}},
    {{mc_quiebre}} Bs.
22. **¿Qué es el costo final en Santa Cruz?** Fábrica + flete + aduana, en bolivianos. Para {{ej_id}} con CIF,
    {{ej_costo_puesto}}. Con FOB se suma el flete ({{fob_flete_pct}} % desde China); con CIF ya viene en el precio.
23. **¿Qué es el índice estacional?** La venta de cada mes ÷ el promedio. El más alto es {{tm_pico}}, con
    {{tm_pico_i}}.

### 7.4 El portal

24. **¿Por qué el menú son preguntas y no funciones?** Porque quien compra no piensa en «Alertas» o «Simulador»:
    piensa «¿qué tengo que comprar?». Cada pregunta junta lo que la responde y abre con la respuesta corta, calculada
    por el motor. Las técnicas van en «Cómo funciona por dentro».
25. **¿Cómo saben que ninguna cifra está escrita a mano?** Las pantallas no calculan: muestran lo que devuelve el
    motor. Una prueba cambia los datos y comprueba que cambia cada frase con cifras; otra regenera esta guía y la
    compara con la versión guardada.
26. **¿Cómo saben que los cálculos están bien?** Con {{n_pruebas}} pruebas automáticas y {{n_e2e}} pruebas en el
    navegador. El motor tiene una copia en Python que debe dar lo mismo.
27. **¿Cómo se generaron los clientes?** Cada unidad real se asignó a uno de {{cli_n}} clientes según su tamaño y su
    preferencia por la categoría, con semilla fija.
28. **¿Por qué las ventas están en bolivianos si carparts no tiene precios?** Se multiplican las unidades reales por
    el precio de lista de hoy, para comparar períodos con un mismo precio.
29. **¿Dónde se guardan las cotizaciones, ventas y pedidos?** En la base D1 de Cloudflare. El servidor recalcula el
    precio con el motor antes de guardarlo.
30. **¿Es seguro?** Hay sesión firmada por rol; el proveedor solo recibe sus datos y los precios los calcula el
    servidor.
31. **¿Es accesible?** Los textos tienen contraste de 4,5:1 o más, los botones miden 44 px o más, el foco se ve al
    navegar con el teclado, los gráficos dicen sus valores a los lectores de pantalla y se respetan las preferencias
    de menos movimiento, menos transparencia y más contraste. Una prueba en el navegador lo revisa en cada pantalla, a
    1440 y a 390 px.
32. **¿El correo de la cotización se manda de verdad?** No: es de demostración. Se registra el correo y se muestra
    cómo llegaría.
33. **¿Qué tendría que darles una importadora real para usarlo de verdad?** Sus ventas, proveedores, costos, stock y
    clientes. Se reemplazan los archivos de datos y se regenera.
35. **¿Por qué el mes en curso no cuenta?** Porque está sin terminar: compararlo con meses completos lo haría parecer
    malo al principio del mes o, si entran ventas de prueba, el mejor de todos. Por eso `Motor.dashboard` y
    `Motor.comoVamos` reciben la fecha de hoy y dejan aparte las ventas del mes de hoy: no cuentan para la frase de
    arriba (que compara los últimos 12 meses **completos** con los 12 anteriores), ni para «tu mejor mes», ni para el
    promedio, ni para la tendencia de cada cliente en «¿Quién me compra?». Se muestran igual, al final del gráfico, en
    un tono más claro y con la etiqueta «{{ec_etiqueta}}». Ejemplo con los datos al {{rp_hoy}}: si en {{ec_mes}} se
    registraran 34 unidades de REP-0001 ({{ec_bs}}), la frase, el mes más alto y el promedio {{ec_igual}}. El
    título dice «{{ec_tit}}» (con el año si se llama igual que el mes en curso) y debajo del gráfico se lee
    «{{ec_texto}}» Cuando el mes termina, cuenta como cualquier otro: el título pasaría a ser «{{ec_tit_si}}». Lo comprueba `tests/test_mes_en_curso.py`.
36. **¿Y las ventas de prueba que quedaron en la base publicada?** No se borran: se anulan con
    `src/portal/limpiar_pruebas.py`, que primero las lista y simula. Al anular una venta deja de contar y su stock
    vuelve; queda quién, cuándo y por qué, y el historial del repuesto lo muestra como «Anulación». Las pruebas en el
    navegador que escriben datos solo corren contra un portal local con una base temporal (ver `tests/e2e/LEEME.md`).
37. **¿Qué limitaciones tiene?**
    - Las ventas no son de Santa Cruz ni de estos años.
    - La predicción ordena bien pero no asegura ventas (los repuestos se venden poco).
    - Precios, stock y clientes son de demostración.

---

## 8. Glosario

- **ABC:** clasificación de los repuestos por importancia económica. A, primer 80 % del valor; B, hasta el 95 %; C,
  el resto. En pantalla: imprescindibles, importantes y ocasionales.
- **ADI:** intervalo medio entre ventas, en meses.
- **AUC:** área bajo la curva ROC; capacidad de un modelo para ordenar los casos. 0,5 es azar y 1 es perfecto.
- **BCB:** Banco Central de Bolivia.
- **Brier (puntaje de):** error promedio al cuadrado de una probabilidad; mientras más bajo, mejor.
- **carparts:** conjunto público de ventas mensuales de repuestos de auto (Hyndman y otros, 2008).
- **CIF, FOB, EXW:** Incoterms. CIF incluye flete y seguro hasta destino; FOB, puesto en el barco de origen; EXW, se
  retira en la fábrica.
- **Cobertura:** meses que dura el stock al ritmo de venta. En pantalla: «te alcanza para X semanas».
- **Costo puesto:** costo de tener una unidad en el almacén: fábrica + flete + aduana. En pantalla: costo final en
  Santa Cruz.
- **Croston / SBA:** métodos de pronóstico para venta ocasional; SBA corrige el sesgo de Croston.
- **CV²:** variabilidad del tamaño de la venta.
- **D1:** base de datos de Cloudflare donde el portal guarda cotizaciones, ventas, pedidos, movimientos y clientes.
- **Estandarizar:** restar la media y dividir por el desvío, para comparar variables en una misma escala.
- **Incoterm:** regla internacional que define qué gastos de envío paga cada parte.
- **INE:** Instituto Nacional de Estadística de Bolivia.
- **Matriz de confusión:** tabla que cruza lo que predijo un modelo con lo que pasó.
- **Monte Carlo:** método que repite un cálculo en muchos escenarios sorteados al azar. En pantalla: «probamos
  {{simulaciones}} futuros posibles».
- **P2P:** plataformas de compraventa de dólares entre personas.
- **Pareto (principio de):** pocos elementos explican la mayor parte del total.
- **«Pide antes del…»:** la regla de reposición de Piezta (5.13).
- **Promedio móvil:** promedio de los últimos n períodos, recalculado en cada período.
- **Regresión logística:** modelo que estima una probabilidad entre 0 y 1 a partir de variables.
- **Rotación:** veces al año que se vende el equivalente al stock.
- **(s, S):** política de reposición clásica: pedir al llegar a s, hasta S.
- **Semilla:** número que fija los sorteos para que el resultado se pueda repetir.
- **Sensibilidad / especificidad:** proporción de ventas previstas / de meses sin venta bien previstos.
- **Stock de seguridad:** unidades extra para cubrir variaciones de la venta o del plazo. En pantalla: reserva.
- **TC:** tipo de cambio; precio del dólar en bolivianos.
- **Validación temporal:** probar un modelo con meses posteriores a los que usó para aprender.
- **Youden (índice de):** sensibilidad + especificidad − 1; sirve para elegir el corte de una probabilidad.
