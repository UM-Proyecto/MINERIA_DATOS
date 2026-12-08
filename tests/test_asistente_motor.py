"""Asistente «Pregúntale a Piezta»: las dos funciones nuevas del motor (motor.js y su copia en motor_ref.py).

- Motor.coberturaRepuesto: los días que alcanza un repuesto con y sin lo que viene en camino, sobre la fila de
  Motor.reposicion (las cifras con camino son las mismas de esa fila).
- Motor.proveedoresParecidos: los proveedores que cuestan menos de 1 % más que el más barato.
- JavaScript y Python dan lo mismo en casos fijos (los de test_reposicion, más uno con costos casi iguales).
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src", "simulador"))
sys.path.insert(0, os.path.dirname(__file__))
import motor_ref as ref  # noqa: E402
from test_reposicion import cargar, casos  # noqa: E402
from test_temporadas_cotizar import diferencias  # noqa: E402

MOTOR = os.path.join(RAIZ, "src", "simulador", "motor.js")
IDS = ["REP-0022", "REP-0001", "REP-0002", "REP-0023", "REP-0030", "REP-NO-EXISTE"]

RUNNER = r"""
const fs = require("fs");
const M = require(process.argv[2]);
const C = JSON.parse(fs.readFileSync(process.argv[3], "utf8")), IDS = JSON.parse(process.argv[4]);
process.stdout.write(JSON.stringify(C.map(([D, tc, h]) => ({
  cob: IDS.map(id => M.coberturaRepuesto(D, tc, h, id)),
  par: IDS.slice(0, 5).map(id => M.proveedoresParecidos(D, id, tc)) }))));
"""


class Equivalencia(unittest.TestCase):
    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("node no está instalado")
        cs = casos(cargar())
        with tempfile.TemporaryDirectory() as tmp:
            ruta, run = os.path.join(tmp, "c.json"), os.path.join(tmp, "r.js")
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(cs, f)
            with open(run, "w", encoding="utf-8") as f:
                f.write(RUNNER)
            js = json.loads(subprocess.run(["node", run, MOTOR, ruta, json.dumps(IDS)], capture_output=True, text=True,
                                           encoding="utf-8", check=True).stdout)
        py = [{"cob": [ref.cobertura_repuesto(d, tc, h, i) for i in IDS],
               "par": [ref.proveedores_parecidos(d, i, tc) for i in IDS[:5]]} for d, tc, h in cs]
        self.assertEqual(diferencias(py, js), [])


class Cobertura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()

    def test_con_camino_es_la_fila_de_reposicion(self):
        fila = next(x for x in ref.reposicion(self.d, 11.75, "2026-12-08") if x["id"] == "REP-0022")
        c = ref.cobertura_repuesto(self.d, 11.75, "2026-12-08", "REP-0022")
        self.assertEqual(c["dias_con_camino"], fila["dias_que_alcanza"])
        self.assertEqual((c["stock"], c["en_camino"], c["estado"]), (fila["stock"], fila["en_camino"], fila["estado"]))
        self.assertAlmostEqual(c["dias_sin_camino"], fila["stock"] / fila["venta_diaria"])
        self.assertLess(c["dias_sin_camino"], c["dias_con_camino"])

    def test_sin_ventas_no_da_dias(self):
        c = ref.cobertura_repuesto(self.d, 11.75, "2026-12-08", "REP-0023")
        self.assertEqual(c["estado"], "sin_ventas")
        self.assertIsNone(c["dias_sin_camino"])
        self.assertIsNone(ref.cobertura_repuesto(self.d, 11.75, "2026-12-08", "REP-NO-EXISTE"))


class Parecidos(unittest.TestCase):
    def test_bujia_de_iridio_tres_empatados(self):
        p = ref.proveedores_parecidos(cargar(), "REP-0022", 11.75)
        self.assertEqual(p["parecidos"], ["PROV-CN-02", "PROV-BR-03", "PROV-US-02"])
        self.assertFalse(p["decide_costo"])
        self.assertEqual([x["proveedor_id"] for x in p["proveedores"]],
                         [x["proveedor_id"] for x in ref.comparar_proveedores(cargar(), "REP-0022", 11.75)])

    def test_umbral_de_uno_por_ciento(self):
        d = cargar()
        rep = next(r for r in d["repuestos"] if r["repuesto_id"] == "REP-0022")
        lista = ref.comparar_proveedores(d, "REP-0022", 11.75)
        mn = lista[0]["total_bs"]
        # Con proveedores falsos: uno a +0,5 %, otro a +1,5 % del más barato (mismo incoterm, plazo distinto).
        base = next(p for p in d["proveedores"] if p["proveedor_id"] == lista[0]["proveedor_id"])
        d["proveedores"] = [base, dict(base, proveedor_id="P-MEDIO", plazo_normal_dias=20), dict(base, proveedor_id="P-UNO-Y-MEDIO")]
        orig = ref.costo_puesto

        def costo(r, p, tc):
            c = dict(orig(r, p, tc))
            k = {"P-MEDIO": 1.005, "P-UNO-Y-MEDIO": 1.015}.get(p["proveedor_id"], 1)
            c["total_bs"] = c["total_bs"] * k
            return c
        ref.costo_puesto = costo
        try:
            p = ref.proveedores_parecidos(d, rep["repuesto_id"], 11.75)
        finally:
            ref.costo_puesto = orig
        self.assertEqual(p["parecidos"], [base["proveedor_id"], "P-MEDIO"])
        self.assertEqual([x["diferencia_pct"] for x in p["proveedores"]], [0.0, 0.5, 1.5])
        self.assertAlmostEqual(mn, p["proveedores"][0]["total_bs"])


if __name__ == "__main__":
    unittest.main()
