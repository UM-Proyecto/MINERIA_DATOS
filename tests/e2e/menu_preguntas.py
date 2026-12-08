"""Menú de preguntas (Piezta fase 4). Para el importador: el menú tiene exactamente las 7 preguntas más «Pregúntale a
Piezta» (el asistente, solo en el portal) y, al pie,
«Cómo funciona por dentro»; cada dirección vieja (#alertas, #plan, …) abre su pregunta y deja a la vista su sección;
la pregunta activa lleva aria-current="page" y el tinte #E6EBFF; el título es la pregunta y debajo va la frase del
motor. Para el proveedor, solo «Mis repuestos». En el celular, el menú va arriba, contraído, y se abre con «Menú».
Uso: python tests/e2e/menu_preguntas.py <url base> [carpeta de capturas]."""
import sys
from playwright.sync_api import sync_playwright
import os  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seguro import sin_escrituras  # noqa: E402

B = sys.argv[1].rstrip("/"); out = sys.argv[2] if len(sys.argv) > 2 else None
PREGUNTAS = ["¿Cómo vamos?", "¿Qué tengo que comprar?", "¿Qué tengo en el almacén?", "¿Cuánto pido y a quién?",
             "¿Qué se vende más?", "¿Quién me compra?", "Cotizar y vender"]
MENU = PREGUNTAS + ["Pregúntale a Piezta"]   # el asistente va al final, solo en el portal
VIEJAS = {"dashboard": "como-vamos", "predicciones": "que-se-vende", "alertas": "comprar", "simulador": "cuanto-y-a-quien",
          "proveedores": "cuanto-y-a-quien", "plan": "comprar", "rotacion": "que-se-vende", "temporadas": "que-se-vende",
          "clientes": "quien-me-compra", "catalogo": "cotizar", "cotizar": "cotizar", "cotizaciones": "cotizar",
          "cargar": "cotizar", "mineria": "como-funciona", "almacen": "almacen"}
malos = []


def falla(msg):
    print("FALLA:", msg); malos.append(msg)


def entrar(pg, u):
    pg.goto(B + "/empresa"); pg.wait_for_timeout(700)
    pg.fill("#ent-u", u); pg.fill("#ent-c", "demo-" + u); pg.click("#ent-b"); pg.wait_for_timeout(1500)


