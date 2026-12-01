"""«Cómo funciona por dentro» (Piezta fase 9) a 1440 y 390 px.

- #mineria lleva a la pantalla; ocho secciones y un anexo, cada técnica con «Qué pregunta responde», «Fórmula»,
  «Ejemplo con un repuesto real» y «Dónde se usa en Piezta».
- El índice fijo salta a cada sección y la marca como actual; en el escritorio sigue a la vista al bajar.
- La tabla de Monte Carlo se completa sola (puntaje, dólar de quiebre y sensibilidad).
- Regresión logística: tabla de términos con la probabilidad igual a la del portal, dos matrices de confusión y el
  gráfico de calibración con role="img" y aria-label con valores.
- La tabla de diferencias de la regla de reposición tiene REP-0022, REP-0023, REP-0029 y REP-0030.
- «Ver la pantalla técnica completa» abre dentro de la sección la pantalla de antes (el simulador en Monte Carlo) y
  al salir de la pantalla vuelve a su lugar.
- 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/como_funciona.py <url base> [carpeta de capturas]."""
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
        pg.goto(B + "/empresa#mineria"); pg.wait_for_timeout(1200)
        ver(pg.evaluate("location.hash") == "#como-funciona" and pg.is_visible("#v-mineria"), f"{w}: #mineria lleva a la pantalla")
        secs = pg.eval_on_selector_all(".cf-sec", "ss => ss.map(s => s.id)")
        ver(secs == ["cf-datos", "cf-clasif", "cf-pron", "cf-repo", "cf-mc", "cf-logit", "cf-calidad", "cf-demanda", "cf-ing"], f"{w}: ocho secciones y el anexo")
        cuatro = pg.eval_on_selector_all(".cf-sec .cf-4", "ds => ds.map(d => [...d.querySelectorAll('dt')].map(x => x.textContent).join('|'))")
        ver(len(cuatro) == 8 and all(c == "Qué pregunta responde|Fórmula|Ejemplo con un repuesto real|Dónde se usa en Piezta" for c in cuatro), f"{w}: cada técnica con sus cuatro partes")
        pg.wait_for_function("document.querySelector('#cf-mc-ej table') !== null", timeout=20000)
        mc = pg.eval_on_selector_all("#cf-mc-ej tbody tr", "rs => rs.length")
        ver(mc == 4 and "Dólar de quiebre" in pg.text_content("#cf-mc-ej") and "Sensibilidad" in pg.text_content("#cf-mc-ej"), f"{w}: Monte Carlo con puntaje, quiebre y sensibilidad")
        repo = pg.eval_on_selector_all("#cf-repo tbody .ayuda", "s => s.map(x => x.textContent)")
        ver(repo == ["REP-0022", "REP-0023", "REP-0029", "REP-0030"], f"{w}: tabla de diferencias {repo}")
        logit = pg.text_content("#cf-logit")
        m = re.search(r"= ([\d,]+ %) \(el portal muestra ([\d,]+ %)\)", logit)
        ver(m is not None and abs(float(m.group(1)[:-2].replace(",", ".")) - float(m.group(2)[:-2].replace(",", "."))) <= 0.11, f"{w}: la probabilidad calculada coincide con la del portal {m.groups() if m else ''}")
        ver(pg.locator("#cf-logit .cf-mat").count() == 2, f"{w}: dos matrices de confusión")
        cal = pg.get_attribute("#cf-logit svg.cf-cal", "aria-label") or ""
        ver(pg.get_attribute("#cf-logit svg.cf-cal", "role") == "img" and re.search(r"el modelo dijo [\d,]+ % y se vendió [\d,]+ %", cal) is not None, f"{w}: calibración con aria-label")
        ver(re.search(r"\d+ pruebas automáticas en \d+ archivos", pg.text_content("#cf-calidad")) is not None, f"{w}: calidad con el conteo de pruebas")
        # Índice
        pg.click('#cf-indice [data-cf="logit"]'); pg.wait_for_timeout(1200)
        top = pg.evaluate("Math.round(document.getElementById('cf-logit').getBoundingClientRect().top)")
        ver(-5 <= top < 200, f"{w}: el índice lleva a «Regresión logística» ({top})")
        if not mov:
            ver(pg.get_attribute('#cf-indice [data-cf="logit"]', "aria-current") == "true", f"{w}: el índice marca la sección actual")
            ver(-5 <= pg.evaluate("Math.round(document.querySelector('.cf-indice').getBoundingClientRect().top)") < 40, f"{w}: el índice sigue a la vista")
        if out: pg.screenshot(path=f"{out}/como_funciona_{w}_logit.png")
        # Pantalla técnica de antes dentro de Monte Carlo
        pg.click('#cf-mc details.cf-mas > summary'); pg.wait_for_timeout(1500)
        ver(pg.evaluate("!!document.querySelector('#cf-mc .cf-prest #v-simulador') && !document.getElementById('v-simulador').hidden"), f"{w}: «Ver la pantalla técnica completa» abre el simulador dentro de la sección")
        pg.goto(B + "/empresa#comprar"); pg.wait_for_timeout(800)
        ver(pg.evaluate("!document.querySelector('#v-mineria #v-simulador') && document.getElementById('v-simulador').hidden"), f"{w}: al salir, el simulador vuelve a su lugar")
        pg.goto(B + "/empresa#como-funciona"); pg.wait_for_timeout(1500)
        chicos = pg.evaluate("() => [...document.querySelectorAll('#cf-indice button, #v-mineria details.cf-mas > summary')].filter(e => e.getBoundingClientRect().height < 44).length")
        ver(chicos == 0, f"{w}: índice y plegables de 44 px o más ({chicos} chicos)")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        ver(re.search(r"Dólar oficial del \d{1,2} de \w+ de \d{4}: Bs \d+,\d\d\.", pg.text_content("#cf-pie")) is not None, f"{w}: pie con fechas")
        if out: pg.screenshot(path=f"{out}/como_funciona_{w}.png", full_page=True)
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
