# Piezta: reglas comunes

Todas las fases del cambio a Piezta leen este documento antes de empezar. Lo decidió el equipo el 28-11-2026.

## MARCA

- **Nombre:** Piezta. Se escribe así, con mayúscula inicial y el resto en minúscula. Nunca «PIEZTA» en el texto
  corrido; las mayúsculas solo van donde la tipografía ya las pone (por ejemplo, en un rótulo de sección).
- **Qué es:** una importadora de repuestos **ficticia** de Santa Cruz de la Sierra, creada para el proyecto de
  Minería de Datos (Univalle). No existe: no tiene dirección, teléfonos, sucursales, horarios, redes ni historia.
- **Antes se llamó MULTIPARTES.** El proyecto usó la marca y el sitio de MULTIPARTES, una empresa real de Santa
  Cruz, hasta el 28-11-2026. Desde esa fecha no se usa nada tomado de su sitio:
  - ni el logotipo, ni los textos (quiénes somos, misión, visión, «desde 1980», «más de 40 años»);
  - ni la dirección (Av. Cristo Redentor), las sucursales, los teléfonos, los correos, el horario ni las redes;
  - ni los rubros, las fotos de rubros, los distribuidores ni los catálogos PDF de su sitio;
  - ni enlaces a multipartes.com.bo.
- **Datos que faltan:** se muestra un marcador entre corchetes, por ejemplo `[Dirección de la tienda]` o
  `[Teléfono de ventas]`. Nunca se inventa un dato que parezca real (direcciones, números, correos, años).
- **Logotipo:** SVG en línea, sin archivos de imagen.
  - Cuadrado redondeado azul `#3451C7` de 32 px, con radio 9.
  - En el centro, un anillo blanco: círculo de radio 7 y trazo 2,4.
  - Dentro del anillo, un punto ámbar `#FFB547` de radio 2,4.
  - Al lado, «Piezta» en negrita, con `letter-spacing: -0.02em`.
  - El SVG está en `src/estilo/logo.svg`; las páginas lo incrustan con la marca `__LOGO_PIEZTA__`.
- **Se quedan:** las fotos del catálogo (licencia libre, `data/raw/scrum-74/fuentes_imagenes.csv`) y los nombres
  de proveedores ficticios.
- **No se cambian** los nombres de archivos de datos, las rutas, los IDs, el dominio ni los workflows de
  `.github` (el dominio va en otra fase). Por eso los archivos generados siguen llamándose
  `MULTIPARTES_Simulador_Compras.html` y `MULTIPARTES_Tienda.html`.
- **Siempre a la vista:** que es un prototipo académico y que los clientes, precios y stock son de demostración.

## PALETA

| Uso | Color |
|---|---|
| Principal | `#3451C7` (hover `#24399A`) |
| Tinte de selección | `#E6EBFF` |
| Fondo informativo | `#EEF1FF` |
| Acento de marca (solo logo y detalles) | ámbar `#FFB547` |
| Fondo de página | `#F3F4F9` |
| Tarjetas | `#FFFFFF` |
| Texto | `#1D1D1F` |
| Texto secundario | `#5E6272` |
| Separadores | `#ECEDF3` |
| Gráficos, de oscuro a claro | `#3451C7`, `#7B93F0`, `#B7C5FA`, `#DFE4F2` |

Semáforo, **solo para estados** (qué pedir, alertas, vendida o no):

| Estado | Color | Fondo | Texto |
|---|---|---|---|
| Rojo | `#D92D20` | `#FFF1F0` | `#8A1C12` |
| Ámbar | `#F5A524` | `#FFF4E0` | `#7A4A00` |
| Verde | `#2E9E4F` | `#ECF8EF` | `#1B5E2E` |

Todo texto tiene un contraste mínimo de 4,5:1 contra su fondo. La prueba `tests/test_piezta.py` lo comprueba para
los pares de la paleta.

## TIPOGRAFÍA Y COMPONENTES

- **Fuente del sistema:** `-apple-system, BlinkMacSystemFont, "SF Pro Text", Inter, system-ui, sans-serif`. No se
  cargan fuentes de internet.
