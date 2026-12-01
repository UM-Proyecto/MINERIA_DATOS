"""Cierre de Piezta: recorre la tienda, la entrada, las 7 preguntas y la vista del proveedor a 1440 y 390 px y revisa,
en lo que el usuario VE (innerText y estilos calculados; «Cómo funciona por dentro» queda afuera, es la pantalla técnica):

- ningún término técnico del diccionario de docs/piezta/REGLAS.md, ni «MULTIPARTES»;
- formato boliviano: sin miles con coma (1,234), sin decimales con punto (11.85) y sin fechas ISO (2026-11-27);
- palabras frecuentes sin su tilde (dolar, pagina, minimo, codigo, categoria, ultimo, tambien…);
- contraste de 4,5:1 en cada texto (3:1 si es grande), sobre su fondo real, también si es un degradado;
- botones, selectores, campos y plegables de 44 px o más; SVG con role="img" y aria-label con valores (o aria-hidden);
- nada más ancho que la pantalla;
- foco visible al navegar con el teclado;
- preferencias del sistema: menos movimiento, menos transparencia y más contraste (emuladas en Chromium).
Uso: python tests/e2e/cierre.py <url base> [carpeta de capturas]. Solo lee: se puede correr contra el sitio publicado."""
import sys
from playwright.sync_api import sync_playwright
import os  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _seguro import sin_escrituras  # noqa: E402

B = sys.argv[1].rstrip("/"); out = sys.argv[2] if len(sys.argv) > 2 else None
DICC = (r"[Cc]lase [ABC]\b|[Pp]unto de pedido|[Ss]tock de seguridad|[Rr]otaci[oó]n|[Cc]obertura|[Cc]apital inmovilizado|[Pp]robabilidad|"
        r"Monte Carlo|[Rr]iesgo de quiebre|[Cc]osto puesto|[Dd]ólar de quiebre|[Íí]ndice estacional|\bSBA\b")
