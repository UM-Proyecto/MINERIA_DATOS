"""Piezta tienda: «Mi cotización» como carrito y la demanda no atendida, en el portal LOCAL (escribe cotizaciones, una
venta y demanda: no correr nunca contra el sitio publicado). Se niega a correr contra cualquier *.pages.dev (piezta-univalle y el viejo multipartes-univalle).

- Carrito: dos repuestos, − y +, el aviso «Agrega N unidades más…», subtotales y total en vivo (iguales a la suma), la
  cotización sigue ahí al volver a cargar, en el celular la barra fija «Mi cotización · N · Bs …».
- Enviar: solo pide el correo; confirmación con el número, el PDF y el correo de demostración; el carrito queda vacío.
- Empresa: la cotización aparece con sus dos repuestos; «Marcar como venta» descuenta el stock de cada uno.
- Demanda: una búsqueda sin resultado, un auto que no está y un pedido llegan a «Lo que te piden y no tienes»; «Marcar
  respondida»; «Cotizaciones que no se cerraron» en «¿Quién me compra?».
Uso: python tests/e2e/tienda_carrito.py <url base del portal local> [carpeta de capturas]."""
import re
import sys
from playwright.sync_api import sync_playwright

B = sys.argv[1].rstrip("/"); out = sys.argv[2] if len(sys.argv) > 2 else None
if "pages.dev" in B or not re.match(r"https?://(localhost|127\.0\.0\.1)", B):
    sys.exit("Esta prueba escribe datos: solo contra el portal local (http://localhost…).")
malos = []


def ver(ok, msg):
    print("OK   " if ok else "FALLA", msg)
    if not ok: malos.append(msg)


bs = lambda s: float(re.search(r"Bs ([\d.]+,\d\d)", s).group(1).replace(".", "").replace(",", "."))

