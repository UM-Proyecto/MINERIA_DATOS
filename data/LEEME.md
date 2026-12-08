# Datos del proyecto

Todos los datos de MULTIPARTES en este repositorio son **FICTICIOS** o **SIMULADOS**, salvo los que se marcan como
públicos (tipo de cambio del BCB, fletes del INE y referencias de prensa) y el conjunto abierto de carparts. Ninguno
es un dato real de la empresa.

`raw/` guarda lo que entra al proyecto, ordenado por origen. `processed/` guarda lo que el código produce, ordenado
por entidad: cada entidad tiene una sola versión, sin importar qué módulo la genera. Las huellas SHA-256 de los
archivos crudos que vienen de afuera están en un solo archivo, [`raw/SHA256SUMS.txt`](raw/SHA256SUMS.txt), con la
ruta relativa a `raw/`.

## Tres conjuntos que no se mezclan

El repositorio trabaja con tres conjuntos de repuestos. Comparten algunos nombres de columna, pero no describen los
mismos repuestos.

| Conjunto | Qué es | Códigos | Dónde está |
|---|---|---|---|
| A. Muestra del equipo | Movimientos, catálogo, stock y conteos ficticios que armó el equipo para las historias de inventario (HU-17, HU-18, HU-30 y siguientes) | `codigo_repuesto` como `FIL-001`; `codigo_unico` de `REP-0001` a `REP-0020` | `raw/equipo/`, `processed/inventario/`, `processed/compras/*_sintetico.csv` |
| B. Simulación de la limpieza | Ventas, compras e inventario simulados para describir y limpiar datos (HU-34) y para el panel de precios (HU-03) | `sku` de `RP001` a `RP030` | `raw/simulados/`, `processed/ventas/ventas_limpias.csv`, `processed/compras/compras_limpias.csv`, `processed/inventario/inventario_limpio.csv` |
| C. Carparts | Ventas reales del conjunto abierto carparts, adaptadas a 30 repuestos con nombres ILUSTRATIVOS; alimenta el simulador, el portal y la tienda | `repuesto_id` de `REP-0001` a `REP-0030` | `raw/carparts/`, `processed/repuestos/`, `processed/proveedores/`, `processed/ventas/ventas_mensuales.csv`, `processed/compras/compras_historicas.csv` |

**Cuidado:** `REP-0001` del conjunto A y `REP-0001` del conjunto C son repuestos distintos. No se cruzan tablas de un
conjunto con las de otro por ese código.

## raw/: lo que entra, por origen

| Archivo | Qué es | Lo lee |
|---|---|---|
| `carparts/expsmooth_data.zip` | Conjunto abierto carparts (Hyndman), copia sin modificar | `src/datos/carparts/adaptar_carparts.py` |
| `bcb/capturas/tco_bcb_AAAA-MM-DD.html` | Captura diaria de la página del tipo de cambio oficial del BCB. Algunos días seguidos son idénticos porque el BCB no publicó cambios (fines de semana y feriados) | Las guarda `src/tipo_cambio/diario/obtener_tco_bcb.py` |
| `bcb/tco_bcb_diario_captura_2026-10-25.csv` | Tabla del TCO del BCB leída el 25-10-2026, con el texto original de cada fecha | `src/tipo_cambio/series/obtener_series_tc.py` |
| `ine/ine_repuestos_flete_implicito_mensual.csv` | Flete implícito mensual de repuestos según el INE | `src/datos/historico/cotizaciones_costos.py` |
| `referencias/flete_referencias_puntuales.csv` | Cotizaciones de flete publicadas por agentes de carga | `src/datos/historico/cotizaciones_costos.py` |
| `referencias/puntos_documentados.csv` | Valores sueltos del dólar oficial, referencial y paralelo citados en prensa | `src/tipo_cambio/series/obtener_series_tc.py` |
| `equipo/catalogo_repuestos.csv` | Catálogo del conjunto A | `limp.py`, `conciliacion.py`, `genera_datos_sinteticos.py`, `carga_historico.py` |
| `equipo/movimientos_inventario.csv` | Movimientos de septiembre del conjunto A | `src/datos/depuracion/limp.py`, `genera_datos_sinteticos.py` |
| `equipo/stock_inicial.csv` | Stock al 31-08-2026 del conjunto A | `conciliacion.py`, `genera_datos_sinteticos.py`, `verificar_datos.py` |
| `equipo/conteos_fisicos.csv`, `equipo/ajustes_solicitados.csv` | Conteos y pedidos de ajuste del conjunto A | `src/datos/conciliacion/conciliacion.py` |
| `simulados/{ventas,compras,inventario}_simuladas.csv` | Conjunto B. Los genera `src/datos/limpieza/generar_datos.py` con semilla fija | `src/datos/limpieza/limpieza_multiparte.py` |
| `imagenes/*.jpg` y `imagenes/fuentes_imagenes.csv` | Fotos del catálogo con licencia libre, con autor, licencia y página de origen | `armar_catalogo.py`, `generar_app.py`, `generar_tienda.py` |
| `tienda/contenido_sitio.json`, `tienda/fuentes_imagenes.csv` | Textos y fuentes de imágenes de la tienda pública | `armar_aplicaciones.py`, `generar_tienda.py` |
| `configuracion/conjuntos.csv` | Lista de conjuntos de datos con su ruta, su origen y su tipo de dato | `src/datos/fuentes/registro_fuentes.py` |
| `configuracion/parametros_sinteticos.csv` | Costo base y proveedor de cada repuesto del conjunto A, solo para inventar datos | `genera_datos_sinteticos.py` |
| `configuracion/escenarios.json` | Escenarios cambiarios y logísticos | `src/analisis/escenarios/comparar_escenarios.py` |
| `configuracion/reposicion.json`, `configuracion/demanda_prevista.csv` | Entradas y parámetros de las alertas de reposición del conjunto A | `src/analisis/reposicion/verificar_datos.py` |

