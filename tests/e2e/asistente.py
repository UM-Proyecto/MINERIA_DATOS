"""E2E de «Pregúntale a Piezta» en el portal local, con el modelo FALSO de las pruebas (sin Workers AI).

Uso: python tests/e2e/asistente.py [local | http://localhost:PUERTO] [carpeta de capturas]
Sin dirección arranca un portal local con base temporal y --ia-falsa. Con una dirección local, ese portal tiene que
estar corriendo con --ia-falsa. Cada pregunta suma al tope del día, por eso nunca corre contra el sitio publicado.
Comprueba, en un navegador real, a 1440 y a 390 px:
- la pregunta está en el menú del importador y no en el del proveedor;
- la caja de texto (máximo 500 caracteres, con contador) y las tres preguntas de ejemplo;
- tocar un ejemplo muestra la respuesta, el aviso de demostración y «Cómo respondió» plegado, con la traza en orden;
- la pregunta compuesta pasa por proveedores y demanda;
- una pregunta vacía no se manda;
- sin desborde horizontal y con botones de al menos 44 px.
Termina con «FALLAS: ninguna» o con la lista de lo que falló.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["PIEZTA_E2E_IA_FALSA"] = "1"
from _seguro import portal_local  # noqa: E402  (antes de Playwright: sin portal local no abre nada)
B, out = portal_local()
from playwright.sync_api import sync_playwright

falla = []


def ok(cond, que):
    print(("OK    " if cond else "FALLA ") + que)
    if not cond:
        falla.append(que)


def entrar(pg, u="importador", c="demo-importador"):
    pg.goto(B + "/empresa#entrar", wait_until="networkidle"); pg.wait_for_timeout(500)
    pg.fill("#ent-u", u); pg.fill("#ent-c", c); pg.click("#ent-b"); pg.wait_for_timeout(1500)


def esperar_respuesta(pg):
    pg.wait_for_function("document.querySelector('#as-enviar') && !document.querySelector('#as-enviar').disabled && !document.querySelector('#as-resp').hidden", timeout=15000)


with sync_playwright() as p:
    br = p.chromium.launch()
    for w, h in ((1440, 900), (390, 844)):
        movil = w < 500
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=movil, is_mobile=movil)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        entrar(pg)
        ok(pg.locator('#menu a[data-p="preguntale"]').count() == 1, f"{w}: «Pregúntale a Piezta» en el menú")
        pg.goto(B + "/empresa#preguntale"); pg.wait_for_timeout(800)
        ok(pg.inner_text("#h1-as") == "Pregúntale a Piezta", f"{w}: título")
        ok(pg.get_attribute("#as-texto", "maxlength") == "500", f"{w}: máximo 500 caracteres")
        ej = pg.locator(".as-ej").all_inner_texts()
        ok(ej == ["¿Qué repuestos debo pedir hoy y cuánto cuesta?", "¿A qué proveedor le compro la bujía de iridio y por qué?",
                  "¿Se va a vender la bujía de iridio el próximo mes?"], f"{w}: tres preguntas de ejemplo")
        # Vacía: no se manda.
        pg.fill("#as-texto", "   "); pg.click("#as-enviar"); pg.wait_for_timeout(300)
        ok("de 1 a 500" in pg.inner_text("#as-msg") and pg.locator("#as-resp").is_hidden(), f"{w}: una pregunta vacía no se manda")
        pg.fill("#as-texto", "hola"); ok(pg.inner_text("#as-cuenta") == "4 de 500 caracteres", f"{w}: contador de caracteres")
        # Ejemplo 1: reposición.
        pg.locator(".as-ej").nth(0).click(); esperar_respuesta(pg)
        ok("Hoy hay que pedir" in pg.inner_text("#as-respuesta"), f"{w}: respuesta de qué pedir")
        ok("de demostración" in pg.inner_text("#as-aviso"), f"{w}: aviso de datos de demostración")
        ok(pg.get_attribute("#as-como", "open") is None, f"{w}: «Cómo respondió» empieza plegado")
        pg.click("#as-como summary"); pg.wait_for_timeout(300)
        pasos = pg.locator("#as-traza li").all_inner_texts()
        # «¿… y cuánto cuesta?»: el modelo falso delega también en proveedores, así que son 6 pasos.
        ok(len(pasos) == 6 and "delegar_reposicion" in pasos[0] and "pedir_hoy" in pasos[1] and pasos[-1].startswith("Verificador"),
           f"{w}: traza en orden ({len(pasos)} pasos)")
        ok(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        chicos = pg.evaluate("""[...document.querySelectorAll('#v-asistente button, #v-asistente summary')].filter(b => b.getClientRects().length)
            .filter(b => b.getBoundingClientRect().height < 43.5).map(b => b.textContent.trim().slice(0, 30))""")
        ok(chicos == [], f"{w}: botones de al menos 44 px {chicos}")
        pg.screenshot(path=os.path.join(out, f"asistente_reposicion_{w}.png"), full_page=True)
        # Ejemplo 2: proveedores (y la pregunta compuesta de la prueba 2, escrita a mano).
        pg.fill("#as-texto", "¿A quién le compro la bujía de iridio y se va a vender?"); pg.click("#as-enviar"); esperar_respuesta(pg)
        pg.click("#as-como summary"); pg.wait_for_timeout(300)
        traza = pg.inner_text("#as-traza")
        ok("comparar_proveedores" in traza and "prediccion_venta" in traza, f"{w}: la compuesta pasa por proveedores y demanda")
        ok(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde con la traza abierta")
        pg.screenshot(path=os.path.join(out, f"asistente_compuesta_{w}.png"), full_page=True)
        ok(errs == [], f"{w}: sin errores de JavaScript {errs[:2]}")
        ctx.close()
    # El proveedor no la ve.
    ctx = br.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    entrar(pg, "proveedor", "demo-proveedor")
    ok(pg.locator('#menu a[data-p="preguntale"]').count() == 0, "proveedor: sin «Pregúntale a Piezta»")
    pg.goto(B + "/empresa#preguntale"); pg.wait_for_timeout(800)
    ok(pg.locator("#v-asistente").is_hidden(), "proveedor: la dirección no muestra la pantalla")
    br.close()

print("Capturas en", out)
print("FALLAS:", ", ".join(falla) if falla else "ninguna")
sys.exit(1 if falla else 0)
