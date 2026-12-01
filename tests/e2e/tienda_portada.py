"""Piezta tienda: encabezado, portada, «mi auto», la ilustración del auto y «Mi cotización», a 1440 y 390 px.

Solo lee (no guarda nada en el servidor): se puede correr también contra el sitio publicado.
- Encabezado: secciones, buscador, chip «Elige tu auto», «Mi cotización 0» y «Acceso empresa»; en el celular el menú
  se contrae.
- Portada: «Dólar oficial de hoy: Bs …», el título, las 4 etiquetas; «¿Qué auto tienes?» sin marca avisa; con marca,
  modelo y año filtra el catálogo, el chip dice el auto y, al volver a cargar, lo recuerda.
- Ilustración: tocar un punto (o Enter sobre él) filtra el catálogo por esa categoría; las tarjetas de categoría también.
- «Cotizar» suma a «Mi cotización» con la miniatura que vuela; el panel lista lo sumado y «Quitar» lo saca. Con
  «menos movimiento» no hay vuelo.
- Ningún fondo negro (pie y bloque de acceso en azul profundo), 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/tienda_portada.py <url base> [carpeta de capturas]."""
import re
import sys
from playwright.sync_api import sync_playwright
import os  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seguro import sin_escrituras  # noqa: E402

B = sys.argv[1].rstrip("/"); out = sys.argv[2] if len(sys.argv) > 2 else None
malos = []


def ver(ok, msg):
    print("OK   " if ok else "FALLA", msg)
    if not ok: malos.append(msg)


