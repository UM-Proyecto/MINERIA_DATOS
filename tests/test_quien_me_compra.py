"""Piezta fase 8: «¿Quién me compra?» con Motor.tableroClientes y Motor.dashboard.

- Motor.quienMeCompra (motor.js) da lo mismo que quien_me_compra (motor_ref.py): con los datos, con otro dólar, con
  más de 5 tipos de cliente y sin compras. «¿Cómo vamos?» sigue igual con la dona compartida (donaTipos).
- La frase «La mitad de tus ventas viene de N clientes.» sale del % real de los clientes, de mayor a menor.
- Chips por tendencia (últimos 6 meses contra los 6 anteriores), «Llámale…» para los que bajan 30 % o más, y la ficha de
  cada cliente (trimestres y sus 3 repuestos más comprados).
- Sin términos técnicos; la plantilla con la nota de demostración, SVG con role="img" y 44 px.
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
from test_como_vamos import con_seis_tipos, sin_ventas  # noqa: E402

DATOS = RAIZ / "data/processed/simulador/datos_app.json"
PLANTILLA = RAIZ / "src/simulador/plantilla_app.html"
MOTOR = RAIZ / "src/simulador/motor.js"
TC, FTC = 11.85, "2026-11-27"


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(DATOS.read_text(encoding="utf-8"))
        cls.q = ref.quien_me_compra(cls.d, TC, FTC)
        cls.T = ref.dashboard(cls.d, TC)

    def test_la_mitad(self):
        ac, n = 0, 0
        for c in self.T["clientes"]:
            ac += c["pct_total"]
            n += 1
            if ac >= 50:
                break
        self.assertEqual(self.q["frase"], f"La mitad de tus ventas viene de {n} clientes.")
        self.assertIn(f"dejan el {ref.miles_txt(self.T['top5_pct'])} % de lo vendido", self.q["sub"])

    def test_mejores_y_chips(self):
        m = self.q["mejores"]
        self.assertEqual([x["id"] for x in m], [c["id"] for c in self.T["clientes"][:5]])
        self.assertEqual(m[0]["ancho_pct"], 100)
        esperado = {"sube": "Compra más", "baja": "Compra menos", "estable": "Igual"}
        for x, c in zip(m, self.T["clientes"]):
            self.assertEqual(x["chip"]["txt"], esperado.get(c["tendencia"], x["chip"]["txt"]))
            self.assertIn(f"Bs {ref.miles_txt(c['ult6_bs'])}", x["chip"]["info"])
            self.assertTrue(x["ultima"].startswith("Última compra: "))
            self.assertNotIn("(ficticio)", x["nombre"])

    def test_bajan(self):
        ids = [c["id"] for c in sorted((c for c in self.T["clientes"] if c["variacion_pct"] is not None and c["variacion_pct"] <= -30),
                                       key=lambda c: (c["variacion_pct"], c["id"]))]
        self.assertEqual([x["id"] for x in self.q["bajan"]], ids)
        for x in self.q["bajan"]:
            c = next(c for c in self.T["clientes"] if c["id"] == x["id"])
            if c["ult6_bs"] > 0:
                self.assertEqual(x["sugerencia"], f"Llámale: compró {ref.miles_txt(abs(c['variacion_pct']))} % menos que antes.")
            else:
                self.assertEqual(x["sugerencia"], "Llámale: no te compró nada en los últimos 6 meses.")
        self.assertTrue(self.q["bajan_titulo"].startswith(f"{len(ids)} clientes bajaron sus compras"))

    def test_dona_y_fichas(self):
        self.assertEqual(self.q["dona"]["titulo"], "Los talleres mecánicos son más de la mitad de tus ventas")
        self.assertAlmostEqual(sum(p["pct"] for p in self.q["dona"]["porciones"]), 100, delta=0.3)
        self.assertEqual(len(self.q["fichas"]), len(self.T["clientes"]))
        f = self.q["fichas"]["CLI-01"]
        self.assertEqual(len(f["trimestres"]), len(self.T["trimestres"]))
        self.assertEqual(max(x["alto_pct"] for x in f["trimestres"]), 100)
        self.assertRegex(f["trimestres"][0]["etiqueta"], r"^[a-z]{3}–[a-z]{3} \d{4}$")
        self.assertEqual(len(f["top"]), 3)
        self.assertRegex(f["top"][0]["texto"], r"^\d+ unidad(es)?$")
        self.assertIn("Compras por trimestre de", f["trim_aria"])

    def test_casos_borde(self):
        self.assertEqual(len(ref.quien_me_compra(con_seis_tipos(self.d), TC, FTC)["dona"]["porciones"]), 5)
        v = ref.quien_me_compra(sin_ventas(self.d), TC, FTC)
        self.assertTrue(v["vacio"])
        self.assertIn("demostración", v["nota"])

    def test_sin_terminos_tecnicos(self):
        textos = [self.q["frase"], self.q["sub"], self.q["dona"]["titulo"], self.q["bajan_titulo"], self.q["nota"], self.q["pie"], self.q["mejores_aria"]]
        textos += [x["sugerencia"] for x in self.q["bajan"]] + [x["chip"]["txt"] + " " + x["chip"]["info"] for x in self.q["mejores"]]
        textos += [f["trim_aria"] for f in self.q["fichas"].values()]
        for s in textos:
            self.assertIsNone(DICCIONARIO.search(s), s)
            self.assertIsNone(RX.search(s), s)

    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("hace falta Node")
        casos = [[self.d, TC, FTC], [self.d, 12.4, None], [con_seis_tipos(self.d), TC, FTC], [sin_ventas(self.d), TC, FTC]]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify(C.map(c=>[M.quienMeCompra(...c), M.comoVamos(c[0],c[1],'2026-11-27','todo',c[2])])))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(casos, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = [[ref.quien_me_compra(*c), ref.como_vamos(c[0], c[1], "2026-11-27", "todo", c[2])] for c in casos]
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = PLANTILLA.read_text(encoding="utf-8")
        cls.html = h
        i = h.index('<section class="vista qm" id="v-compra"')
        cls.sec = h[i:h.index('<section class="vista" id="v-clientes"', i)]
        j = h.index("/* ==================== ¿QUIÉN ME COMPRA? (Piezta fase 8)")
        cls.js = h[j:h.index("/* ==================== ¿QUÉ SE VENDE MÁS? (Piezta fase 7)", j)]

    def test_una_seccion_nueva(self):
        self.assertIn('{k:"quien-me-compra", t:"¿Quién me compra?", ic:"cli", vistas:["compra"], propia:true}', self.html)
        self.assertIn('clientes:"compra"', self.html)
        self.assertIn('id="v-clientes"', self.html)   # sigue, en «Cómo funciona por dentro»
        self.assertRegex(self.html, r'prest:\["dashboard","clientes"\]')

    def test_partes(self):
        for id_ in ("h1-qm", "qm-sub", "qm-nota", "qm-dona", "qm-top", "qm-baja", "qm-pie", "qm-panel", "qm-panel-cuerpo"):
            self.assertIn(f'id="{id_}"', self.sec, id_)
        self.assertIn("Clientes que compran menos", self.sec)
        self.assertIn('class="alm-panel"', self.sec)
        self.assertIn("Motor.quienMeCompra(DM(), tcHoy(), OF.fecha, hoyBolivia())", self.js)
        for t in ("Sus compras por trimestre", "Sus 3 repuestos más comprados", "$(\"qm-nota\").textContent = V.nota"):
            self.assertIn(t, self.js)

    def test_graficos_y_44_px(self):
        self.assertIn('role="img" aria-label="${esc(x.nombre)}: ${esc(x.monto_txt)}"', self.js)
        self.assertIn('role="img" aria-label="${esc(F.trim_aria)}"', self.js)
        self.assertIn("cvDona(V.dona)", self.js)
        self.assertIn(".qm-cli{min-height:44px", self.html)

    def test_la_pagina_no_calcula(self):
        pintado = self.js[self.js.index("function pintarCompra(){"):self.js.index("function abrirCliente(")]
        self.assertNotRegex(pintado, r"\.reduce\(|Math\.|\* *100|/ *100")


if __name__ == "__main__":
    unittest.main()
