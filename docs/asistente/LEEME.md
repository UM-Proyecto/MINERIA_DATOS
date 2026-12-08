# Asistente «Pregúntale a Piezta» (LLM y agentes)

Pantalla del menú de empresa donde el importador escribe una pregunta de compras en español y recibe una
recomendación corta. Es un sistema **multiagente**: un modelo de lenguaje entiende la pregunta, reparte el trabajo
entre especialistas y redacta. **Todas las cifras salen del motor de Piezta** (`src/simulador/motor.js`), el mismo de
las otras pantallas. El modelo no calcula nada: llama herramientas que devuelven lo que calcula el motor.

- Código: [`src/asistente/`](../../src/asistente) (cliente del modelo, agentes, herramientas y orquestador).
- Ruta del servidor: `POST /api/asistente`, en [`src/portal/worker_api.js`](../../src/portal/worker_api.js).
- Pantalla: «Pregúntale a Piezta», en [`src/simulador/plantilla_app.html`](../../src/simulador/plantilla_app.html).
- Pruebas: [`tests/test_asistente.py`](../../tests/test_asistente.py), [`tests/test_asistente_motor.py`](../../tests/test_asistente_motor.py) y
  [`tests/e2e/asistente.py`](../../tests/e2e/asistente.py). Ninguna llama a la API real: usan un modelo falso.

## Modelo

| | |
|---|---|
| Modelo | `@cf/zai-org/glm-4.7-flash`, de Workers AI (Cloudflare). Está en una sola constante: `MODELO` en `src/asistente/cliente_llm.js` |
| Por qué este | Hace llamadas a herramientas (incluso varias a la vez), escribe bien en español y no exige plan de pago. Se revisó en la documentación de Cloudflare el 08-12-2026 |
| Cómo se llama | Con el binding `env.AI` del Worker: no hay clave de API ni secreto en el repositorio |
| Costo | Cero mientras se use la cuota gratuita de Workers AI: 10.000 neuronas por día, que vuelve a cero a las 00:00 UTC |
| Ajustes | Temperatura 0,2, hasta 700 tokens de salida por llamada y sin razonamiento visible (`enable_thinking: false`) |

Para gastar poco: los prompts de sistema son cortos; para responder se usan como máximo 4 llamadas al modelo
(decidir, hasta 2 especialistas y redactar), más 1 del verificador y 2 por cada corrección (redactar y verificar), con
2 correcciones como máximo: 9 llamadas en el peor caso. El servidor acepta como máximo **15 preguntas por día** (se
cambia con la variable `ASISTENTE_LIMITE` del proyecto).

Estimación, no medida: una pregunta usa unos 5.000 tokens de entrada y 500 de salida, unas 45 neuronas con los
precios publicados de glm-4.7-flash (5.500 neuronas por millón de tokens de entrada y 36.400 por millón de salida). Con
correcciones puede llegar al doble. Las 15 preguntas del día quedan muy por debajo de las 10.000 neuronas.

## Flujo, de la consulta a la respuesta

```mermaid
flowchart TD
    U["Importador escribe la pregunta<br/>(Pregúntale a Piezta)"] --> R["POST /api/asistente<br/>rol importador · 1 a 500 caracteres · tope del día"]
    R --> O1["Orquestador (LLM)<br/>¿a qué especialistas delego?"]
    O1 -->|delegar_reposicion| E1["Agente de reposición (LLM)"]
    O1 -->|delegar_proveedores| E2["Agente de proveedores y costos (LLM)"]
    O1 -->|delegar_demanda| E3["Agente de demanda (LLM)"]
    E1 --> H1["pedir_hoy · stock_repuesto"]
    E2 --> H2["comparar_proveedores · dolar_hoy · sensibilidad_dolar"]
    E3 --> H3["prediccion_venta · clasificar_demanda · indice_temporada"]
    H1 & H2 & H3 --> M[("Motor de Piezta<br/>motor.js + datos del portal")]
    M --> J["Resultados en JSON"]
    J --> O2["Orquestador (LLM)<br/>redacta en español sencillo"]
    O2 --> V{"Verificador (LLM)<br/>¿cada cifra tiene respaldo?"}
    V -->|sí| F["{respuesta, traza, aviso}"]
    V -->|no, hasta 2 vueltas| O3["Orquestador corrige"] --> V
    V -->|no, después de 2 vueltas| X["No se muestra: «No pude dar una respuesta<br/>con todas las cifras respaldadas…»"]
```

1. **Orquestador, decidir.** Lee la pregunta y llama una o más herramientas `delegar_…` con la consulta y, si la
   pregunta nombra uno, el repuesto. Si no delega (por ejemplo, un saludo), su texto ya es la respuesta.
2. **Especialistas.** Cada uno recibe la consulta, elige sus herramientas en **una sola llamada** al modelo (como
   máximo 6 herramientas) y devuelve los resultados en JSON, sin redactar. Solo puede llamar las suyas: una
   herramienta ajena no corre y queda anotada como «no permitida». Si el orquestador pide tres especialistas, el
   tercero no se consulta (tope de 4 llamadas) y queda anotado en la traza.
