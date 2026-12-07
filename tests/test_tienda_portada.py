"""Piezta tienda: colores por categoría, portada, «mi auto» y la ilustración del auto con sus piezas.

- Paleta ampliada (piezta.css y REGLAS.md): cada categoría con fondo suave, color fuerte y texto oscuro; el texto oscuro
  y el negro de texto tienen 4,5:1 o más sobre el fondo suave. El pie y el bloque de acceso van en azul profundo.
- Ningún fondo negro en el CSS de la tienda generada (el negro #1D1D1F es solo para texto).
- Encabezado: secciones, buscador, chip «mi auto», «Mi cotización» con su número y «Acceso empresa» discreto.
- Portada: el dólar de hoy, el título, las 4 etiquetas y «¿Qué auto tienes?» con marca, modelo y año de la tabla de
  aplicaciones; «mi auto» se guarda en localStorage con try/catch.
- La ilustración es el SVG aprobado (docs/piezta/auto_piezas.svg) sin cambios: cada elemento del dibujo está igual, en
  el mismo orden, y cada punto es un botón con su nombre que filtra una categoría que existe en el catálogo.
- Animaciones: miniatura que vuela y salto del número, sin vuelos con «menos movimiento».
"""
import json
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tests"))
from test_piezta import contraste  # noqa: E402

CSS = RAIZ / "src/estilo/piezta.css"
PLANTILLA = RAIZ / "src/tienda/plantilla_tienda.html"
TIENDA = RAIZ / "reports/tienda/MULTIPARTES_Tienda.html"
SVG = RAIZ / "docs/piezta/auto_piezas.svg"
REGLAS = RAIZ / "docs/piezta/REGLAS.md"
CATS = {"pastillas": ("#FFEDE7", "#FF7A59"), "discos": ("#E6EBFF", "#3451C7"), "bujias": ("#FFF4E0", "#F5A524"),
        "filtros": ("#E0F7F4", "#14B8A6"), "correas": ("#F1EAFE", "#8B5CF6"), "embrague": ("#FDE7F3", "#EC4899"),
        "amortiguadores": ("#E0F2FE", "#0EA5E9"), "cubos": ("#ECF8EF", "#2E9E4F")}


def estilos(html):
    return "\n".join(re.findall(r"<style>(.*?)</style>", html, re.S))


class Paleta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = CSS.read_text(encoding="utf-8")
        i = cls.css.index(":root{")
        cls.tok = dict(re.findall(r"--(pz-[a-z0-9-]+):(#[0-9A-Fa-f]{6})\b", cls.css[i:cls.css.index("}", i)]))

    def test_colores_de_categoria(self):
        for k, (f, c) in CATS.items():
            self.assertEqual(self.tok[f"pz-cat-{k}-f"].upper(), f, k)
            self.assertEqual(self.tok[f"pz-cat-{k}"].upper(), c, k)

    def test_contraste_de_categoria(self):
        for k in CATS:
            fondo = self.tok[f"pz-cat-{k}-f"]
            self.assertGreaterEqual(contraste(self.tok[f"pz-cat-{k}-t"], fondo), 4.5, f"texto de {k}")
            self.assertGreaterEqual(contraste("#1D1D1F", fondo), 4.5, f"nombre sobre {k}")
            self.assertGreaterEqual(contraste(self.tok[f"pz-cat-{k}"], "#FFFFFF"), 2.0, f"ícono de {k}")   # el ícono va sobre blanco
        # Control: el color fuerte no sirve como texto sobre su fondo (por eso hay un tono oscuro).
        self.assertLess(contraste(self.tok["pz-cat-bujias"], self.tok["pz-cat-bujias-f"]), 4.5)

    def test_base_y_azul_profundo(self):
        self.assertEqual(self.tok["pz-fondo"].upper(), "#F6F7FC")
        self.assertEqual(self.tok["pz-azul-profundo"].upper(), "#1E2A6E")
        self.assertGreaterEqual(contraste("#C9D2F5", "#1E2A6E"), 4.5)   # texto del pie
        self.assertGreaterEqual(contraste("#FFFFFF", "#1E2A6E"), 4.5)

    def test_en_las_reglas(self):
        r = REGLAS.read_text(encoding="utf-8")
        for k, (f, c) in CATS.items():
            self.assertIn(f"`{f}` | `{c}`", r, k)
        self.assertIn("azul profundo `#1E2A6E`", r)
        self.assertIn("| Fondo de página | `#F6F7FC` |", r)


