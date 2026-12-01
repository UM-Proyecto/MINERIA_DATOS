"""Piezta: el mes en curso (sin terminar) no se compara con meses completos.

- Con ventas en el mes de hoy, «¿Cómo vamos?» da la misma frase, el mismo mejor mes, el mismo promedio y la misma
  comparación con el año anterior que sin ellas: el mes en curso solo se muestra, al final del gráfico, con otro tono
  y «<mes> (en curso)». Cuando el mes termina, cuenta como cualquier otro.
- La frase principal compara los últimos 12 meses COMPLETOS con los 12 anteriores.
- Lo mismo en «¿Quién me compra?» y en el tablero de clientes: la tendencia de cada cliente (últimos 6 meses contra los
  6 anteriores) usa meses completos.
- Motor.dashboard, comoVamos, quienMeCompra y tableroClientes (motor.js) dan lo mismo que motor_ref.py con hoy.
- La plantilla pasa hoy al motor y dibuja la columna del mes en curso con otro tono.
"""
import copy
import json
import os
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
TC, FTC = 11.85, "2026-11-27"
EN_NOV, EN_DIC = "2026-11-29", "2026-12-01"   # noviembre en curso / noviembre ya terminado


def cargar():
    return json.loads(DATOS.read_text(encoding="utf-8"))


