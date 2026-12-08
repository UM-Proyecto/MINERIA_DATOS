"""Piezta fase 9: «Cómo funciona por dentro», la única pantalla con términos técnicos (para el docente y la defensa).

- Motor.comoFunciona (motor.js) da lo mismo que como_funciona (motor_ref.py), con la simulación de Monte Carlo y sin ella.
- Sus cifras son las de las funciones del motor y de datos_app.json: rotacion, alertas, reposicion, pronostico,
  simular, quiebreDolar, sensibilidad y la validación de src/analisis/prediccion_venta.
- La lista de funciones del motor que tienen copia en Python es la que exporta el motor.
- generar_app.py cuenta las pruebas al armar la página (la sección «Calidad» no escribe cifras a mano).
- La plantilla: siete secciones y un anexo, índice fijo, las pantallas técnicas de antes dentro de cada sección,
  región técnica marcada (la prueba de lenguaje simple no la mira), gráfico de calibración con role="img".
"""
import importlib.util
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

DATOS = RAIZ / "data/processed/simulador/datos_app.json"
PLANTILLA = RAIZ / "src/simulador/plantilla_app.html"
MOTOR = RAIZ / "src/simulador/motor.js"
HOY, TC, FTC = "2026-11-27", 11.85, "2026-11-27"


def node():
    return shutil.which("node") is not None


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(DATOS.read_text(encoding="utf-8"))
        cls.c = ref.como_funciona(cls.d, TC, HOY, FTC, False)

    def test_datos(self):
        D = self.c["datos"]
        self.assertEqual(D["ventas"]["repuestos"], len(self.d["ventas"]))
        self.assertEqual(D["dolar"]["dias"], len(self.d["tc"]["serie"]))
        self.assertEqual(D["dolar"]["hasta"], self.d["tc"]["serie"][-1][0])
        self.assertEqual({f["origen"] for f in D["flete"]}, {p["origen"] for p in self.d["proveedores"]})
        self.assertTrue(any(f["real"] for f in D["flete"]))
        self.assertEqual(D["demo"]["clientes"], len(self.d["clientes"]["lista"]))
        # Sin marcas internas de las fuentes en lo que se muestra.
        self.assertNotRegex(json.dumps(D, ensure_ascii=False), r"SCRUM-\d|HU-\d|SINTÉTIC|ficticio")

    def test_clasificacion(self):
        RT = ref.rotacion(self.d, TC)
        A = [r for r in RT["repuestos"] if r.get("clase_abc") == "A" and not r["sin_datos"]]
        self.assertEqual(self.c["clasificacion"]["abc"]["a"], len(A))
        self.assertAlmostEqual(self.c["clasificacion"]["abc"]["a_pct"], sum(r["pct_valor"] for r in A), places=1)
        ej = self.c["clasificacion"]["demanda"]["ejemplo"]
        rep = next(r for r in self.d["repuestos"] if r["repuesto_id"] == ej["id"])
        self.assertEqual((ej["adi"], ej["tipo"]), (round(rep["adi"], 4), rep["tipo_demanda"]))
        self.assertAlmostEqual(ej["adi"], ej["meses_con_dato"] / ej["meses_con_venta"], places=2)

    def test_pronostico(self):
        P = self.c["pronostico"]
        pr = ref.pronostico(self.d["ventas"][self.c["ejemplo"]["id"]], "irregular")
        self.assertAlmostEqual(P["sba"]["mensual"], pr["unidades_mes"], places=4)
        self.assertAlmostEqual(P["sba"]["factor"] * P["sba"]["z"] / P["sba"]["p"], P["sba"]["mensual"], places=3)
        self.assertEqual(P["u12"], sum(P["ultimos12"]))

    def test_reposicion(self):
        R = self.c["reposicion"]
        rep = {a["id"]: a for a in ref.reposicion(self.d, TC, HOY)}
        al = {a["id"]: a for a in ref.alertas(self.d, TC)}
        self.assertEqual([x["id"] for x in R["tabla"]], ["REP-0022", "REP-0023", "REP-0029", "REP-0030"])
        for x in R["tabla"]:
            self.assertEqual((x["nueva"], x["clasica"]), (rep[x["id"]]["etiqueta"], al[x["id"]]["etiqueta"]))
        n = R["nueva"]
        self.assertAlmostEqual(n["dias_que_alcanza"] - (n["plazo"] + n["reserva"]), n["dias_para_pedir"], places=1)

    def test_logistica(self):
        L = self.c["logistica"]
        self.assertAlmostEqual(L["p"], L["p_portal"], places=3)
        self.assertAlmostEqual(L["constante"] + sum(t["aporte"] for t in L["terminos"]), L["z"], places=3)
        V = self.d["prediccion"]["validacion"]
        self.assertEqual(L["modelo"], V["modelo"])
        self.assertEqual(L["calibracion"], V["calibracion"])

    def test_funciones_del_motor(self):
        if not node():
            self.skipTest("hace falta Node")
        exp = json.loads(subprocess.run(["node", "-e", "process.stdout.write(JSON.stringify(Object.keys(require(process.argv[1]))))", str(MOTOR)],
                                        capture_output=True, text=True, check=True).stdout)
        self.assertEqual(sorted(self.c["calidad"]["funciones"]), sorted(k for k in exp if k not in ("TRAMOS_EJEMPLO", "_interno")))

    def test_js_y_python_dan_lo_mismo(self):
        if not node():
            self.skipTest("hace falta Node")
        casos = [[self.d, TC, HOY, FTC, True], [self.d, 12.4, "2027-02-10", None, False]]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify(C.map(c=>M.comoFunciona(...c))))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(casos, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = [ref.como_funciona(*c) for c in casos]
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])
        mc = py[0]["montecarlo"]
        self.assertEqual([a["k"] for a in mc["alternativas"]], ["A", "B", "C", "D"])
        self.assertIn(mc["mejor"], "ABCD")
        self.assertEqual({x["supuesto"] for x in mc["sensibilidad"]}, {"dolar", "venta", "atraso"})