PREGUNTAS = ["como-vamos", "comprar", "almacen", "cuanto-y-a-quien", "que-se-vende", "quien-me-compra", "cotizar"]
REVISAR = r"""(dicc) => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const fuera = e => e.closest('#v-mineria') || e.closest('details.tecnico:not([open])');
  const partes = [...document.querySelectorAll('body > *')].filter(e => vis(e) && e.tagName !== 'SCRIPT');
  let t = partes.map(e => e.innerText).join('\n');
  const m = document.getElementById('v-mineria'); if(m && vis(m)) t = t.replace(m.innerText, '');
  const ctx = rx => { const o = []; let x; const r = new RegExp(rx, 'g'); while((x = r.exec(t)) && o.length < 3) o.push(t.slice(Math.max(0, x.index - 25), x.index + x[0].length + 10).replace(/\s+/g, ' ')); return o; };
  const p = {
    diccionario: ctx(dicc), multipartes: ctx('MULTIPARTES'),
    miles_con_coma: ctx('\\b\\d{1,3}(,\\d{3})+\\b(?!,\\d)'),
    decimal_con_punto: ctx('(?<!motor )(?<!diésel )(?<!motor diésel )(?<!CC BY )(?<!CC BY-SA )(?<!CC0 )\\b\\d+\\.\\d{1,2}\\b(?!\\.\\d)'),
    fecha_iso: ctx('\\b20\\d\\d-\\d\\d-\\d\\d\\b'),
    sin_tilde: ctx('\\b(dolar|dolares|pagina|minimo|maximo|numero|codigo|categoria|categorias|proximo|ultimo|ultima|tambien|deposito|metodo|telefono|prediccion|cotizacion|informacion)\\b')
  };
  const chicos = [...document.querySelectorAll('button, select, input:not([type=hidden]):not([type=checkbox]):not([type=radio]), summary')]
    .filter(e => vis(e) && !fuera(e) && !e.classList.contains('info') && e.getBoundingClientRect().height < 43.5)
    .map(e => (e.id || e.className || e.tagName) + ' ' + Math.round(e.getBoundingClientRect().height) + 'px «' + (e.innerText || e.value || '').trim().slice(0, 20) + '»');
  const svg = [...document.querySelectorAll('svg')].filter(s => vis(s) && !fuera(s) && !s.closest('[aria-hidden=true]') && s.getAttribute('aria-hidden') !== 'true' && s.getBoundingClientRect().width > 40)
    // Un dibujo con botones adentro (el auto de la tienda) no puede ser role="img": sería un solo objeto para el lector
    // de pantalla. Va como role="group" con nombre y botones con el suyo.
    .filter(s => !(s.getAttribute('role') === 'group' && (s.getAttribute('aria-label') || (document.getElementById(s.getAttribute('aria-labelledby') || '') || {}).textContent || '').trim()
      && s.querySelector('[role=button][aria-label]')))
    .filter(s => s.getAttribute('role') !== 'img' || !/\d/.test(s.getAttribute('aria-label') || '')).map(s => (s.getAttribute('class') || s.parentElement.id) + ' sin aria-label con valores');
  const rgb = c => { const x = String(c).match(/rgba?\(([^)]+)\)/); if(!x) return null; const q = x[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [q[0], q[1], q[2], q.length > 3 ? q[3] : 1]; };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const sobre = (a, b) => [a[0] * a[3] + b[0] * (1 - a[3]), a[1] * a[3] + b[1] * (1 - a[3]), a[2] * a[3] + b[2] * (1 - a[3]), 1];
  const fondo = e => { const capas = []; for(let x = e; x; x = x.parentElement){ const s = getComputedStyle(x);
      if(/gradient/.test(s.backgroundImage)){ const g = rgb(s.backgroundImage); if(g){ capas.push([g[0], g[1], g[2], 1]); break; } }
      const c = rgb(s.backgroundColor); if(c && c[3] > 0){ capas.push(c); if(c[3] >= 1) break; } }
    let f = [255, 255, 255, 1]; for(let i = capas.length - 1; i >= 0; i--) f = sobre(capas[i], f); return f; };
  const contraste = [];
  document.querySelectorAll('body *').forEach(e => {
    if(!vis(e) || fuera(e) || e.closest('svg') || e.closest('#info-pop')) return;
    if(![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1)) return;
    const s = getComputedStyle(e), c = rgb(s.color); if(!c) return;
    let op = 1; for(let x = e; x; x = x.parentElement) op *= +getComputedStyle(x).opacity;
    const f = fondo(e), col = sobre([c[0], c[1], c[2], c[3] * op], f), L1 = lum(col), L2 = lum(f), k = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05);
    const grande = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && +s.fontWeight >= 700);
    if(k < (grande ? 3 : 4.5) - .01) contraste.push(`«${e.innerText.trim().slice(0, 25)}» ${k.toFixed(2)}:1`);
  });
  return Object.assign(p, {chicos: [...new Set(chicos)], svg: [...new Set(svg)], contraste: [...new Set(contraste)].slice(0, 8), ancho: document.documentElement.scrollWidth});
}"""
malos = []


def revisar(pg, w, nombre):
    # Se abren los plegables de negocio y se espera a que terminen de aparecer (empiezan transparentes).
    pg.evaluate("document.querySelectorAll('details:not(.tecnico):not(.cf-mas)').forEach(d => { if(!d.closest('#v-mineria')) d.open = true; })")
    pg.wait_for_timeout(700)
    r = pg.evaluate(REVISAR, DICC)
    problemas = {k: v for k, v in r.items() if k != "ancho" and v}
    if r["ancho"] > w:
        problemas["más ancho que la pantalla"] = r["ancho"]
    print("OK   " if not problemas else "FALLA", w, nombre, problemas or "")
    if problemas: malos.append((w, nombre, problemas))


def ver(ok, msg):
    print("OK   " if ok else "FALLA", msg)
    if not ok: malos.append(msg)