def con_ventas_de(d, mes, unidades=34):
    """Las ventas de prueba que inflaban noviembre: muchas unidades de un repuesto en un mes que recién empieza."""
    d = copy.deepcopy(d)
    cli = d["clientes"]["lista"][0]["cliente_id"]
    d["clientes"]["ventas"].append([mes, "REP-0001", cli, unidades])
    return d


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()
        cls.inf = con_ventas_de(cls.d, "2026-11")

    def test_el_mes_en_curso_no_cambia_las_cifras(self):
        base = ref.como_vamos(self.d, TC, EN_NOV, "12m", FTC)
        v = ref.como_vamos(self.inf, TC, EN_NOV, "12m", FTC)
        for k in ("frase", "ventas_bs", "cambio_pct"):
            self.assertEqual(v[k], base[k], k)
        self.assertEqual(v["piezas"]["valor"], base["piezas"]["valor"])
        for k in ("titulo", "promedio_bs", "promedio_pct"):
            self.assertEqual(v["meses"][k], base["meses"][k], k)
        self.assertNotIn("Noviembre", v["meses"]["titulo"])
        self.assertTrue(v["frase"].startswith("En los últimos 12 meses completos vendiste Bs "), v["frase"])

    def test_el_mes_en_curso_va_al_final_con_otro_tono(self):
        v = ref.como_vamos(self.inf, TC, EN_NOV, "12m", FTC)
        b = v["meses"]["barras"]
        self.assertEqual(len(b), 13)
        self.assertEqual([x["en_curso"] for x in b], [False] * 12 + [True])
        self.assertEqual((b[-1]["mes"], b[-1]["etiqueta"], b[-1]["mayor"]), ("2026-11", "nov", False))
        self.assertEqual(sum(x["mayor"] for x in b), 1)
        C = v["meses"]["en_curso"]
        self.assertEqual(C["etiqueta"], "Noviembre (en curso)")
        self.assertEqual(C["unidades"], 34)
        self.assertTrue(C["texto"].startswith("Noviembre va en curso (Bs "), C["texto"])
        self.assertIn("noviembre de 2026 va en curso, con Bs", v["meses"]["aria"])
        self.assertTrue(v["pie"].startswith("Ventas hasta noviembre de 2026;"), v["pie"])
        # «Desde 2022» tampoco lo suma.
        t0, t = ref.como_vamos(self.d, TC, EN_NOV, "todo", FTC), ref.como_vamos(self.inf, TC, EN_NOV, "todo", FTC)
        self.assertEqual((t["frase"], t["meses"]["titulo"], t["meses"]["promedio_bs"]), (t0["frase"], t0["meses"]["titulo"], t0["meses"]["promedio_bs"]))
        self.assertTrue(t["meses"]["barras"][-1]["en_curso"])

    def test_cuando_el_mes_termina_cuenta(self):
        v = ref.como_vamos(self.inf, TC, EN_DIC, "12m", FTC)
        self.assertIsNone(v["meses"]["en_curso"])
        self.assertEqual(v["meses"]["barras"][-1]["mes"], "2026-11")
        self.assertFalse(any(x["en_curso"] for x in v["meses"]["barras"]))
        self.assertNotEqual(v["ventas_bs"], ref.como_vamos(self.d, TC, EN_DIC, "12m", FTC)["ventas_bs"])

    def test_mismo_nombre_que_el_mes_en_curso_lleva_el_anio(self):
        v = ref.como_vamos(con_ventas_de(self.d, "2026-12"), TC, EN_DIC, "12m", FTC)
        b = v["meses"]["barras"]
        self.assertEqual([x["etiqueta"] for x in b if x["mes"][5:] == "12"], ["dic", "dic"])
        self.assertEqual(v["meses"]["titulo"], "Diciembre de 2025 fue tu mejor mes")
        self.assertEqual(ref.como_vamos(self.d, TC, EN_DIC, "12m", FTC)["meses"]["titulo"], "Diciembre fue tu mejor mes")

    def test_sin_hoy_como_antes(self):
        T = ref.dashboard(self.inf, TC)
        self.assertEqual(T["ultimo_mes"], "2026-11")
        self.assertIsNone(T["en_curso"])

    def test_dashboard_y_tendencia_de_clientes(self):
        T0, T = ref.dashboard(self.d, TC, EN_NOV), ref.dashboard(self.inf, TC, EN_NOV)
        self.assertEqual((T["ultimo_mes"], T["ult12_bs"], T["prev12_bs"]), (T0["ultimo_mes"], T0["ult12_bs"], T0["prev12_bs"]))
        self.assertEqual({c["id"]: (c["tendencia"], c["variacion_pct"]) for c in T["clientes"]},
                         {c["id"]: (c["tendencia"], c["variacion_pct"]) for c in T0["clientes"]})
        self.assertEqual(T["en_curso"]["mes"], "2026-11")
        self.assertEqual(T["en_curso"]["unidades"], 34)
        q0, q = ref.quien_me_compra(self.d, TC, FTC, EN_NOV), ref.quien_me_compra(self.inf, TC, FTC, EN_NOV)
        self.assertEqual((q["frase"], q["mejores"], q["bajan"]), (q0["frase"], q0["mejores"], q0["bajan"]))
        tc0, tc1 = ref.tablero_clientes(self.d, TC, EN_NOV), ref.tablero_clientes(self.inf, TC, EN_NOV)
        self.assertEqual(tc1["total"], tc0["total"])

    def test_un_mes_que_recien_empieza_sin_meses_completos(self):
        d = copy.deepcopy(self.d)
        d["clientes"]["ventas"] = [["2026-11", "REP-0001", d["clientes"]["lista"][0]["cliente_id"], 3]]
        v = ref.como_vamos(d, TC, EN_NOV, "12m", FTC)
        self.assertTrue(v["vacio"])
        self.assertEqual(v["frase"], "Este mes va en curso: todavía no hay un mes completo para comparar.")

    def test_sin_terminos_tecnicos(self):
        v = ref.como_vamos(self.inf, TC, EN_NOV, "12m", FTC)
        for s in (v["frase"], v["meses"]["en_curso"]["texto"], v["meses"]["en_curso"]["etiqueta"], v["meses"]["aria"]):
            self.assertIsNone(DICCIONARIO.search(s), s)
            self.assertIsNone(RX.search(s), s)

    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("hace falta Node")
        d, inf = self.d, self.inf
        cv = [[inf, TC, EN_NOV, "12m", FTC], [inf, TC, EN_NOV, "todo", FTC], [inf, TC, EN_DIC, "12m", FTC], [d, 12.2, EN_NOV, "12m", None], [con_ventas_de(d, "2026-12"), TC, EN_DIC, "12m", FTC]]
        db = [[inf, TC, EN_NOV], [inf, TC], [d, TC, EN_DIC]]
        qm = [[inf, TC, FTC, EN_NOV], [inf, TC, FTC]]
        tb = [[inf, TC, EN_NOV], [inf, TC]]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify({cv:C.cv.map(c=>M.comoVamos(...c)),db:C.db.map(c=>M.dashboard(...c)),"
                   "qm:C.qm.map(c=>M.quienMeCompra(...c)),tb:C.tb.map(c=>M.tableroClientes(...c))}))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump({"cv": cv, "db": db, "qm": qm, "tb": tb}, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = {"cv": [ref.como_vamos(*c) for c in cv], "db": [ref.dashboard(*c) for c in db],
              "qm": [ref.quien_me_compra(*c) for c in qm], "tb": [ref.tablero_clientes(*c) for c in tb]}
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = PLANTILLA.read_text(encoding="utf-8")

    def test_pasa_hoy_al_motor(self):
        for s in ("Motor.dashboard(DM(), tcHoy(), hoyBolivia())", "Motor.tableroClientes(DM(), tcHoy(), hoyBolivia())",
                  "Motor.quienMeCompra(DM(), tcHoy(), OF.fecha, hoyBolivia())", "Motor.comoVamos(Object.assign({}, DM(), {ventas_registradas: VENTAS_REG}), tcHoy(), hoyBolivia(), S.cvPer, OF.fecha)"):
            self.assertIn(s, self.h)
        self.assertNotIn("Motor.dashboard(DM(), tcHoy()))", self.h)

    def test_columna_en_curso(self):
        j = self.h.index("function cvColumnas(M){")
        js = self.h[j:self.h.index("function cvDona(C){", j)]
        self.assertIn('x.en_curso ? "curso"', js)
        self.assertIn("(en curso)</text>", js)
        self.assertIn(".cv-col rect.curso{fill:var(--pz-g4)", self.h)
        self.assertIn('<p class="cv-curso" id="cv-curso" hidden></p>', self.h)
        self.assertIn('$("cv-curso").textContent = M.en_curso ? M.en_curso.texto : ""', self.h)
        self.assertIn("(T.en_curso ? `<tr class=\"en-curso\"><td>${mesL(T.en_curso.mes)} (en curso)</td>", self.h)


if __name__ == "__main__":
    unittest.main()
