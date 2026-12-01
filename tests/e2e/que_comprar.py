"""«¿Qué tengo que comprar?» (Piezta) a 1440 y 390 px, en el portal local (hace un pedido: no correr contra el sitio
publicado).

- #alertas y #plan llevan a la pregunta; la frase de arriba es «Hoy hay que pedir N repuestos. Cuesta Bs X.» (o «Hoy
  no hay nada urgente…»), con la frase gris debajo.
- «¿Cuánto tienes para comprar?» responde al escribir: con mucho dinero «Te alcanza para … y te sobran Bs …», con
  poco «No te alcanza ni para el primero…» y la tarjeta queda marcada «No alcanza».
- «Pedir hoy»: tarjetas con «Quedan … y vienen …», proveedor, «Llega en unos N días», «Pide Q · Bs X» y «Pedir»;
  «Pedir» crea el pedido y la tarjeta pasa a «Pedido el … · llega el …» (también al volver a entrar).
- Los gráficos tienen role="img" y aria-label con valores; «Ver en detalle cuánto y a quién →» abre ese repuesto.
- «Descargar pedido» baja el CSV agrupado por proveedor y arma la página para imprimir.
- Las tarjetas de abajo, el detalle, el pie con las fechas; 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/que_comprar.py <url base> [carpeta de capturas]."""
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seguro import portal_local  # noqa: E402  (antes de Playwright: sin portal local no abre nada)
B, out = portal_local()
from playwright.sync_api import sync_playwright

malos = []


def ver(ok, msg):
    print("OK   " if ok else "FALLA", msg)
    if not ok: malos.append(msg)