- **Títulos grandes:** `letter-spacing: -0.025em`, `line-height: 1.12`. **Texto normal:** `letter-spacing: 0`,
  `line-height: 1.5`. Los tamaños nuevos van en `rem`.
- **Tarjeta:** radio de 20 a 24 px, sombra suave
  (`0 1px 2px rgba(16,24,64,.06), 0 8px 24px rgba(16,24,64,.05)`), sin bordes de color a la izquierda.
- **Botones:** el principal es azul y el secundario blanco con borde; los dos miden al menos 44 px de alto y tienen
  radio de 12 px.
- **Control segmentado:** fondo `#E4E6EE`; la opción elegida va en blanco.
- **Insignia numérica roja** en el menú (por ejemplo, cuántos repuestos hay que pedir ya).
- **Puntos de semáforo** junto a cada estado.
- **Menú lateral translúcido:** `rgba(255,255,255,.72)` con `backdrop-filter: blur(20px) saturate(180%)`; en el
  celular se apila arriba.
- **Gráficos:** barras con esquinas redondeadas, donas de 5 porciones como máximo, sin cuadrícula pesada.
- **Cada pantalla:**
  1. arriba, la respuesta en una frase generada desde los datos;
  2. un gráfico principal;
  3. una acción clara;
  4. el detalle en «Ver detalle».

Todo esto vive en `src/estilo/piezta.css`, que `generar_app.py` y `generar_tienda.py` incrustan en las dos páginas.

## MOVIMIENTO

- Los botones reaccionan al presionar: `transform: scale(.97)` en 100 ms.
- Paneles, diálogos y avisos aparecen desde el elemento que los abrió (`transform-origin`), sin rebote (unos
  300 ms, curva ease-out), y salen por el mismo camino. Nada bloquea la interacción mientras anima.
- Se respetan las preferencias del sistema:
  - `prefers-reduced-motion`: solo fundido;
  - `prefers-reduced-transparency`: menú sólido, sin desenfoque;
  - `prefers-contrast: more`: texto secundario más oscuro y bordes visibles.

## DICCIONARIO

En las pantallas de negocio va siempre la palabra simple, nunca la técnica. Los términos técnicos solo van en
«Cómo funciona por dentro».

| Técnico | En pantalla |
|---|---|
| Clase A / B / C | Imprescindible / Importante / Ocasional |
| Punto de pedido | «pide antes del…» |
| Stock de seguridad | reserva |
| Rotación, cobertura | «te alcanza para X semanas» |
| Capital inmovilizado | dinero parado en el almacén |
| Probabilidad | muy probable / posible / poco probable |
| Monte Carlo | «probamos 1.500 futuros posibles» |
| Riesgo de quiebre | «X de cada 10 veces te quedarías sin stock» |
| Costo puesto | costo final en Santa Cruz (con flete y aduana) |
| Dólar de quiebre | «si el dólar pasa de X, compra más ahora» |
| Índice estacional | «se vende X % más que un mes normal» |

Las cifras de estas frases (X) salen de los datos, nunca escritas a mano.

## REGLAS DEL PROYECTO

- Todo cálculo nuevo va en `src/simulador/motor.js` y se repite igual en `src/simulador/motor_ref.py`, con casos
  en la prueba de equivalencia. Las páginas no calculan: muestran lo que devuelve el motor o el servidor.
- Nunca cifras ni conclusiones escritas a mano: se generan desde los datos. Si cambia la guía, se regenera con
  `src/guia/generar_guia.py`.
- Los datos de demostración siempre van señalados como tales, con la fecha de los datos y la del dólar.
- Cada fase:
  - va en su propia rama;
  - trae pruebas nuevas para lo nuevo, y todas las pruebas quedan en verde;
  - actualiza la documentación;
  - termina en un pull request contra `main`, **sin merge**.
- Para regenerar y probar:

```bash
python src/simulador/preparar_datos.py
python src/simulador/generar_app.py
python src/tienda/generar_tienda.py
python -m unittest discover -s tests
```

  y, si están disponibles, las pruebas en el navegador de `tests/e2e` (ver `tests/e2e/LEEME.md`).
