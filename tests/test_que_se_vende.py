"""Piezta fase 7: «¿Qué se vende más?» junta Importancia y ritmo de venta, Temporadas y la Predicción de ventas.

- Motor.queSeVende (motor.js) da lo mismo que que_se_vende (motor_ref.py), también con los niveles de la predicción
  cambiados para pasar por todas las acciones, con otra fecha y otro dólar, y sin predicción.
- Las cifras salen de rotacion, temporadas, reposicion y datos.prediccion; los nombres son los simples de REGLAS.md.
- Ninguna frase usa términos técnicos.
- La plantilla: una sola sección nueva (v-vende), las vistas de antes quedan en «Cómo funciona por dentro», barra
  apilada y columnas con role="img" y aria-label, chips con el porcentaje en el ícono «i», «Ver detalle en tablas».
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


def niveles_cruzados(d):
    """Cada repuesto con otro nivel, para pasar por todas las combinaciones de nivel y estado."""
    d = copy.deepcopy(d)
    for i, p in enumerate(d["prediccion"]["predicciones"]):
        p["nivel"] = ["alta", "media", "baja"][i % 3]
    return d


def sin_prediccion(d):
    d = copy.deepcopy(d)
    d["prediccion"] = {"predicciones": []}
    return d


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()
        cls.v = ref.que_se_vende(cls.d, TC, HOY, FTC)
        cls.rt = ref.rotacion(cls.d, TC)

    def test_frase_y_grupos(self):
        a = [r for r in self.rt["repuestos"] if r.get("clase_abc") == "A" and not r["sin_datos"]]
        pct = sum(r["pct_valor"] for r in a)
        self.assertEqual(self.v["frase"], f"{len(a)} repuestos no pueden faltar: dejan el {ref.miles_txt(pct)} % de tus ventas.")
        self.assertEqual([c["nombre"] for c in self.v["clases"]], ["Imprescindibles", "Importantes", "Ocasionales"])
        self.assertEqual(sum(c["n"] for c in self.v["clases"]), len([r for r in self.rt["repuestos"] if r.get("clase_abc") and not r["sin_datos"]]))
        self.assertAlmostEqual(sum(c["pct"] for c in self.v["clases"]), 100, delta=0.2)
        for c in self.v["clases"]:
            self.assertEqual(len(c["repuestos"]), c["n"])
            self.assertIn(c["nombre"] + ": " + c["texto"], self.v["barra_aria"])

    def test_acumulan(self):
        self.assertEqual(self.v["acumulan"]["n"], self.rt["acumulacion"])
        self.assertAlmostEqual(self.v["acumulan"]["valor_bs"], self.rt["valor_acumulado_bs"], places=2)
        self.assertIn(f"Bs {ref.miles_txt(self.rt['valor_acumulado_bs'])} parados", self.v["acumulan"]["texto"])

    def test_temporada(self):
        ind = ref.temporadas(self.d)["total"]["indice"]
        m = max(range(12), key=lambda i: ind[i])
        t = self.v["temporada"]
        self.assertEqual(t["frase"], f"{ref.MESES_TXT[m].capitalize()} se vende {ref.miles_txt((ind[m] - 1) * 100)} % más que un mes normal.")
        self.assertEqual(len(t["meses"]), 12)
        self.assertEqual([x["alta"] for x in t["meses"]], [x >= ref.TEMPORADA_ALTA for x in ind])
        self.assertEqual(sum(x["pico"] for x in t["meses"]), 1)
        self.assertIn(f"{ref.MESES_TXT[m]} {t['meses'][m]['vs_normal']}", t["aria"])
        self.assertIn("carparts", t["nota"])

    def test_proximo_mes(self):
        P = self.v["prediccion"]
        self.assertEqual(len(P["lista"]), len(self.d["prediccion"]["predicciones"]))
        self.assertEqual([x["de_cada_100"] for x in P["lista"]], sorted((x["de_cada_100"] for x in P["lista"]), reverse=True))
        chips = {"alta": "Muy probable", "media": "Posible", "baja": "Poco probable"}
        for x in P["lista"]:
            self.assertEqual(x["chip"], chips[x["nivel"]])
            self.assertNotIn("%", x["chip"])
            self.assertIn(f"En {x['de_cada_100']} de cada 100 casos", x["info"])
        rep = {a["id"]: a["estado"] for a in ref.reposicion(self.d, TC, HOY)}
        self.assertTrue(all(x["estado"] == rep[x["id"]] for x in P["lista"]))
        self.assertEqual(P["ver_todos"], f"Ver los {len(P['lista'])}")

    def test_todas_las_acciones(self):
        hoy = HOY
        filas = {"pedir_ya": {"estado": "pedir_ya"}, "pronto": {"estado": "pronto", "fecha_limite": "2026-12-25"}, "bien": {"estado": "bien"},
                 "sin_ventas": {"estado": "sin_ventas"}, "sin_datos": {"estado": "sin_datos"}}
        self.assertEqual(ref.accion_venta("alta", filas["pedir_ya"], hoy), "Pídelo ya: te queda poco y es muy probable que se venda.")
        self.assertEqual(ref.accion_venta("media", filas["pedir_ya"], hoy), "Pídelo ya: te queda poco.")
        self.assertTrue(ref.accion_venta("baja", filas["pedir_ya"], hoy).startswith("Pide lo justo"))
        self.assertEqual(ref.accion_venta("alta", filas["pronto"], hoy), "Pídelo antes del 25 de diciembre: es muy probable que se venda.")
        self.assertEqual(ref.accion_venta("baja", filas["pronto"], hoy), "Pídelo antes del 25 de diciembre.")
        self.assertEqual(ref.accion_venta("media", filas["bien"], hoy), "No hace falta pedir.")
        self.assertTrue(ref.accion_venta("alta", filas["sin_ventas"], hoy).startswith("No lo pidas"))
        self.assertTrue(ref.accion_venta("alta", filas["sin_datos"], hoy).startswith("Falta"))
        self.assertTrue(ref.accion_venta("alta", None, hoy).startswith("Falta"))

    def test_sin_prediccion(self):
        v = ref.que_se_vende(sin_prediccion(self.d), TC, HOY, FTC)
        self.assertEqual(v["prediccion"]["lista"], [])
        self.assertEqual(v["prediccion"]["resumen"], "Todavía no hay predicción.")

    def test_sin_terminos_tecnicos(self):
        textos = [self.v["frase"], self.v["barra_aria"], self.v["acumulan"]["texto"], self.v["temporada"]["frase"], self.v["temporada"]["aria"],
                  self.v["prediccion"]["resumen"], self.v["pie"]] + [x["accion"] + " " + x["info"] + " " + x["chip"] for x in
                                                                     ref.que_se_vende(niveles_cruzados(self.d), TC, HOY, FTC)["prediccion"]["lista"]]
        for s in textos:
            self.assertIsNone(DICCIONARIO.search(s), s)
            self.assertIsNone(RX.search(s), s)

    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("hace falta Node")
        d = self.d
        casos = [[d, TC, HOY, FTC], [niveles_cruzados(d), TC, HOY, FTC], [d, 12.4, "2027-02-10", None], [sin_prediccion(d), 11.75, "2026-03-15", FTC]]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify(C.map(c=>M.queSeVende(...c))))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(casos, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = [ref.que_se_vende(*c) for c in casos]
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = PLANTILLA.read_text(encoding="utf-8")
        cls.html = h
        i = h.index('<section class="vista vd" id="v-vende"')
        cls.sec = h[i:h.index('<section class="vista" id="v-temporadas"', i)]
        j = h.index("/* ==================== ¿QUÉ SE VENDE MÁS? (Piezta fase 7)")
        cls.js = h[j:h.index("/* ==================== ¿CUÁNTO PIDO Y A QUIÉN? (Piezta fase 6)", j)]

    def test_una_seccion_nueva(self):
        self.assertIn('{k:"que-se-vende", t:"¿Qué se vende más?", ic:"rt", vistas:["vende"], propia:true}', self.html)
        self.assertIn('rotacion:"vende", temporadas:"vende", predicciones:"vende"', self.html)
        for v in ("rotacion", "temporadas", "predicciones"):   # siguen, en «Cómo funciona por dentro»
            self.assertIn(f'id="v-{v}"', self.html)
            self.assertRegex(self.html, r'prest:\[[^\]]*"' + v + '"')

    def test_partes(self):
        for id_ in ("h1-vd", "vd-barra", "vd-clases", "vd-acu", "vd-meses", "vd-mes-frase", "vd-mes-nota", "vd-pred", "b-vd-pr", "t-vd-rep", "t-vd-mes", "t-vd-pr", "vd-pie"):
            self.assertIn(f'id="{id_}"', self.sec, id_)
        for t in ("Imprescindibles, importantes y ocasionales", "¿En qué meses se vende más?", "¿Qué se venderá el próximo mes?", "<summary>Ver detalle en tablas</summary>"):
            self.assertIn(t, self.sec + self.js)
        self.assertIn('<a href="#almacen">Ver en el almacén →</a>', self.js)
        self.assertIn("Motor.queSeVende(datosVende(), tcHoy(), hoyBolivia(), OF.fecha)", self.js)

    def test_graficos_y_chips(self):
        self.assertIn('role="img" aria-label="${esc(V.barra_aria)}"', self.js)
        self.assertIn('role="img" aria-label="${esc(T.aria)}"', self.js)
        self.assertIn("${esc(x.chip)}</span>${info(x.chip, x.info)}", self.js)   # el porcentaje va en la «i»

    def test_la_pagina_no_arma_frases_con_cifras(self):
        # Fuera del dibujo de las columnas (que solo pasa porcentajes a píxeles), la página no calcula.
        pintado = self.js[self.js.index("function pintarVende(){"):]
        self.assertNotRegex(pintado, r"\.reduce\(|Math\.round|/ *100\b")
        self.assertNotRegex(pintado, r"\b(Bs|%) *\$\{")

    def test_44_px(self):
        for r in (".vd-acu a{display:inline-flex;align-items:center;min-height:44px", ".vd-clase>summary{display:flex;gap:10px;align-items:center;min-height:44px",
                  ".cv-ver{margin-top:12px;min-height:44px", ".cv-detalle>summary{min-height:44px"):
            self.assertIn(r, self.html)


if __name__ == "__main__":
    unittest.main()
