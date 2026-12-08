# Piezta: inteligencia de compras para una importadora de repuestos

Piezta es el proyecto integrador de Minería de Datos de la Universidad Privada del Valle (VI semestre, 2026). Estudia
las decisiones de compra de MULTIPARTES, una importadora de repuestos de auto de Santa Cruz de la Sierra, y responde a
una pregunta de negocio: qué repuestos comprar, cuántos, a quién y cuándo. Para eso usa la demanda real de una base
pública, el dólar oficial del día y el plazo de cada proveedor.

Las técnicas son de minería de datos: clasificación ABC y de la demanda, pronóstico SBA, índice estacional, regresión
logística y simulación de Monte Carlo. El portal las muestra en palabras simples, y cada pregunta abre con su
respuesta en una frase calculada desde los datos.

Los datos de la empresa son FICTICIOS. Las ventas vienen del conjunto público carparts, con las fechas trasladadas a
2022-2026, y el dólar es el oficial del Banco Central de Bolivia, que se actualiza cada día. Clientes, proveedores,
precios y stock son de demostración, y el portal lo dice en una nota fija.

La pregunta enfocada del proyecto es:

> ¿Qué técnicas de análisis de datos permiten apoyar las decisiones de compra de la empresa MULTIPARTES de Santa Cruz
> de la Sierra durante el segundo semestre de 2026?

## Equipo

