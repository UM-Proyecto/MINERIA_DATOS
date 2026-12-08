# Piezta: inteligencia de compras para una importadora de repuestos

## Qué es Piezta

**Piezta** es una importadora de repuestos de auto **ficticia** de Santa Cruz de la Sierra. Su portal responde a una
pregunta de negocio: **qué repuestos comprar, cuántos, a quién y cuándo**, con la demanda real de una base pública, el
dólar oficial del día y el plazo de los proveedores. Lo hace con técnicas de minería de datos (clasificación ABC y de
la demanda, pronóstico SBA, índice estacional, regresión logística y simulación de Monte Carlo), pero en pantalla habla
en palabras simples: cada pregunta abre con su respuesta en una frase calculada desde los datos.

Es el proyecto integrador de Minería de Datos (Universidad Privada del Valle, VI semestre, 2026). Equipo: Sabrina
Adrian Zelaya, Samuel Castillo y Fiorella Sandoval. Docente: Ing. William Mauricio. Tablero de trabajo:
[Jira SCRUM](https://fsandoval09.atlassian.net/jira/software/projects/SCRUM/boards/1).

- **Guía de estudio** (para explicar cada parte y preparar la defensa):
  [`docs/GUIA_ESTUDIO_PORTAL.md`](docs/GUIA_ESTUDIO_PORTAL.md).
- **Reglas de marca, estilo y proyecto:** [`docs/piezta/REGLAS.md`](docs/piezta/REGLAS.md).
- **Motor de cálculo:** [`docs/simulador/MOTOR.md`](docs/simulador/MOTOR.md). **Portal y servidor:**
  [`docs/portal/LEEME.md`](docs/portal/LEEME.md).

## Sitio y usuarios de demostración

- **Sitio:** <https://piezta-univalle.pages.dev/#inicio>.
- **Tienda** (`/`): catálogo con precios en bolivianos, cotización por cantidad y envío de la cotización por correo
  (de demostración).
- **Área de la empresa** (`/empresa`):

| Usuario | Clave | Qué ve |
|---|---|---|
| `importador` | `demo-importador` | El personal de compras: el menú de 7 preguntas y «Cómo funciona por dentro» |
| `proveedor` | `demo-proveedor` | Un proveedor: solo «Mis repuestos» |

Las ventas son reales (base pública carparts, con las fechas trasladadas a 2022-2026) y el dólar es el oficial del
Banco Central de Bolivia, actualizado cada día. Clientes, proveedores, precios y stock son de demostración, y el portal
lo dice en una nota fija.

## El menú: 7 preguntas y las historias que cubre cada una

| Pregunta | Qué responde | Historias | Dónde está |
|---|---|---|---|
| ¿Cómo vamos? | Ventas del año contra el anterior, qué comprar hoy, dinero parado, meses, clientes y tipos de repuesto | SCRUM-79, Piezta 5 | `Motor.comoVamos`, vista `dashboard` |
| ¿Qué tengo que comprar? | Cuántos repuestos pedir hoy y cuánto cuesta, qué entra en tu presupuesto, «Pedir», los próximos 30 días y «Descargar pedido» por proveedor | HU-09, SCRUM-66 a 70, Piezta 3A y «¿Qué tengo que comprar?» | `Motor.queComprar`, `alcanzaPara`, `pedidoPorProveedor` (sobre `reposicion`); vista `comprar` |
| ¿Qué tengo en el almacén? | Stock, próximos pedidos, cuánto dura cada repuesto; recibir mercadería, contar el almacén, historial y aviso al vender | HU-18, Piezta 3B | `Motor.almacen`, `avisoVenta`; vista `almacen`; API `/api/pedidos`, `/api/conteo` |
| ¿Cuánto pido y a quién? | Proveedor más conveniente, cuánto pedir y qué pasa si cambia el dólar; «Pedir esta opción» | SCRUM-53 a 64, 67 a 70, Piezta 6 | `Motor.compararProveedores`, `simular`, `quiebreDolar`, `sensibilidad`; vista `cuanto` |
| ¿Qué se vende más? | Imprescindibles, importantes y ocasionales; temporadas; qué se venderá el próximo mes | SCRUM-75, 80 y 81, Piezta 7 | `Motor.queSeVende`, `src/analisis/prediccion_venta`; vista `vende` |
| ¿Quién me compra? | De quién dependen las ventas y quién compra menos | SCRUM-76 y 79, Piezta 8 | `Motor.quienMeCompra`, `src/datos/clientes`; vista `compra` |
| Cotizar y vender | Buscar un repuesto, cotizarlo en un panel (cantidad, cliente, descuento, total), guardar o enviar por correo, la lista de cotizaciones con «Marcar como venta» y «Ver PDF», y agregar repuestos y clientes | SCRUM-72, 73, 74, 77 y 83, Piezta | `Motor.vitrina`, `panelCotizar`, `resumenCotizaciones` (sobre `cotizar`), `src/datos/catalogo`, `src/portal`; vista `vender` |
| Cómo funciona por dentro (al pie) | Las técnicas, con fórmula y un ejemplo calculado por el motor (la única pantalla con términos técnicos) | Proyecto integrador, Piezta 9 | `Motor.comoFunciona`, vista `mineria` |

Además: la **tienda** (SCRUM-72, 74, 78 y 83), la **vista del proveedor** (SCRUM-78), el **dólar diario** (SCRUM-54 y
71) y los **datos** de SCRUM-55. El código de cada historia, en detalle, está en
[Dónde está cada historia](#dónde-está-cada-historia).

## Cómo regenerar y probar

Desde la raíz del repositorio (Python 3.12 y Node 22):

```bash
python src/simulador/preparar_datos.py      # datos_app.json desde los datos procesados
python src/simulador/generar_app.py         # área de la empresa: reports/simulador/MULTIPARTES_Simulador_Compras.html
python src/tienda/generar_tienda.py         # tienda: reports/tienda/MULTIPARTES_Tienda.html
python src/guia/generar_guia.py             # guía de estudio, con todas sus cifras calculadas por el motor
python -m unittest discover -s tests        # pruebas automáticas
```

Las pruebas en el navegador (Playwright) se corren contra el portal local o el publicado; ver
[`tests/e2e/LEEME.md`](tests/e2e/LEEME.md):

```bash
python src/portal/armar_portal.py && node src/portal/servir_local.mjs --puerto 8790
python tests/e2e/cierre.py http://localhost:8790          # textos, formato, contraste, 44 px y 390 px en todas las pantallas
```

El motor está en JavaScript para que corra dentro de la página, con una copia en Python que solo sirve para probarlo:
las dos tienen que dar lo mismo. Ninguna cifra de las pantallas ni de la guía está escrita a mano.

## Cambio de nombre: de MULTIPARTES a Piezta

El proyecto se llamó **MULTIPARTES** hasta el 28 de noviembre de 2026 y usaba la marca y el sitio de una importadora
real de Santa Cruz. Desde esa fecha es **Piezta**, una marca ficticia, y el portal no lleva nada tomado de aquel sitio
(textos, logotipo, direcciones, teléfonos, rubros ni catálogos). No cambiaron los nombres de archivos, rutas, IDs ni el
dominio, por eso las páginas generadas se siguen llamando `MULTIPARTES_…html`; los informes de `reports/hu-*` quedan
como historia. La pregunta enfocada, aprobada antes del cambio, se mantiene tal como se escribió:

> ¿Qué técnicas de análisis de datos permiten apoyar las decisiones de compra de la empresa MULTIPARTES de Santa Cruz
> de la Sierra durante el segundo semestre de 2026?

---

# Índice del proyecto

## Dónde está cada historia

Índice para encontrar cada historia en el repositorio y en el portal publicado
(<https://piezta-univalle.pages.dev/#inicio>). La tienda está en `/` y el área de la empresa en `/empresa`; ahí se entra
con `importador` / `demo-importador` o `proveedor` / `demo-proveedor`. La columna «Pantalla» dice qué se ve en el
portal; «—» significa que la historia no tiene pantalla en el portal y se lee en su informe.

Muchas historias del simulador y del portal **no tienen carpeta propia**: viven en `src/simulador`, que reúne el
motor de cálculo (`motor.js`, con su copia de prueba `motor_ref.py`) y la página del área de la empresa
(`plantilla_app.html`). La columna «Dónde está» lo indica con la función o la vista de cada una.

### Historias de la primera etapa (HU)

| Historia | Jira | Dónde está | Pantalla |
|---|---|---|---|
| HU-29 | SCRUM-5 | `docs/hu-29` | — |
| HU-02 | SCRUM-12 | `src/datos/fuentes`, `reports/datos/fuentes` | — |
| HU-03 | SCRUM-16, SCRUM-51 | `src/paneles/precios`, `reports/paneles/precios`, `docs/paneles/precios` | — (panel aparte: `reports/paneles/precios`) |
| HU-06 | — | `src/analisis/escenarios`, `docs/analisis/escenarios` | — |
| HU-07 | SCRUM-20 | `src/analisis/pronostico`, `reports/analisis/pronostico` | — |
| HU-09 | SCRUM-66 | `src/analisis/reposicion`, `docs/analisis/reposicion`; en el portal, `src/simulador` (`Motor.alertas`) | Empresa › ¿Qué tengo que comprar? |
| HU-12 | — | `src/paneles/decision_compra`, `reports/paneles/decision_compra`, `docs/paneles/decision_compra` | — (antecesora del Simulador de compra) |
| HU-17 | SCRUM-9 | `src/datos/depuracion` | — |
| HU-18 | SCRUM-10 | `src/datos/conciliacion` | — |
| HU-30 y HU-31 | SCRUM-6, SCRUM-7 | `src/datos/historico`, `docs/datos/historico` | — (los fletes y gastos de aduana de HU-31 entran en el costo puesto del simulador) |
| HU-32 | SCRUM-8 | `src/tipo_cambio/series`, `docs/tipo_cambio/series` | — |
| HU-33 | SCRUM-44 | `docs/hu-33` | — |
| HU-34 | SCRUM-45, SCRUM-50 | `src/datos/limpieza`, `reports/datos/limpieza` | — |
| HU-36 | SCRUM-47 | Pendiente de subir (resultado comentado en Jira) | — |

### Simulador y portal (SCRUM-53 en adelante)

| Historia | Dónde está | Pantalla |
|---|---|---|
| SCRUM-54 y SCRUM-71 | `src/tipo_cambio/diario` (lee el dólar del BCB) y `.github/workflows/tco-diario.yml` (lo actualiza cada día) | Empresa › ¿Cuánto pido y a quién? (el dólar de hoy y el control «Dólar en 90 días»); el dólar de todas las pantallas |
| SCRUM-55 | `src/datos/carparts` (ventas de carparts adaptadas, proveedores y stock), `docs/datos/carparts` | Los datos de todas las pantallas |
| SCRUM-53, SCRUM-56 a SCRUM-63 | `src/simulador/motor.js` (sin carpeta propia), `docs/simulador/MOTOR.md` | Empresa › ¿Cuánto pido y a quién? (paso 2 y «¿Y si cambia algo?»); el simulador completo, en Cómo funciona por dentro › Simulación de Monte Carlo |
| SCRUM-64 | `src/simulador` (`preparar_datos.py`, `generar_app.py`, `plantilla_app.html`), `docs/simulador/LEEME.md` | Toda el área de la empresa |
| SCRUM-65 | `docs/scrum-65/GUIA_simulador.md` | — (guía) |
| SCRUM-66 | `src/simulador/motor.js` (`alertas`), sin carpeta propia | Empresa › ¿Qué tengo que comprar? |
| SCRUM-67 a SCRUM-70 | `src/simulador/plantilla_app.html` (vista `cuanto`, paso 1, y vista `plan`), sin carpeta propia | Empresa › ¿Cuánto pido y a quién? (paso 1, «¿A quién?»); ¿Qué tengo que comprar? (plan con presupuesto) |
| SCRUM-72 | `src/simulador/motor.js` (`cotizar`), sin carpeta propia | Tienda › Cotizar; Empresa › Cotizar y vender |
| SCRUM-73, SCRUM-77, SCRUM-78 | `src/portal` (`worker_api.js`, `armar_portal.py`), `docs/portal/LEEME.md` | Empresa › Cotizar y vender (cotizaciones guardadas; registrar repuestos y clientes); Mis repuestos (proveedor) |
| SCRUM-74 | `src/datos/catalogo` (catálogo), fotos en `data/raw/datos/catalogo` | Tienda › Catálogo; Empresa › Cotizar y vender (catálogo) |
| SCRUM-75 | `src/simulador/motor.js` (`temporadas`), sin carpeta propia | Empresa › ¿Qué se vende más? («¿En qué meses se vende más?»); la pantalla técnica, en Cómo funciona por dentro |
| SCRUM-76 | `src/datos/clientes` (clientes), cálculo en `src/simulador/motor.js` | Empresa › ¿Quién me compra?; la pantalla técnica, en Cómo funciona por dentro |
| SCRUM-78 (mejora v2) | `src/tienda` (`plantilla_tienda.html`, `generar_tienda.py`) | Tienda (la raíz del sitio) |
| SCRUM-79 | `src/simulador/motor.js` (`dashboard`) y la vista `dashboard` de `plantilla_app.html`, sin carpeta propia | Empresa › ¿Cómo vamos? (tablas en «Ver detalle en tablas») |
| SCRUM-80 | `src/analisis/prediccion_venta/predecir_venta.py` (modelo), vista `predicciones` de `plantilla_app.html` | Empresa › ¿Qué se vende más? («¿Qué se venderá el próximo mes?»); la pantalla técnica, en Cómo funciona por dentro |
| SCRUM-81 | `src/simulador/motor.js` (`rotacion`) y la vista `rotacion`, sin carpeta propia | Empresa › ¿Qué se vende más? (imprescindibles, importantes y ocasionales); la pantalla técnica, en Cómo funciona por dentro |
| SCRUM-82 | `src/simulador/plantilla_app.html` y `src/tienda/plantilla_tienda.html` (textos e íconos «i»), sin carpeta propia | Todas las pantallas |
| Piezta 3A (regla «pide antes del…» y pedidos) | `src/simulador/motor.js` (`reposicion`, `planPresupuesto`), `src/portal/worker_api.js` (`/api/pedidos`), sin carpeta propia; `docs/simulador/MOTOR.md` | Empresa › ¿Qué tengo que comprar?; Mis repuestos (proveedor) |
| Piezta 3B (almacén, recibir, conteo y avisos) | `src/simulador/motor.js` (`almacen`, `avisoVenta`), vista `almacen` de `plantilla_app.html`, `src/portal/worker_api.js` (`/api/conteo`, `/api/historial`), sin carpeta propia; pruebas `tests/test_almacen.py` y `tests/e2e/almacen.py` | Empresa › ¿Qué tengo en el almacén?; aviso al marcar una venta |
| Piezta 4 (menú de preguntas) | `src/simulador/plantilla_app.html` (`PREGUNTAS`, `ruta`, `rutaDe`, `ir`), `src/simulador/motor.js` (`respuestasMenu`, la frase bajo cada pregunta), sin carpeta propia; pruebas `tests/test_menu_preguntas.py` y `tests/e2e/menu_preguntas.py` | El menú de la empresa: siete preguntas y, al pie, «Cómo funciona por dentro»; las direcciones viejas (`#alertas`, `#plan`, …) llevan a su pregunta |
| Piezta 5 («¿Cómo vamos?» rediseñada) | `src/simulador/motor.js` (`comoVamos`, `filasVenta`, `pluralNombre`) y la vista `dashboard` de `plantilla_app.html` (`pintarDashboard`), sin carpeta propia; pruebas `tests/test_como_vamos.py` y `tests/e2e/como_vamos.py` | Empresa › ¿Cómo vamos?: la frase del año, el control «Últimos 12 meses / Desde 2022», tres tarjetas, ventas de cada mes, quién te compra y qué vendes más |
| Piezta 6 («¿Cuánto pido y a quién?» rediseñada) | `src/simulador/plantilla_app.html` (vista `cuanto`: `pintarCuanto`, `calcularCu`, `fraseCu`; rutas `ALIAS`), sin carpeta propia; el motor no cambia (`compararProveedores`, `simular`, `quiebreDolar`, `sensibilidad`); pruebas `tests/test_cuanto.py` y `tests/e2e/cuanto.py` | Empresa › ¿Cuánto pido y a quién?: la frase, paso 1 «¿A quién?», paso 2 «¿Cuánto?», «¿Y si cambia algo?», «Pedir esta opción» y «Cómo lo calculamos»; `#simulador` y `#proveedores` llevan aquí |
| Piezta 7 («¿Qué se vende más?» rediseñada) | `src/simulador/motor.js` (`queSeVende`, `accionVenta`, `pieTexto`) y la vista `vende` de `plantilla_app.html` (`pintarVende`), sin carpeta propia; pruebas `tests/test_que_se_vende.py` y `tests/e2e/que_se_vende.py` | Empresa › ¿Qué se vende más?: la frase, imprescindibles, importantes y ocasionales, los meses del año y el próximo mes; `#rotacion`, `#temporadas` y `#predicciones` llevan aquí |
| Piezta 8 («¿Quién me compra?» rediseñada) | `src/simulador/motor.js` (`quienMeCompra`, `donaTipos`) y la vista `compra` de `plantilla_app.html` (`pintarCompra`, `abrirCliente`), sin carpeta propia; pruebas `tests/test_quien_me_compra.py` y `tests/e2e/quien_me_compra.py` | Empresa › ¿Quién me compra?: la frase de la mitad de tus ventas, la dona por tipo, tus 5 mejores clientes, los que compran menos y el panel de cada cliente; `#clientes` lleva aquí |
| Piezta 9 («Cómo funciona por dentro» rediseñada) | `src/simulador/motor.js` (`comoFunciona`), `src/simulador/generar_app.py` (`contar_pruebas`) y la vista `mineria` de `plantilla_app.html`, sin carpeta propia; pruebas `tests/test_como_funciona.py` y `tests/e2e/como_funciona.py` | Empresa › Cómo funciona por dentro |
| Piezta, «¿Qué tengo que comprar?» rediseñada | `src/simulador/motor.js` (`queComprar`, `alcanzaPara`, `pedidoPorProveedor`) y la vista `comprar` de `plantilla_app.html` (`pintarComprar`; «Pedir» con `POST /api/pedidos`), sin carpeta propia; pruebas `tests/test_que_comprar.py` y `tests/e2e/que_comprar.py` | Empresa › ¿Qué tengo que comprar?: la frase, «¿Cuánto tienes para comprar?», «Pedir hoy», los próximos 30 días, «Descargar pedido» (CSV y PDF) y el enlace a «¿Cuánto pido y a quién?»; `#alertas` y `#plan` llevan aquí y sus pantallas quedan en Cómo funciona por dentro |
| Piezta: sin datos de prueba y mes en curso | `src/simulador/motor.js` y `motor_ref.py` (`dashboard`, `comoVamos`, `quienMeCompra` y `tableroClientes` con `hoy`: el mes en curso queda aparte, en `en_curso`, y no cuenta para la frase, el mejor mes, el promedio ni la tendencia de clientes; la frase compara los últimos 12 meses completos), la columna «(en curso)» en «¿Cómo vamos?», `src/portal/worker_api.js` (`POST /api/anular`, `GET /api/anulaciones`, columnas `anulada…`; lo anulado no cuenta), `src/portal/limpiar_pruebas.py` (lista, simula y anula con confirmación), `tests/e2e/_seguro.py` (las e2e que escriben solo corren contra un portal local con base temporal; las de solo lectura no pueden escribir contra el sitio publicado) | `tests/test_mes_en_curso.py`, `tests/test_limpiar_pruebas.py` (con `tests/_anular_runner.mjs`), `tests/test_e2e_seguro.py`; guía regenerada (pregunta 35) |
| Piezta tienda: carrito de cotización y demanda no atendida | `src/tienda/plantilla_tienda.html` («Mi cotización» como carrito, barra fija del celular, registro de demanda y aviso de privacidad), `src/simulador/motor.js` (`cotizarCarrito`, `resumenDemanda`), `src/portal/worker_api.js` (cotizaciones de varias líneas en `cotizacion_lineas`, venta por línea, `/api/demanda`, `/api/solicitudes/{id}/respondida`), `src/portal/cotizacion_doc.js` (PDF y correo de varios repuestos), `src/simulador/plantilla_app.html` («Lo que te piden y no tienes», «Cotizaciones que no se cerraron», sección 8 de «Cómo funciona por dentro»); pruebas `tests/test_carrito_demanda.py` y `tests/e2e/tienda_carrito.py` | Tienda: «Mi cotización» con varios repuestos, − y +, descuento y total en vivo; Empresa: lo que piden y no hay, y las cotizaciones sin cerrar |
| Piezta tienda: catálogo, ficha y ayuda | `src/tienda/plantilla_tienda.html` (tarjetas con sello de «mi auto», ficha, filtros, «¿No encuentras tu auto o el repuesto?»), `src/simulador/motor.js` (`buscarRepuestos`, `stockTienda`, `enlaceWhatsapp`), `src/portal/worker_api.js` (`/api/solicitudes`, `llega` en `/api/stock`), `src/tienda/generar_tienda.py` (`WHATSAPP`); pruebas `tests/test_tienda_catalogo.py` y `tests/e2e/tienda_catalogo.py` | Tienda: catálogo con sellos, stock en palabras y WhatsApp; ficha del repuesto; buscador que perdona errores; «Pídenos el repuesto» |
| Piezta tienda: colores, portada y mi auto | `src/tienda/plantilla_tienda.html` (encabezado, portada «¿Qué auto tienes?», «¿Qué estás buscando?» con el dibujo aprobado `docs/piezta/auto_piezas.svg`, «Mi cotización»), `src/estilo/piezta.css` y `docs/piezta/REGLAS.md` (un color por categoría, azul profundo para fondos oscuros, el negro solo en texto); pruebas `tests/test_tienda_portada.py` y `tests/e2e/tienda_portada.py` | Tienda: encabezado con buscador, chip «mi auto» y «Mi cotización»; portada; el auto con sus piezas que filtran el catálogo; «mi auto» guardado en el navegador |
| Piezta, «Cotizar y vender» rediseñada | `src/simulador/motor.js` (`vitrina`, `panelCotizar`, `resumenCotizaciones`) y la vista `vender` de `plantilla_app.html` (`pintarVender`, `abrirCotizar`, `pintarCotizaciones`), con la API del portal; el catálogo de la tienda con el mismo aspecto (`src/tienda/plantilla_tienda.html`, solo estilos); pruebas `tests/test_cotizar_vender.py` y `tests/e2e/cotizar_vender.py` | Empresa › Cotizar y vender: «¿Qué repuesto buscas?», el panel «Cotizar», «Cotizaciones» (todas, sin vender, vendidas) y «Agregar repuesto» / «Agregar cliente»; `#catalogo`, `#cotizaciones` y `#cargar` llevan aquí |
| Piezta, cierre (textos, accesibilidad y guía) | `src/estilo/piezta.css` (desactivados legibles, preferencias del sistema), fechas «4 de diciembre» en las páginas, el motor y la cotización; guía de estudio reescrita (`src/guia/plantilla_guia.md`); pruebas `tests/test_cierre.py` y `tests/e2e/cierre.py` | Todas las pantallas |
| SCRUM-83 | `src/portal/cotizacion_doc.js` (cotización imprimible y correo de demostración), `src/portal/worker_api.js` (columna `correo`), `tests/e2e` | Tienda › Cotizar; Empresa › Cotizar y vender (cotizaciones guardadas, «Ver PDF») |
| Minería de datos (proyecto integrador) | `src/simulador/plantilla_app.html` (vista `mineria`: `CF_SECCIONES`, `pintarMineria`, `abrirMas`, `pintarVal`, `pintarCap`, `pintarTc2`, `pintarIng`), `src/simulador/motor.js` (`comoFunciona`), sin carpeta propia | Empresa › Cómo funciona por dentro (al pie del menú): desde Piezta 9, una página con índice fijo y una sección por técnica (datos, clasificación, pronóstico, reposición, Monte Carlo, regresión logística y calidad), cada una con su fórmula y un ejemplo calculado por el motor; las pantallas técnicas de antes, plegadas dentro de cada sección |

Las pruebas de todas están en `tests/` (`python3 -m unittest discover -s tests`).

## De dónde salen los datos

- **FICTICIOS:** movimientos de inventario, stock, catálogo, ventas y compras. MULTIPARTES facilitó una muestra inicial
  pequeña, de unos 20 registros. Para poder aplicar y comparar las técnicas, el equipo la amplió con datos de prueba
  con la misma estructura. Cada archivo indica si es de prueba.
- **PÚBLICOS y reales, del simulador:** las ventas mensuales de repuestos de auto del conjunto carparts (Hyndman,
  Koehler, Ord y Snyder, 2008), con las fechas adaptadas a 2022-2026, y el tipo de cambio oficial diario del BCB desde el
  27-06-2026. Clientes, proveedores, costos, precios y stock del simulador son SINTÉTICOS; en pantalla lo dice una nota
  fija al pie del menú y de la tienda (decisión de Sam del 17-11-2026, SCRUM-82).
- **PÚBLICOS y reales:** los fletes de importación (INE de Bolivia, cotizaciones de un agente de carga y el índice SCFI de
  Shanghái) y el tipo de cambio oficial del Banco Central de Bolivia.
- **MIXTOS:** los costos de importación de HU-31 y la comparación del tipo de cambio de HU-32 combinan las fuentes
  públicas con datos FICTICIOS de la empresa.
- El registro de cada conjunto, con su origen, su fecha de corte y su fecha de actualización, está en
  [`data/processed/datos/fuentes/registro_actualizaciones.csv`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/datos/fuentes/registro_actualizaciones.csv).

## Criterios de éxito (HU-33)

| Criterio | Meta | Línea base (datos ficticios) |
|---|---|---|
| Pronóstico de salidas mejor que la referencia «último periodo» (MAE) | 15 % menos de error | Sin método elegible: falta un año de historial |
| Costo de importación con respaldo documentado | 80 % o más | 6 de 15 componentes (40 %) |
| Días entre la fecha de los datos y la decisión de compra | 30 días o menos | 42 días |

## Documentos del equipo

- Pregunta enfocada y objetivo: [`docs/pregunta-enfocada/`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/pregunta-enfocada)
- HU-29, fuentes y permisos de acceso: [`docs/hu-29/`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/hu-29)
- Los `.zip` de `docs/datos/conciliacion` y `docs/tipo_cambio/series` son las entregas originales tal como se subieron. Los archivos que valen son
  los de `data/` y `src/`.

## Historias de usuario terminadas

| HU | Jira | Responsable | Qué hace | Origen de los datos | Código | Resultado | Documento |
|---|---|---|---|---|---|---|---|
| Pregunta enfocada | [SCRUM-37](https://fsandoval09.atlassian.net/browse/SCRUM-37) | Fiorella | Pregunta y objetivo de investigación | No usa datos | — | — | [`docs/pregunta-enfocada`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/pregunta-enfocada) |
| HU-29 | [SCRUM-5](https://fsandoval09.atlassian.net/browse/SCRUM-5) | Sabrina | Fuentes de datos y permisos de acceso | No usa datos | — | — | [`docs/hu-29`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/hu-29) |
| HU-02 | [SCRUM-12](https://fsandoval09.atlassian.net/browse/SCRUM-12) | Samuel | Registro de origen y fecha de actualización de cada conjunto de datos | FICTICIO y público, según el conjunto (lo dice el propio registro) | [`src/datos/fuentes`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/fuentes) | [`data/processed/datos/fuentes`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/datos/fuentes) | [`reports/datos/fuentes`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/datos/fuentes) |
| HU-03 | [SCRUM-16](https://fsandoval09.atlassian.net/browse/SCRUM-16) · [SCRUM-51](https://fsandoval09.atlassian.net/browse/SCRUM-51) | Fiorella | Panel interactivo de evolución de precios (con la referencia de 11 BOB/USD) | FICTICIO (precios), convertidos con 11 BOB/USD, una referencia fija elegida por el equipo | [`src/paneles/precios`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/paneles/precios) | [`reports/paneles/precios`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/paneles/precios) | [`docs/paneles/precios`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/paneles/precios) |
| HU-06 | — | Equipo | Comparación de escenarios cambiarios y logísticos con una canasta fija | MIXTO SIMULADO: compras ficticias, referencias de HU-31/HU-32 y supuestos explícitos | [`src/analisis/escenarios`](src/analisis/escenarios) | [`data/processed/analisis/escenarios`](data/processed/analisis/escenarios) · [`informe`](reports/analisis/escenarios/REPORTE_HU06.md) | [`docs/analisis/escenarios`](docs/analisis/escenarios/LEEME.md) |
| HU-07 | [SCRUM-20](https://fsandoval09.atlassian.net/browse/SCRUM-20) | Fiorella | Comparación de tres técnicas de pronóstico (MAE) | FICTICIO (movimientos de HU-17) | [`src/analisis/pronostico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/analisis/pronostico) | [`data/processed/analisis/pronostico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/analisis/pronostico) | [`reports/analisis/pronostico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/analisis/pronostico) |
| HU-09 | [SCRUM-66](https://fsandoval09.atlassian.net/browse/SCRUM-66) | Sabrina y Samuel | Alertas de reposición y de faltantes, unidas con las del simulador | Ventas REALES de carparts; stock, plazo y costo SINTÉTICOS (SCRUM-55) | [`src/analisis/reposicion`](src/analisis/reposicion) | [`resultados`](data/processed/analisis/reposicion) · [`informe`](reports/analisis/reposicion/REPORTE_HU09.md) | [`docs/analisis/reposicion`](docs/analisis/reposicion/LEEME.md) |
| HU-17 | [SCRUM-9](https://fsandoval09.atlassian.net/browse/SCRUM-9) | Sabrina | Normalización de códigos y depuración de duplicados | FICTICIO | [`src/datos/depuracion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/depuracion) | [`data/raw/datos/depuracion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/raw/datos/depuracion) | [`data/processed/datos/depuracion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/datos/depuracion) |
| HU-18 | [SCRUM-10](https://fsandoval09.atlassian.net/browse/SCRUM-10) | Sabrina | Conciliación del inventario con conteos físicos | FICTICIO | [`src/datos/conciliacion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/conciliacion) | [`data/raw/datos/conciliacion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/raw/datos/conciliacion) | [`data/processed/datos/conciliacion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/datos/conciliacion) |
| HU-30 | [SCRUM-6](https://fsandoval09.atlassian.net/browse/SCRUM-6) | Samuel | Histórico de movimientos de inventario | FICTICIO | [`src/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/historico) | [`data/processed/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/datos/historico) | [`docs/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/datos/historico) |
| HU-31 | [SCRUM-7](https://fsandoval09.atlassian.net/browse/SCRUM-7) | Samuel | Cotizaciones y costos de importación | MIXTO: fletes públicos (INE, agente de carga, SCFI) y cotizaciones de proveedor FICTICIAS | [`src/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/historico) | [`data/processed/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/datos/historico) | [`docs/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/datos/historico) |
| HU-32 | [SCRUM-8](https://fsandoval09.atlassian.net/browse/SCRUM-8) | Sabrina | Series históricas del tipo de cambio | MIXTO: tipo de cambio oficial del BCB (público) y tipo de cambio pagado por la empresa (FICTICIO) | [`src/tipo_cambio/series`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/tipo_cambio/series) | [`data/processed/tipo_cambio/series`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/tipo_cambio/series) | [`docs/tipo_cambio/series`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/tipo_cambio/series) |
| HU-33 | [SCRUM-44](https://fsandoval09.atlassian.net/browse/SCRUM-44) | Samuel | Criterios de éxito del proyecto (3 indicadores) | Se calculan sobre HU-02, HU-07, HU-30 y HU-31 | [`docs/hu-33`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/hu-33) | [`docs/hu-33/CRITERIOS_APROBADOS.md`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/hu-33/CRITERIOS_APROBADOS.md) | [`docs/hu-33`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/hu-33) |
| HU-34 | [SCRUM-45](https://fsandoval09.atlassian.net/browse/SCRUM-45) · [SCRUM-50](https://fsandoval09.atlassian.net/browse/SCRUM-50) | Fiorella | Descripción y limpieza de los conjuntos de datos | FICTICIO (simulados) | [`src/datos/limpieza`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/limpieza) | [`data/processed/datos/limpieza`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/datos/limpieza) | [`reports/datos/limpieza`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/datos/limpieza) |
| HU-36 | [SCRUM-47](https://fsandoval09.atlassian.net/browse/SCRUM-47) | Fiorella | Repetición de los pronósticos con 284 días de historial | FICTICIO | Pendiente de subir | Pendiente de subir | Resultado comentado en Jira |

## Simulador de compras (SCRUM-53 a SCRUM-70)

Todas las historias son de Samuel. Cada una tiene sus criterios de aceptación en Jira.

| Jira | Qué hace | Código | Documento |
|---|---|---|---|
| [SCRUM-54](https://fsandoval09.atlassian.net/browse/SCRUM-54) | Lee el tipo de cambio oficial diario del BCB, guarda la página con su sha256 y valida la serie | [`src/tipo_cambio/diario`](src/tipo_cambio/diario) | [`docs/tipo_cambio/diario`](docs/tipo_cambio/diario/LEEME.md) |
| [SCRUM-55](https://fsandoval09.atlassian.net/browse/SCRUM-55) | Adapta las ventas reales de carparts a 30 repuestos de Piezta, con proveedores y stock SINTÉTICOS | [`src/datos/carparts`](src/datos/carparts) | [`docs/datos/carparts`](docs/datos/carparts/LEEME.md) |
| [SCRUM-53](https://fsandoval09.atlassian.net/browse/SCRUM-53), [SCRUM-56](https://fsandoval09.atlassian.net/browse/SCRUM-56) a [SCRUM-63](https://fsandoval09.atlassian.net/browse/SCRUM-63) | Motor: costo puesto con Incoterm y flete, dólar a 90 días, venta, atraso del proveedor, riesgo de quedarse sin stock, capital inmovilizado, cuatro alternativas con puntaje, dólar de quiebre y qué supuesto pesa más | [`src/simulador/motor.js`](src/simulador/motor.js) y su referencia [`motor_ref.py`](src/simulador/motor_ref.py) | [`docs/simulador/MOTOR.md`](docs/simulador/MOTOR.md) |
| [SCRUM-64](https://fsandoval09.atlassian.net/browse/SCRUM-64) | La app, con la explicación de cada campo | [`src/simulador`](src/simulador) | [`docs/simulador/LEEME.md`](docs/simulador/LEEME.md) |
| [SCRUM-66](https://fsandoval09.atlassian.net/browse/SCRUM-66) a [SCRUM-70](https://fsandoval09.atlassian.net/browse/SCRUM-70) | Alertas de reposición, comparar proveedores y plan con presupuesto (las vistas de clasificación y «¿qué hubiera pasado?» se quitaron el 16-11-2026) | [`src/simulador`](src/simulador) | [`docs/simulador/LEEME.md`](docs/simulador/LEEME.md) |
| [SCRUM-65](https://fsandoval09.atlassian.net/browse/SCRUM-65) | Guía del simulador y preguntas del docente | — | [`docs/scrum-65/GUIA_simulador.md`](docs/scrum-65/GUIA_simulador.md) |

Para regenerar todo desde los datos:

```bash
python3 src/tipo_cambio/diario/obtener_tco_bcb.py          # vuelve a leer el BCB (--desde-archivo para trabajar sin red)
python3 src/datos/carparts/adaptar_carparts.py
python3 src/simulador/preparar_datos.py
python3 src/simulador/generar_app.py
python3 -m unittest discover -s tests
```

El motor está escrito en JavaScript para que corra dentro de la página, y tiene una copia en Python que solo sirve para
probarlo: las dos versiones deben dar el mismo resultado en 20 casos fijos.

## Portal y funciones para el cliente (SCRUM-71 a SCRUM-78)

Salen de los requisitos que Fiorella trajo el 13-11-2026, y las historias están a su nombre. El portal funciona como
fuente de datos de demanda para la decisión de compra: cada cotización guardada registra lo que pidió un cliente,
aunque no haya comprado.

| Jira | Qué hace | Código | Documento |
|---|---|---|---|
| [SCRUM-71](https://fsandoval09.atlassian.net/browse/SCRUM-71) | El dólar oficial del BCB se actualiza solo cada día (GitHub Actions) | [`.github/workflows/tco-diario.yml`](.github/workflows/tco-diario.yml) | [`docs/tipo_cambio/diario`](docs/tipo_cambio/diario/LEEME.md) |
| [SCRUM-72](https://fsandoval09.atlassian.net/browse/SCRUM-72) | Cotizar por cantidad con descuento por volumen (tramos de EJEMPLO) | [`src/simulador`](src/simulador) | [`docs/simulador/LEEME.md`](docs/simulador/LEEME.md) |
| [SCRUM-75](https://fsandoval09.atlassian.net/browse/SCRUM-75) | Temporadas: venta promedio por mes del año, con las ventas reales | [`src/simulador`](src/simulador) | [`docs/simulador/LEEME.md`](docs/simulador/LEEME.md) |
| [SCRUM-74](https://fsandoval09.atlassian.net/browse/SCRUM-74) | Catálogo con foto, nombres ILUSTRATIVOS y fotos con licencia libre | [`src/datos/catalogo`](src/datos/catalogo) | [`data/raw/datos/catalogo/fuentes_imagenes.csv`](data/raw/datos/catalogo/fuentes_imagenes.csv) |
| [SCRUM-76](https://fsandoval09.atlassian.net/browse/SCRUM-76) | Clientes que más compran, en temporada y fuera de ella (clientes SINTÉTICOS) | [`src/datos/clientes`](src/datos/clientes) | [`docs/simulador/LEEME.md`](docs/simulador/LEEME.md) |
| [SCRUM-73](https://fsandoval09.atlassian.net/browse/SCRUM-73), [SCRUM-77](https://fsandoval09.atlassian.net/browse/SCRUM-77) y [SCRUM-78](https://fsandoval09.atlassian.net/browse/SCRUM-78) | Portal con roles: cotizaciones guardadas, carga de repuestos y clientes, vista del proveedor | [`src/portal`](src/portal) | [`docs/portal/LEEME.md`](docs/portal/LEEME.md) |
| Mejora v2 (14-11-2026) | Tienda pública en `/` (desde el 28-11-2026, de la marca ficticia Piezta) y área de la empresa aparte en `/empresa` | [`src/tienda`](src/tienda) | [`docs/portal/LEEME.md`](docs/portal/LEEME.md) |

## Estructura

```text
data/
  raw/        datos fuente, organizados por historia de usuario
  processed/  resultados generados, organizados por historia de usuario
docs/         documentación y material de respaldo
reports/      informes y resultados interpretados
src/          scripts de procesamiento y análisis
tests/        pruebas automatizadas
```

Los datos y resultados de cada historia de usuario usan el mismo identificador (`hu-02`, `hu-03`, `hu-06`, `hu-07`, `hu-09`, `hu-17`, `hu-18`, `hu-30-31`, `hu-32`, `hu-33` y `hu-34`) para mantener su trazabilidad. Las historias nuevas usan su clave de Jira (`scrum-54`, `scrum-55`) y el simulador vive en `simulador`.

## Ejecución

Ejecutar desde la raíz del repositorio:

```bash
python src/analisis/escenarios/comparar_escenarios.py
python src/analisis/pronostico/comparar_pronosticos.py
python src/analisis/reposicion/generar_alertas.py
python src/analisis/reposicion/verificar_datos.py
python src/tipo_cambio/series/obtener_series_tc.py
python src/datos/limpieza/generar_datos.py
python src/datos/limpieza/limpieza_multiparte.py
python src/paneles/precios/generar_panel.py
python src/datos/historico/ejecutar_todo.py
python src/datos/fuentes/registro_fuentes.py actualizar --todos
python -m unittest discover -s tests -p "test_*.py" -v
```

## Comparación de escenarios (HU-06)

La configuración está en [`data/raw/analisis/escenarios/escenarios.json`](data/raw/analisis/escenarios/escenarios.json).
El módulo reutiliza compras de HU-30/31, excluye duplicados identificados por HU-17
y selecciona cambios por serie y fecha exactas de HU-32. Genera la canasta base,
la comparación y el detalle en `data/processed/analisis/escenarios/`, además de un
[informe con gráfico SVG](reports/analisis/escenarios/REPORTE_HU06.md).

Incluye un base, una alternativa que solo cambia el tipo de cambio, otra que solo
cambia la logística y un combinado. Los cuatro conservan 205 unidades y
2.740,85 USD de mercancía. El peso de 100 kg es un supuesto explícito; el resultado
es simulado y no incluye una liquidación real de tributos. No modifica entradas
ni resultados de otras historias. No es necesario volver a ejecutar sus generadores.

Instrucciones, fórmulas, cambios expresos y limitaciones en
[`docs/analisis/escenarios/LEEME.md`](docs/analisis/escenarios/LEEME.md). Para ejecutar solo sus pruebas:

```bash
python -m unittest discover -s tests -p "test_comparar_escenarios.py" -v
```

## Alertas de reposición (HU-09 y SCRUM-66)

> **Piezta 3A (28-11-2026).** Las pantallas de negocio usan la regla nueva «pide antes del…» (`Motor.reposicion`):
> venta de los últimos 12 meses con la temporada, para cuántas semanas alcanza lo que hay y hasta qué fecha pedir.
> Suma las ventas registradas en el portal y los pedidos a proveedores en camino (API `/api/pedidos`). La regla de
> abajo queda como «regla clásica» en el detalle técnico y en esta exportación. Fórmulas, parámetros y comparación:
> [`docs/simulador/MOTOR.md`](docs/simulador/MOTOR.md); API de pedidos: [`docs/portal/LEEME.md`](docs/portal/LEEME.md).

Las alertas tienen una sola lógica, la del motor del simulador, con los criterios de faltante y de calidad de datos de
la HU-09 de Sabrina: un dato que falta no se vuelve cero, la igualdad no es alerta y no se redondea antes de comparar.
La app las muestra en «¿Qué tengo que comprar?» y `python src/analisis/reposicion/generar_alertas.py` las exporta a
[`data/processed/analisis/reposicion/alertas_faltantes.csv`](data/processed/analisis/reposicion/alertas_faltantes.csv), a un
[informe](reports/analisis/reposicion/REPORTE_HU09.md) y a un gráfico de prioridades. Con el dólar oficial al 12-11-2026 salen
3 «Pedir ya», 4 «Vigilar» y 23 «Cubierto».

La conciliación de inventario y plazo de Sabrina sigue aparte, como verificación de datos de HU-17, HU-18 y HU-31:
`python src/analisis/reposicion/verificar_datos.py` deja
[`data/processed/analisis/reposicion/dataset_consolidado.csv`](data/processed/analisis/reposicion/dataset_consolidado.csv) y un
[informe](reports/analisis/reposicion/VERIFICACION_DATOS_HU09.md). Qué aportó cada versión y qué cambió:
[`docs/analisis/reposicion/LEEME.md`](docs/analisis/reposicion/LEEME.md).