with sync_playwright() as p:
    br = p.chromium.launch()
    sin_escrituras(br, B)   # contra el sitio publicado, la página no puede escribir nada
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(800)
        if out: pg.screenshot(path=f"{out}/tienda_portada_{w}.jpg", type="jpeg", quality=80)
        # Encabezado
        ver(pg.is_visible("#cab-q") and pg.text_content("#miauto").strip() == "Elige tu auto" and pg.text_content("#micot-n") == "0", f"{w}: buscador, chip y «Mi cotización 0»")
        if mov:
            ver(not pg.is_visible("#menu a[href='#catalogo']"), f"{w}: el menú empieza contraído")
            pg.click("#burg"); pg.wait_for_timeout(200)
            ver(pg.is_visible("#menu a[href='#catalogo']") and pg.is_visible("#a-emp"), f"{w}: «☰» abre el menú con «Acceso empresa»")
            pg.click("#burg"); pg.wait_for_timeout(200)
        else:
            ver(all(pg.is_visible(f"#menu a[href='{x}']") for x in ("#repuestos", "#catalogo", "#cotizar", "#contacto")) and pg.is_visible("#a-emp"), f"{w}: secciones y «Acceso empresa»")
        # Portada
        ver(re.fullmatch(r"Dólar oficial de hoy: Bs \d+,\d\d", pg.text_content("#h-dolar")) is not None, f"{w}: «{pg.text_content('#h-dolar')}»")
        ver(pg.text_content(".hero h1") == "El repuesto de tu auto, con su precio al instante." and pg.locator("#h-tags li").count() == 4
            and re.search(r"Descuento desde \d+ unidades", pg.text_content("#h-tags")) is not None, f"{w}: título y 4 etiquetas")
        pg.click("#ma-ver"); pg.wait_for_timeout(200)
        ver(pg.text_content("#ma-msg") == "Elige al menos la marca de tu auto.", f"{w}: sin marca avisa")
        marca = pg.eval_on_selector("#ma-ma", "s => s.options[1].value"); pg.select_option("#ma-ma", marca); pg.wait_for_timeout(100)
        modelo = pg.eval_on_selector("#ma-mo", "s => s.options[1].value"); pg.select_option("#ma-mo", modelo); pg.wait_for_timeout(100)
        anio = pg.eval_on_selector("#ma-an", "s => s.options[1].value"); pg.select_option("#ma-an", anio); pg.wait_for_timeout(100)
        pg.click("#ma-ver"); pg.wait_for_timeout(900)
        auto = f"{marca} {modelo} {anio}"
        ver(auto in pg.text_content("#ca-n") and "· cambiar" in pg.text_content("#miauto") and auto in pg.text_content("#miauto"), f"{w}: «Ver repuestos para mi auto» filtra ({pg.text_content('#ca-n')})")
        pg.reload(wait_until="networkidle"); pg.wait_for_timeout(800)
        ver(auto in pg.text_content("#miauto") and pg.input_value("#ma-ma") == marca and pg.input_value("#ca-ma") == marca and auto in pg.text_content("#ca-n"),
            f"{w}: al volver, recuerda mi auto y el catálogo sigue filtrado")
        pg.evaluate("localStorage.removeItem('piezta-mi-auto')"); pg.reload(wait_until="networkidle"); pg.wait_for_timeout(700)
        ver(pg.text_content("#miauto").strip() == "Elige tu auto", f"{w}: sin auto guardado, «Elige tu auto»")
        # Ilustración
        pg.evaluate("document.getElementById('repuestos').scrollIntoView()"); pg.wait_for_timeout(400)
        if out: pg.screenshot(path=f"{out}/tienda_buscando_{w}.jpg", type="jpeg", quality=80)
        pg.click("g.pz-pt[data-rubro='Disco de freno'] circle.pz-hit", force=True); pg.wait_for_timeout(900)
        cats = set(pg.eval_on_selector_all("#fichas .k", "k => k.map(x => x.textContent)"))
        ver(pg.input_value("#ca-r") == "Disco de freno" and cats == {"Disco de freno"}, f"{w}: el punto «Discos de freno» filtra el catálogo {cats}")
        pg.evaluate("document.getElementById('repuestos').scrollIntoView()"); pg.wait_for_timeout(300)
        pg.focus("g.pz-pt[data-rubro='Bujía de encendido']"); pg.keyboard.press("Enter"); pg.wait_for_timeout(900)
        ver(pg.input_value("#ca-r") == "Bujía de encendido", f"{w}: Enter sobre «Bujías» filtra")
        n_pts = pg.locator("g.pz-pt[role=button]").count()
        etiquetas = pg.eval_on_selector_all("g.pz-pt", "g => g.map(x => x.getAttribute('aria-label'))")
        ver(n_pts == 8 and all(e.endswith(": ver sus repuestos") for e in etiquetas), f"{w}: 8 puntos con su nombre")
        pg.evaluate("document.getElementById('repuestos').scrollIntoView()"); pg.wait_for_timeout(300)
        pg.click("#rubros [data-rubro='Kit de embrague']"); pg.wait_for_timeout(900)
        ver(pg.input_value("#ca-r") == "Kit de embrague", f"{w}: la tarjeta «Kit de embrague» filtra")
        tarj = pg.eval_on_selector_all("#rubros .cat-c", "c => c.map(x => x.innerText.replace(/\\s+/g, ' '))")
        ver(len(tarj) == 8 and all(re.search(r"\d+ opci(ón|ones)$", x) for x in tarj), f"{w}: 8 categorías con sus opciones")
        # «Mi cotización»
        pg.click("#ca-limpiar"); pg.wait_for_timeout(400)
        b = pg.locator("#fichas button[data-cot] >> nth=0"); b.scroll_into_view_if_needed(); b.click(); pg.wait_for_timeout(120)
        vuela = pg.locator(".vuela").count()
        pg.wait_for_timeout(1200)
        ver(vuela == 1 and pg.locator(".vuela").count() == 0 and pg.text_content("#micot-n") == "1", f"{w}: la miniatura vuela y «Mi cotización» pasa a 1")
        pg.click("#micot"); pg.wait_for_timeout(500)
        ver(pg.is_visible("#micot-dlg") and pg.locator("#micot-l li").count() == 1, f"{w}: el panel lista lo sumado")
        if out: pg.screenshot(path=f"{out}/tienda_micot_{w}.jpg", type="jpeg", quality=80)
        pg.click("#micot-l [data-quitar]"); pg.wait_for_timeout(300)
        ver(pg.text_content("#micot-n") == "0" and pg.locator("#micot-l li").count() == 0, f"{w}: «Quitar» lo saca")
        pg.click("#micot-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        # Sin fondos negros: el pie y el bloque de acceso, en azul profundo.
        fondos = pg.evaluate("[getComputedStyle(document.querySelector('footer')).backgroundColor, getComputedStyle(document.querySelector('.empb')).backgroundColor]")
        negros = pg.evaluate("""[...document.querySelectorAll('body *')].filter(e => e.getClientRects().length && getComputedStyle(e).backgroundColor === 'rgb(29, 29, 31)').map(e => e.tagName + '.' + e.className)""")
        ver(fondos == ["rgb(30, 42, 110)", "rgb(30, 42, 110)"] and not negros, f"{w}: pie y acceso en azul profundo, ningún fondo negro {negros[:3]}")
        chicos = pg.evaluate("""() => [...document.querySelectorAll('header button, header input, header a, #mi-auto button, #mi-auto select, .ma-no, #rubros button, #fichas button')]
          .filter(e => e.getClientRects().length && e.getBoundingClientRect().height < 43.5).map(e => e.id || e.className || e.textContent.trim().slice(0, 20))""")
        ver(not chicos, f"{w}: 44 px o más {chicos}")
        if not mov:
            zonas = pg.evaluate("[...document.querySelectorAll('rect.pz-hit')].map(r => Math.round(r.getBoundingClientRect().height))")
            ver(min(zonas) >= 44, f"{w}: las etiquetas del dibujo se tocan en 44 px o más {zonas}")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    # «Menos movimiento»: sin vuelo, el número cambia igual.
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce"); pg = ctx.new_page()
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(700)
    b = pg.locator("#fichas button[data-cot] >> nth=0"); b.scroll_into_view_if_needed(); b.click(); pg.wait_for_timeout(100)
    ver(pg.locator(".vuela").count() == 0 and pg.text_content("#micot-n") == "1", "menos movimiento: sin vuelo y el número cambia")
    ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
