"""«¿Cuánto pido y a quién?» (Piezta fase 6) a 1440 y 390 px.

- Abre con el repuesto del enlace (#cuanto-y-a-quien/REP-0022); #simulador y #proveedores llevan a la pregunta.
- La frase de arriba coincide con la opción recomendada y el proveedor elegido; dice desde qué dólar cambia.
- Paso 1: un botón por proveedor, el más conveniente marcado, con «cumple a tiempo X de cada 10 veces» y una barra SVG
  con role="img" y aria-label; elegir otro cambia la frase y las opciones.
- Paso 2: cuatro tarjetas con nombres simples, «X de cada 10 veces te quedarías sin stock» y la recomendada con
  «Gana en X de cada 100 futuros».
- «¿Y si cambia algo?»: mover el dólar recalcula; «Lo que más cambia tu ganancia es …».
- «Pedir esta opción» crea el pedido; «Cómo lo calculamos» enlaza «Cómo funciona por dentro» (técnica de Monte Carlo).
- Botones y controles de 44 px o más, sin desborde ni errores.
Uso: python tests/e2e/cuanto.py <url base> [carpeta de capturas]. Crea un pedido de prueba: contra el sitio real, no."""
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seguro import portal_local  # noqa: E402  (antes de Playwright: sin portal local no abre nada)
B, out = portal_local()
from playwright.sync_api import sync_playwright

OPC = ["Lo justo", "Para 1 mes más", "Para 2 meses más", "En dos partes"]
malos = []


def ver(ok, msg):
    print("OK   " if ok else "FALLA", msg)
    if not ok: malos.append(msg)


def listo(pg):
    pg.wait_for_function("document.getElementById('cu-ops').getAttribute('aria-busy') === 'false' && document.getElementById('cu-sens').textContent.length > 0", timeout=20000)
    pg.wait_for_timeout(200)


def estado(pg):
    return pg.evaluate("""() => ({frase: document.getElementById('h1-cu').textContent,
      elegido: document.querySelector('#cu-provs [aria-pressed=true] .cu-prov-n').firstChild.textContent,
      rec: (() => { const a = document.querySelector('.cu-op.rec'); return a ? {n: a.querySelector('h3').firstChild.textContent, q: a.querySelector('.cu-q').textContent, gana: (a.querySelector('.cu-gana') || {}).textContent} : null; })(),
      ops: [...document.querySelectorAll('.cu-op h3')].map(h => h.firstChild.textContent),
      sinStock: [...document.querySelectorAll('.cu-op dd')].map(d => d.textContent).filter(t => t.includes('te quedarías sin stock')),
      sens: document.getElementById('cu-sens').textContent})""")


