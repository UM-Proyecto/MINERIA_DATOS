"""Piezta: nueva marca ficticia y sistema visual compartido (docs/piezta/REGLAS.md, 28-11-2026).

- En el HTML generado de la tienda, del área de la empresa y de la cotización imprimible (y su correo) no aparecen
  «MULTIPARTES», «multipartes.com.bo», «Cristo Redentor» ni «1980».
- El logotipo es el SVG de la regla (cuadrado #3451C7 de 32 px y radio 9, anillo blanco de radio 7 y trazo 2,4, punto
  ámbar #FFB547 de radio 2,4) y es el mismo en las tres piezas.
- Las dos páginas incrustan src/estilo/piezta.css, usan la fuente del sistema y no cargan nada de internet.
- Los pares de texto y fondo de la paleta tienen contraste de 4,5:1 o más.
- El CSS trae el movimiento y respeta las preferencias del sistema; el menú tiene la insignia roja.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TIENDA = RAIZ / "reports/tienda/MULTIPARTES_Tienda.html"
APP = RAIZ / "reports/simulador/MULTIPARTES_Simulador_Compras.html"
CSS = RAIZ / "src/estilo/piezta.css"
LOGO = RAIZ / "src/estilo/logo.svg"
PROHIBIDOS = [r"multipartes", r"multipartes\.com\.bo", r"cristo\s+redentor"]
JS_COT = r"""
const D = require(process.argv[1] + "/src/portal/cotizacion_doc.js");
const M = require(process.argv[1] + "/src/simulador/motor.js");
const d = require(process.argv[1] + "/data/processed/simulador/datos_app.json");
const c = M.cotizar(d, "REP-0019", 12, d.tc.oficial.valor);
const q = Object.assign({numero: 1, fecha: "2026-11-28T13:00:00Z", tc_fecha: d.tc.oficial.fecha, correo: "a@b.com",
  cliente_nombre: "Taller", repuesto_id: "REP-0019", repuesto_nombre: "Correa"}, c);
