"""Piezta tienda: catálogo, ficha, buscador, WhatsApp y «¿No encuentras tu auto o el repuesto?», a 1440 y 390 px, en el
portal local (envía una solicitud: no correr contra el sitio publicado).

- Tarjetas: foto sobre el color de su categoría con la etiqueta, qué es en una línea, stock en palabras y color, precio,
  WhatsApp y «Agregar». Con un auto elegido: sello «Le sirve a tu …» o «Confírmalo con nosotros», y el título «Para tu …».
- Filtros como botones: «Hay en almacén» deja solo los que tienen stock y «Menor precio» los ordena.
- La ficha sale de la tarjeta: qué es, cuándo cambiarlo, autos compatibles (de demostración), descuentos y disponibilidad.
- El buscador perdona tildes y errores («bujia», «filtro aseite»); si no hay nada: «No encontramos ‘…’» con las tres salidas.
- WhatsApp sin número real: muestra el mensaje ya escrito y avisa que es de demostración.
- «Mi auto no está en la lista» muestra todo el catálogo con un aviso; nunca queda una página vacía.
- «Pídenos el repuesto» valida en línea y, con los datos, responde «Te escribimos en 24 horas».
- 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/tienda_catalogo.py <url base> [carpeta de capturas]."""
import re
import sys
from urllib.parse import unquote
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seguro import portal_local  # noqa: E402  (antes de Playwright: sin portal local no abre nada)
B, out = portal_local()
from playwright.sync_api import sync_playwright

malos = []


def ver(ok, msg):
    print("OK   " if ok else "FALLA", msg)
    if not ok: malos.append(msg)


def ir_catalogo(pg):
    pg.evaluate("document.getElementById('catalogo').scrollIntoView()"); pg.wait_for_timeout(300)