3. **Orquestador, redactar.** Recibe la pregunta y todos los resultados, y redacta con sus reglas (abajo).
4. **Verificador.** Recibe la respuesta y los resultados, y devuelve `{"ok", "cifras_sin_respaldo"}`. Si hay cifras sin
   respaldo, el orquestador reescribe sin ellas y se vuelve a verificar (2 vueltas como máximo). Si la respuesta no
   tiene cifras, no se llama al verificador.
5. **Traza.** La respuesta trae la lista, en orden, de qué agente llamó qué herramienta, con qué argumentos y un
   resumen del resultado. La pantalla la muestra en el panel plegable «Cómo respondió».

## Agentes y herramientas

| Agente | Rol | Herramientas |
|---|---|---|
| Orquestador | Entiende la pregunta, delega, junta los resultados y redacta | `delegar_reposicion`, `delegar_proveedores`, `delegar_demanda` |
| Agente de reposición | Qué pedir hoy y cuánto alcanza el stock | `pedir_hoy`, `stock_repuesto` |
| Agente de proveedores y costos | A quién comprar, cuánto cuesta y qué pasa con el dólar | `comparar_proveedores`, `dolar_hoy`, `sensibilidad_dolar` |
| Agente de demanda | Si se va a vender, qué tan importante es y la temporada | `prediccion_venta`, `clasificar_demanda`, `indice_temporada` |
| Verificador | Revisa que cada cifra salga de un resultado | Ninguna |

Todas las herramientas son funciones puras **de solo lectura** sobre los datos del portal (el dataset con los
pedidos, conteos, ventas y ajustes guardados encima, como lo arma el servidor). Ninguna crea pedidos ni cotizaciones.
El repuesto se puede nombrar como se diga («bujía de iridio», «bujia», «REP-0022»): lo encuentra el buscador de la
tienda (`Motor.buscarRepuestos`).

| Herramienta | Qué devuelve | De dónde sale |
|---|---|---|
| `pedir_hoy` | Repuestos para pedir ya y pronto, cantidad sugerida, costo y total de hoy | `Motor.reposicion` y `Motor.queComprar` |
| `stock_repuesto` | Stock en el almacén, en camino y días que alcanza con y sin lo que viene en camino | `Motor.coberturaRepuesto` (sobre `Motor.reposicion`) |
| `comparar_proveedores` | Costo final en Santa Cruz con cada proveedor, plazo, puntualidad y cuáles cuestan casi lo mismo (menos de 1 %) | `Motor.proveedoresParecidos` (sobre `Motor.compararProveedores`) |
| `dolar_hoy` | Dólar oficial del día, fecha y fuente | El mismo dólar que usa el servidor (`/api/tc`) |
| `sensibilidad_dolar` | Costo con el dólar de hoy y desde qué dólar conviene comprar más | `Motor.costoPuesto` y `Motor.quiebreDolar` |
| `prediccion_venta` | Si es probable que se venda el mes siguiente y qué conviene hacer | `Motor.queSeVende` (regresión logística de `data/processed/analisis/prediccion.json`) |
| `clasificar_demanda` | Imprescindible, importante u ocasional, ritmo de venta y tipo de demanda (ADI y CV²) | `Motor.rotacion` y `Motor.queSeVende` |
| `indice_temporada` | Cuánto se vende cada mes contra un mes normal y el mes que viene | `Motor.temporadas` y `Motor.queSeVende` |

`Motor.coberturaRepuesto` y `Motor.proveedoresParecidos` se agregaron para el asistente (con su copia en
`motor_ref.py` y la prueba de equivalencia), sin cambiar ninguna función existente. `sensibilidad_dolar` no usa
`Motor.sensibilidad` porque corre muchas simulaciones (unos 130 ms de CPU) y el plan gratuito de Workers permite 10 ms
por solicitud; el dólar de quiebre solo tarda unos 80 ms y puede pasar de ese límite igual (ver «Límites»).

### Reglas del orquestador (prompt de sistema)

- No inventar cifras: toda cifra sale de un resultado de herramienta, tal cual o redondeada; si falta un dato, decirlo.
- Dar una recomendación y el porqué en pocas líneas.
- Aclarar que los datos de proveedores, precios y stock son de demostración.
- Nunca crear pedidos ni cotizaciones: solo recomendar.
- Al hablar de cuánto alcanza un repuesto: el stock en el almacén y lo que viene en camino por separado, y los días que
  alcanza con y sin lo que viene en camino.
- Si varios proveedores cuestan casi lo mismo (`casi_igual`, menos de 1 %), comparar también plazo y puntualidad.
- Palabras simples (las del diccionario de [`docs/piezta/REGLAS.md`](../piezta/REGLAS.md)).

Los especialistas tienen un prompt de una línea: llamar las herramientas y no redactar. Todos los prompts están en
`src/asistente/agentes.js`.

## La ruta `POST /api/asistente`

