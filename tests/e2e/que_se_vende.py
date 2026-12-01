"""«¿Qué se vende más?» (Piezta fase 7) a 1440 y 390 px.

- #rotacion, #temporadas y #predicciones llevan a la pregunta.
- La frase «N repuestos no pueden faltar: dejan el X % de tus ventas.» coincide con la tarjeta «Imprescindibles».
- Barra apilada y columnas con role="img" y aria-label con valores; tres grupos que muestran sus repuestos al tocarlos;
  «Se están acumulando» con enlace a #almacen.
- Doce columnas, la temporada alta destacada, «… se vende X % más que un mes normal» y la nota de carparts.
- Próximo mes: chips «Muy probable», «Posible» y «Poco probable», sin porcentaje a la vista; el porcentaje está en la «i».
  «Ver los 30» los muestra todos. Cada uno con una acción.
- «Ver detalle en tablas» abre las tres tablas; el pie lleva la fecha de los datos y del dólar.
- 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/que_se_vende.py <url base> [carpeta de capturas]."""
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
        pg.goto(B + "/empresa"); pg.wait_for_timeout(700)
        pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        for vieja in ("rotacion", "temporadas", "predicciones"):
            pg.goto(B + "/empresa#" + vieja); pg.wait_for_timeout(700)
            ver(pg.evaluate("location.hash") == "#que-se-vende" and pg.is_visible("#v-vende") and not pg.is_visible("#v-" + vieja), f"{w}: #{vieja} lleva a la pregunta")
        frase = pg.text_content("#h1-vd")
        m = re.fullmatch(r"(\d+) repuestos? no pueden? faltar: dejan? el (\d+ %) de tus ventas\.", frase)
        ver(m is not None, f"{w}: frase «{frase}»")
        grupos = pg.eval_on_selector_all(".vd-clase summary", "s => s.map(x => x.innerText.replace(/\\s+/g, ' ').trim())")
        ver(len(grupos) == 3 and grupos[0].startswith("Imprescindibles") and grupos[1].startswith("Importantes") and grupos[2].startswith("Ocasionales"), f"{w}: tres grupos {grupos}")
        ver(m is not None and f"{m.group(1)} repuestos · {m.group(2)} de tus ventas" in grupos[0], f"{w}: la frase coincide con «Imprescindibles»")
        pg.click(".vd-clase >> nth=0 >> summary"); pg.wait_for_timeout(200)
        n = pg.locator(".vd-clase >> nth=0 >> li").count()
        ver(m is not None and n == int(m.group(1)), f"{w}: tocar «Imprescindibles» muestra sus {n} repuestos")
        acu = pg.text_content("#vd-acu")
        ver(re.search(r"\d+ repuestos? se est[áa]n? acumulando: hay Bs [\d.]+ parados", acu) is not None and pg.get_attribute("#vd-acu a", "href") == "#almacen", f"{w}: acumulando con enlace al almacén")
        imgs = pg.eval_on_selector_all('#v-vende [role="img"]', "es => es.map(e => e.getAttribute('aria-label'))")
        ver(len(imgs) == 2 and all(re.search(r"\d", x or "") for x in imgs), f"{w}: barra y columnas con aria-label con valores")
        cols = pg.evaluate("[document.querySelectorAll('#vd-meses rect').length, document.querySelectorAll('#vd-meses rect.alto').length]")
        ver(cols[0] == 12 and 0 < cols[1] < 12, f"{w}: 12 meses y la temporada alta destacada {cols}")
        ver(re.fullmatch(r"\w+ se vende \d+ % más que un mes normal\.", pg.text_content("#vd-mes-frase")) is not None and "carparts" in pg.text_content("#vd-mes-nota"), f"{w}: frase de temporada y nota")
        chips = pg.eval_on_selector_all(".vd-chip", "c => c.map(x => x.textContent)")
        ver(len(chips) == 10 and set(chips) <= {"Muy probable", "Posible", "Poco probable"}, f"{w}: chips sin porcentaje ({len(chips)})")
        ver(not re.search(r"\d+ ?%", pg.text_content("#vd-pred")), f"{w}: ningún porcentaje a la vista en la lista")
        # La «i» se cierra al desplazar la página: primero se la trae a la vista y después se toca.
        pg.locator("#vd-pred li >> nth=0 >> .info").scroll_into_view_if_needed(); pg.wait_for_timeout(400)
        pg.click("#vd-pred li >> nth=0 >> .info"); pg.wait_for_timeout(150)
        pop = pg.evaluate("(() => { const e = document.getElementById('info-pop'); return e && !e.hidden ? e.textContent : ''; })()")
        ver(re.search(r"En \d+ de cada 100 casos como este", pop) is not None, f"{w}: la «i» muestra el «de cada 100» «{pop}»")
        pg.keyboard.press("Escape")
        acciones = pg.eval_on_selector_all("#vd-pred li p", "ps => ps.map(p => p.textContent)")
        ver(all(len(a) > 5 for a in acciones), f"{w}: cada repuesto con su acción")
        # Los totales salen de la pantalla: en el portal publicado puede haber repuestos registrados además de los 30.
        total = int(re.search(r"\d+", pg.text_content("#b-vd-pr")).group(0))
        en_grupos = sum(int(re.search(r"(\d+) repuestos?", g).group(1)) for g in grupos)
        pg.click("#b-vd-pr"); pg.wait_for_timeout(300)
        ver(pg.locator("#vd-pred li").count() == total, f"{w}: «Ver los {total}» los muestra todos")
        pg.click("#vd-detalle > summary"); pg.wait_for_timeout(300)
        filas = [pg.locator(f"#{t} tbody tr").count() for t in ("t-vd-rep", "t-vd-mes", "t-vd-pr")]
        ver(filas[0] >= en_grupos and filas[1] == 12 and filas[2] == total, f"{w}: las tres tablas del detalle {filas}")
        ver(re.search(r"Ventas hasta \w+ de \d{4}.*Dólar oficial del \d{1,2} de \w+ de \d{4}: Bs \d+,\d\d\.", pg.text_content("#vd-pie")) is not None, f"{w}: pie con fechas")
        chicos = pg.evaluate("""() => [...document.querySelectorAll('#v-vende .vd-clase > summary, #vd-acu a, #b-vd-pr, #vd-detalle > summary')]
          .filter(e => e.getBoundingClientRect().height < 44).map(e => e.id || e.className || e.tagName)""")
        ver(not chicos, f"{w}: 44 px o más {chicos}")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        if out:
            pg.goto(B + "/empresa#que-se-vende"); pg.wait_for_timeout(900)
            pg.screenshot(path=f"{out}/que_se_vende_{w}.png", full_page=True)
        pg.click("#vd-acu a"); pg.wait_for_timeout(800)
        ver(pg.evaluate("location.hash") == "#almacen", f"{w}: «Ver en el almacén» lleva a #almacen")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