class ConteoDePruebas(unittest.TestCase):
    def test_cuenta_las_pruebas(self):
        spec = importlib.util.spec_from_file_location("generar_app", RAIZ / "src/simulador/generar_app.py")
        g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
        c = g.contar_pruebas()
        self.assertEqual(c["archivos"], len(list((RAIZ / "tests").glob("test_*.py"))))
        self.assertGreaterEqual(c["pruebas"], 380)
        self.assertIn("como_funciona", c["e2e_nombres"])
        self.assertGreaterEqual(c["equivalencia"], 5)


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = PLANTILLA.read_text(encoding="utf-8")
        cls.html = h
        i = h.index('<section class="vista cf" id="v-mineria"')
        cls.sec = h[i:h.index("</section>\n  <p class=\"nota-datos\">", i)]
        j = h.index("const CF_SECCIONES = [")
        cls.js = h[j:h.index("/* técnico: fin */", h.index("function pintarMineria(){"))]

    def test_siete_secciones_y_anexo(self):
        claves = re.findall(r'\{k:"(\w+)", t:"([^"]+)", n:"([^"]+)"', self.js)
        # Piezta tienda: la sección 8, demanda no atendida (el registro propio de lo que piden y no hay).
        self.assertEqual([c[0] for c in claves], ["datos", "clasif", "pron", "repo", "mc", "logit", "calidad", "demanda", "ing"])
        self.assertEqual([c[2] for c in claves], ["1", "2", "3", "4", "5", "6", "7", "8", "+"])
        self.assertIn('{k:"mc", t:"Simulación de Monte Carlo", n:"5", nuevas:["cap"], prest:["simulador"]}', self.js)
        for t in ("Qué pregunta responde", "Fórmula", "Ejemplo con un repuesto real", "Dónde se usa en Piezta"):
            self.assertIn(t, self.js)

    def test_region_tecnica(self):
        # Toda la sección y su código están marcados: la prueba de lenguaje simple no los mira.
        self.assertTrue(self.sec.split("\n")[1].strip().startswith("<!-- /* técnico: inicio */"))
        self.assertIn("<!-- /* técnico: fin */ -->", self.sec)
        antes = self.html[:self.html.index("const CF_SECCIONES = [")]
        self.assertGreater(antes.rindex("/* técnico: inicio */"), antes.rindex("/* técnico: fin */"))

    def test_indice_fijo_y_accesible(self):
        self.assertIn('<nav class="cf-indice" aria-label="Secciones de Cómo funciona por dentro">', self.sec)
        self.assertIn(".cf-indice{position:sticky;top:16px", self.html)
        self.assertIn(".cf-indice button{width:100%;min-height:44px", self.html)
        self.assertIn('class="cf-cal" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(aria)}"', self.js)
        self.assertIn(".cf-mas>summary{min-height:44px", self.html)

    def test_cifras_del_motor(self):
        self.assertIn("Motor.comoFunciona(cfDatos(), tcHoy(), hoyBolivia(), OF.fecha, false)", self.js)
        self.assertIn("D.calidad", self.js)
        self.assertNotIn("1.500", self.js)
        self.assertNotRegex(self.js, r"de 9 a 15|−30 % a \+30 %")

    def test_las_pantallas_tecnicas_siguen_a_mano(self):
        prest = {v for g in re.findall(r"prest:\[([^\]]*)\]", self.js) for v in re.findall(r'"(\w+)"', g)}
        self.assertEqual(prest, {"dashboard", "clientes", "rotacion", "temporadas", "alertas", "plan", "simulador", "predicciones"})
        self.assertIn('{k:"como-funciona", t:"Cómo funciona por dentro", ic:"mn", vistas:["mineria"], pie:true, propia:true}', self.html)


if __name__ == "__main__":
    unittest.main()