## processed/: lo que se genera, por entidad

| Carpeta | Archivos | Los genera | Los leen |
|---|---|---|---|
| `repuestos/` | `repuestos.csv` (C), `catalogo.csv` (C), `aplicaciones.csv` (C, ILUSTRATIVO) | `adaptar_carparts.py`, `armar_catalogo.py`, `armar_aplicaciones.py` | `preparar_datos.py`, `generar_clientes.py` |
| `proveedores/` | `proveedores.csv` (C) | `adaptar_carparts.py` | `preparar_datos.py` |
| `clientes/` | `clientes.csv` (C, FICTICIO) | `generar_clientes.py` | `preparar_datos.py` |
| `ventas/` | `ventas_mensuales.csv` (C), `ventas_por_cliente.csv` (C), `ventas_limpias.csv` (B) | `adaptar_carparts.py`, `generar_clientes.py`, `limpieza_multiparte.py` | `preparar_datos.py`, `predecir_venta.py`, los dos paneles |
| `compras/` | `compras_historicas.csv` (C), `compras_limpias.csv` (B), `cotizaciones_proveedor_sintetico.csv` (A), `costos_complementarios_sintetico.csv` (A), `costos_importacion.csv` | `adaptar_carparts.py`, `limpieza_multiparte.py`, `genera_datos_sinteticos.py`, `cotizaciones_costos.py` | `adaptar_carparts.py`, `verificar_datos.py`, `comparar_escenarios.py`, los dos paneles |
| `inventario/` | `movimientos_depurados.csv`, `movimientos_sinteticos.csv`, `movimientos_importados.csv`, `campos_faltantes.csv`, `registro_carga.json`, `conciliacion_inventario.csv`, `ajustes_inventario.csv`, `historial_ajustes.csv` (todos A); `inventario_limpio.csv` (B) | `limp.py`, `genera_datos_sinteticos.py`, `carga_historico.py`, `conciliacion.py`, `limpieza_multiparte.py` | `conciliacion.py`, `carga_historico.py`, `comparar_pronosticos.py`, `verificar_datos.py`, `obtener_series_tc.py`, `comparar_escenarios.py` |
| `tipo_cambio/` | `tco_bcb_diario.csv`, `dolar_paralelo_diario.csv`, `tc_series_diaria.csv`, `tc_fuentes.csv`, `tc_fechas_faltantes.csv`, `tc_referencia_vs_utilizado.csv` | `obtener_tco_bcb.py` y `obtener_paralelo.py` (cada día, por `.github/workflows/tco-diario.yml`), `obtener_series_tc.py` | `preparar_datos.py`, `adaptar_carparts.py`, el portal (`src/portal/worker_api.js` lee el TCO de la rama main), `analisis_tc.py`, `comparar_escenarios.py` |
| `analisis/` | `clasificacion_abc.csv` y `resumen_clasificacion.csv` (C), `prediccion.json` (C), `comparacion_pronosticos.csv` (A), `canasta_base.csv`, `comparacion_escenarios.csv` y `detalle_costos.csv` (A), `alertas_faltantes.csv` (C), `dataset_consolidado.csv` (A), `analisis_tc.json` (B) | `adaptar_carparts.py`, `predecir_venta.py`, `comparar_pronosticos.py`, `comparar_escenarios.py`, `generar_alertas.py`, `verificar_datos.py`, `analisis_tc.py` | `preparar_datos.py`, el panel de decisión de compra, los informes de `reports/analisis/` |
| `registro/` | `registro_actualizaciones.csv`, `historial_cargas.csv`, `fuente_carparts.json` | `registro_fuentes.py`, `adaptar_carparts.py` | Se consultan desde el README y `docs/datos/fuentes.md`; no los lee ningún script |
| `simulador/` | `datos_app.json`: todo lo que usa el área de la empresa, en un solo archivo | `src/simulador/preparar_datos.py` | `generar_app.py`, `generar_tienda.py`, `generar_alertas.py`, el portal |

Entre paréntesis va el conjunto (A, B o C) de cada archivo. El orden de los generadores está en el README, en
«Cómo correrlo».