class SinFondoNegro(unittest.TestCase):
    def test_css_de_la_tienda_generada(self):
        css = estilos(TIENDA.read_text(encoding="utf-8"))
        negro = r"#1D1D1F|#000000|#000\b|\bblack\b|var\(--pz-texto\)|var\(--graphite\)|var\(--ink\)"
        malos = re.findall(r"background(?:-color)?\s*:\s*(?:" + negro + r")", css, re.I)
        self.assertEqual(malos, [])
        self.assertIn("footer{background:var(--pz-azul-profundo)", css)
        self.assertIn(".empb{background:var(--pz-azul-profundo)", css)
        # Control: el patrón ve un fondo negro.
        self.assertTrue(re.search(r"background(?:-color)?\s*:\s*(?:" + negro + r")", "footer{background:#1D1D1F}", re.I))


class Portada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = PLANTILLA.read_text(encoding="utf-8")

    def test_encabezado(self):
        for s in ('<a href="#repuestos">Categorías</a>', '<a href="#catalogo">Catálogo</a>', '<a href="#cotizar">Cómo cotizar</a>', '<a href="#contacto">Contacto</a>',
                  'id="cab-q" type="search" placeholder="Buscar repuesto"', 'id="miauto"', '<span>Mi cotización</span><b class="micot-n" id="micot-n">0</b>',
                  '<a class="emp" id="a-emp" href="/empresa">Acceso empresa</a>', '<div class="proto" role="note">', 'id="burg"'):
            self.assertIn(s, self.h, s)
        self.assertIn(".menu .emp{background:none;color:var(--pz-texto-2)", self.h)   # discreto: no es un botón azul

    def test_portada(self):
        self.assertIn('<h1>El repuesto de tu auto, con su precio <span class="ya">al instante</span>.</h1>', self.h)
        self.assertIn('$("h-dolar").textContent = `Dólar oficial de hoy: Bs ${nf(TC.valor)}`', self.h)
        self.assertIn('$("h-desc").textContent = `Descuento desde ${T1.desde} unidades`', self.h)   # del motor, no escrito a mano
        for s in ("Precio en bolivianos", "Stock a la vista", "Cotización por correo"):
            self.assertIn(s, self.h)
        for s in ('<h2 id="ma-h">¿Qué auto tienes?</h2>', 'id="ma-ma"', 'id="ma-mo"', 'id="ma-an"', ">Ver repuestos para mi auto</button>",
                  '<a class="ma-no" href="#no-encuentras">Mi auto no está en la lista</a>', 'id="no-encuentras"', "¿No encuentras tu auto o el repuesto?"):
            self.assertIn(s, self.h, s)
        self.assertIn("FV.marcas(APL).map(m => opt(m, m))", self.h)   # marcas de la tabla de aplicaciones

    def test_mi_auto_en_el_navegador(self):
        self.assertIn('const CLAVE_AUTO = "piezta-mi-auto"', self.h)
        self.assertIn("function guardarAuto(a){ try { localStorage.setItem(CLAVE_AUTO, JSON.stringify(a)); } catch(e){} }", self.h)
        self.assertIn('try { const x = JSON.parse(localStorage.getItem(CLAVE_AUTO) || "null");', self.h)
        self.assertIn("MI = leerAuto(); AUTO = leerAuto(); if(MI.marca){ V.marca = MI.marca; V.modelo = MI.modelo; V.anio = MI.anio; }", self.h)

    def test_animaciones(self):
        self.assertIn('const reducir = () => matchMedia("(prefers-reduced-motion: reduce)").matches;', self.h)
        self.assertIn("if(!img || reducir()){ fin(); return; }", self.h)   # sin vuelo con «menos movimiento»
        self.assertIn('[{transform: "scale(1)"}, {transform: "scale(1.35)"}, {transform: "scale(1)"}]', self.h)
        self.assertIn("function abrirDesde(dlg, el)", self.h)
        self.assertIn("--pz-origen", self.h)

    def test_44_px(self):
        for r in (".miauto,.micot{display:inline-flex;align-items:center;gap:8px;min-height:44px", ".cab-q{display:flex;align-items:center;gap:8px;flex:1;min-width:150px;max-width:280px;margin-left:auto;padding:0 14px;min-height:44px",
                  ".ma-no{display:inline-flex;align-items:center;min-height:44px", ".cat-c{display:flex;align-items:center;gap:14px;min-height:72px", ".micot-acc button{flex:1;min-height:44px}"):
            self.assertIn(r, self.h, r)