Samuel Castillo, Fiorella Sandoval y Sabrina Adrian Zelaya. Docente: Ing. William Mauricio. Tablero de trabajo:
[Jira SCRUM](https://fsandoval09.atlassian.net/jira/software/projects/SCRUM/boards/1).

## El portal

Está publicado en <https://piezta-univalle.pages.dev/#inicio>.

- La tienda (`/`) tiene el catálogo con precios en bolivianos y permite cotizar por cantidad y enviar la cotización
  por correo (de demostración).
- El área de la empresa (`/empresa`) se abre con uno de estos usuarios de demostración:

| Usuario | Clave | Qué ve |
|---|---|---|
| `importador` | `demo-importador` | El menú de siete preguntas del personal de compras y «Cómo funciona por dentro» |
| `proveedor` | `demo-proveedor` | Solo «Mis repuestos» |

Las siete preguntas del menú son:

| Pregunta | Qué responde |
|---|---|
| ¿Cómo vamos? | Ventas del año contra el anterior, qué comprar hoy, dinero parado, clientes y tipos de repuesto |
| ¿Qué tengo que comprar? | Cuántos repuestos pedir hoy, cuánto cuesta, qué entra en el presupuesto y los próximos 30 días |
| ¿Qué tengo en el almacén? | Stock, pedidos en camino, cuánto dura cada repuesto, recepción y conteo |
| ¿Cuánto pido y a quién? | El proveedor más conveniente, la cantidad y qué pasa si cambia el dólar |
| ¿Qué se vende más? | Imprescindibles, importantes y ocasionales, temporadas y qué se venderá el próximo mes |
| ¿Quién me compra? | De qué clientes dependen las ventas y quiénes compran menos |
| Cotizar y vender | Buscar un repuesto, cotizarlo, guardar la cotización y marcarla como venta |

Al pie del menú, «Cómo funciona por dentro» explica cada técnica con su fórmula y un ejemplo calculado por el motor.

En el portal, el importador también tiene «Pregúntale a Piezta»: un asistente con agentes y un modelo de lenguaje de Workers AI que responde preguntas de compras con las cifras del motor ([`docs/asistente/LEEME.md`](docs/asistente/LEEME.md)).

## Estructura del repositorio

```text
src/
  datos/          ingesta, limpieza y preparación de los conjuntos de datos
    fuentes         registro del origen y la fecha de actualización de cada conjunto
    historico       histórico de movimientos de inventario y costos de importación
    depuracion      normalización de códigos y depuración de duplicados
    conciliacion    conciliación del inventario con conteos físicos
    limpieza        descripción y limpieza de compras, ventas e inventario
    carparts        adaptación de las ventas de carparts a los 30 repuestos de Piezta
    catalogo        catálogo de repuestos y tabla repuesto ↔ vehículo
    clientes        clientes de demostración sobre las ventas de carparts
  tipo_cambio/
    diario          dólar oficial del BCB y paralelo, actualizados cada día
    series          series históricas del tipo de cambio
  analisis/
    pronostico      comparación de técnicas de pronóstico
    prediccion_venta  probabilidad de venta del mes siguiente (regresión logística)
    escenarios      escenarios cambiarios y logísticos sobre una canasta fija
    reposicion      alertas de reposición y verificación de datos de inventario
  paneles/
    precios         panel interactivo de evolución de precios
    decision_compra panel de decisión de compra con el tipo de cambio
  simulador/      motor de cálculo (motor.js, con su copia de prueba motor_ref.py) y área de la empresa
  portal/         servidor del portal (Cloudflare) y armado del sitio
  tienda/         tienda pública
  guia/           guía de estudio, con todas sus cifras calculadas por el motor
  estilo/         estilos, íconos y logotipo
data/             mapa de cada archivo en data/LEEME.md
  raw/            datos fuente, por origen: carparts, bcb, ine, referencias, equipo, simulados,
                  imagenes, tienda y configuracion; un solo SHA256SUMS.txt con sus huellas
  processed/      resultados, por entidad: repuestos, proveedores, clientes, ventas, compras,
                  inventario, tipo_cambio, analisis, registro y simulador
reports/          informes por área (datos, analisis, paneles) y páginas del simulador y la tienda
docs/             un .md por módulo en la carpeta de su área, documentos del proyecto y guía de estudio
notebooks/        notebook explicado de la limpieza de datos
tests/            pruebas automáticas; tests/e2e tiene las pruebas en el navegador
.github/workflows/  actualización diaria del dólar, vista previa y publicación del portal
```

El código se ordena por módulo y los datos por lo que son: cada entidad tiene una sola versión, sin importar qué
módulo la genera. Por ejemplo, `src/analisis/reposicion` lee `data/raw/configuracion/reposicion.json`, escribe en
`data/processed/analisis/`, deja su informe en `reports/analisis/` y se documenta en `docs/analisis/reposicion.md`.
[`data/LEEME.md`](data/LEEME.md) dice, archivo por archivo, quién lo genera y quién lo lee.

El trabajo se organizó en historias de usuario de Jira. En
[`docs/HISTORIAS_DE_USUARIO.md`](docs/HISTORIAS_DE_USUARIO.md) está cada historia con su ticket, su responsable y la
carpeta donde quedó.

## Cómo correrlo

Desde la raíz del repositorio, con Python 3.12 y Node 22:

```bash
python src/simulador/preparar_datos.py      # datos_app.json desde los datos procesados
python src/simulador/generar_app.py         # área de la empresa: reports/simulador/MULTIPARTES_Simulador_Compras.html
python src/tienda/generar_tienda.py         # tienda: reports/tienda/MULTIPARTES_Tienda.html
python src/guia/generar_guia.py             # guía de estudio
python -m unittest discover -s tests        # pruebas automáticas
```

Para regenerar los datos de los que parte el simulador:

```bash
python src/tipo_cambio/diario/obtener_tco_bcb.py    # vuelve a leer el BCB (--desde-archivo para trabajar sin red)
python src/datos/carparts/adaptar_carparts.py
python src/datos/catalogo/armar_catalogo.py
python src/datos/catalogo/armar_aplicaciones.py
python src/datos/clientes/generar_clientes.py
python src/analisis/prediccion_venta/predecir_venta.py
```

Los demás módulos se corren igual, por ejemplo `python src/analisis/escenarios/comparar_escenarios.py` o
`python src/datos/historico/ejecutar_todo.py`. `limp.py`, `conciliacion.py` y `limpieza_multiparte.py` necesitan pandas.

Para probar el portal en el navegador (Playwright), se arma y se sirve en local; los detalles están en
[`tests/e2e/LEEME.md`](tests/e2e/LEEME.md):

```bash
python src/portal/armar_portal.py && node src/portal/servir_local.mjs --puerto 8790
python tests/e2e/cierre.py http://localhost:8790
```

El motor está en JavaScript para que corra dentro de la página, y tiene una copia en Python que solo sirve para
probarlo: las dos tienen que dar el mismo resultado. Ninguna cifra de las pantallas ni de la guía está escrita a mano.

## De dónde salen los datos

- FICTICIOS: movimientos de inventario, stock, catálogo, ventas y compras de la empresa. MULTIPARTES facilitó una
  muestra de unos 20 registros, y el equipo la amplió con datos de prueba de la misma estructura. Cada archivo indica
  si es de prueba.
- Públicos y reales: las ventas mensuales de repuestos del conjunto carparts (Hyndman, Koehler, Ord y Snyder, 2008),
  el tipo de cambio oficial diario del BCB desde el 27-06-2026 y los fletes de importación (INE de Bolivia,
  cotizaciones de un agente de carga y el índice SCFI de Shanghái).
- Mixtos: los costos de importación y la comparación del tipo de cambio combinan fuentes públicas con datos FICTICIOS
  de la empresa.

El origen, la fecha de corte y la fecha de actualización de cada conjunto están en
[`data/processed/registro/registro_actualizaciones.csv`](data/processed/registro/registro_actualizaciones.csv).

## Criterios de éxito

| Criterio | Meta | Línea base (datos ficticios) |
|---|---|---|
| Pronóstico de salidas mejor que la referencia «último periodo» (MAE) | 15 % menos de error | Sin método elegible: falta un año de historial |
| Costo de importación con respaldo documentado | 80 % o más | 6 de 15 componentes (40 %) |
| Días entre la fecha de los datos y la decisión de compra | 30 días o menos | 42 días |

Los criterios aprobados están en [`docs/proyecto/CRITERIOS_APROBADOS.md`](docs/proyecto/CRITERIOS_APROBADOS.md).

## Documentación

- Guía de estudio, para explicar cada parte y preparar la defensa: [`docs/GUIA_ESTUDIO_PORTAL.md`](docs/GUIA_ESTUDIO_PORTAL.md)
- Motor de cálculo: [`docs/simulador/MOTOR.md`](docs/simulador/MOTOR.md)
- Portal y servidor: [`docs/portal/LEEME.md`](docs/portal/LEEME.md)
- Asistente con LLM y agentes («Pregúntale a Piezta»): [`docs/asistente/LEEME.md`](docs/asistente/LEEME.md)
- Reglas de marca y estilo: [`docs/piezta/REGLAS.md`](docs/piezta/REGLAS.md)
- Pregunta enfocada, fuentes y permisos de acceso, y criterios de éxito: [`docs/proyecto`](docs/proyecto)
- Historias de usuario y dónde quedó cada una: [`docs/HISTORIAS_DE_USUARIO.md`](docs/HISTORIAS_DE_USUARIO.md)

## Nombre

El proyecto se llamó MULTIPARTES hasta el 28 de noviembre de 2026 y usaba la marca y el sitio de la importadora real.
Desde esa fecha el portal es de Piezta, una marca ficticia, y no lleva textos, logotipo, direcciones, teléfonos ni
catálogos de aquel sitio. Los archivos generados conservan el nombre `MULTIPARTES_…html` porque el portal los lee por
esa ruta.
