"""«Cotizar y vender» (Piezta) a 1440 y 390 px, en el portal local (guarda cotizaciones, registra un cliente y marca una
venta: no correr contra el sitio publicado).

- #catalogo, #cotizaciones y #cargar llevan a la pregunta; la frase de arriba sale del motor.
- Buscador: escribir filtra; un tipo filtra; las tarjetas tienen foto, «Bs …», «Hay …» y «Cotizar»; «Ver los N
  repuestos» muestra todos.
- Panel «Cotizar»: con 12 unidades marca «Desde 10 unidades, 5 % menos» y da el total; una cantidad inválida avisa y
  desactiva los botones; un cliente se busca o se registra ahí mismo; «Guardar cotización» y «Enviar por correo» (con
  el correo de demostración).
- Cotizaciones: filtros «Todas», «Sin vender» y «Vendidas»; «Marcar como venta» pide confirmación y la deja vendida.
- «Agregar repuesto» y «Agregar cliente» validan en línea.
- 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/cotizar_vender.py <url base> [carpeta de capturas]."""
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
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/empresa"); pg.wait_for_timeout(700)
        pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        for vieja in ("catalogo", "cotizaciones", "cargar"):
            pg.goto(B + "/empresa#" + vieja); pg.wait_for_timeout(900)
            ver(pg.evaluate("location.hash") == "#cotizar" and pg.is_visible("#v-vender"), f"{w}: #{vieja} lleva a la pregunta")
        frase = pg.text_content("#h1-vv")
        ver(re.fullmatch(r"Tienes \d+ repuestos? para vender: \d+ tienen? stock hoy\.", frase) is not None, f"{w}: frase «{frase}»")
        ver("Desde 10 unidades, 5 % menos" in pg.text_content("#vv-sub"), f"{w}: el descuento explicado arriba")
        ver(pg.is_visible("label[for=vv-q]") and pg.text_content("label[for=vv-q]") == "¿Qué repuesto buscas?", f"{w}: buscador grande")
        n0 = pg.locator("#vv-grid .vv-card").count()
        txt = pg.inner_text("#vv-grid .vv-card >> nth=0")
        ver(pg.locator("#vv-grid .vv-card >> nth=0 >> img").count() == 1 and re.search(r"Bs [\d.]+,\d\d", txt) and re.search(r"Hay \d+|Bajo pedido", txt) and "Cotizar" in txt,
            f"{w}: tarjeta con foto, precio, «hay» y «Cotizar»")
        total = int(re.search(r"\d+", pg.text_content("#vv-todos")).group(0))
        pg.click("#vv-todos"); pg.wait_for_timeout(300)
        ver(n0 == 8 and pg.locator("#vv-grid .vv-card").count() == total, f"{w}: «Ver los {total} repuestos» muestra todos ({n0} → {pg.locator('#vv-grid .vv-card').count()})")
        pg.fill("#vv-q", "bujía"); pg.wait_for_timeout(400)
        bujias = pg.locator("#vv-grid .vv-card").count()
        ver(0 < bujias < total and all("buj" in t.lower() for t in pg.eval_on_selector_all("#vv-grid h3", "hs => hs.map(h => h.textContent)")), f"{w}: escribir filtra ({bujias})")
        pg.fill("#vv-q", ""); pg.wait_for_timeout(300)
        pg.click("#vv-tipos [data-tipo='Disco de freno']"); pg.wait_for_timeout(300)
        tipos = set(pg.eval_on_selector_all("#vv-grid .cat", "c => c.map(x => x.textContent)"))
        ver(tipos == {"Disco de freno"} and pg.get_attribute("#vv-tipos [data-tipo='Disco de freno']", "aria-pressed") == "true", f"{w}: filtro por tipo {tipos}")
        pg.click("#vv-tipos [data-tipo='']"); pg.wait_for_timeout(300)
        # Panel «Cotizar».
        pg.click("#vv-grid [data-cot] >> nth=0"); pg.wait_for_timeout(600)
        ver(pg.is_visible("#vv-panel"), f"{w}: «Cotizar» abre el panel")
        pg.fill("#vv-cant", "12"); pg.wait_for_timeout(400)
        ver(pg.text_content("#vv-tramos li.on").startswith("✓Desde 10 unidades, 5 % menos") and re.match(r"TotalBs [\d.]+,\d\d", pg.text_content("#vv-total")) is not None
            and "Por llevar 12 unidades, 5 % menos por unidad." in pg.text_content("#vv-total"), f"{w}: con 12, el tramo marcado y el total")
        pg.fill("#vv-cant", "0"); pg.wait_for_timeout(400)
        ver(pg.text_content("#vv-cant-err") == "Escribe una cantidad entera de 1 o más." and pg.is_disabled("#vv-guardar"), f"{w}: cantidad inválida avisa y no deja guardar")
        pg.click("#vv-mas"); pg.wait_for_timeout(300)
        ver(pg.input_value("#vv-cant") == "1" and not pg.is_disabled("#vv-guardar"), f"{w}: «+» corrige la cantidad")
        # Cliente: registrar uno nuevo ahí mismo y usarlo.
        pg.click("#vv-ncli > summary"); pg.wait_for_timeout(200)
        pg.click("#f-vv-cli button[type=submit]"); pg.wait_for_timeout(200)
        ver(pg.text_content("#vn-nom-err") == "Escribe el nombre del cliente.", f"{w}: el cliente nuevo se valida en línea")
        nom = f"Taller Prueba {w}"
        pg.fill("#vn-nom", nom); pg.fill("#vn-zona", "Equipetrol"); pg.click("#f-vv-cli button[type=submit]"); pg.wait_for_timeout(1800)
        ver(nom in (pg.text_content("#vv-cli-elegido") or ""), f"{w}: el cliente nuevo queda elegido")
        pg.fill("#vv-cant", "12"); pg.wait_for_timeout(300)
        pg.click("#vv-guardar"); pg.wait_for_timeout(1500)
        ver(re.match(r"Cotización N° \d+ guardada: 12 unidades de .+, total Bs ", pg.text_content("#vv-p-msg")) is not None, f"{w}: «Guardar cotización» «{pg.text_content('#vv-p-msg')[:60]}»")
        pg.fill("#vv-correo", "mal"); pg.click("#vv-enviar"); pg.wait_for_timeout(300)
        ver(pg.text_content("#vv-correo-err").startswith("Revisa el correo"), f"{w}: un correo mal escrito se avisa")
        pg.fill("#vv-correo", "compras@tallerprueba.com"); pg.click("#vv-enviar"); pg.wait_for_timeout(1500)
        env = pg.text_content("#vv-enviado") or ""
        ver(pg.is_visible("#vv-enviado") and "Envío de demostración" in env and "compras@tallerprueba.com" in env, f"{w}: «Enviar por correo» muestra el correo de demostración")
        if out: pg.screenshot(path=f"{out}/cotizar_panel_{w}.png")
        pg.click("#vv-panel [data-cerrar]"); pg.wait_for_timeout(500)
        # Cotizaciones: filtros y «Marcar como venta».
        pg.wait_for_timeout(800)
        fil = pg.eval_on_selector_all("#vv-fil button", "b => b.map(x => x.textContent)")
        ver(len(fil) == 3 and fil[0].startswith("Todas (") and fil[1].startswith("Sin vender (") and fil[2].startswith("Vendidas ("), f"{w}: filtros {fil}")
        ver(re.match(r"\d+ cotizaci(ón|ones): ", pg.text_content("#vv-cot-frase")) is not None, f"{w}: frase de la lista «{pg.text_content('#vv-cot-frase')}»")
        pg.click("#vv-fil [data-fil=sin_vender]"); pg.wait_for_timeout(300)
        b = pg.locator("#t-cz button[data-venta] >> nth=0"); num = b.get_attribute("data-venta")
        b.click(); pg.wait_for_timeout(500)
        ver(pg.is_visible("#vt-dlg") and "Stock en el almacén" in pg.text_content("#vt-cuerpo"), f"{w}: «Marcar como venta» pide confirmación")
        pg.click("#vt-ok"); pg.wait_for_timeout(2500)
        ver(pg.text_content("#cz-msg").startswith(f"Venta registrada: la cotización N° {num}"), f"{w}: venta registrada «{pg.text_content('#cz-msg')[:50]}»")
        pg.click("#vv-fil [data-fil=vendidas]"); pg.wait_for_timeout(300)
        ver(any(t.strip() == num for t in pg.eval_on_selector_all("#t-cz tbody td:first-child", "t => t.map(x => x.textContent)")), f"{w}: la N° {num} aparece en «Vendidas»")
        if out:
            pg.goto(B + "/empresa#cotizar"); pg.wait_for_timeout(1500)
            pg.screenshot(path=f"{out}/cotizar_{w}.png", full_page=True)
        # Agregar repuesto y Agregar cliente: validación en línea.
        pg.click("#vv-add-rep"); pg.wait_for_timeout(500)
        pg.fill("#cg-costo", "0"); pg.locator("#cg-costo").blur(); pg.wait_for_timeout(200)
        ver(pg.text_content("#cg-costo-err") == "Escribe un costo mayor que cero." and pg.get_attribute("#cg-costo", "aria-invalid") == "true", f"{w}: «Agregar repuesto» valida en línea")
        pg.click("#f-nuevo-rep button[type=submit]"); pg.wait_for_timeout(300)
        ver(pg.text_content("#cg-rep-msg") == "Revisa los datos marcados." and pg.text_content("#cg-nom-err") == "Escribe el nombre del repuesto.", f"{w}: sin datos no se guarda")
        pg.click("#vv-rep-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        pg.click("#vv-add-cli"); pg.wait_for_timeout(500)
        ver(pg.is_visible("#vv-cli-dlg") and nom in pg.text_content("#t-cg-cli"), f"{w}: «Agregar cliente» lista los registrados")
        pg.click("#vv-cli-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        ver(re.search(r"Dólar oficial del \d{1,2} de \w+ de \d{4}: Bs \d+,\d\d\.", pg.text_content("#vv-pie")) is not None, f"{w}: pie con fechas")
        chicos = pg.evaluate("""() => [...document.querySelectorAll('#v-vender button:not(.info), #v-vender summary, #vv-q, #vv-panel button, #vv-cant')]
          .filter(e => e.getClientRects().length && e.getBoundingClientRect().height < 43.5).map(e => e.id || e.className || e.textContent.trim().slice(0, 20))""")
        ver(not chicos, f"{w}: 44 px o más {chicos}")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