with sync_playwright() as p:
    br = p.chromium.launch()
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov, accept_downloads=True); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/empresa"); pg.wait_for_timeout(700)
        pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        for vieja in ("alertas", "plan"):
            pg.goto(B + "/empresa#" + vieja); pg.wait_for_timeout(800)
            ver(pg.evaluate("location.hash") == "#comprar" and pg.is_visible("#v-comprar") and not pg.is_visible("#v-" + vieja), f"{w}: #{vieja} lleva a la pregunta")
        frase = pg.text_content("#h1-qc")
        hay = re.fullmatch(r"Hoy hay que pedir (\d+) repuestos?\. Cuesta Bs [\d.]+\.", frase)
        ver(hay is not None or frase.startswith(("Hoy no hay nada urgente.", "Ya pediste lo urgente de hoy.")), f"{w}: frase «{frase}»")
        if hay:
            ver(pg.text_content("#qc-sub").endswith("antes de que llegue el pedido."), f"{w}: frase gris debajo")
        tarjetas = pg.locator("#qc-hoy .qc-card:not(.hecho)").count()
        ver(hay is None or tarjetas == int(hay.group(1)), f"{w}: una tarjeta por repuesto para pedir ({tarjetas})")
        if tarjetas:
            t0 = pg.locator("#qc-hoy .qc-card:not(.hecho) >> nth=0")
            txt = t0.inner_text()
            ver(re.search(r"(Quedan [\d.]+|No queda ninguno) y (vienen [\d.]+|no viene ninguno)", txt) and re.search(r"Llega en unos \d+ días", txt)
                and re.search(r"Pide [\d.]+ · Bs [\d.]+", txt) and "Pedir" in txt and "Ver en detalle cuánto y a quién →" in txt, f"{w}: partes de la tarjeta")
            # Presupuesto: mucho y poco.
            pg.fill("#qc-monto", "10000000"); pg.wait_for_timeout(400)
            ver(re.match(r"Te alcanza para (el repuesto|los \d+) y te sobran Bs [\d.]+\.", pg.text_content("#qc-alc")) is not None, f"{w}: con mucho dinero «{pg.text_content('#qc-alc')}»")
            pg.fill("#qc-monto", "1"); pg.wait_for_timeout(400)
            ver(pg.text_content("#qc-alc").startswith("No te alcanza ni para el primero: cuesta Bs "), f"{w}: con poco dinero «{pg.text_content('#qc-alc')}»")
            ver(pg.locator("#qc-hoy .qc-card.fuera .qc-tag").count() == tarjetas, f"{w}: las tarjetas que no entran dicen «No alcanza»")
            ver(pg.locator("#qc-barra svg[role=img]").count() == 1, f"{w}: barra del presupuesto")
            pg.fill("#qc-monto", ""); pg.wait_for_timeout(400)
            ver(pg.text_content("#qc-alc") == "" and pg.locator("#qc-hoy .qc-card.fuera").count() == 0, f"{w}: sin monto, sin respuesta")
        imgs = pg.eval_on_selector_all('#v-comprar [role="img"]', "es => es.map(e => e.getAttribute('aria-label'))")
        ver(all(re.search(r"\d", x or "") for x in imgs), f"{w}: gráficos con aria-label con valores ({len(imgs)})")
        ver(pg.text_content("#qc-prox-t").startswith("Próximos ") and pg.locator("#qc-prox li").count() >= 1, f"{w}: próximos días")
        ver(re.match(r"Los otros \d+ repuestos? (está|están) bien", pg.text_content("#qc-bien h2") or "") is not None, f"{w}: tarjeta verde")
        ver("¿Cómo lo sabe Piezta?" in pg.text_content("#qc-como"), f"{w}: «¿Cómo lo sabe Piezta?»")
        ver(re.search(r"Ventas hasta \w+ de \d{4}.*Dólar oficial del \d{1,2} de \w+ de \d{4}: Bs \d+,\d\d\.", pg.text_content("#qc-pie")) is not None, f"{w}: pie con fechas")
        pg.click("#qc-detalle > summary"); pg.wait_for_timeout(300)
        ver(pg.locator("#t-qc tbody tr").count() >= 30, f"{w}: detalle de los repuestos")
        pg.click("#qc-detalle > summary"); pg.wait_for_timeout(300)
        # Descargar pedido: el CSV, agrupado por proveedor, y la página para imprimir.
        if tarjetas:
            pg.click("#qc-descargar"); pg.wait_for_timeout(500)
            ver(pg.is_visible("#qc-desc-dlg") and "Pedido de Piezta del " in pg.text_content("#qc-desc-cuerpo"), f"{w}: diálogo de descarga")
            with pg.expect_download() as d:
                pg.click("#qc-csv")
            csv = open(d.value.path(), encoding="utf-8-sig").read()
            ver(d.value.suggested_filename.startswith("pedido_piezta_") and csv.startswith("Fecha;Proveedor;Código;Repuesto;Cantidad") and ";Total;" in csv and ";Subtotal " in csv,
                f"{w}: CSV por proveedor ({d.value.suggested_filename})")
            pg.evaluate("window.print = () => {}")   # sin el diálogo de impresión en la prueba
            pg.click("#qc-pdf"); pg.wait_for_timeout(800)
            doc = pg.evaluate("(() => { const f = [...document.querySelectorAll('iframe')].pop(); return f ? f.srcdoc : ''; })()")
            ver("Pedido de Piezta del " in doc and "Subtotal" in doc and "Total:" in doc, f"{w}: página para imprimir o guardar como PDF")
            pg.click("#qc-desc-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        # «Pedir» (una sola vez, en escritorio): la tarjeta pasa a «Pedido el …».
        if tarjetas and w == 1440:
            rid = pg.get_attribute("#qc-hoy [data-qc-pedir] >> nth=0", "data-qc-pedir")
            pg.click(f'#qc-hoy [data-qc-pedir="{rid}"]'); pg.wait_for_timeout(2500)
            card = pg.locator(f'#qc-hoy .qc-card[data-id="{rid}"]')
            ver(card.count() == 1 and "hecho" in (card.get_attribute("class") or "") and re.search(r"Pedido el \d+ de \w+ · llega el \d+ de \w+", card.inner_text()) is not None,
                f"{w}: «Pedir» deja la tarjeta como pedida")
            ver(pg.text_content("#qc-msg").startswith("Pedido PED-"), f"{w}: aviso del pedido «{pg.text_content('#qc-msg')}»")
        if w == 390:
            ver(pg.locator("#qc-hoy .qc-card.hecho").count() >= 1, f"{w}: el pedido de hoy sigue marcado al volver a entrar")
        if out:
            pg.goto(B + "/empresa#comprar"); pg.wait_for_timeout(900)
            pg.screenshot(path=f"{out}/que_comprar_{w}.png", full_page=True)
        chicos = pg.evaluate("""() => [...document.querySelectorAll('#v-comprar button:not(.info), #v-comprar a, #v-comprar .qc-sel, #v-comprar summary, #qc-monto')]
          .filter(e => e.getClientRects().length && e.getBoundingClientRect().height < 43.5).map(e => e.id || e.className || e.tagName)""")
        ver(not chicos, f"{w}: 44 px o más {chicos}")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        link = pg.locator("#v-comprar .qc-ver[href^='#cuanto-y-a-quien/'] >> nth=0")
        if link.count():
            href = link.get_attribute("href"); link.click(); pg.wait_for_timeout(1500)
            ver(pg.evaluate("location.hash") == href and pg.is_visible("#v-cuanto") and pg.input_value("#cu-rep") == href.split("/")[1], f"{w}: «Ver en detalle» abre {href}")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