with sync_playwright() as p:
    br = p.chromium.launch()
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/empresa"); pg.wait_for_timeout(700)
        pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        for vieja in ("simulador", "proveedores"):
            pg.goto(B + "/empresa#" + vieja); pg.wait_for_timeout(700)
            ver(pg.evaluate("location.hash") == "#cuanto-y-a-quien" and pg.is_visible("#v-cuanto") and not pg.is_visible("#v-simulador"), f"{w}: #{vieja} lleva a la pregunta")
        pg.goto(B + "/empresa#cuanto-y-a-quien/REP-0022"); listo(pg)
        ver(pg.input_value("#cu-rep") == "REP-0022", f"{w}: abre con el repuesto del enlace")
        e = estado(pg)
        ver(e["ops"] == OPC, f"{w}: las cuatro opciones con nombres simples {e['ops']}")
        ver(e["rec"] is not None and re.fullmatch(r"Gana en \d+ de cada 100 futuros", e["rec"]["gana"] or "") is not None, f"{w}: recomendada «{e['rec']}»")
        ver(e["frase"].startswith(f"Te conviene pedir {e['rec']['q']} a {e['elegido']}"), f"{w}: la frase coincide con la recomendada y el proveedor «{e['frase']}»")
        ver(re.search(r"Si el dólar (pasa|baja) de \d+,\d\d Bs, pide \d+ unidad|Aunque el dólar suba o baje", e["frase"]) is not None, f"{w}: la frase dice qué hacer si cambia el dólar")
        ver(len(e["sinStock"]) == 4 and all(re.fullmatch(r"(10|\d) de cada 10 veces te quedarías sin stock", x) for x in e["sinStock"]), f"{w}: «X de cada 10 veces» {e['sinStock'][:1]}")
        ver(re.fullmatch(r"Lo que más cambia tu ganancia es (el precio del dólar|cuánto vendas|el atraso del proveedor)\.", e["sens"]) is not None, f"{w}: «{e['sens']}»")
        provs = pg.eval_on_selector_all(".cu-prov", "bs => bs.map(b => ({tag: !!b.querySelector('.cu-tag'), d: b.querySelector('.cu-prov-d').textContent, aria: b.querySelector('svg[role=img]').getAttribute('aria-label')}))")
        ver(len(provs) >= 2 and provs[0]["tag"] and not any(x["tag"] for x in provs[1:]), f"{w}: el más conveniente marcado ({len(provs)} proveedores)")
        ver(all(re.search(r"cumple a tiempo (10|\d) de cada 10 veces", x["d"]) and re.search(r"Bs [\d.]+ por unidad", x["aria"]) for x in provs), f"{w}: plazo, cumplimiento y barra con aria-label")
        ver(re.search(r"Dólar oficial del \d{1,2} de \w+ de \d{4}: Bs \d+,\d\d\.", pg.text_content("#cu-pie")) is not None, f"{w}: pie con fechas")
        if out: pg.screenshot(path=f"{out}/cuanto_{w}.png", full_page=True)
        # Elegir otro proveedor recalcula todo.
        otro = pg.locator(".cu-prov").nth(3); nombre = otro.locator(".cu-prov-n").evaluate("e => e.firstChild.textContent")
        otro.click(); listo(pg); e2 = estado(pg)
        ver(e2["elegido"] == nombre and nombre in e2["frase"] and nombre in pg.text_content("#cu-p2-sub"), f"{w}: elegir {nombre} recalcula la frase y las opciones")
        # Mover el dólar recalcula al instante.
        antes = pg.text_content("#cu-ops")
        pg.eval_on_selector("#cu-tc", "i => { i.value = 14.5; i.dispatchEvent(new Event('input', {bubbles:true})); }"); listo(pg)
        ver(pg.text_content("#cu-tc-v") == "14,50 Bs" and pg.text_content("#cu-ops") != antes, f"{w}: el dólar a 14,50 recalcula las opciones")
        # Tamaños y desborde.
        chicos = pg.evaluate("""() => [...document.querySelectorAll('#cu-rep, .cu-prov, .cu-elegir, #b-cu-pedir, #v-cuanto input[type=range], #cu-como-d > summary')]
          .filter(e => e.getBoundingClientRect().height < 44).map(e => e.id || e.className)""")
        ver(not chicos, f"{w}: controles de 44 px o más {chicos}")
        ver(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}: sin desborde horizontal")
        # Pedir esta opción.
        if w == 1440:
            pg.click("#b-cu-pedir"); pg.wait_for_timeout(400)
            ver(pg.is_visible("#cu-ped-dlg"), f"{w}: «Pedir esta opción» pide confirmación")
            pg.click("#cu-ped-ok"); pg.wait_for_timeout(1500)
            ver(re.match(r"Pedido \S+ hecho: \d+ unidad", pg.text_content("#cu-msg") or "") is not None, f"{w}: crea el pedido «{pg.text_content('#cu-msg')}»")
        # Cómo lo calculamos → Cómo funciona por dentro, en la técnica de Monte Carlo.
        pg.click("#cu-como-d > summary"); pg.wait_for_timeout(200)
        ver("futuros posibles con las ventas reales, el plazo del proveedor y el dólar" in pg.text_content("#cu-como"), f"{w}: «Cómo lo calculamos»")
        pg.click("#cu-ir-mc"); pg.wait_for_timeout(1500)
        top = pg.evaluate("(() => { const s = document.getElementById('cf-mc'); return s ? Math.round(s.getBoundingClientRect().top) : null; })()")
        ver(pg.evaluate("location.hash") == "#como-funciona" and top is not None and -5 <= top < 200, f"{w}: lleva a «Cómo funciona por dentro», en la sección de Monte Carlo ({top})")
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
