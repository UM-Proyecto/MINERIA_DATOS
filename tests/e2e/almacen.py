"""E2E de Piezta 3B en el portal local: «¿Qué tengo en el almacén?», pedir, recibir, contar, historial y aviso al vender.

Uso: python tests/e2e/almacen.py <url base> <carpeta de capturas>
Contra un portal local recién levantado (base vacía). Comprueba, en un navegador real:
- la vista muestra la frase, el valor y el estado de Motor.almacen, sin desborde a 1440 y a 390 px, y todos sus botones
  miden al menos 44 px de alto;
- «Pedir ahora» crea el pedido con la cantidad sugerida y sube lo que viene en camino;
- «Recibir mercadería» con «Llegó menos» sube el stock y saca el pedido de «en camino»;
- «Contar el almacén» no deja guardar una diferencia sin motivo, y con motivo deja el ajuste en el historial;
- el aviso aparece al vender solo si la venta cambia el estado del repuesto, y se va solo.
Termina con «FALLAS: ninguna» o con la lista de lo que falló.
"""
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seguro import portal_local  # noqa: E402  (antes de Playwright: sin portal local no abre nada)
B, out = portal_local()
from playwright.sync_api import sync_playwright

falla = []


def ok(cond, que):
    print(("OK    " if cond else "FALLA ") + que)
    if not cond:
        falla.append(que)


def entrar(pg):
    pg.goto(B + "/empresa#entrar", wait_until="networkidle"); pg.wait_for_timeout(500)
    pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)


def ir(pg, vista):
    pg.goto(B + "/empresa#" + vista); pg.wait_for_timeout(1200)


def botones_chicos(pg):
    # Los íconos «i» miden 17 px, pero su zona táctil (::after) llega a 44 px: se revisa aparte.
    return pg.evaluate("""[...document.querySelectorAll('#v-almacen button:not(.info)')].filter(b => b.getClientRects().length)
        .filter(b => b.getBoundingClientRect().height < 43.5).map(b => b.textContent.trim().slice(0, 30))""")