const op = {tramos: M.TRAMOS_EJEMPLO, validez_dias: 7};
process.stdout.write(JSON.stringify({doc: D.documento(q, op), correo: D.correo(q, op)}));
"""


def sin_datos_incrustados(html):
    """El HTML sin los datos en base64 ni el bloque JSON de datos: así un número como 1980 dentro de un precio o de
    una imagen no cuenta, y sí cuenta si aparece en el texto, el código o los comentarios."""
    t = re.sub(r"data:image/[a-z+]+;base64,[A-Za-z0-9+/=]+", "", html)
    return re.sub(r'<script type="application/json" id="datos">.*?</script>', "", t, flags=re.S)


def luminancia(hexa):
    r, g, b = (int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contraste(a, b):
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class SinLaMarcaAnterior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paginas = {"tienda": TIENDA.read_text(encoding="utf-8"), "empresa": APP.read_text(encoding="utf-8")}
        if shutil.which("node"):
            r = json.loads(subprocess.run(["node", "-e", JS_COT, str(RAIZ)], capture_output=True, text=True, check=True).stdout)
            cls.paginas["cotización"] = r["doc"]
            cls.paginas["correo"] = json.dumps(r["correo"], ensure_ascii=False)

    def test_control_positivo(self):
        # El mismo control detecta la marca anterior donde está: en la historia de la carpeta de datos del sitio.
        viejo = (RAIZ / "data/raw/tienda/contenido_sitio.json").read_text(encoding="utf-8")
        for p in PROHIBIDOS:
            self.assertRegex(viejo, re.compile(p, re.I))
        self.assertIn("1980", viejo)

    def test_ninguna_pagina_nombra_la_marca_anterior(self):
        self.assertGreaterEqual(len(self.paginas), 2)
        for nombre, html in self.paginas.items():
            for p in PROHIBIDOS:
                self.assertIsNone(re.search(p, html, re.I), f"{p} en {nombre}")
            self.assertNotIn("1980", sin_datos_incrustados(html), nombre)
            self.assertIn("Piezta", html, nombre)

    def test_cotizacion_y_correo_son_de_piezta(self):
        if "correo" not in self.paginas:
            self.skipTest("hace falta Node")
        c = json.loads(self.paginas["correo"])
        self.assertIn("de Piezta:", c["asunto"])
        self.assertTrue(c["adjunto"].startswith("Cotizacion_Piezta_"))
        self.assertIn("marca ficticia", self.paginas["cotización"])


class Logotipo(unittest.TestCase):
    def test_svg_de_la_regla(self):
        s = LOGO.read_text(encoding="utf-8")
        self.assertIn('viewBox="0 0 32 32" width="32" height="32"', s)
        self.assertIn('<rect width="32" height="32" rx="9" fill="#3451C7"/>', s)
        self.assertIn('<circle cx="16" cy="16" r="7" fill="none" stroke="#FFFFFF" stroke-width="2.4"/>', s)
        self.assertIn('<circle cx="16" cy="16" r="2.4" fill="#FFB547"/>', s)

    def test_el_mismo_en_las_tres_piezas(self):
        s = LOGO.read_text(encoding="utf-8").strip()
        self.assertIn(s, TIENDA.read_text(encoding="utf-8"))
        self.assertIn(s, APP.read_text(encoding="utf-8"))
        self.assertIn("var LOGO = '" + s + "';", (RAIZ / "src/portal/cotizacion_doc.js").read_text(encoding="utf-8"))
        # Al lado, «Piezta» en negrita con letter-spacing -0.02em.
        self.assertRegex(CSS.read_text(encoding="utf-8"), r"\.pz-logo\{[^}]*font-weight:700[^}]*letter-spacing:-\.02em")


class SistemaVisual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = CSS.read_text(encoding="utf-8")
        # Los tokens del primer :root (sección 1). El bloque de prefers-contrast redefine algunos, y esos no cuentan aquí.
        i = cls.css.index(":root{")
        cls.tok = dict(re.findall(r"--(pz-[a-z0-9-]+):(#[0-9A-Fa-f]{6})\b", cls.css[i:cls.css.index("}", i)]))

    def test_incrustado_en_las_dos_paginas_sin_fuentes_de_internet(self):
        for ruta in (TIENDA, APP):
            h = ruta.read_text(encoding="utf-8")
            self.assertIn(self.css, h, ruta.name)
            self.assertLess(h.rindex(self.css), h.index("</head>"), ruta.name)   # después del CSS propio, antes de </head>
            self.assertNotIn("fonts.googleapis", h, ruta.name)
            self.assertNotIn("Poppins", h, ruta.name)
            self.assertNotRegex(h, r"#01863e|#016726", ruta.name)                # la paleta verde ya no está

    def test_paleta_de_la_regla(self):
        esperado = {"pz-azul": "#3451C7", "pz-azul-hover": "#24399A", "pz-tinte": "#E6EBFF", "pz-info": "#EEF1FF",
                    "pz-ambar": "#FFB547", "pz-fondo": "#F6F7FC", "pz-tarjeta": "#FFFFFF", "pz-texto": "#1D1D1F",
                    "pz-texto-2": "#5E6272", "pz-sep": "#ECEDF3", "pz-g1": "#3451C7", "pz-g2": "#7B93F0", "pz-g3": "#B7C5FA",
                    "pz-g4": "#DFE4F2", "pz-rojo": "#D92D20", "pz-rojo-f": "#FFF1F0", "pz-rojo-t": "#8A1C12",
                    "pz-ambar-e": "#F5A524", "pz-ambar-f": "#FFF4E0", "pz-ambar-t": "#7A4A00", "pz-verde": "#2E9E4F",
                    "pz-verde-f": "#ECF8EF", "pz-verde-t": "#1B5E2E"}
        for k, v in esperado.items():
            self.assertEqual(self.tok.get(k, "").upper(), v, k)

    def test_contraste_de_texto(self):
        t = self.tok
        pares = [("pz-texto", "pz-fondo"), ("pz-texto", "pz-tarjeta"), ("pz-texto-2", "pz-tarjeta"), ("pz-texto-2", "pz-fondo"),
                 ("pz-azul", "pz-tarjeta"), ("pz-azul", "pz-tinte"), ("pz-azul-hover", "pz-tinte"), ("pz-info-texto", "pz-info"),
                 ("pz-rojo-t", "pz-rojo-f"), ("pz-ambar-t", "pz-ambar-f"), ("pz-verde-t", "pz-verde-f"), ("pz-rojo", "pz-tarjeta")]
        for a, b in pares:
            self.assertGreaterEqual(contraste(t[a], t[b]), 4.5, f"{a} sobre {b}")
        # Texto blanco sobre los botones azules.
        for b in ("pz-azul", "pz-azul-hover"):
            self.assertGreaterEqual(contraste("#FFFFFF", t[b]), 4.5, b)
        # Control: un par malo se detecta (el ámbar de marca no sirve para texto sobre blanco).
        self.assertLess(contraste(t["pz-ambar"], "#FFFFFF"), 4.5)

    def test_componentes(self):
        c = self.css
        self.assertIn("--pz-radio:22px", c)
        self.assertIn("0 1px 2px rgba(16,24,64,.06),0 8px 24px rgba(16,24,64,.05)", c)
        self.assertIn("--pz-radio-chico:12px", c)
        self.assertRegex(c, r"min-height:44px")
        self.assertIn("--pz-seg:#E4E6EE", c)
        self.assertIn("--pz-translucido:rgba(255,255,255,.72)", c)
        self.assertIn("--pz-desenfoque:blur(20px) saturate(180%)", c)
        self.assertIn('-apple-system,BlinkMacSystemFont,"SF Pro Text",Inter,system-ui,sans-serif', c)
        self.assertIn("letter-spacing:-.025em;line-height:1.12", c)
        self.assertIn(".tecnica,.mn-intro,.guia,.su{border-left:0}", c)   # sin bordes de color a la izquierda

    def test_movimiento_y_preferencias(self):
        c = self.css
        self.assertIn("transform:scale(.97)", c)
        self.assertIn("transform 100ms", c)
        self.assertIn("--pz-dur:300ms", c)
        self.assertIn("transform-origin:var(--pz-origen", c)
        self.assertIn("pz-sale", c)
        for m in ("prefers-reduced-motion:reduce", "prefers-reduced-transparency:reduce", "prefers-contrast:more"):
            self.assertIn(f"@media ({m})", c)
        i = c.index("@media (prefers-reduced-transparency:reduce)")
        self.assertIn("backdrop-filter:none", c[i:c.index("}\n", c.index("}", i) + 1)])
        self.assertNotIn("pointer-events:none", c)    # nada bloquea la interacción mientras anima

    def test_insignia_roja_en_el_menu(self):
        h = APP.read_text(encoding="utf-8")
        self.assertIn('<b class="pz-num" aria-hidden="true">${n}</b>', h)
        self.assertIn('k === "comprar" ? pedirYa() : 0', h)   # fase 4: la insignia va en «¿Qué tengo que comprar?»
        self.assertIn("background:var(--pz-rojo)", self.css[self.css.index(".pz-num{"):])


if __name__ == "__main__":
    unittest.main()