| | |
|---|---|
| Quién | Solo el importador (401 sin sesión, 403 para el proveedor) |
| Cuerpo | `{"texto": "…"}`, de 1 a 500 caracteres (si no, 400) |
| Respuesta | `{respuesta, traza, aviso, verificada, quedan}` |
| Sin binding `AI` | 503: «El asistente no está activado: falta conectar Workers AI…» |
| Tope del día alcanzado | 503: «Ya se hicieron las 15 preguntas de hoy…». Lleva la cuenta la tabla `asistente_uso` (fecha de Bolivia y cantidad; no guarda el texto de las preguntas) |
| Cuota de Workers AI agotada | 503: «Se acabó por hoy la cuota gratuita del modelo…» |
| El modelo tarda | 504 (20 s por llamada, 55 s por pregunta) |
| Otro error del modelo | 502 |

Una pregunta que llega al modelo cuenta para el tope aunque después falle; las rechazadas por rol, largo o falta de
binding no cuentan.

## Cómo activar Workers AI en Cloudflare

Sin este paso el portal funciona igual y la pantalla responde que el asistente no está activado.

1. Entrar al panel de Cloudflare con la cuenta del proyecto y abrir **Workers & Pages**.
2. Elegir el proyecto de Pages **piezta-univalle** y entrar a **Settings**.
3. En el entorno **Production**: **Bindings** → **Add** → **Workers AI**.
4. En **Variable name** escribir `AI`, exactamente así, en mayúsculas, y guardar.
5. Opcional: en **Variables and Secrets**, agregar `ASISTENTE_LIMITE` con otro tope diario (por defecto 15).
6. Volver a publicar para que el binding tome efecto: correr el workflow «Portal en Cloudflare» desde la pestaña
   Actions de GitHub (botón **Run workflow**) o publicar cualquier cambio de `src/portal`, `src/asistente` o el motor.
7. Probar con el guion de abajo. El aviso de la respuesta dice cuántas preguntas quedan hoy.

Cloudflare permite un solo binding de Workers AI por proyecto de Pages. El uso se ve en el panel, en **AI** →
**Workers AI**. Con `wrangler pages dev --ai AI` también se puede probar en la computadora, pero esa prueba usa la
cuenta de verdad y gasta cuota.

## Probarlo en la computadora sin Workers AI

```bash
python src/simulador/generar_app.py
python src/portal/armar_portal.py
node src/portal/servir_local.mjs --puerto 8790 --ia-falsa   # el modelo FALSO de las pruebas
```

Entrar a <http://localhost:8790/empresa> con `importador` / `demo-importador` y abrir «Pregúntale a Piezta». El
modelo falso decide con reglas simples (palabras de la pregunta) y redacta con las cifras de los resultados: sirve
para ver la pantalla, la traza y los errores, no para juzgar las respuestas. Sin `--ia-falsa` la ruta responde 503.

Pruebas automáticas:

```bash
python -m unittest tests.test_asistente tests.test_asistente_motor
python tests/e2e/asistente.py            # arranca un portal local con base temporal y el modelo falso
```

## Guion de prueba con el modelo de verdad

Con el binding activado, entrar como importador y hacer estas tres preguntas. Para cada una, abrir «Cómo respondió» y
comparar las cifras con la pantalla que se indica: tienen que ser las mismas.

| Pregunta | Debería pasar por | Comparar con |
|---|---|---|
| ¿Qué repuestos debo pedir hoy y cuánto cuesta? | Agente de reposición → `pedir_hoy` | «¿Qué tengo que comprar?»: la frase de arriba («Hoy hay que pedir … Cuesta Bs …») y las tarjetas de «Pedir hoy» |
| ¿A qué proveedor le compro la bujía de iridio y por qué? | Agente de proveedores → `comparar_proveedores` (y quizás `sensibilidad_dolar`) | «¿Cuánto pido y a quién?» con la bujía de iridio (REP-0022). Si varios proveedores tienen el mismo costo, la respuesta tiene que comparar plazo y puntualidad |
| ¿Se va a vender la bujía de iridio el próximo mes? | Agente de demanda → `prediccion_venta` | «¿Qué se vende más?», sección del próximo mes: el mismo nivel («muy probable», «posible» o «poco probable») y el mismo mes |

Qué revisar además: que la respuesta diga que los datos son de demostración, que no proponga haber creado un pedido o
una cotización, y que el aviso diga «el verificador las revisó». Si el verificador encuentra una cifra sin respaldo,
la traza muestra la corrección.

## Límites

- **El modelo puede equivocarse al elegir herramientas o al redactar.** Las cifras se controlan dos veces (vienen del
  motor y el verificador las revisa), pero el verificador también es un modelo: no es una prueba formal.
- **La predicción es la del modelo de SCRUM-80**: el mes predicho es el siguiente al último mes con datos, no el mes
  siguiente a hoy. La herramienta devuelve ese mes y el asistente lo dice.
- **CPU del plan gratuito.** `sensibilidad_dolar` tarda unos 80 ms de CPU; si el proyecto está en el plan gratuito de
  Workers (10 ms por solicitud), Cloudflare puede cortar esa pregunta. Las demás herramientas tardan pocos ms.
- **Fuera del portal** (el archivo HTML abierto con doble clic) la pantalla no aparece: el modelo corre en el servidor.