with sync_playwright() as p:
    br = p.chromium.launch()
    sin_escrituras(br, B)   # contra el sitio publicado, la página no puede escribir nada
    for w, h, mov in ((1440, 900, False), (390, 844, True)):
        ctx = br.new_context(viewport={"width": w, "height": h}, has_touch=mov, is_mobile=mov); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/"); pg.wait_for_timeout(1500); revisar(pg, w, "tienda")
        if out: pg.screenshot(path=f"{out}/tienda_{w}.png", full_page=True)
        pg.goto(B + "/empresa"); pg.wait_for_timeout(900); revisar(pg, w, "entrada")
        pg.fill("#ent-u", "importador"); pg.fill("#ent-c", "demo-importador"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        for k in PREGUNTAS:
            pg.goto(B + "/empresa#" + k); pg.wait_for_timeout(2500 if k == "cuanto-y-a-quien" else 1100)
            revisar(pg, w, k)
            if out:
                pg.evaluate("document.querySelectorAll('details:not(.tecnico)').forEach(d => d.open = false); scrollTo(0, 0)")
                pg.screenshot(path=f"{out}/{k}_{w}.png", full_page=True)
        if not mov:
            # Foco visible: con Tab, el elemento enfocado lleva un contorno o una sombra.
            pg.goto(B + "/empresa#como-vamos"); pg.wait_for_timeout(1000); pg.mouse.click(5, 5)
            focos = []
            for _ in range(6):
                pg.keyboard.press("Tab")
                focos.append(pg.evaluate("(() => { const e = document.activeElement, s = getComputedStyle(e); return [e.tagName, (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2) || s.boxShadow !== 'none']; })()"))
            ver(all(f[1] for f in focos), f"{w}: foco visible con el teclado {focos}")
            # Preferencias del sistema, emuladas en Chromium.
            cdp = ctx.new_cdp_session(pg)
            antes = pg.evaluate("[getComputedStyle(document.querySelector('.side')).backgroundColor, getComputedStyle(document.documentElement).getPropertyValue('--pz-texto-2').trim()]")
            cdp.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}, {"name": "prefers-reduced-transparency", "value": "reduce"},
                                                                  {"name": "prefers-contrast", "value": "more"}]})
            pg.wait_for_timeout(300)
            r = pg.evaluate("""(() => { const b = document.querySelector('.btn1, .btn2, button'), s = getComputedStyle(document.querySelector('.side'));
              return {transicion: getComputedStyle(b).transitionProperty, fondo: s.backgroundColor, desenfoque: s.backdropFilter || s.webkitBackdropFilter,
                      texto2: getComputedStyle(document.documentElement).getPropertyValue('--pz-texto-2').trim()}; })()""")
            ver("transform" not in r["transicion"], f"{w}: menos movimiento quita la animación de escala ({r['transicion']})")
            ver(r["fondo"] == "rgb(255, 255, 255)" and r["fondo"] != antes[0] and r["desenfoque"] in ("none", ""), f"{w}: menos transparencia vuelve sólido el menú ({antes[0]} → {r['fondo']}, {r['desenfoque']})")
            ver(r["texto2"].lower() != antes[1].lower(), f"{w}: más contraste oscurece el texto secundario ({antes[1]} → {r['texto2']})")
            cdp.send("Emulation.setEmulatedMedia", {"features": []})
        pg.evaluate("document.getElementById('b-salir').click()"); pg.wait_for_timeout(600)
        pg.fill("#ent-u", "proveedor"); pg.fill("#ent-c", "demo-proveedor"); pg.click("#ent-b"); pg.wait_for_timeout(1500)
        revisar(pg, w, "proveedor")
        if out: pg.screenshot(path=f"{out}/proveedor_{w}.png", full_page=True)
        ver(not errs, f"{w}: sin errores de la página {errs}")
        ctx.close()
    br.close()
print("FALLAS:", malos or "ninguna")