with sync_playwright() as p:
    br = p.chromium.launch()
    sin_escrituras(br, B)   # contra el sitio publicado, la página no puede escribir nada
    # --- Importador, escritorio
    ctx = br.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    entrar(pg, "importador")
    menu = pg.eval_on_selector_all("#menu a", "as => as.map(a => a.querySelector('span').textContent)")
    pie = pg.eval_on_selector_all("#menu-pie a", "as => as.map(a => a.textContent)")
    if menu != MENU: falla(f"menú del importador: {menu}")
    if pie != ["Cómo funciona por dentro"]: falla(f"pie del menú: {pie}")
    if pg.locator(".navt").count(): falla("quedó un título de grupo en el menú")
    if pg.evaluate("location.hash") != "#como-vamos": falla("al entrar no abre «¿Cómo vamos?»: " + pg.evaluate("location.hash"))
    insignia = pg.locator('#menu a[data-p="comprar"] .pz-num')
    print("insignia de «¿Qué tengo que comprar?»:", insignia.text_content() if insignia.count() else "ninguna")
    if out: pg.screenshot(path=f"{out}/preguntas_como-vamos_1440.png")
    for vieja, nueva in VIEJAS.items():
        pg.goto(B + "/empresa#" + vieja); pg.wait_for_timeout(900)
        # Fase 6: «Comparar proveedores» y el simulador se juntaron en una sección nueva (v-cuanto).
        sec = "cuanto" if vieja in ("simulador", "proveedores") else "vende" if vieja in ("rotacion", "temporadas", "predicciones") else "compra" if vieja == "clientes" else "comprar" if vieja in ("alertas", "plan") else "vender" if vieja in ("catalogo", "cotizar", "cotizaciones", "cargar") else vieja   # fases 6 a 8, «¿Qué tengo que comprar?» y «Cotizar y vender»
        r = pg.evaluate("""v => { const s = document.getElementById('v-' + v), b = s.getBoundingClientRect(),
            a = document.querySelector('[aria-current=page][data-p]');
          return {oculto: s.hidden || !s.offsetParent, top: Math.round(b.top), activa: a && a.dataset.p, tinte: a && getComputedStyle(a).backgroundColor,
                  tit: document.getElementById('preg-tit').textContent, frase: document.getElementById('preg-frase').textContent,
                  cab: !document.getElementById('preg-cab').hidden, hash: location.hash}; }""", sec)
        # «¿Cómo vamos?» (fase 5) lleva su propia cabecera: la frase es el título de la sección, sin la cabecera común.
        propias = {"como-vamos": ("#h1-db", "En los últimos 12 meses completos"), "cuanto-y-a-quien": ("#h1-cu", ""), "que-se-vende": ("#h1-vd", ""), "quien-me-compra": ("#h1-qm", "La mitad"), "como-funciona": ("#h1-mn", "Las técnicas"), "comprar": ("#h1-qc", ""), "cotizar": ("#h1-vv", "Tienes ")}   # cabecera propia (fases 5 a 9)
        if nueva == "cuanto-y-a-quien": pg.wait_for_function("document.getElementById('h1-cu').textContent.length > 0", timeout=15000)
        cab_ok = (not r["cab"] and pg.text_content(propias[nueva][0]).startswith(propias[nueva][1])) if nueva in propias else (r["cab"] and r["frase"])
        ok = not r["oculto"] and r["activa"] == nueva and -5 <= r["top"] < 300 and cab_ok
        if r["tinte"] != "rgb(230, 235, 255)": ok = False
        if not (r["hash"] == "#" + nueva or r["hash"] == f"#{nueva}/{vieja}"): ok = False   # la dirección queda con la ruta nueva
        print(f"#{vieja} → {nueva}", r, "OK" if ok else "FALLA")
        if not ok: falla(f"#{vieja} no abre «{nueva}» con su sección a la vista: {r}")
    # Las rutas nuevas y el clic en el menú
    for i, k in enumerate(["como-vamos", "comprar", "almacen", "cuanto-y-a-quien", "que-se-vende", "quien-me-compra", "cotizar", "como-funciona"]):
        pg.goto(B + "/empresa#entrar"); pg.wait_for_timeout(300)
        pg.click(f'[data-p="{k}"]'); pg.wait_for_timeout(900)
        tit = pg.text_content("#preg-tit"); vis = pg.eval_on_selector_all(".vista", "ss => ss.filter(s => !s.hidden && !s.parentElement.closest('.vista')).map(s => s.id)")
        print(f"#{k}", tit, vis)
        if k in ("como-vamos", "comprar", "cuanto-y-a-quien", "que-se-vende", "quien-me-compra", "cotizar", "como-funciona"): tit = pg.text_content("#miga")   # sin cabecera común: la pregunta va en la miga
        if tit != (PREGUNTAS + ["Cómo funciona por dentro"])[i] or not vis: falla(f"#{k}: {tit} {vis}")
        if out and k in ("comprar", "que-se-vende", "cotizar"): pg.screenshot(path=f"{out}/preguntas_{k}_1440.png")
    # «¿Qué tengo que comprar?» es una sola sección: #comprar/plan (enlace de la fase 4) abre la pregunta.
    pg.goto(B + "/empresa#comprar/plan"); pg.wait_for_timeout(900)
    if pg.evaluate("location.hash") != "#comprar" or not pg.is_visible("#v-comprar"): falla("#comprar/plan no abre «¿Qué tengo que comprar?»")
    if errs: falla(f"errores de consola del importador: {errs}")
    ctx.close()

    # --- Proveedor: solo «Mis repuestos»; una dirección de pregunta no le muestra nada de la empresa
    ctx = br.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    entrar(pg, "proveedor")
    menu = pg.eval_on_selector_all("#menu a, #menu-pie a", "as => as.map(a => a.textContent.trim())")
    if menu != ["Mis repuestos"]: falla(f"menú del proveedor: {menu}")
    pg.goto(B + "/empresa#alertas"); pg.wait_for_timeout(900)
    vis = pg.eval_on_selector_all(".vista", "ss => ss.filter(s => !s.hidden && !s.parentElement.closest('.vista')).map(s => s.id)")
    if vis != ["v-miprov"]: falla(f"el proveedor ve con #alertas: {vis}")
    if errs: falla(f"errores de consola del proveedor: {errs}")
    ctx.close()

    # --- Celular: menú arriba, contraído; «Menú» lo abre, elegir una pregunta lo cierra
    ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    entrar(pg, "importador")
    if pg.is_visible("#menu a"): falla("en el celular el menú no empieza contraído")
    if out: pg.screenshot(path=f"{out}/preguntas_celular_cerrado.png")
    pg.click("#menu-tog"); pg.wait_for_timeout(300)
    vistos = pg.eval_on_selector_all("#menu a", "as => as.filter(a => a.offsetParent).map(a => a.querySelector('span').textContent)")
    alto = pg.eval_on_selector_all("#menu a, #menu-pie a, #menu-tog", "as => Math.min(...as.map(a => a.getBoundingClientRect().height))")
    if vistos != MENU: falla(f"menú abierto en el celular: {vistos}")
    if alto < 44: falla(f"en el celular hay un ítem del menú de {alto} px")
    ancho = pg.evaluate("document.documentElement.scrollWidth")
    if ancho > 390: falla(f"desborde horizontal en el celular: {ancho}")
    if out: pg.screenshot(path=f"{out}/preguntas_celular_abierto.png")
    pg.click('#menu a[data-p="comprar"]'); pg.wait_for_timeout(900)
    if pg.get_attribute("#menu-tog", "aria-expanded") != "false" or pg.is_visible("#menu a"): falla("elegir una pregunta no cierra el menú")
    # «¿Qué tengo que comprar?» lleva su propia cabecera: la pregunta va en la miga y la sección queda a la vista.
    if pg.text_content("#miga") != "¿Qué tengo que comprar?" or not pg.is_visible("#v-comprar"): falla("en el celular no abrió «¿Qué tengo que comprar?»")
    if out: pg.screenshot(path=f"{out}/preguntas_celular_comprar.png")
    if errs: falla(f"errores de consola en el celular: {errs}")
    ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