with sync_playwright() as p:
    br = p.chromium.launch()
    for w, h in ((1440, 900), (390, 844)):
        movil = w < 500
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=movil, is_mobile=movil)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        entrar(pg); ir(pg, "almacen")
        frase = pg.inner_text("#alm-frase")
        ok(bool(re.match(r"^Tienes [\d.]+ piezas? guardadas? y [\d.]+ en camino\.$", frase)), f"{w}: frase principal ({frase})")
        ok(pg.inner_text("#alm-valor").startswith(("Valen Bs", "Vale Bs")), f"{w}: valor del almacén")
        ok(pg.locator("#alm-prox li").count() >= 1, f"{w}: próximos pedidos")
        ok(pg.locator("#alm-dura .alm-barra-fila").count() == 5, f"{w}: cinco barras de duración")
        ok(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        ok(botones_chicos(pg) == [], f"{w}: botones de al menos 44 px {botones_chicos(pg)}")
        zona = pg.evaluate("(() => { const b = document.querySelector('#v-almacen .info'); const s = getComputedStyle(b, '::after'); return b.getBoundingClientRect().height - 2 * parseFloat(s.top); })()")
        ok(zona >= 44, f"{w}: la zona táctil de los íconos «i» mide {zona:.0f} px")
        pg.screenshot(path=f"{out}/almacen_{w}.png", full_page=True)
        ok(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()

    # Flujos completos en escritorio.
    ctx = br.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    entrar(pg); ir(pg, "almacen")
    camino = lambda: int(re.search(r"y ([\d.]+) en camino", pg.inner_text("#alm-frase")).group(1).replace(".", ""))
    piezas = lambda: int(re.search(r"Tienes ([\d.]+) pieza", pg.inner_text("#alm-frase")).group(1).replace(".", ""))
    c0, p0 = camino(), piezas()
    # Pedir ahora: el primero que se pueda pedir.
    b = pg.locator("[data-pedir]").first
    rep = b.get_attribute("data-pedir")
    b.click(); pg.wait_for_timeout(500)
    cuerpo = pg.inner_text("#alm-ped-cuerpo")
    ok("Cantidad" in cuerpo and "Proveedor" in cuerpo and "Costo final" in cuerpo, "pedir: la confirmación muestra cantidad, proveedor y costo")
    pg.screenshot(path=f"{out}/almacen_pedir.png")
    pg.click("#alm-ped-ok"); pg.wait_for_timeout(1500)
    ok("Pedido PED-" in pg.inner_text("#alm-msg"), "pedir: se crea el pedido")
    cant = int(re.search(r"([\d.]+) unidad", pg.inner_text("#alm-msg")).group(1))
    ok(camino() == c0 + cant, f"pedir: en camino sube de {c0} a {c0 + cant} ({camino()})")
    # Recibir con «Llegó menos».
    pg.click("#alm-recibir"); pg.wait_for_timeout(1200)
    fila = pg.locator("#alm-rec-lista [data-ped]").first
    ok(fila.count() == 1, "recibir: lista los pedidos en camino")
    if cant > 1:
        fila.locator("[data-rec=menos]").click(); fila.locator("input").fill(str(cant - 1)); fila.locator("[data-rec=confirmar]").click()
        llegan = cant - 1
    else:
        fila.locator("[data-rec=completo]").click(); llegan = cant
    pg.wait_for_timeout(1500)
    ok("recibido" in pg.inner_text("#alm-rec-msg"), "recibir: confirma la recepción")
    pg.click("#alm-rec-dlg [data-cerrar]"); pg.wait_for_timeout(400)
    ok(camino() == c0 and piezas() == p0 + llegan, f"recibir: stock +{llegan} y sale de «en camino» ({piezas()}, {camino()})")
    # Contar: un repuesto, con una diferencia; sin motivo no guarda.
    pg.click("#alm-contar"); pg.wait_for_timeout(500)
    pg.locator(f"[data-con={rep}]").check(); pg.click("#alm-con-sig"); pg.wait_for_timeout(300)
    pg.fill(f"#cnt-{rep}", "0"); pg.click("#alm-con-sig"); pg.wait_for_timeout(300)
    ok("el sistema dice" in pg.inner_text("#alm-con-cuerpo"), "contar: muestra la diferencia")
    pg.screenshot(path=f"{out}/almacen_contar.png")
    pg.click("#alm-con-sig"); pg.wait_for_timeout(400)
    ok("Falta el motivo" in pg.inner_text("#alm-con-msg"), "contar: sin motivo no se guarda")
    pg.select_option(f"#mot-{rep}", "perdido"); pg.fill(f"#det-{rep}", "prueba e2e"); pg.click("#alm-con-sig"); pg.wait_for_timeout(1500)
    ok("Conteo guardado: 1 ajuste" in pg.inner_text("#alm-msg"), "contar: guarda el ajuste")
    # Historial del repuesto: pedido, recepción y ajuste con motivo, usuario y fecha.
    pg.locator(f"#v-almacen [data-hist={rep}]").first.click(); pg.wait_for_timeout(1200)
    hist = pg.inner_text("#alm-hist-lista")
    for t in ("Ajuste", "Conteo físico: Perdido (prueba e2e)", "Recepción", "Pedido al proveedor", "importador"):
        ok(t in hist, f"historial: {t}")
    pg.screenshot(path=f"{out}/almacen_historial.png")
    pg.click("#alm-hist [data-cerrar]"); pg.wait_for_timeout(400)
    # Aviso al vender: una venta que cambia el estado (REP-0028, de «pronto» a «pedir ya») y una que no (REP-0001).
    def vender(rid, q):
        n = pg.evaluate(f"""fetch('/api/cotizaciones', {{method:'POST', headers:{{'content-type':'application/json'}},
            body: JSON.stringify({{repuesto_id:'{rid}', cantidad:{q}}})}}).then(r => r.json()).then(d => d.numero)""")
        ir(pg, "cotizaciones"); pg.locator(f'button[data-venta="{n}"]').click(); pg.wait_for_timeout(400)
        pg.click("#vt-ok"); pg.wait_for_timeout(1800)
    vender("REP-0028", 2)
    visible = pg.evaluate("!document.getElementById('aviso-venta').hidden")
    ok(visible and pg.inner_text("#aviso-venta-txt").startswith("Vendiste 2 unidades"), f"aviso: aparece cuando la venta cambia el estado ({pg.inner_text('#aviso-venta-txt') if visible else 'oculto'})")
    pg.screenshot(path=f"{out}/aviso_venta.png")
    pg.wait_for_timeout(8600)
    ok(pg.evaluate("document.getElementById('aviso-venta').hidden"), "aviso: se va solo a los 8 segundos")
    vender("REP-0001", 1)
    ok(pg.evaluate("document.getElementById('aviso-venta').hidden"), "aviso: no aparece si el estado no cambia")
    ok(not errs, f"flujos sin errores de la página {errs}")
    br.close()

print("FALLAS:", falla if falla else "ninguna")
