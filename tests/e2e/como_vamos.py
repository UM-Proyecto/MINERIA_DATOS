"""«¿Cómo vamos?» (Piezta fase 5) a 1440 y 390 px: la frase de arriba, el control «Últimos 12 meses / Desde 2022»
que cambia todas las cifras, las tres tarjetas («Para comprar hoy» lleva a #comprar), las ventas de cada mes con el
mes más alto marcado, la temporada, la dona y las barras con «Ver los 8 tipos», «Ver detalle en tablas» y el pie con
la fecha de los datos y del dólar. Gráficos con role="img" y aria-label; botones de 44 px o más; sin desborde ni
errores. Uso: python tests/e2e/como_vamos.py <url base> [carpeta de capturas]."""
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


def estado(pg):
    return pg.evaluate("""() => ({frase: document.getElementById('h1-db').textContent,
      tarjetas: document.getElementById('cv-tarjetas').innerText, mes: document.getElementById('cv-mes-tit').firstChild.textContent, piezas: document.querySelector('#cv-tarjetas .cv-t-v').textContent,
      barras: document.querySelectorAll('#cv-mes-graf rect:not(.curso)').length, altos: document.querySelectorAll('#cv-mes-graf rect.alto').length,
    curso: document.querySelectorAll('#cv-mes-graf rect.curso').length, curso_txt: (document.querySelector('#cv-mes-graf text.curso') || {}).textContent || '',
    curso_nota: document.getElementById('cv-curso').hidden ? '' : document.getElementById('cv-curso').textContent,
      dona: document.querySelector('#cv-cli svg').getAttribute('aria-label'), tipos: document.querySelector('#cv-tip ul').getAttribute('aria-label'),
      cabComun: !document.getElementById('preg-cab').hidden})""")


with sync_playwright() as p:
    br = p.chromium.launch()
    sin_escrituras(br, B)   # contra el sitio publicado, la página no puede escribir nada
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/empresa"); pg.wait_for_timeout(700)
        pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        ver(pg.evaluate("location.hash") == "#como-vamos", f"{w}: al entrar abre «¿Cómo vamos?»")
        a = estado(pg)
        ver(re.fullmatch(r"En los últimos 12 meses completos vendiste Bs [\d.]+, un \d+ % (más|menos) que en los 12 anteriores\.", a["frase"]) is not None, f"{w}: frase de arriba «{a['frase']}»")
        ver(not a["cabComun"], f"{w}: la pregunta no repite la cabecera común")
        ver(a["barras"] == 12 and a["altos"] == 1, f"{w}: 12 columnas completas y una sola destacada ({a['barras']}, {a['altos']})")
        # Mes en curso (si hay ventas este mes): una columna más, con otro tono, «(en curso)» y su nota; no es la destacada.
        ver(a["curso"] == 0 and not a["curso_nota"] or a["curso"] == 1 and a["curso_txt"] == "(en curso)" and " va en curso (Bs " in a["curso_nota"],
            f"{w}: mes en curso aparte ({a['curso']}, «{a['curso_txt']}», «{a['curso_nota']}»)")
        ver(a["mes"].endswith("fue tu mejor mes"), f"{w}: título de los meses «{a['mes']}»")
        ver("Piezas vendidas" in a["tarjetas"] and "Para comprar hoy" in a["tarjetas"] and "Dinero parado en el almacén" in a["tarjetas"], f"{w}: tres tarjetas")
        ver(pg.is_visible("#cv-temporada") and "más que en un mes normal" in pg.text_content("#cv-temporada"), f"{w}: aviso de temporada")
        pie = pg.text_content("#cv-pie")
        ver(re.search(r"Ventas hasta \w+ de \d{4}.*Dólar oficial del \d{1,2} de \w+ de \d{4}: Bs \d+,\d\d\.", pie) is not None, f"{w}: pie con fechas «{pie}»")
        etiquetas = pg.eval_on_selector_all('#v-dashboard [role="img"]', "es => es.map(e => e.getAttribute('aria-label'))")
        ver(len(etiquetas) == 3 and all(re.search(r"\d", x or "") for x in etiquetas), f"{w}: 3 gráficos con aria-label con valores")
        if out: pg.screenshot(path=f"{out}/como_vamos_{w}.png", full_page=True)
        # Período «Desde 2022»: cambian la frase, las piezas, las columnas, la dona y las barras.
        pg.click('#cv-per button:not([aria-pressed="true"])'); pg.wait_for_timeout(400)
        t = estado(pg)
        ver(t["frase"].startswith("Desde ") and t["frase"] != a["frase"], f"{w}: «Desde 2022» cambia la frase «{t['frase']}»")
        ver(t["barras"] > 12 and t["dona"] != a["dona"] and t["tipos"] != a["tipos"], f"{w}: cambian columnas, dona y barras")
        ver(t["piezas"] != a["piezas"], f"{w}: cambian las piezas vendidas ({a['piezas']} → {t['piezas']})")
        ver(pg.get_attribute('#cv-per [aria-pressed="true"]', "data-per") == "todo", f"{w}: el botón elegido queda marcado")
        if out: pg.screenshot(path=f"{out}/como_vamos_{w}_desde.png", full_page=True)
        # «Ver los 8 tipos»
        pg.click("#b-cv-tip"); pg.wait_for_timeout(300)
        n = pg.locator("#cv-tip li").count()
        ver(n == 8 and pg.get_attribute("#b-cv-tip", "aria-expanded") == "true", f"{w}: «Ver los 8 tipos» muestra {n}")
        # Tamaños: botones, enlace y resumen de 44 px o más; sin desborde.
        chicos = pg.evaluate("""() => [...document.querySelectorAll('#cv-per button, #b-cv-tip, #cv-tarjetas a, #v-dashboard .cv-detalle > summary')]
          .filter(e => e.getBoundingClientRect().height < 44).map(e => e.textContent.trim())""")
        ver(not chicos, f"{w}: botones de 44 px o más {chicos}")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        # Detalle en tablas
        pg.click(".cv-detalle > summary"); pg.wait_for_timeout(300)
        filas = pg.locator("#t-db-mes tbody tr").count()
        ver(filas > 12 and pg.is_visible("#t-db-anio") and pg.is_visible("#t-db-rep"), f"{w}: «Ver detalle en tablas» abre las tablas ({filas} meses)")
        # «Ver cuáles» lleva a «¿Qué tengo que comprar?»
        pg.click("#cv-tarjetas a"); pg.wait_for_timeout(800)
        ver(pg.evaluate("location.hash") == "#comprar", f"{w}: «Ver cuáles» lleva a #comprar")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
