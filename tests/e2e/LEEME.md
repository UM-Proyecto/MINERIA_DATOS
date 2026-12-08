# Pruebas en navegador (E2E)

Estas pruebas abren el portal en un navegador real (Chromium, con Playwright) y hacen lo que haría una persona. No
corren con `python3 -m unittest`, porque necesitan Playwright y un portal andando. Se corren a mano antes de unir un
cambio de pantalla, contra el portal local o contra el publicado.

## Preparación

```
pip install playwright && python -m playwright install chromium
python3 src/simulador/generar_app.py && python3 src/tienda/generar_tienda.py && python3 src/portal/armar_portal.py
node src/portal/servir_local.mjs --puerto 8790      # portal local con una base D1 de prueba en memoria
```

## La base publicada no se toca

Las pruebas que **escriben datos** nunca corren contra el sitio publicado. Hasta el 1-12-2026 algunas se corrieron
contra él, y sus ventas de prueba inflaron «¿Cómo vamos?» (ver `src/portal/limpiar_pruebas.py`).

- **Las que escriben** (marcar venta, pedir, recibir, cancelar, contar, carrito, cotizaciones, solicitudes, demanda
  y preguntas al asistente, que suman al tope del día): `almacen`, `cuanto`, `cotizacion_por_correo`,
  `cotizar_vender`, `tienda_catalogo`, `que_comprar`, `tienda_carrito` y `asistente`.
  - Lo primero que hacen, antes de abrir el navegador, es llamar a `portal_local()` de `tests/e2e/_seguro.py`.
  - Con `https://piezta-univalle.pages.dev`, `https://multipartes-univalle.pages.dev` o cualquier dirección que no
    sea `localhost` o `127.0.0.1`, terminan con «Esta prueba escribe datos: corre solo contra el portal local…».
  - **Sin dirección (o con `local`)** arrancan `src/portal/servir_local.mjs` en un puerto libre, con una base
    temporal en memoria, y lo apagan al terminar. Cada corrida empieza con la base vacía. `asistente` lo arranca con
    `--ia-falsa` (el modelo falso de las pruebas, sin Workers AI).
- **Las que solo leen** (`tienda_portada`, `menu_preguntas`, `como_vamos`, `textos_y_ayuda`, `como_funciona`,
  `que_se_vende`, `quien_me_compra`, `menu_desplazable` y `cierre`) se pueden correr contra el sitio publicado.
  - Pasan el navegador por `sin_escrituras()`: contra un sitio que no es local, la página solo puede leer y entrar.
    Hace falta porque la tienda anota demanda sola, por ejemplo al elegir un auto sin repuestos.
  - Al final dicen cuántas escrituras se bloquearon.
- **`tests/test_e2e_seguro.py`** lo comprueba en cada `unittest`:
  - corre de verdad las ocho pruebas que escriben con las dos direcciones publicadas y verifica que se niegan sin
    abrir nada;
  - busca en todas las pruebas los botones que escriben, para que una prueba nueva que escriba no quede sin
    protección;
  - revisa que las de solo lectura bloqueen las escrituras.

```
python tests/e2e/tienda_carrito.py                       # arranca su propio portal local con una base temporal
python tests/e2e/almacen.py local /tmp/capturas          # lo mismo, con carpeta de capturas
python tests/e2e/almacen.py http://localhost:8790 /tmp/capturas    # contra un portal local ya andando
python tests/e2e/cierre.py https://piezta-univalle.pages.dev /tmp/capturas    # solo lee: se puede
```

## Las pruebas