with sync_playwright() as p:
    br = p.chromium.launch()
    numero = None
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(800)
        # Dos repuestos al carrito.
        for rid in ("REP-0001", "REP-0005"):
            b = pg.locator(f'#fichas button[data-cot="{rid}"]'); b.scroll_into_view_if_needed(); b.click(); pg.wait_for_timeout(700)
        ver(pg.text_content("#micot-n") == "2", f"{w}: dos repuestos en «Mi cotización»")
        if mov:
            ver(pg.is_visible("#micot-barra") and re.fullmatch(r"Mi cotización · 2 · Bs [\d.]+,\d\d", pg.text_content("#micot-barra")) is not None, f"{w}: barra fija «{pg.text_content('#micot-barra')}»")
            pg.click("#micot-barra")
        else:
            ver(not pg.is_visible("#micot-barra"), f"{w}: sin barra fija en escritorio")
            pg.click("#micot")
        pg.wait_for_timeout(500)
        ver(pg.locator("#micot-l li").count() == 2, f"{w}: el panel lista las dos líneas")
        av = pg.text_content('#micot-l li[data-linea="REP-0001"] .car-av:not(.on)')
        ver(av == "Agrega 9 unidades más y obtienes 5 % de descuento", f"{w}: aviso «{av}»")
        for _ in range(9):
            pg.click('#micot-l [data-mas="REP-0001"]'); pg.wait_for_timeout(60)
        ver(pg.text_content('#micot-l li[data-linea="REP-0001"] .car-n') == "10" and "Ya tienes 5 % de descuento" in pg.text_content('#micot-l li[data-linea="REP-0001"]'), f"{w}: con 10, el descuento")
        pg.click('#micot-l [data-menos="REP-0001"]'); pg.wait_for_timeout(100)
        ver(pg.text_content('#micot-l li[data-linea="REP-0001"] .car-n') == "9", f"{w}: «−» baja una")
        subt = [bs(x) for x in pg.eval_on_selector_all("#micot-l .car-st", "b => b.map(x => x.textContent)")]
        tot = bs(pg.text_content("#car-tot"))
        ver(abs(sum(subt) - tot) < 0.011, f"{w}: total {tot} = suma de las líneas {subt}")
        ver(pg.is_disabled('#micot-l [data-menos="REP-0005"]'), f"{w}: con 1 unidad, «−» no baja de 1")
        chicos = pg.evaluate("[...document.querySelectorAll('#micot-dlg button')].filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 43.5).map(b => b.textContent.trim())")
        ver(not chicos, f"{w}: botones del panel de 44 px o más {chicos}")
        if out: pg.screenshot(path=f"{out}/tienda_carrito_{w}.jpg", type="jpeg", quality=80)
        # Sigue ahí al volver.
        pg.reload(wait_until="networkidle"); pg.wait_for_timeout(700)
        ver(pg.text_content("#micot-n") == "2", f"{w}: al volver, la cotización sigue")
        (pg.click("#micot-barra") if mov else pg.click("#micot")); pg.wait_for_timeout(500)
        ver(pg.text_content('#micot-l li[data-linea="REP-0001"] .car-n') == "9", f"{w}: con sus cantidades")
        # Enviar: solo el correo.
        pg.click("#car-enviar"); pg.wait_for_timeout(300)
        ver(pg.text_content("#car-correo-err").startswith("Escribe el correo"), f"{w}: sin correo no envía")
        pg.fill("#car-correo", "compras@tallercarrito.com"); pg.click("#car-enviar"); pg.wait_for_selector("#car-ok:not([hidden])", timeout=8000); pg.wait_for_timeout(500)
        ok = pg.inner_text("#car-ok")
        m = re.search(r"Cotización N° (\d+) enviada a compras@tallercarrito.com", ok)
        ver(m is not None and "2 repuestos" in ok and pg.locator("#car-pdf").count() == 1, f"{w}: confirmación con número, PDF y correo")
        if m and w == 1440: numero = int(m.group(1))
        if out: pg.screenshot(path=f"{out}/tienda_carrito_enviada_{w}.jpg", type="jpeg", quality=80)
        pg.click("#micot-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        ver(pg.text_content("#micot-n") == "0" and not pg.is_visible("#micot-barra"), f"{w}: después de enviar, el carrito queda vacío")
        # Demanda: una búsqueda sin resultado y un auto que no está.
        pg.fill("#ca-q", f"pieza inexistente {w}"); pg.wait_for_timeout(2200)
        pg.fill("#ca-q", ""); pg.wait_for_timeout(300)
        pg.select_option("#ca-ma", "__no_esta__"); pg.wait_for_timeout(500)
        pg.fill("#ne-auto-t", "Mazda BT-50 2015"); pg.click("#ne-auto button[type=submit]"); pg.wait_for_timeout(800)
        ver("lo anotamos, sin tus datos" in pg.text_content("#ne-auto-msg"), f"{w}: «mi auto no está» con el auto escrito")
        ver("sin tu nombre ni tu correo" in pg.inner_text("#no-encuentras") and "sin tu nombre ni tu correo" in pg.inner_text("footer"), f"{w}: aviso de privacidad")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    # Un pedido de «Pídenos el repuesto».
    ctx = br.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(600)
    pg.click("#ne-b [data-pedir]"); pg.wait_for_timeout(400)
    pg.fill("#sol-auto", "Mazda BT-50 2015"); pg.fill("#sol-rep", "Filtro de aire"); pg.fill("#sol-correo", "luis@correo.bo"); pg.click("#sol-enviar"); pg.wait_for_timeout(1200)
    ctx.close()
    # Empresa.
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/empresa"); pg.wait_for_timeout(700)
        pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        pg.goto(B + "/empresa#comprar"); pg.wait_for_timeout(2000)
        f = pg.inner_text("#qc-dem-f")
        ver(re.search(r"\d+ clientes? (buscó|buscaron) repuestos para Mazda BT-50", f) is not None and "sin resultado este mes" in f and (w != 1440 or "espera" in f), f"{w}: «Lo que te piden y no tienes»")
        # En 1440 se marca respondida: en 390 ya figura así.
        ver("luis@correo.bo" in pg.inner_text("#t-qc-sol") and ("Nueva" if w == 1440 else "Respondida") in pg.inner_text("#t-qc-sol"), f"{w}: los pedidos con su estado")
        if w == 1440:
            if out: pg.locator("#qc-dem").screenshot(path=f"{out}/empresa_demanda_{w}.jpg", type="jpeg", quality=80)
            pg.click("#t-qc-sol [data-resp] >> nth=0"); pg.wait_for_timeout(1200)
            ver("Respondida" in pg.inner_text("#t-qc-sol"), f"{w}: «Marcar respondida»")
        pg.goto(B + "/empresa#quien-me-compra"); pg.wait_for_timeout(2000)
        ver(pg.is_visible("#qm-nc") and re.search(r"Este mes, \d+ cotizaci(ón no se cerró|ones no se cerraron): Bs", pg.text_content("#qm-nc-f")) is not None, f"{w}: «Cotizaciones que no se cerraron» «{pg.text_content('#qm-nc-f')}»")
        if w == 1440 and numero:
            pg.goto(B + "/empresa#cotizar"); pg.wait_for_timeout(2000)
            fila = pg.locator(f'#t-cz tbody tr:has(button[data-venta="{numero}"])')
            ver(fila.count() == 1 and "2 repuestos" in fila.inner_text(), f"{w}: la cotización N° {numero} con sus dos repuestos")
            antes = pg.evaluate("fetch('/api/stock').then(r => r.json()).then(d => Object.fromEntries(d.repuestos.map(x => [x.repuesto_id, x.stock])))")
            pg.click(f'#t-cz button[data-venta="{numero}"]'); pg.wait_for_timeout(500)
            ver(pg.locator("#vt-cuerpo li").count() == 2, f"{w}: la confirmación muestra el stock de cada repuesto")
            pg.click("#vt-ok"); pg.wait_for_timeout(2500)
            despues = pg.evaluate("fetch('/api/stock').then(r => r.json()).then(d => Object.fromEntries(d.repuestos.map(x => [x.repuesto_id, x.stock])))")
            ver(despues["REP-0001"] == antes["REP-0001"] - 9 and despues["REP-0005"] == antes["REP-0005"] - 1, f"{w}: «Marcar como venta» descuenta cada stock ({antes['REP-0001']}→{despues['REP-0001']}, {antes['REP-0005']}→{despues['REP-0005']})")
            ver("descontó el stock de 2 repuestos" in pg.text_content("#cz-msg"), f"{w}: aviso de la venta")
        pg.goto(B + "/empresa#como-funciona"); pg.wait_for_timeout(1500)
        ver("demanda censurada" in pg.inner_text("#cf-demanda") and re.search(r"Hoy hay \d+ eventos? registrados?", pg.inner_text("#cf-demanda")) is not None, f"{w}: «Cómo funciona por dentro»: demanda no atendida")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: empresa sin desborde horizontal")
        ver(not errs, f"{w}: empresa sin errores {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
