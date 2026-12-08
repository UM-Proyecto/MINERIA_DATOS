# SCRUM-6 y SCRUM-7: historial, cotizaciones y costos de importación

Esta carpeta guarda los datos y el código de la HU-30 (historial de ventas, compras e inventario) y de la HU-31 (cotizaciones y costos de importación). MULTIPARTES facilitó una muestra inicial pequeña; para tener un historial suficiente, se amplió con datos FICTICIOS generados con números pseudoaleatorios, y cada registro lo indica.

## Cómo correrlo

Hace falta Python 3.8 o superior. No usa librerías externas, así que funciona igual en Windows, Linux o Mac y desde cualquier carpeta:

    python src/datos/historico/ejecutar_todo.py

Eso genera los datos ficticios, los carga con su registro de trazabilidad y arma los costos de importación. Con la misma semilla (`--semilla`, por defecto 20261019) y la misma fecha (`--fecha-actualizacion`) siempre salen los mismos archivos.

## Qué hay en cada carpeta

- `data/raw/equipo/`: los archivos de Sabrina del repositorio del equipo (HU-17 y HU-18), con su huella en `data/raw/SHA256SUMS.txt`. El código los lee tal cual y no los modifica.
- `data/raw/ine/` y `data/raw/referencias/flete_referencias_puntuales.csv`: datos públicos (INE y cotizaciones de referencia de flete) para el costo de importación.
- `data/raw/configuracion/parametros_sinteticos.csv`: costo base y proveedor principal de cada repuesto, usados solo para inventar los datos ficticios.
- `data/processed/inventario/` y `data/processed/compras/`: lo que se genera. `inventario/movimientos_sinteticos.csv` conserva los movimientos de septiembre de Sabrina con su precio agregado, y el historial anterior termina exactamente en su stock inicial del 31 de agosto. `inventario/registro_carga.json` guarda la ruta y la huella SHA-256 de la fuente cargada; ya no se guarda una copia aparte. Las cotizaciones y los costos complementarios ficticios quedan en `compras/`.
- `data/processed/compras/costos_importacion.csv`: costos con su respaldo, separados en DOCUMENTADO, ESTIMACION y PENDIENTE.

## Cuando la empresa entregue un historial más amplio

1. Reemplazar el movimiento ficticio por el archivo real con la misma estructura y una columna `precio` o `precio_unitario_usd`.
2. Correr `python carga_historico.py --movimientos <archivo real>`: reporta campos faltantes, códigos que no están en el catálogo y guarda la copia del original.
3. Cargar las cotizaciones y facturas reales en lugar de las filas SINTETICO.

Los precios, cantidades y porcentajes de los datos ficticios no representan a MULTIPARTES.
