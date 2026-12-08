# Historias de usuario: dónde quedó cada una

Hasta el 8 de diciembre de 2026 el repositorio estaba ordenado por historia de usuario: cada una tenía su carpeta
`hu-*` o `scrum-*` en `src/`, `data/`, `reports/` y `docs/`. Desde entonces se ordena por función (datos, tipo de
cambio, análisis, paneles y la aplicación), y este documento conserva la trazabilidad con el tablero de
[Jira SCRUM](https://fsandoval09.atlassian.net/jira/software/projects/SCRUM/boards/1).

## Carpeta anterior y carpeta nueva

En `src/` cada historia tiene la carpeta de la tabla. En `reports/` y `docs/` se usa la carpeta del área, sin la
subcarpeta: el informe de `src/analisis/reposicion` está en `reports/analisis/` y su documentación es
`docs/analisis/reposicion.md`.

En `data/` ya no hay carpeta por historia ni por módulo (segunda etapa, también del 8 de diciembre). `data/raw/` se
ordena por origen del dato (carparts, BCB, INE, referencias públicas, muestra del equipo, datos simulados,
imágenes y configuración) y `data/processed/` por entidad (repuestos, proveedores, clientes, ventas, compras,
inventario, tipo de cambio, análisis y registro). El mapa de cada archivo, con quién lo genera y quién lo lee, está
en [`data/LEEME.md`](../data/LEEME.md).

| Historia | Carpeta anterior | Carpeta nueva |
|---|---|---|
| HU-02 | `hu-02` | `datos/fuentes` |
| HU-03 | `hu-03` | `paneles/precios` |
| HU-06 | `hu-06` | `analisis/escenarios` |
| HU-07 | `hu-07` | `analisis/pronostico` |
| HU-09 | `hu-09` | `analisis/reposicion` |
| HU-12 | `hu-12` | `paneles/decision_compra` |
| HU-17 | `hu-17` | `datos/depuracion` |
| HU-18 | `hu-18` | `datos/conciliacion` |
| HU-29 | `hu-29` | `proyecto (solo docs)` |
| HU-30 y HU-31 | `hu-30-31` | `datos/historico` |
| HU-32 | `hu-32` | `tipo_cambio/series` |
| HU-33 | `hu-33` | `proyecto (solo docs)` |
| HU-34 | `hu-34` | `datos/limpieza` |
| Pregunta enfocada | `pregunta-enfocada` | `proyecto (solo docs)` |
| SCRUM-54 y SCRUM-71 | `scrum-54` | `tipo_cambio/diario` |
| SCRUM-55 | `scrum-55` | `datos/carparts` |
| SCRUM-65 | `scrum-65` | `simulador (solo docs)` |
| SCRUM-74 | `scrum-74` | `datos/catalogo` |
| SCRUM-76 | `scrum-76` | `datos/clientes` |
| SCRUM-80 | `scrum-80` | `analisis/prediccion_venta` |

El notebook de HU-34 pasó de `notebooks/hu-34/` a `notebooks/`. Lo que nunca tuvo carpeta propia (el motor, el portal,
la tienda y la guía) sigue en `src/simulador`, `src/portal`, `src/tienda` y `src/guia`.

## Archivos renombrados

Los archivos que llevaban la historia en el nombre se renombraron por su función. Quien cite el nombre anterior lo
encuentra aquí.

| Historia | Nombre anterior | Nombre actual |
|---|---|---|
| HU-02 | `reports/hu-02/REPORTE_HU02.md` | `reports/datos/REPORTE_fuentes.md` |
| HU-06 | `reports/hu-06/REPORTE_HU06.md` | `reports/analisis/REPORTE_escenarios.md` |
| HU-06 | `reports/hu-06/AUDITORIA_FINAL_HU06.md` | `reports/analisis/AUDITORIA_FINAL_escenarios.md` |
| HU-07 | `reports/hu-07/REPORTE_HU07.md` | `reports/analisis/REPORTE_pronostico.md` |
| HU-09 | `reports/hu-09/REPORTE_HU09.md` | `reports/analisis/REPORTE_reposicion.md` |
| HU-09 | `reports/hu-09/AUDITORIA_FINAL_HU09.md` | `reports/analisis/AUDITORIA_FINAL_reposicion.md` |
| HU-09 | `reports/hu-09/VALIDACION_HU09.md` | `reports/analisis/VALIDACION_reposicion.md` |
| HU-09 | `reports/hu-09/VERIFICACION_DATOS_HU09.md` | `reports/analisis/VERIFICACION_DATOS_reposicion.md` |
| HU-30 | `data/processed/hu-30-31/sintetico/hu30/` | `data/processed/inventario/` |
| HU-07 y HU-17 | `data/processed/datos/depuracion/reporte_depuracion_final.csv` | `data/processed/inventario/movimientos_depurados.csv` |
| HU-30 | `data/processed/datos/historico/sintetico/movimientos_inventario_sintetico.csv` | `data/processed/inventario/movimientos_sinteticos.csv` |
| HU-30 | `data/processed/datos/historico/sintetico/carga/original/` (copia del original) | se quitó; la ruta y la huella SHA-256 quedan en `data/processed/inventario/registro_carga.json` |
| HU-09 | `data/raw/analisis/reposicion/configuracion.json` | `data/raw/configuracion/reposicion.json` |
| HU-32 | `data/processed/tipo_cambio/series/fuentes_tipo_cambio.csv` | `data/processed/tipo_cambio/tc_fuentes.csv` |
| HU-32 | `data/raw/tipo_cambio/series/insumos_publicos/bcb_tco_diario_captura_2026-10-25.csv` | `data/raw/bcb/tco_bcb_diario_captura_2026-10-25.csv` |
| SCRUM-54 | `data/raw/tipo_cambio/diario/tco_bcb_*.html` | `data/raw/bcb/capturas/tco_bcb_*.html` |
| SCRUM-55 | `data/processed/datos/carparts/clasificacion_2674.csv` | `data/processed/analisis/clasificacion_abc.csv` |
| SCRUM-55 | `data/processed/datos/carparts/fuente.json` | `data/processed/registro/fuente_carparts.json` |
| Varias | seis `SHA256SUMS.txt`, uno por carpeta de datos crudos | `data/raw/SHA256SUMS.txt`, con la ruta relativa a `data/raw/` |
| Varias | copias repetidas de `catalogo_repuestos.csv`, `movimientos_inventario.csv` y `stock_inicial.csv` | una sola copia en `data/raw/equipo/` |
| HU-34 | `docs/datos/limpieza/Guia_Limpieza.md` | `docs/datos/limpieza.md` |
| HU-03 | `docs/paneles/precios/LEEME_Guia_Explicada.md` y `Validacion_Entrega.md` | `docs/paneles/precios.md` y `docs/paneles/precios_validacion.md` |
| Todas | `docs/<área>/<módulo>/LEEME.md` | `docs/<área>/<módulo>.md` |
| HU-31 | `data/processed/hu-30-31/hu31_costos_importacion.csv` | `data/processed/compras/costos_importacion.csv` |
| HU-31 | `data/processed/hu-30-31/sintetico/hu31_costos_complementarios_sintetico.csv` | `data/processed/compras/costos_complementarios_sintetico.csv` |
| HU-31 | `data/processed/hu-30-31/sintetico/hu31_cotizaciones_proveedor_sintetico.csv` | `data/processed/compras/cotizaciones_proveedor_sintetico.csv` |
| HU-32 | `docs/hu-32/HU-32 - Obtener series históricas del tipo de cambio.zip` | `docs/tipo_cambio/series_entrega_original.zip` |
| HU-34 | `docs/hu-34/HU34_Descripcion_Datos_MULTIPARTE.md` | `docs/datos/limpieza_descripcion_datos.md` |
| SCRUM-54 | `tests/test_scrum54_tco.py` | `tests/test_tipo_cambio_diario.py` |
| SCRUM-55 | `tests/test_scrum55_carparts.py` | `tests/test_carparts.py` |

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
| HU-29 | SCRUM-5 | `docs/proyecto` | — |
| HU-02 | SCRUM-12 | `src/datos/fuentes`, `reports/datos` | — |
| HU-03 | SCRUM-16, SCRUM-51 | `src/paneles/precios`, `reports/paneles`, `docs/paneles/precios` | — (panel aparte: `reports/paneles`) |
| HU-06 | — | `src/analisis/escenarios`, `docs/analisis/escenarios.md` | — |
| HU-07 | SCRUM-20 | `src/analisis/pronostico`, `reports/analisis` | — |
| HU-09 | SCRUM-66 | `src/analisis/reposicion`, `docs/analisis/reposicion.md`; en el portal, `src/simulador` (`Motor.alertas`) | Empresa › ¿Qué tengo que comprar? |
| HU-12 | — | `src/paneles/decision_compra`, `reports/paneles`, `docs/paneles/decision_compra.md` | — (antecesora del Simulador de compra) |
| HU-17 | SCRUM-9 | `src/datos/depuracion` | — |
| HU-18 | SCRUM-10 | `src/datos/conciliacion` | — |
| HU-30 y HU-31 | SCRUM-6, SCRUM-7 | `src/datos/historico`, `docs/datos/historico.md` | — (los fletes y gastos de aduana de HU-31 entran en el costo puesto del simulador) |
| HU-32 | SCRUM-8 | `src/tipo_cambio/series`, `docs/tipo_cambio/series.md` | — |
| HU-33 | SCRUM-44 | `docs/proyecto` | — |
| HU-34 | SCRUM-45, SCRUM-50 | `src/datos/limpieza`, `reports/datos` | — |
| HU-36 | SCRUM-47 | Pendiente de subir (resultado comentado en Jira) | — |

### Simulador y portal (SCRUM-53 en adelante)

| Historia | Dónde está | Pantalla |
|---|---|---|
| SCRUM-54 y SCRUM-71 | `src/tipo_cambio/diario` (lee el dólar del BCB) y `.github/workflows/tco-diario.yml` (lo actualiza cada día) | Empresa › ¿Cuánto pido y a quién? (el dólar de hoy y el control «Dólar en 90 días»); el dólar de todas las pantallas |
| SCRUM-55 | `src/datos/carparts` (ventas de carparts adaptadas, proveedores y stock), `docs/datos/carparts.md` | Los datos de todas las pantallas |
| SCRUM-53, SCRUM-56 a SCRUM-63 | `src/simulador/motor.js` (sin carpeta propia), `docs/simulador/MOTOR.md` | Empresa › ¿Cuánto pido y a quién? (paso 2 y «¿Y si cambia algo?»); el simulador completo, en Cómo funciona por dentro › Simulación de Monte Carlo |
| SCRUM-64 | `src/simulador` (`preparar_datos.py`, `generar_app.py`, `plantilla_app.html`), `docs/simulador/LEEME.md` | Toda el área de la empresa |
| SCRUM-65 | `docs/simulador/GUIA_simulador.md` | — (guía) |
| SCRUM-66 | `src/simulador/motor.js` (`alertas`), sin carpeta propia | Empresa › ¿Qué tengo que comprar? |
| SCRUM-67 a SCRUM-70 | `src/simulador/plantilla_app.html` (vista `cuanto`, paso 1, y vista `plan`), sin carpeta propia | Empresa › ¿Cuánto pido y a quién? (paso 1, «¿A quién?»); ¿Qué tengo que comprar? (plan con presupuesto) |
| SCRUM-72 | `src/simulador/motor.js` (`cotizar`), sin carpeta propia | Tienda › Cotizar; Empresa › Cotizar y vender |
| SCRUM-73, SCRUM-77, SCRUM-78 | `src/portal` (`worker_api.js`, `armar_portal.py`), `docs/portal/LEEME.md` | Empresa › Cotizar y vender (cotizaciones guardadas; registrar repuestos y clientes); Mis repuestos (proveedor) |
| SCRUM-74 | `src/datos/catalogo` (catálogo), fotos en `data/raw/imagenes` | Tienda › Catálogo; Empresa › Cotizar y vender (catálogo) |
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

## Criterios de éxito (HU-33)

| Criterio | Meta | Línea base (datos ficticios) |
|---|---|---|
| Pronóstico de salidas mejor que la referencia «último periodo» (MAE) | 15 % menos de error | Sin método elegible: falta un año de historial |
| Costo de importación con respaldo documentado | 80 % o más | 6 de 15 componentes (40 %) |
| Días entre la fecha de los datos y la decisión de compra | 30 días o menos | 42 días |

## Historias de usuario terminadas

| HU | Jira | Responsable | Qué hace | Origen de los datos | Código | Resultado | Documento |
|---|---|---|---|---|---|---|---|
| Pregunta enfocada | [SCRUM-37](https://fsandoval09.atlassian.net/browse/SCRUM-37) | Fiorella | Pregunta y objetivo de investigación | No usa datos | — | — | [`docs/proyecto`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/proyecto) |
| HU-29 | [SCRUM-5](https://fsandoval09.atlassian.net/browse/SCRUM-5) | Sabrina | Fuentes de datos y permisos de acceso | No usa datos | — | — | [`docs/proyecto`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/proyecto) |
| HU-02 | [SCRUM-12](https://fsandoval09.atlassian.net/browse/SCRUM-12) | Samuel | Registro de origen y fecha de actualización de cada conjunto de datos | FICTICIO y público, según el conjunto (lo dice el propio registro) | [`src/datos/fuentes`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/fuentes) | [`data/processed/registro`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/registro) | [`reports/datos`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/datos) |
| HU-03 | [SCRUM-16](https://fsandoval09.atlassian.net/browse/SCRUM-16) · [SCRUM-51](https://fsandoval09.atlassian.net/browse/SCRUM-51) | Fiorella | Panel interactivo de evolución de precios (con la referencia de 11 BOB/USD) | FICTICIO (precios), convertidos con 11 BOB/USD, una referencia fija elegida por el equipo | [`src/paneles/precios`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/paneles/precios) | [`reports/paneles`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/paneles) | [`docs/paneles/precios`](https://github.com/UM-Proyecto/MINERIA_DATOS/blob/main/docs/paneles/precios.md) |
| HU-06 | — | Equipo | Comparación de escenarios cambiarios y logísticos con una canasta fija | MIXTO SIMULADO: compras ficticias, referencias de HU-31/HU-32 y supuestos explícitos | [`src/analisis/escenarios`](../src/analisis/escenarios) | [`data/processed/analisis`](../data/processed/analisis) · [`informe`](../reports/analisis/REPORTE_escenarios.md) | [`docs/analisis/escenarios.md`](analisis/escenarios.md) |
| HU-07 | [SCRUM-20](https://fsandoval09.atlassian.net/browse/SCRUM-20) | Fiorella | Comparación de tres técnicas de pronóstico (MAE) | FICTICIO (movimientos de HU-17) | [`src/analisis/pronostico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/analisis/pronostico) | [`data/processed/analisis`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/analisis) | [`reports/analisis`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/analisis) |
| HU-09 | [SCRUM-66](https://fsandoval09.atlassian.net/browse/SCRUM-66) | Sabrina y Samuel | Alertas de reposición y de faltantes, unidas con las del simulador | Ventas REALES de carparts; stock, plazo y costo SINTÉTICOS (SCRUM-55) | [`src/analisis/reposicion`](../src/analisis/reposicion) | [`resultados`](../data/processed/analisis) · [`informe`](../reports/analisis/REPORTE_reposicion.md) | [`docs/analisis/reposicion.md`](analisis/reposicion.md) |
| HU-17 | [SCRUM-9](https://fsandoval09.atlassian.net/browse/SCRUM-9) | Sabrina | Normalización de códigos y depuración de duplicados | FICTICIO | [`src/datos/depuracion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/depuracion) | [`data/raw/equipo`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/raw/equipo) | [`data/processed/inventario`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/inventario) |
| HU-18 | [SCRUM-10](https://fsandoval09.atlassian.net/browse/SCRUM-10) | Sabrina | Conciliación del inventario con conteos físicos | FICTICIO | [`src/datos/conciliacion`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/conciliacion) | [`data/raw/equipo`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/raw/equipo) | [`data/processed/inventario`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/inventario) |
| HU-30 | [SCRUM-6](https://fsandoval09.atlassian.net/browse/SCRUM-6) | Samuel | Histórico de movimientos de inventario | FICTICIO | [`src/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/historico) | [`data/processed/inventario`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/inventario) | [`docs/datos/historico.md`](https://github.com/UM-Proyecto/MINERIA_DATOS/blob/main/docs/datos/historico.md) |
| HU-31 | [SCRUM-7](https://fsandoval09.atlassian.net/browse/SCRUM-7) | Samuel | Cotizaciones y costos de importación | MIXTO: fletes públicos (INE, agente de carga, SCFI) y cotizaciones de proveedor FICTICIAS | [`src/datos/historico`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/historico) | [`data/processed/compras`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/compras) | [`docs/datos/historico.md`](https://github.com/UM-Proyecto/MINERIA_DATOS/blob/main/docs/datos/historico.md) |
| HU-32 | [SCRUM-8](https://fsandoval09.atlassian.net/browse/SCRUM-8) | Sabrina | Series históricas del tipo de cambio | MIXTO: tipo de cambio oficial del BCB (público) y tipo de cambio pagado por la empresa (FICTICIO) | [`src/tipo_cambio/series`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/tipo_cambio/series) | [`data/processed/tipo_cambio`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/tipo_cambio) | [`docs/tipo_cambio/series.md`](https://github.com/UM-Proyecto/MINERIA_DATOS/blob/main/docs/tipo_cambio/series.md) |
| HU-33 | [SCRUM-44](https://fsandoval09.atlassian.net/browse/SCRUM-44) | Samuel | Criterios de éxito del proyecto (3 indicadores) | Se calculan sobre HU-02, HU-07, HU-30 y HU-31 | [`docs/proyecto`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/proyecto) | [`docs/proyecto/CRITERIOS_APROBADOS.md`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/proyecto/CRITERIOS_APROBADOS.md) | [`docs/proyecto`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/docs/proyecto) |
| HU-34 | [SCRUM-45](https://fsandoval09.atlassian.net/browse/SCRUM-45) · [SCRUM-50](https://fsandoval09.atlassian.net/browse/SCRUM-50) | Fiorella | Descripción y limpieza de los conjuntos de datos | FICTICIO (simulados) | [`src/datos/limpieza`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/src/datos/limpieza) | [`data/processed/ventas`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/ventas) · [`data/processed/compras`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/data/processed/compras) | [`reports/datos`](https://github.com/UM-Proyecto/MINERIA_DATOS/tree/main/reports/datos) |
| HU-36 | [SCRUM-47](https://fsandoval09.atlassian.net/browse/SCRUM-47) | Fiorella | Repetición de los pronósticos con 284 días de historial | FICTICIO | Pendiente de subir | Pendiente de subir | Resultado comentado en Jira |

## Simulador de compras (SCRUM-53 a SCRUM-70)

Todas las historias son de Samuel. Cada una tiene sus criterios de aceptación en Jira.

| Jira | Qué hace | Código | Documento |
|---|---|---|---|
| [SCRUM-54](https://fsandoval09.atlassian.net/browse/SCRUM-54) | Lee el tipo de cambio oficial diario del BCB, guarda la página con su sha256 y valida la serie | [`src/tipo_cambio/diario`](../src/tipo_cambio/diario) | [`docs/tipo_cambio/diario.md`](tipo_cambio/diario.md) |
| [SCRUM-55](https://fsandoval09.atlassian.net/browse/SCRUM-55) | Adapta las ventas reales de carparts a 30 repuestos de Piezta, con proveedores y stock SINTÉTICOS | [`src/datos/carparts`](../src/datos/carparts) | [`docs/datos/carparts.md`](datos/carparts.md) |
| [SCRUM-53](https://fsandoval09.atlassian.net/browse/SCRUM-53), [SCRUM-56](https://fsandoval09.atlassian.net/browse/SCRUM-56) a [SCRUM-63](https://fsandoval09.atlassian.net/browse/SCRUM-63) | Motor: costo puesto con Incoterm y flete, dólar a 90 días, venta, atraso del proveedor, riesgo de quedarse sin stock, capital inmovilizado, cuatro alternativas con puntaje, dólar de quiebre y qué supuesto pesa más | [`src/simulador/motor.js`](../src/simulador/motor.js) y su referencia [`motor_ref.py`](../src/simulador/motor_ref.py) | [`docs/simulador/MOTOR.md`](simulador/MOTOR.md) |
| [SCRUM-64](https://fsandoval09.atlassian.net/browse/SCRUM-64) | La app, con la explicación de cada campo | [`src/simulador`](../src/simulador) | [`docs/simulador/LEEME.md`](simulador/LEEME.md) |
| [SCRUM-66](https://fsandoval09.atlassian.net/browse/SCRUM-66) a [SCRUM-70](https://fsandoval09.atlassian.net/browse/SCRUM-70) | Alertas de reposición, comparar proveedores y plan con presupuesto (las vistas de clasificación y «¿qué hubiera pasado?» se quitaron el 16-11-2026) | [`src/simulador`](../src/simulador) | [`docs/simulador/LEEME.md`](simulador/LEEME.md) |
| [SCRUM-65](https://fsandoval09.atlassian.net/browse/SCRUM-65) | Guía del simulador y preguntas del docente | — | [`docs/simulador/GUIA_simulador.md`](simulador/GUIA_simulador.md) |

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
| [SCRUM-71](https://fsandoval09.atlassian.net/browse/SCRUM-71) | El dólar oficial del BCB se actualiza solo cada día (GitHub Actions) | [`.github/workflows/tco-diario.yml`](../.github/workflows/tco-diario.yml) | [`docs/tipo_cambio/diario.md`](tipo_cambio/diario.md) |
| [SCRUM-72](https://fsandoval09.atlassian.net/browse/SCRUM-72) | Cotizar por cantidad con descuento por volumen (tramos de EJEMPLO) | [`src/simulador`](../src/simulador) | [`docs/simulador/LEEME.md`](simulador/LEEME.md) |
| [SCRUM-75](https://fsandoval09.atlassian.net/browse/SCRUM-75) | Temporadas: venta promedio por mes del año, con las ventas reales | [`src/simulador`](../src/simulador) | [`docs/simulador/LEEME.md`](simulador/LEEME.md) |
| [SCRUM-74](https://fsandoval09.atlassian.net/browse/SCRUM-74) | Catálogo con foto, nombres ILUSTRATIVOS y fotos con licencia libre | [`src/datos/catalogo`](../src/datos/catalogo) | [`data/raw/imagenes/fuentes_imagenes.csv`](../data/raw/imagenes/fuentes_imagenes.csv) |
| [SCRUM-76](https://fsandoval09.atlassian.net/browse/SCRUM-76) | Clientes que más compran, en temporada y fuera de ella (clientes SINTÉTICOS) | [`src/datos/clientes`](../src/datos/clientes) | [`docs/simulador/LEEME.md`](simulador/LEEME.md) |
| [SCRUM-73](https://fsandoval09.atlassian.net/browse/SCRUM-73), [SCRUM-77](https://fsandoval09.atlassian.net/browse/SCRUM-77) y [SCRUM-78](https://fsandoval09.atlassian.net/browse/SCRUM-78) | Portal con roles: cotizaciones guardadas, carga de repuestos y clientes, vista del proveedor | [`src/portal`](../src/portal) | [`docs/portal/LEEME.md`](portal/LEEME.md) |
| Mejora v2 (14-11-2026) | Tienda pública en `/` (desde el 28-11-2026, de la marca ficticia Piezta) y área de la empresa aparte en `/empresa` | [`src/tienda`](../src/tienda) | [`docs/portal/LEEME.md`](portal/LEEME.md) |

## Comparación de escenarios (HU-06)

La configuración está en [`data/raw/configuracion/escenarios.json`](../data/raw/configuracion/escenarios.json).
El módulo reutiliza compras de HU-30/31, excluye duplicados identificados por HU-17
y selecciona cambios por serie y fecha exactas de HU-32. Genera la canasta base,
la comparación y el detalle en `data/processed/analisis/`, además de un
[informe con gráfico SVG](../reports/analisis/REPORTE_escenarios.md).

Incluye un base, una alternativa que solo cambia el tipo de cambio, otra que solo
cambia la logística y un combinado. Los cuatro conservan 205 unidades y
2.740,85 USD de mercancía. El peso de 100 kg es un supuesto explícito; el resultado
es simulado y no incluye una liquidación real de tributos. No modifica entradas
ni resultados de otras historias. No es necesario volver a ejecutar sus generadores.

Instrucciones, fórmulas, cambios expresos y limitaciones en
[`docs/analisis/escenarios.md`](analisis/escenarios.md). Para ejecutar solo sus pruebas:

```bash
python -m unittest discover -s tests -p "test_comparar_escenarios.py" -v
```

## Alertas de reposición (HU-09 y SCRUM-66)

> **Piezta 3A (28-11-2026).** Las pantallas de negocio usan la regla nueva «pide antes del…» (`Motor.reposicion`):
> venta de los últimos 12 meses con la temporada, para cuántas semanas alcanza lo que hay y hasta qué fecha pedir.
> Suma las ventas registradas en el portal y los pedidos a proveedores en camino (API `/api/pedidos`). La regla de
> abajo queda como «regla clásica» en el detalle técnico y en esta exportación. Fórmulas, parámetros y comparación:
> [`docs/simulador/MOTOR.md`](simulador/MOTOR.md); API de pedidos: [`docs/portal/LEEME.md`](portal/LEEME.md).

Las alertas tienen una sola lógica, la del motor del simulador, con los criterios de faltante y de calidad de datos de
la HU-09 de Sabrina: un dato que falta no se vuelve cero, la igualdad no es alerta y no se redondea antes de comparar.
La app las muestra en «¿Qué tengo que comprar?» y `python src/analisis/reposicion/generar_alertas.py` las exporta a
[`data/processed/analisis/alertas_faltantes.csv`](../data/processed/analisis/alertas_faltantes.csv), a un
[informe](../reports/analisis/REPORTE_reposicion.md) y a un gráfico de prioridades. Con el dólar oficial al 12-11-2026 salen
3 «Pedir ya», 4 «Vigilar» y 23 «Cubierto».

La conciliación de inventario y plazo de Sabrina sigue aparte, como verificación de datos de HU-17, HU-18 y HU-31:
`python src/analisis/reposicion/verificar_datos.py` deja
[`data/processed/analisis/dataset_consolidado.csv`](../data/processed/analisis/dataset_consolidado.csv) y un
[informe](../reports/analisis/VERIFICACION_DATOS_reposicion.md). Qué aportó cada versión y qué cambió:
[`docs/analisis/reposicion.md`](analisis/reposicion.md).
