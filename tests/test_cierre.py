"""Cierre de Piezta: textos, cifras, fechas y accesibilidad, revisados sobre lo generado.

- En el HTML generado de la empresa y de la tienda, fuera de «Cómo funciona por dentro» (la pantalla técnica) y de las
  pantallas técnicas de antes que solo se abren dentro de ella, no hay términos del diccionario de REGLAS.md ni
  «MULTIPARTES» en lo que puede llegar a la pantalla.
- Las frases de arriba de cada pantalla salen de los datos: si cambian los datos, cambia cada frase que tiene cifras
  (el equivalente, para las pantallas, de la prueba de la guía que detecta una cifra escrita a mano).
- Fechas como «4 de diciembre»: el pie del motor y los ayudantes de fecha de la empresa, la tienda y la cotización.
- Las preferencias del sistema (menos movimiento, menos transparencia, más contraste) y el foco visible están en el CSS.
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src" / "simulador"))
sys.path.insert(0, os.path.dirname(__file__))
import motor_ref as ref  # noqa: E402
from test_almacen import DICCIONARIO  # noqa: E402
from test_lenguaje_simple import visible  # noqa: E402

APP = RAIZ / "reports/simulador/MULTIPARTES_Simulador_Compras.html"
TIENDA = RAIZ / "reports/tienda/MULTIPARTES_Tienda.html"
CSS = RAIZ / "src/estilo/piezta.css"
DATOS = RAIZ / "data/processed/simulador/datos_app.json"
HOY, TC, FTC = "2026-11-27", 11.85, "2026-11-27"
# Pantallas que solo se ven dentro de «Cómo funciona por dentro» (fases 6 a 9): ahí sí van los términos técnicos.
TECNICAS = ("mineria", "simulador", "predicciones", "rotacion", "temporadas", "clientes")


def sin_tecnicas(html):
    for v in TECNICAS:
        i = html.index(f'id="v-{v}"')
        i = html.rindex("<section", 0, i)
        j, prof = i, 0
        for m in re.finditer(r"<(/?)section\b", html[i:]):
            prof += -1 if m.group(1) else 1
            if prof == 0:
                j = i + m.end()
                break
        html = html[:i] + html[j:]
    return html


class Textos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = APP.read_text(encoding="utf-8")
        cls.app = visible(sin_tecnicas(app[:app.index('<script type="application/json" id="datos">')]))
        t = TIENDA.read_text(encoding="utf-8")
        cls.tienda = visible(t[:t.index("<script")])

    def test_sin_terminos_del_diccionario(self):
        for nombre, html in (("empresa", self.app), ("tienda", self.tienda)):
            texto = re.sub(r"<[^>]+>", " ", html)
            self.assertEqual([m.group(0) for m in DICCIONARIO.finditer(texto)], [], nombre)
        # Control: en la pantalla técnica sí están.
        app = APP.read_text(encoding="utf-8")
        i = app.index('id="v-mineria"')
        self.assertTrue(DICCIONARIO.search(app[i:i + 200000]))

    def test_sin_multipartes_a_la_vista(self):
        for nombre, html in (("empresa", self.app), ("tienda", self.tienda)):
            self.assertNotIn("MULTIPARTES", re.sub(r"<[^>]+>", " ", html), nombre)
        self.assertIn("<title>Piezta", APP.read_text(encoding="utf-8"))
        self.assertIn("<title>Piezta", TIENDA.read_text(encoding="utf-8"))


def frases(d, tc=TC, hoy=HOY):
    out = dict(("menu " + k, v) for k, v in ref.respuestas_menu(d, tc, hoy).items())
    out["¿Cómo vamos?"] = ref.como_vamos(d, tc, hoy, "12m", FTC)["frase"]
    out["¿Qué se vende más?"] = ref.que_se_vende(d, tc, hoy, FTC)["frase"]
    out["¿Quién me compra?"] = ref.quien_me_compra(d, tc, FTC)["frase"]
    a = ref.almacen(d, tc, hoy)["resumen"]
    out["almacén"] = a["frase"] + " " + a["frase_valor"]
    return out


class FrasesDesdeLosDatos(unittest.TestCase):
    """Si una cifra de una frase estuviera escrita a mano, no cambiaría al cambiar los datos."""

    def test_cambian_con_los_datos(self):
        d = json.loads(DATOS.read_text(encoding="utf-8"))
        d2 = copy.deepcopy(d)
        for v in d2["clientes"]["ventas"]:
            if v[0] >= "2025-11":
                v[3] = v[3] * 3                       # el último año vende el triple
            if v[2] == "CLI-01":
                v[3] = v[3] * 20                      # y un cliente pasa a comprar más de la mitad
        d2["clientes"]["ventas"] = d2["clientes"]["ventas"][: len(d2["clientes"]["ventas"]) - 40]
        for r in d2["repuestos"]:
            r["stock_al_2026_11_10"] = (r["stock_al_2026_11_10"] or 0) + 7
        for p in d2["prediccion"]["predicciones"]:
            p["nivel"] = "alta"
        for serie in d2["ventas"].values():           # y las ventas de carparts del último mes suben
            serie[-1] = [serie[-1][0], serie[-1][1] + 5]
        a, b = frases(d), frases(d2, 12.4)
        fijas = {"menu como-funciona"}                # sin cifras: no tiene que cambiar
        for k, v in a.items():
            if k in fijas or not re.search(r"\d", v):
                continue
            self.assertNotEqual(v, b[k], f"«{k}» no cambia con los datos: {v}")

    def test_cada_pregunta_abre_con_su_frase(self):
        h = APP.read_text(encoding="utf-8")
        for s in ('$("h1-db").textContent = V.frase', '$("h1-vd").textContent = V.frase', '$("h1-qm").textContent = V.frase',
                  '$("h1-cu").textContent = f', 'const r = seguro(respuestas); $("preg-frase").textContent = r ? r[q.k] : ""'):
            self.assertIn(s, h)
        self.assertEqual(set(ref.respuestas_menu(json.loads(DATOS.read_text(encoding="utf-8")), TC, HOY)),
                         {"como-vamos", "comprar", "almacen", "cuanto-y-a-quien", "que-se-vende", "quien-me-compra", "cotizar", "como-funciona"})


@unittest.skipUnless(shutil.which("node"), "hace falta Node")
class Fechas(unittest.TestCase):
    def test_formato_4_de_diciembre(self):
        self.assertIn("Dólar oficial del 27 de noviembre de 2026: Bs 11,85.", ref.pie_texto("2026-10", TC, FTC))
        anio = "new Date(Date.now() - 4 * 3600e3).getUTCFullYear()"
        for f in (APP, TIENDA):
            h = f.read_text(encoding="utf-8")
            meses = re.search(r"const MESES_L = (\[[^\]]+\]);", h).group(1)
            fn = re.search(r"const fecha = (f => \{.*?\});", h).group(1)
            js = (f"const MESES_L = {meses}; const fecha = {fn}; const a = {anio};"
                  "process.stdout.write(JSON.stringify([fecha(a + '-12-04'), fecha('2031-01-08'), fecha(a + '-03-01T10:00:00Z')]))")
            r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
            self.assertEqual(r, ["4 de diciembre", "8 de enero de 2031", "1 de marzo"], f.name)
        doc = (RAIZ / "src/portal/cotizacion_doc.js").read_text(encoding="utf-8")
        self.assertIn('return d.getDate() + " de " + MES[d.getMonth()] + " de " + d.getFullYear(); }', doc)


class Accesibilidad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = CSS.read_text(encoding="utf-8")

    def test_preferencias_del_sistema(self):
        self.assertIn("@media (prefers-reduced-motion:reduce)", self.css)
        self.assertRegex(self.css, r"@media \(prefers-reduced-transparency:reduce\)\{\s*\.side,[^{]*\.cf-indice")
        self.assertIn("@media (prefers-contrast:more){\n  :root{--pz-texto-2:#3A3D48", self.css)

    def test_foco_visible_y_desactivados(self):
        self.assertIn(":focus-visible{outline:3px solid", self.css)
        self.assertNotRegex(self.css, r"outline:\s*(0|none)")
        self.assertIn(".cat-veh .btn2:disabled{opacity:1;cursor:default}", self.css)   # sin transparencia: texto legible

    def test_tarjetas_de_acceso_de_la_tienda(self):
        t = (RAIZ / "src/tienda/plantilla_tienda.html").read_text(encoding="utf-8")
        self.assertIn(".empb .ec{padding:24px;background:rgba(255,255,255,.06)", t)   # no la pisa la tarjeta blanca común
        # En la entrada de la empresa, el texto de las tarjetas de acceso iba en blanco al 88 %: 4,28:1 (medido en el
        # sitio publicado después del cierre). En blanco pleno pasa el 4,5:1.
        app = (RAIZ / "src/simulador/plantilla_app.html").read_text(encoding="utf-8")
        self.assertIn(".acc-rol span{font-size:13px;color:#fff}", app)


if __name__ == "__main__":
    unittest.main()
