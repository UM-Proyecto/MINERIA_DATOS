"""«¿Quién me compra?» (Piezta fase 8) a 1440 y 390 px.

- #clientes lleva a la pregunta.
- La frase «La mitad de tus ventas viene de N clientes.» y debajo el % de los mejores; la nota de demostración.
- Dona por tipo de cliente con role="img" y aria-label con valores.
- «Tus 5 mejores clientes»: barras con aria-label, chip «Compra más / Compra menos / Igual» con su «i», última compra.
- «Clientes que compran menos»: «Llámale: …» en cada uno.
- Tocar un cliente abre el panel lateral con sus compras por trimestre (SVG con aria-label) y sus 3 repuestos; se
  cierra con «Cerrar».
- Pie con la fecha de los datos y del dólar; 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/quien_me_compra.py <url base> [carpeta de capturas]."""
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
        pg.goto(B + "/empresa#clientes"); pg.wait_for_timeout(900)
        ver(pg.evaluate("location.hash") == "#quien-me-compra" and pg.is_visible("#v-compra") and not pg.is_visible("#v-clientes"), f"{w}: #clientes lleva a la pregunta")
        ver(re.fullmatch(r"La mitad de tus ventas viene de \d+ clientes?\.", pg.text_content("#h1-qm")) is not None, f"{w}: frase «{pg.text_content('#h1-qm')}»")
        ver(re.fullmatch(r"Tus \d+ mejores clientes dejan el \d+ % de lo vendido desde \w+ de \d{4}\.", pg.text_content("#qm-sub")) is not None, f"{w}: debajo, el % de los mejores")
        ver("demostración" in pg.text_content("#qm-nota") and pg.is_visible("#qm-nota"), f"{w}: nota de clientes de demostración")
        dona = pg.get_attribute("#qm-dona svg", "aria-label") or ""
        ver(re.search(r"Talleres mecánicos [\d,]+ %", dona) is not None and pg.get_attribute("#qm-dona svg", "role") == "img", f"{w}: dona por tipo «{dona}»")
        top = pg.eval_on_selector_all("#qm-top li", """ls => ls.map(l => ({chip: l.querySelector('.qm-chip').textContent, aria: l.querySelector('svg[role=img]').getAttribute('aria-label'),
          ult: l.querySelector('small').textContent}))""")
        ver(len(top) == 5 and all(x["chip"] in ("Compra más", "Compra menos", "Igual", "Cliente nuevo", "Sin compras") for x in top), f"{w}: 5 mejores con chip {[x['chip'] for x in top]}")
        ver(all(re.search(r": Bs [\d.]+$", x["aria"]) and x["ult"].startswith("Última compra: ") for x in top), f"{w}: barras con aria-label y última compra")
        bajan = pg.eval_on_selector_all("#qm-baja li p", "ps => ps.map(p => p.textContent)")
        ver(len(bajan) > 0 and all(re.fullmatch(r"Llámale: (compró \d+ % menos que antes|no te compró nada en los últimos \d+ meses)\.", b) for b in bajan), f"{w}: «Llámale…» en {len(bajan)} clientes")
        if out: pg.screenshot(path=f"{out}/quien_me_compra_{w}.png", full_page=True)
        # Panel lateral.
        nombre = pg.text_content("#qm-top .qm-cli >> nth=0")
        pg.click("#qm-top .qm-cli >> nth=0"); pg.wait_for_timeout(600)
        ver(pg.is_visible("#qm-panel") and pg.text_content("#qm-panel-tit") == nombre, f"{w}: tocar {nombre} abre su panel")
        tri = pg.get_attribute("#qm-panel svg.qm-tri", "aria-label") or ""
        ver(tri.startswith(f"Compras por trimestre de {nombre}") and pg.locator("#qm-panel svg.qm-tri rect").count() > 4, f"{w}: compras por trimestre")
        ver(pg.locator("#qm-panel .qm-rep li").count() == 3, f"{w}: sus 3 repuestos más comprados")
        if out: pg.screenshot(path=f"{out}/quien_me_compra_{w}_panel.png")
        pg.click("#qm-panel [data-cerrar]"); pg.wait_for_timeout(500)
        ver(not pg.is_visible("#qm-panel"), f"{w}: «Cerrar» cierra el panel")
        pg.click("#qm-baja .qm-cli >> nth=0"); pg.wait_for_timeout(600)
        ver(pg.is_visible("#qm-panel"), f"{w}: un cliente que compra menos también abre su panel")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
        ver(re.search(r"Ventas hasta \w+ de \d{4}.*Dólar oficial del \d{1,2} de \w+ de \d{4}: Bs \d+,\d\d\.", pg.text_content("#qm-pie")) is not None, f"{w}: pie con fechas")
        chicos = pg.evaluate("() => [...document.querySelectorAll('#v-compra .qm-cli')].filter(e => e.getBoundingClientRect().height < 44).length")
        ver(chicos == 0, f"{w}: clientes tocables de 44 px o más ({chicos} chicos)")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
