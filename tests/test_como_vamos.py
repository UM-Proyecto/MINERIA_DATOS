"""Piezta fase 5: la pregunta «¿Cómo vamos?» rediseñada.

- Motor.comoVamos (motor.js) da lo mismo que como_vamos (motor_ref.py) en los dos períodos y en casos borde: sin ventas,
  más de 5 tipos de cliente (la dona junta el resto en «Otros»), un año igual al anterior y sin temporada alta.
- Las cifras salen de las funciones que ya usan las otras pantallas (dashboard, reposicion, almacen, temporadas).
- Las frases y los títulos son conclusiones armadas con los datos y no usan términos técnicos.
- La plantilla: frase arriba, control de período, tres tarjetas, gráficos con role="img" y aria-label, «Ver detalle en
  tablas» y la fecha de los datos y del dólar al pie.
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src" / "simulador"))
sys.path.insert(0, os.path.dirname(__file__))
import motor_ref as ref  # noqa: E402
from test_temporadas_cotizar import diferencias  # noqa: E402
from test_lenguaje_simple import RX  # noqa: E402
from test_almacen import DICCIONARIO  # noqa: E402

DATOS = RAIZ / "data/processed/simulador/datos_app.json"
PLANTILLA = RAIZ / "src/simulador/plantilla_app.html"
MOTOR = RAIZ / "src/simulador/motor.js"
HOY, TC, FTC = "2026-11-27", 11.85, "2026-11-27"


def cargar():
    return json.loads(DATOS.read_text(encoding="utf-8"))


def node():
    return shutil.which("node") is not None


def con_seis_tipos(d):
    """Seis tipos de cliente: la dona tiene que mostrar 4 y juntar el resto en «Otros»."""
    d = copy.deepcopy(d)
    for i, c in enumerate(d["clientes"]["lista"][:4]):
        c["tipo"] = ["Taller mecánico", "Repuestera", "Flota de empresa", "Particular", "Camión de reparto", "Lubricentro"][i % 6]
    d["clientes"]["lista"][4]["tipo"] = "Camión de reparto"
    d["clientes"]["lista"][5]["tipo"] = "Lubricentro"
    return d


def sin_ventas(d):
    d = copy.deepcopy(d)
    d["clientes"]["ventas"] = []
    return d


def anio_igual(d):
    """Copia las ventas de hace 12 a 23 meses en los últimos 12: mismo dinero que el año pasado."""
    d = copy.deepcopy(d)
    v = d["clientes"]["ventas"]
    ult = max(x[0] for x in v)
    d12, d24 = ref.mes_menos(ult, 11), ref.mes_menos(ult, 23)
    previas = [x for x in v if d24 <= x[0] < d12]
    d["clientes"]["ventas"] = [x for x in v if x[0] < d12] + [[ref.mes_menos(x[0], -12)] + x[1:] for x in previas]
    return d


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()
        cls.a = ref.como_vamos(cls.d, TC, HOY, "12m", FTC)
        cls.t = ref.como_vamos(cls.d, TC, HOY, "todo", FTC)
        cls.T = ref.dashboard(cls.d, TC)

    def test_frase_del_anio(self):
        self.assertRegex(self.a["frase"], r"^En los últimos 12 meses completos vendiste Bs [\d.]+, un \d+ % (más|menos) que en los 12 anteriores\.$")
        self.assertAlmostEqual(self.a["ventas_bs"], ref.redondear(self.T["ult12_bs"], 2), places=2)
        self.assertRegex(self.t["frase"], r"^Desde \w+ de \d{4} vendiste Bs [\d.]+ en \d+ meses\.$")
        self.assertAlmostEqual(self.t["ventas_bs"], ref.redondear(self.T["total"]["monto_bs"], 2), places=2)
        # La frase del menú es la misma.
        self.assertEqual(ref.respuestas_menu(self.d, TC, HOY)["como-vamos"], self.a["frase"])

    def test_el_periodo_cambia_las_cifras(self):
        for k in ("frase", "ventas_bs"):
            self.assertNotEqual(self.a[k], self.t[k], k)
        self.assertNotEqual(self.a["piezas"]["valor"], self.t["piezas"]["valor"])
        self.assertEqual(len(self.a["meses"]["barras"]), 12)
        self.assertEqual(len(self.t["meses"]["barras"]), len(self.T["meses"]))
        self.assertNotEqual(self.a["clientes"]["porciones"], self.t["clientes"]["porciones"])
        self.assertNotEqual(self.a["tipos"]["lista"], self.t["tipos"]["lista"])
        self.assertEqual([p["t"] for p in self.a["periodos"]], ["Últimos 12 meses", "Desde " + self.T["meses"][0][:4]])

    def test_tarjetas_de_hoy(self):
        rep = ref.reposicion(self.d, TC, HOY)
        ya = [x for x in rep if x["estado"] == "pedir_ya"]
        self.assertEqual(self.a["comprar"]["n"], len(ya))
        self.assertAlmostEqual(self.a["comprar"]["costo_bs"], sum(x["costo_bs"] for x in ya), places=2)
        sv = ref.almacen(self.d, TC, HOY)["sin_ventas"]
        self.assertAlmostEqual(self.a["parado"]["valor_bs"], sv["valor_parado_bs"], places=2)
        self.assertEqual(self.a["parado"]["n"], len(sv["repuestos"]))
        self.assertEqual(self.a["comprar"], self.t["comprar"])   # no cambian con el período

    def test_ventas_de_cada_mes(self):
        b = self.a["meses"]["barras"]
        alto = max(b, key=lambda x: x["monto_bs"])
        self.assertEqual(sum(x["mayor"] for x in b), 1)
        self.assertTrue([x for x in b if x["mayor"]][0]["monto_bs"] == alto["monto_bs"])
        self.assertEqual(alto["alto_pct"], 100)
        mes = ref.MESES_TXT[int([x for x in b if x["mayor"]][0]["mes"][5:7]) - 1]
        self.assertEqual(self.a["meses"]["titulo"], mes.capitalize() + " fue tu mejor mes")
        prom = sum(x["monto_bs"] for x in b) / len(b)
        self.assertIn(f"Bs {ref.miles_txt(prom)} al mes", self.a["meses"]["sub"])
        self.assertIn("El más alto es", self.a["meses"]["aria"])

    def test_temporada(self):
        ind = ref.temporadas(self.d)["total"]["indice"]
        m = max(range(12), key=lambda i: ind[i])
        self.assertTrue(self.a["temporada"].startswith(f"En {ref.MESES_TXT[m]} se vende {ref.miles_txt((ind[m] - 1) * 100)} % más"))

    def test_dona_y_tipos(self):
        c = self.a["clientes"]
        self.assertLessEqual(len(c["porciones"]), 5)
        self.assertAlmostEqual(sum(p["pct"] for p in c["porciones"]), 100, delta=0.3)
        self.assertEqual(c["centro_pct"], c["porciones"][0]["pct_txt"])
        self.assertEqual(c["titulo"], "Los talleres mecánicos son más de la mitad de tus ventas")
        t = self.a["tipos"]
        self.assertEqual(t["ver_todos"], f"Ver los {len(t['lista'])} tipos")
        self.assertEqual(t["lista"][0]["ancho_pct"], 100)
        self.assertTrue(t["titulo"].endswith("son lo que más vendes"))
        self.assertAlmostEqual(sum(x["monto_bs"] for x in t["lista"]), self.a["ventas_bs"], delta=1)

    def test_mas_de_cinco_tipos_de_cliente(self):
        c = ref.como_vamos(con_seis_tipos(self.d), TC, HOY, "todo", FTC)["clientes"]
        self.assertEqual(len(c["porciones"]), 5)
        self.assertEqual(c["porciones"][-1]["tipo"], "Otros")

    def test_plurales(self):
        casos = {"Taller mecánico": "los talleres mecánicos", "Flota de empresa": "las flotas de empresa", "Kit de embrague": "los kits de embrague",
                 "Pastillas de freno": "las pastillas de freno", "Cubo y rodamiento de rueda": "los cubos y rodamientos de rueda",
                 "Camión de reparto": "los camiones de reparto", "Amortiguador": "los amortiguadores", "Particular": "los particulares",
                 "Bujía de encendido": "las bujías de encendido", "Correa de distribución": "las correas de distribución"}
        for s, esperado in casos.items():
            p = ref.plural_nombre(s)
            self.assertEqual(p["articulo"] + " " + p["texto"], esperado)

    def test_casos_borde(self):
        v = ref.como_vamos(sin_ventas(self.d), TC, HOY, "12m", FTC)
        self.assertTrue(v["vacio"])
        self.assertEqual(v["frase"], "Todavía no hay ventas registradas.")
        ig = ref.como_vamos(anio_igual(self.d), TC, HOY, "12m", FTC)
        self.assertTrue(ig["frase"].endswith(", lo mismo que en los 12 anteriores."), ig["frase"])

    def test_sin_terminos_tecnicos(self):
        for v in (self.a, self.t):
            textos = [v["frase"], v["piezas"]["texto"], v["comprar"]["texto"], v["parado"]["texto"], v["meses"]["titulo"], v["meses"]["sub"],
                      v["temporada"], v["clientes"]["titulo"], v["tipos"]["titulo"], v["pie"]]
            for s in textos:
                self.assertIsNone(DICCIONARIO.search(s), s)
                self.assertIsNone(RX.search(s), s)
                self.assertNotIn("(ficticio)", s)
        self.assertEqual(self.a["pie"], "Ventas hasta octubre de 2026; clientes, precios y stock de demostración. Dólar oficial del 27 de noviembre de 2026: Bs 11,85.")

    def test_js_y_python_dan_lo_mismo(self):
        if not node():
            self.skipTest("hace falta Node")
        d = self.d
        casos = [[d, TC, HOY, "12m", FTC], [d, TC, HOY, "todo", FTC], [d, 12.2, "2027-01-31", "12m", None],
                 [con_seis_tipos(d), TC, HOY, "todo", FTC], [sin_ventas(d), TC, HOY, "12m", FTC], [anio_igual(d), 11.75, "2026-03-15", "12m", FTC]]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify(C.map(c=>M.comoVamos(...c))))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(casos, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = [ref.como_vamos(*c) for c in casos]
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = PLANTILLA.read_text(encoding="utf-8")
        i = h.index('<section class="vista cv" id="v-dashboard"')
        cls.sec = h[i:h.index("<!-- ============ PREDICCIONES", i)]
        j = h.index("function cvColumnas(M){")
        cls.js = h[j:h.index("function pintarTablasVentas(){", j)]
        cls.html = h

    def test_partes_de_la_pantalla(self):
        for id_ in ("h1-db", "cv-per", "cv-tarjetas", "cv-mes-tit", "cv-mes-graf", "cv-temporada", "cv-cli-tit", "cv-cli", "cv-tip-tit", "cv-tip", "b-cv-tip", "cv-pie",
                    "t-db-mes", "t-db-anio", "t-db-rep"):
            self.assertIn(f'id="{id_}"', self.sec, id_)
        self.assertIn("<summary>Ver detalle en tablas</summary>", self.sec)
        self.assertIn('href="#comprar"', self.js)
        self.assertIn('{k:"como-vamos", t:"¿Cómo vamos?", ic:"db", vistas:["dashboard"], propia:true}', self.html)

    def test_la_pagina_no_calcula_cifras(self):
        # Solo muestra lo que devuelve el motor: nada de sumas, promedios ni porcentajes en el pintado.
        self.assertIn("Motor.comoVamos(", self.js)
        self.assertNotRegex(self.js, r"\.reduce\(|Math\.max\(\.\.\.|/ *100 *\*|\* *100\b")
        self.assertNotRegex(self.js, r"\b(Bs|bolivianos) [\d.]+")

    def test_graficos_accesibles(self):
        self.assertEqual(len(re.findall(r'role="img" aria-label="\$\{esc\(', self.js)), 3)

    def test_botones_de_44_px(self):
        for r in (".pz-seg.cv-seg button{min-height:44px", ".cv-ver{margin-top:12px;min-height:44px", ".cv-t a{display:inline-flex;align-items:center;min-height:44px",
                  ".cv-detalle>summary{min-height:44px"):
            self.assertIn(r, self.html)


if __name__ == "__main__":
    unittest.main()