| Archivo | Qué comprueba | Historia |
|---|---|---|
| `asistente.py` | «Pregúntale a Piezta» a 1440 y 390 px, con el modelo falso: la pregunta en el menú del importador y no en el del proveedor; caja de 500 caracteres con contador; las tres preguntas de ejemplo; una pregunta vacía no se manda; la respuesta, el aviso de demostración y «Cómo respondió» plegado con la traza en orden; la pregunta compuesta pasa por proveedores y demanda; 44 px, sin desborde ni errores. Solo contra el portal local. | Asistente |
| `textos_y_ayuda.py` | En la tienda y las 16 pantallas de la empresa, a 1920 y 390: ninguna marca de dato en pantalla, ninguna etiqueta SCRUM o HU fuera de las notas al pie, la nota única a la vista, que los íconos «i» abran, sin errores de consola ni desborde. | SCRUM-82 |
| `menu_desplazable.py` | El menú lateral se desplaza con la rueda o con el dedo (en el celular, abierto con «Menú»), y el último ítem queda a la vista, sin que lo tape la nota, y se puede abrir. Prueba seis tamaños, desde 1920×1080 hasta el celular. | SCRUM-83 |
| `cotizacion_por_correo.py` | En la tienda, un correo vacío o mal escrito no se envía; uno válido muestra la confirmación y la vista del correo, y el adjunto abre la cotización imprimible. En la empresa, la cotización figura con su correo y «Ver PDF» la abre. | SCRUM-83 |
| `almacen.py` | «¿Qué tengo en el almacén?» a 1440 y 390 px (frases del motor, sin desborde, botones de 44 px o más), «Pedir ahora», «Recibir mercadería» con «Llegó menos», el conteo con motivo obligatorio, el historial del repuesto y el aviso al vender, que aparece solo si cambia el estado y se va a los 8 s. Con una base vacía. | Piezta 3B |
| `cierre.py` | La tienda, la entrada, las 7 preguntas y la vista del proveedor a 1440 y 390 px, en lo que el usuario ve: ningún término del diccionario de REGLAS.md ni «MULTIPARTES»; formato boliviano (sin 1,234, 11.85 ni fechas ISO); palabras sin tilde; contraste de 4,5:1 sobre el fondo real (también degradados); 44 px; SVG con `aria-label` con valores; nada más ancho que la pantalla; foco visible con Tab; menos movimiento, menos transparencia y más contraste emulados en Chromium. Solo lee: se puede correr contra el sitio publicado. Control: un «Clase A», «1,234», «11.85», una fecha ISO, «dolar», un botón de 20 px, un SVG sin etiqueta y un texto blanco sobre blanco plantados en una pantalla se detectan los ocho. | Cierre |
| `como_funciona.py` | «Cómo funciona por dentro» a 1440 y 390 px: `#mineria` lleva a la pantalla; siete secciones y el anexo, cada técnica con sus cuatro partes; Monte Carlo con puntaje, quiebre y sensibilidad; la tabla de REP-0022, 0023, 0029 y 0030; la probabilidad calculada igual a la del portal; dos matrices y la calibración con `aria-label`; el conteo de pruebas; el índice que salta, marca la sección y sigue a la vista; la pantalla técnica de antes se abre dentro y vuelve a su lugar; 44 px, sin desborde ni errores. | Piezta 9 |
| `quien_me_compra.py` | «¿Quién me compra?» a 1440 y 390 px: `#clientes` lleva a la pregunta; la frase de la mitad de tus ventas y el % de los mejores; la nota de demostración; la dona con `aria-label`; los 5 mejores con chip, barra con `aria-label` y última compra; «Llámale…» en los que compran menos; el panel lateral de un cliente (trimestres y 3 repuestos) que se abre y se cierra; pie con fechas; 44 px, sin desborde ni errores. | Piezta 8 |
| `que_se_vende.py` | «¿Qué se vende más?» a 1440 y 390 px: `#rotacion`, `#temporadas` y `#predicciones` llevan a la pregunta; la frase coincide con «Imprescindibles»; tres grupos que muestran sus repuestos al tocarlos; «Se están acumulando» con enlace a `#almacen`; 12 meses con la temporada alta destacada y la nota de carparts; chips sin porcentaje a la vista y el «de cada 100» en la «i»; «Ver los 30»; las tres tablas; pie con fechas; `aria-label` con valores; 44 px, sin desborde ni errores. | Piezta 7 |
| `cuanto.py` | «¿Cuánto pido y a quién?» a 1440 y 390 px: `#simulador` y `#proveedores` llevan a la pregunta; abre con el repuesto del enlace; la frase coincide con la opción recomendada y el proveedor y dice qué hacer si cambia el dólar; paso 1 con el más conveniente marcado, «cumple a tiempo X de cada 10 veces» y barras con `aria-label`; elegir otro proveedor y mover el dólar recalculan; cuatro opciones con nombres simples y «X de cada 10 veces te quedarías sin stock»; «Pedir esta opción» crea el pedido; «Cómo lo calculamos» lleva a la técnica de Monte Carlo; 44 px, sin desborde ni errores. Crea un pedido: contra el sitio real, no. | Piezta 6 |
| `como_vamos.py` | «¿Cómo vamos?» a 1440 y 390 px: la frase de arriba; «Desde 2022» cambia la frase, las piezas, las columnas, la dona y las barras; tres tarjetas y «Ver cuáles» a `#comprar/alertas`; 12 columnas con una sola destacada; aviso de temporada; «Ver los 8 tipos»; «Ver detalle en tablas»; pie con la fecha de los datos y del dólar; 3 gráficos con `role="img"` y `aria-label` con valores; botones de 44 px o más; sin desborde ni errores. | Piezta 5 |
| `menu_preguntas.py` | El menú del importador tiene exactamente las 7 preguntas y, al pie, «Cómo funciona por dentro»; cada dirección vieja (`#alertas`, `#plan`, …) abre su pregunta con su sección a la vista y queda escrita con la ruta nueva; la pregunta activa lleva `aria-current` y el tinte #E6EBFF; título y frase del motor arriba. El proveedor ve solo «Mis repuestos» y `#alertas` no le muestra nada de la empresa. En el celular el menú empieza contraído, «Menú» lo abre (ítems de 44 px o más) y elegir una pregunta lo cierra. | Piezta 4 |

```
python tests/e2e/textos_y_ayuda.py http://localhost:8790 /tmp/capturas
python tests/e2e/menu_desplazable.py http://localhost:8790 /tmp/capturas
python tests/e2e/cotizacion_por_correo.py http://localhost:8790 /tmp/capturas
python tests/e2e/almacen.py http://localhost:8790 /tmp/capturas
python tests/e2e/menu_preguntas.py http://localhost:8790 /tmp/capturas
python tests/e2e/como_vamos.py http://localhost:8790 /tmp/capturas
python tests/e2e/cuanto.py http://localhost:8790 /tmp/capturas
python tests/e2e/que_se_vende.py http://localhost:8790 /tmp/capturas
python tests/e2e/quien_me_compra.py http://localhost:8790 /tmp/capturas
python tests/e2e/como_funciona.py http://localhost:8790 /tmp/capturas
python tests/e2e/cierre.py http://localhost:8790 /tmp/capturas
```

Cada una termina con `FALLAS: ninguna` o con la lista de lo que falló, y deja capturas en la carpeta indicada. Con la
dirección publicada (`https://piezta-univalle.pages.dev/#inicio`) se pueden correr solo las de solo lectura; las que
escriben se niegan (ver «La base publicada no se toca»).

**Controles.** Una prueba que no puede fallar no prueba nada. Por eso cada una se comprobó con un caso que tiene que
fallar:

- Con `.side{overflow:hidden}` inyectado, `menu_desplazable.py` falla en 4 de los 6 tamaños.
- Con una etiqueta «SCRUM-61» inyectada en un título, `textos_y_ayuda.py` la encuentra.
- Los correos `compras@taller` y vacío no se envían.