with sync_playwright() as p:
    br = p.chromium.launch()
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(B + "/", wait_until="networkidle"); pg.wait_for_timeout(800)
        # Tarjetas, sin auto elegido: sin sello.
        t0 = pg.locator("#fichas .fi >> nth=0")
        txt = t0.inner_text()
        ver(t0.locator(".fi-cat").count() == 1 and t0.locator(".d1").count() == 1 and re.search(r"(Hay \d+ en almacén|Queda|Quedan|Agotado)", txt)
            and re.search(r"Bs [\d.]+,\d\d", txt) and "WhatsApp" in txt and "Agregar" in txt and t0.locator(".sello").count() == 0, f"{w}: partes de la tarjeta")
        fondo = pg.evaluate("getComputedStyle(document.querySelector('#fichas .fi .fi-foto')).backgroundColor")
        ver(fondo not in ("rgba(0, 0, 0, 0)", "rgb(255, 255, 255)"), f"{w}: la foto va sobre el color de su categoría ({fondo})")
        ver(len(pg.text_content("#fichas .fi >> nth=0 >> .d1").split(". ")) == 1, f"{w}: qué es, en una línea")
        # Filtros como botones.
        n = pg.locator("#fichas .fi").count()
        pg.click("#ca-vista [data-vista=stock]"); pg.wait_for_timeout(300)
        tonos = pg.eval_on_selector_all("#fichas .st", "s => s.map(x => x.className)")
        ver(pg.get_attribute("#ca-vista [data-vista=stock]", "aria-pressed") == "true" and all("no" not in x.split() for x in tonos), f"{w}: «Hay en almacén»")
        pg.click("#ca-vista [data-vista=precio]"); pg.wait_for_timeout(300)
        precios = [float(x.replace("Bs ", "").replace(".", "").replace(",", ".")) for x in pg.eval_on_selector_all("#fichas .pr", "p => p.map(x => x.firstChild.textContent.trim())")]
        ver(precios == sorted(precios) and len(precios) == n, f"{w}: «Menor precio» los ordena")
        pg.click("#ca-vista [data-vista=todos]"); pg.wait_for_timeout(300)
        # Ficha.
        ir_catalogo(pg)
        pg.click("#fichas .fi >> nth=0 >> .fi-n"); pg.wait_for_timeout(600)
        f = pg.inner_text("#ficha-c")
        ver(pg.is_visible("#ficha-dlg") and all(s in f for s in ("Qué es", "Cuándo cambiarlo", "Autos compatibles", "de demostración", "Descuentos por cantidad", "Desde 10 unidades"))
            and re.search(r"(Hay|Queda|Quedan|Agotado)", f), f"{w}: la ficha tiene todo")
        if out and w == 1440: pg.screenshot(path=f"{out}/tienda_ficha_{w}.jpg", type="jpeg", quality=80)
        n0 = int(pg.text_content("#micot-n"))
        pg.click("#ficha-dlg [data-agregar]"); pg.wait_for_timeout(900)
        ver(int(pg.text_content("#micot-n")) == n0 + 1, f"{w}: «Agregar» desde la ficha")
        pg.click("#ficha-dlg [data-wa]"); pg.wait_for_timeout(500)
        msg = pg.text_content("#wa-msg")
        ver(pg.is_visible("#wa-dlg") and msg.startswith("Hola Piezta, busco ") and msg.endswith("para mi auto. ¿Lo tienen?") and "[Número de WhatsApp]" in pg.inner_text("#wa-dlg")
            and unquote(pg.get_attribute("#wa-ir", "href").split("?text=")[1]) == msg, f"{w}: WhatsApp de demostración con el mensaje «{msg[:40]}…»")
        pg.click("#wa-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        if pg.is_visible("#ficha-dlg"): pg.click("#ficha-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        # Buscador que perdona.
        for q, palabra in (("bujia", "Bujía"), ("BUJÍA", "Bujía"), ("filtro aseite", "Filtro de aceite"), ("pastilla", "Pastillas")):
            pg.fill("#ca-q", q); pg.wait_for_timeout(400)
            nombres = pg.eval_on_selector_all("#fichas .fi-n", "b => b.map(x => x.textContent)")
            ver(nombres and all(palabra in x for x in nombres), f"{w}: «{q}» encuentra {len(nombres)}")
        pg.fill("#ca-q", "zzzz"); pg.wait_for_timeout(400)
        v = pg.inner_text("#fichas")
        ver("No encontramos ‘zzzz’" in v and pg.locator("#fichas [data-pedir]").count() == 1 and pg.locator("#fichas [data-wa]").count() == 1 and pg.locator("#fichas [data-todos]").count() == 1,
            f"{w}: sin resultados, «No encontramos» con las tres salidas")
        if out: pg.screenshot(path=f"{out}/tienda_no_encontramos_{w}.jpg", type="jpeg", quality=80)
        # «Pídenos el repuesto»: valida en línea y guarda.
        pg.click("#fichas [data-pedir]"); pg.wait_for_timeout(500)
        ver(pg.is_visible("#sol-dlg") and pg.input_value("#sol-rep") == "zzzz", f"{w}: «Pídenos el repuesto» trae lo que buscabas")
        pg.fill("#sol-auto", ""); pg.click("#sol-enviar"); pg.wait_for_timeout(300)
        ver(pg.text_content("#sol-auto-err") == "Escribe la marca, el modelo y el año de tu auto." and pg.text_content("#sol-correo-err") == "Escribe tu correo para avisarte.", f"{w}: sin datos avisa campo por campo")
        pg.fill("#sol-correo", "ana@taller"); pg.locator("#sol-correo").blur(); pg.wait_for_timeout(200)
        ver(pg.text_content("#sol-correo-err").startswith("Revisa el correo"), f"{w}: el correo se revisa al salir del campo")
        pg.fill("#sol-auto", f"Toyota Corolla 2015 ({w})"); pg.fill("#sol-rep", "Filtro de aire"); pg.fill("#sol-correo", "ana@taller.com")
        ver(pg.text_content("#sol-correo-err") == "", f"{w}: al corregir, el aviso se va")
        pg.click("#sol-enviar"); pg.wait_for_timeout(1500)
        ver(pg.is_visible("#sol-ok") and "Te escribimos en 24 horas" in pg.inner_text("#sol-ok"), f"{w}: «Te escribimos en 24 horas»")
        if out: pg.screenshot(path=f"{out}/tienda_pidenos_{w}.jpg", type="jpeg", quality=80)
        pg.click("#sol-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        pg.click("#fichas [data-todos]"); pg.wait_for_timeout(500)
        ver(pg.locator("#fichas .fi").count() == n and pg.input_value("#ca-q") == "", f"{w}: «Ver todos los repuestos»")
        # Con un auto elegido: sellos y título.
        pg.evaluate("document.getElementById('inicio').scrollIntoView()")
        pg.select_option("#ma-ma", "TOYOTA"); pg.wait_for_timeout(100)
        mo = pg.eval_on_selector("#ma-mo", "s => s.options[1].value"); pg.select_option("#ma-mo", mo); pg.click("#ma-ver"); pg.wait_for_timeout(900)
        ver(pg.text_content("#ca-tit") == f"Para tu TOYOTA {mo}" and all(x == f"Le sirve a tu {mo}" for x in pg.eval_on_selector_all("#fichas .sello", "s => s.map(x => x.textContent)")),
            f"{w}: «Para tu TOYOTA {mo}» y todos «Le sirve a tu {mo}»")
        pg.click("#ca-limpiar"); pg.wait_for_timeout(400)
        sellos = pg.eval_on_selector_all("#fichas .sello", "s => s.map(x => x.className + '|' + x.textContent)")
        ver(len(sellos) == n and {s.split("|")[1] for s in sellos} == {f"Le sirve a tu {mo}", "Confírmalo con nosotros"}
            and all(("si" in s.split("|")[0]) == s.endswith(mo) for s in sellos), f"{w}: sin filtro, sellos verdes y ámbar según el auto")
        if out:
            ir_catalogo(pg); pg.screenshot(path=f"{out}/tienda_catalogo_{w}.jpg", type="jpeg", quality=80)
        pg.click("#fichas [data-wa] >> nth=0"); pg.wait_for_timeout(500)
        ver(pg.text_content("#wa-msg").endswith(f"para mi TOYOTA {mo}. ¿Lo tienen?"), f"{w}: el mensaje de WhatsApp lleva el auto")
        pg.click("#wa-dlg [data-cerrar]"); pg.wait_for_timeout(400)
        # «Mi auto no está en la lista»: todo el catálogo con un aviso amable.
        pg.select_option("#ca-ma", "__no_esta__"); pg.wait_for_timeout(700)
        ver(pg.locator("#fichas .fi").count() == n and pg.is_visible("#ca-aviso") and "No pasa nada" in pg.text_content("#ca-aviso")
            and pg.text_content("#miauto").strip() == "Elige tu auto" and pg.text_content("#ca-tit") == "Catálogo con precios", f"{w}: «Mi auto no está en la lista» muestra todo con un aviso")
        pg.evaluate("document.getElementById('inicio').scrollIntoView()")
        pg.select_option("#ma-ma", "TOYOTA"); pg.wait_for_timeout(100); pg.select_option("#ma-mo", "__no_esta__"); pg.wait_for_timeout(700)
        ver(pg.locator("#fichas .fi").count() == n and pg.is_visible("#ca-aviso"), f"{w}: también al final de los modelos")
        # Un auto sin repuestos para una categoría: nunca vacío.
        marca = pg.eval_on_selector("#ca-ma", "s => s.options[1].value"); pg.select_option("#ca-ma", marca); pg.wait_for_timeout(300)
        cats = pg.eval_on_selector_all("#ca-r option", "o => o.map(x => x.value).filter(Boolean)")
        vacia = None
        for c in cats:
            pg.select_option("#ca-r", c); pg.wait_for_timeout(200)
            if pg.locator("#fichas .fi").count() == 0: vacia = c; break
        if vacia:
            ver(f"Todavía no tenemos repuestos registrados para tu {marca}" in pg.inner_text("#fichas") and pg.locator("#fichas [data-pedir]").count() == 1, f"{w}: «Todavía no tenemos repuestos registrados para tu {marca}» ({vacia})")
        pg.click("#ca-limpiar"); pg.wait_for_timeout(300)
        # Ayuda al final.
        ver(pg.locator("#ne-b [data-pedir]").count() == 1 and pg.locator("#ne-b [data-wa]").count() == 1 and pg.locator("#ne-b [data-todos]").count() == 1
            and "[Número de WhatsApp]" in pg.inner_text("#no-encuentras"), f"{w}: sección de ayuda con sus tres botones")
        chicos = pg.evaluate("""() => [...document.querySelectorAll('#catalogo button, #catalogo a, #catalogo select, #no-encuentras a, #no-encuentras button')]
          .filter(e => e.getClientRects().length && !e.classList.contains('info') && e.getBoundingClientRect().height < 43.5).map(e => e.id || e.className || e.textContent.trim().slice(0, 20))""")
        ver(not chicos, f"{w}: 44 px o más {chicos}")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