class Ilustracion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = PLANTILLA.read_text(encoding="utf-8")
        i = cls.h.index('<svg class="auto-svg"')
        cls.svg = cls.h[i:cls.h.index("</svg>", i) + 6]
        cls.ok = SVG.read_text(encoding="utf-8").strip()

    def test_el_dibujo_aprobado_sin_cambios(self):
        partes = lambda s: re.findall(r"<(?:ellipse|path|rect|circle)[^>]*></(?:ellipse|path|rect|circle)>|<g>.*?</g>", s)
        aprobado = partes(self.ok[self.ok.index(">") + 1:])
        sin_zonas = re.sub(r'<(rect|circle) class="pz-hit"[^>]*></\1>', "", self.svg)
        sin_zonas = re.sub(r'<g class="pz-pt"[^>]*>', "", sin_zonas)
        actual = partes(sin_zonas)
        self.assertEqual(sorted(actual), sorted(aprobado))   # cada elemento, igual
        # Y en el mismo orden de dibujo, salvo que cada etiqueta va junto a su punto (no se tocan con otros puntos).
        sin_etiquetas = lambda xs: [x for x in xs if not x.startswith("<g>")]
        self.assertEqual(sin_etiquetas(actual), sin_etiquetas(aprobado))
        self.assertEqual([x for x in actual if x.startswith("<g>")], [x for x in aprobado if x.startswith("<g>")])
        self.assertIn('viewBox="0 0 1100 340"', self.svg)
        # Las zonas que se tocan son invisibles.
        self.assertTrue(all('fill="transparent"' in z for z in re.findall(r'<(?:rect|circle) class="pz-hit"[^>]*>', self.svg)))

    def test_cada_punto_es_un_boton_que_filtra(self):
        datos = json.loads(re.search(r'<script type="application/json" id="datos">(.*?)</script>', TIENDA.read_text(encoding="utf-8"), re.S).group(1))
        cats = {c["categoria"] for c in datos["catalogo"]}
        pts = re.findall(r'<g class="pz-pt" role="button" tabindex="0" data-rubro="([^"]+)" aria-label="([^"]+): ver sus repuestos">', self.svg)
        self.assertEqual(len(pts), 8)
        self.assertEqual({p[0] for p in pts}, cats)
        self.assertIn('role="group" aria-labelledby="auto-t"', self.svg)   # contiene botones: no puede ser role="img"
        self.assertIn('g.addEventListener("click", () => elegirRubro(g.dataset.rubro));', self.h)
        self.assertIn('if(e.key === "Enter" || e.key === " "){ e.preventDefault(); elegirRubro(g.dataset.rubro); }', self.h)

    def test_tarjetas_de_categoria(self):
        self.assertIn('<div class="cats" id="rubros"></div>', self.h)
        self.assertIn('`<button class="cat-c c-${k}" type="button" data-rubro="${esc(n)}">', self.h)
        self.assertIn('${cuenta[n]} ${cuenta[n] === 1 ? "opción" : "opciones"}', self.h)
        for k in CATS:
            self.assertIn(f".c-{k}{{--c-f:var(--pz-cat-{k}-f);--c:var(--pz-cat-{k});--c-t:var(--pz-cat-{k}-t)}}", self.h)


if __name__ == "__main__":
    unittest.main()
