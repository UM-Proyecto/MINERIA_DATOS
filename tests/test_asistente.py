"""Asistente «Pregúntale a Piezta» (src/asistente y POST /api/asistente), sin llamar a la API real.

Un env.AI falso (tests/_asistente_falso.js) responde con la forma de glm-4.7-flash en Workers AI y decide con reglas
simples, así que estas pruebas revisan el bucle del orquestador, las herramientas y la ruta, no la calidad del modelo:
1. «¿Qué pido hoy?» se enruta al agente de reposición (que solo ve sus herramientas).
2. Una pregunta compuesta llama a proveedores y a demanda (4 llamadas al modelo para responder).
3. El verificador rechaza una cifra inventada y el orquestador corrige; si sigue inventando, no se muestra.
4. Cada herramienta devuelve lo mismo que el motor (REP-0022 en estado pedir_ya) y no cambia los datos.
5. El límite diario, el largo del texto y el 503 sin binding (y con la cuota de Workers AI agotada).
6. La ruta exige el rol importador.
Además: los topes (2 especialistas, 6 herramientas, 2 correcciones, tiempo), una herramienta ajena no corre, la traza
en orden y el modelo en una sola constante.
"""
import importlib.util
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "data/processed/simulador/datos_app.json"
AS = RAIZ / "src/asistente"


def node_con_sqlite():
    return shutil.which("node") is not None and subprocess.run(["node", "-e", "require('node:sqlite')"], capture_output=True).returncode == 0


def correr(*args):
    return json.loads(subprocess.run(["node", "--no-warnings", *map(str, args)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def pasos(traza):
    return [(t["agente"], t["herramienta"]) for t in traza]


@unittest.skipIf(shutil.which("node") is None, "node no está instalado")
class Orquestador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = correr(RAIZ / "tests/_asistente_runner.js", DATOS)

    def test_1_que_pido_hoy_va_a_reposicion(self):
        p = self.r["pido"]
        self.assertEqual(pasos(p["traza"]), [("orquestador", "delegar_reposicion"), ("reposicion", "pedir_hoy"),
                                             ("orquestador", None), ("verificador", None)])
        self.assertEqual(p["herramientas_especialista"], ["pedir_hoy", "stock_repuesto"])
        self.assertEqual(p["llamadas"], {"respuesta": 3, "verificacion": 1})
        self.assertTrue(p["verificada"])
        self.assertTrue(p["sin_razonamiento"])
        self.assertEqual(set(p["modelos"]), {self.r["modelo"]})

    def test_2_pregunta_compuesta_llama_a_proveedores_y_demanda(self):
        c = self.r["compuesta"]
        agentes = [a for a, h in pasos(c["traza"]) if h]
        self.assertEqual(agentes, ["orquestador", "proveedores", "orquestador", "demanda"])
        self.assertIn(("proveedores", "comparar_proveedores"), pasos(c["traza"]))
        self.assertIn(("demanda", "prediccion_venta"), pasos(c["traza"]))
        self.assertEqual([t["argumentos"].get("repuesto") for t in c["traza"] if t["herramienta"] in ("comparar_proveedores", "prediccion_venta")],
                         ["bujía de iridio", "bujía de iridio"])
        self.assertEqual(c["llamadas"]["respuesta"], 4)
        self.assertTrue(c["verificada"])

    def test_3_el_verificador_rechaza_una_cifra_inventada_y_se_corrige(self):
        c = self.r["corrige"]
        resumenes = [t["resumen"] for t in c["traza"] if t["agente"] in ("verificador", "orquestador") and not t["herramienta"]]
        self.assertEqual(resumenes, ["redactó la respuesta", "1 cifra sin respaldo: 98.765", "corrigió la respuesta (vuelta 1 de 2)",
                                     "todas las cifras tienen respaldo"])
        self.assertNotIn("98.765", c["respuesta"])
        self.assertTrue(c["verificada"])
        self.assertEqual(c["llamadas"], {"respuesta": 4, "verificacion": 2})

    def test_3b_si_sigue_inventando_no_se_muestra(self):
        s = self.r["se_rinde"]
        self.assertFalse(s["verificada"])
        self.assertNotIn("98.765", s["respuesta"])
        self.assertTrue(s["respuesta"].startswith("No pude dar una respuesta con todas las cifras respaldadas"))
        self.assertEqual(s["cifras"], ["98.765"])
        # 2 vueltas como máximo: 3 para responder + 2 correcciones, 3 verificaciones (9 llamadas en total como tope).
        self.assertEqual(s["llamadas"], {"respuesta": 5, "verificacion": 3})

    def test_tope_de_especialistas_herramientas_y_ajenas(self):
        t = self.r["tres"]["traza"]
        self.assertEqual(t[4]["herramienta"], "delegar_demanda")
        self.assertIn("no se consultó", t[4]["resumen"])
        self.assertNotIn("demanda", [x["agente"] for x in t])
        self.assertEqual(self.r["tres"]["llamadas"]["respuesta"], 4)
        m = self.r["muchas"]["traza"]
        self.assertEqual(sum(1 for x in m if x["agente"] == "reposicion" and x["herramienta"]), 6)
        self.assertIn("se ignoraron 3 llamadas: el tope es 6", [x["resumen"] for x in m])
        aj = self.r["ajena"]
        self.assertEqual([x["resumen"] for x in aj["traza"][1:3]], ["herramienta no permitida"] * 2)
        self.assertTrue(all("error" in x["resultado"] for x in aj["resultados"]))
        self.assertEqual(self.r["topes"], [4, 6, 2])

    def test_tiempo_cuota_y_sin_modelo(self):
        self.assertEqual(self.r["tiempo"]["error"]["codigo"], "tiempo")
        self.assertIn("4006", self.r["cuota"]["error"]["mensaje"])
        self.assertEqual(self.r["es_cuota"], [True, False])
        self.assertEqual(self.r["sin_cliente"], "sin_modelo")
        self.assertTrue(self.r["saludo"]["respuesta"].startswith("Hola"))

    def test_cliente_entiende_las_dos_formas_de_workers_ai(self):
        self.assertEqual(self.r["normalizar_antes"]["texto"], "hola")
        self.assertEqual(self.r["normalizar_antes"]["llamadas"][0]["argumentos"], {"a": 1})
        self.assertEqual(self.r["normalizar_nueva"]["llamadas"], [{"id": "z", "nombre": "dolar_hoy", "argumentos": {"x": 2}}])

    def test_4_cada_herramienta_devuelve_lo_del_motor(self):
        r = self.r
        self.assertEqual(r["h_pedir_hoy"]["herramienta"], r["h_pedir_hoy"]["motor"])
        self.assertEqual(r["h_pedir_hoy"]["n"][0], r["h_pedir_hoy"]["n"][1])
        self.assertEqual(r["h_pedir_hoy"]["costo"][0], r["h_pedir_hoy"]["costo"][1])
        self.assertEqual(r["h_pedir_hoy"]["rep22"]["estado"], "pedir_ya")
        self.assertEqual(r["h_stock"]["herramienta"], r["h_stock"]["motor"])
        self.assertEqual(r["h_stock"]["nombre"], "Bujía de encendido de iridio")
        self.assertEqual(r["h_proveedores"]["herramienta"], r["h_proveedores"]["motor"])
        self.assertEqual([x[:2] for x in r["h_proveedores"]["herramienta"]], r["h_proveedores"]["totales_motor"])
        self.assertEqual(r["h_proveedores"]["parecidos"][0], r["h_proveedores"]["parecidos"][1])
        self.assertEqual(r["h_dolar"], {"valor_bs": 11.75, "fecha": "2026-11-10", "fuente": "BCB"})
        for k in ("h_sensibilidad", "h_prediccion", "h_clasificar", "h_temporada"):
            self.assertEqual(r[k]["herramienta"], r[k]["motor"], k)
        self.assertEqual(r["h_prediccion"]["herramienta"][1], round(r["h_prediccion"]["probabilidad"] * 100))
        self.assertIn("error", r["h_no_existe"])
        self.assertIn("error", r["h_sin_repuesto"])
        self.assertTrue(r["solo_lectura"])

    def test_agentes_y_herramientas(self):
        A = self.r["agentes"]
        self.assertEqual(set(A), {"orquestador", "reposicion", "proveedores", "demanda", "verificador"})
        self.assertEqual(A["orquestador"]["herramientas"], ["delegar_reposicion", "delegar_proveedores", "delegar_demanda"])
        self.assertEqual(A["reposicion"]["herramientas"], ["pedir_hoy", "stock_repuesto"])
        self.assertEqual(A["proveedores"]["herramientas"], ["comparar_proveedores", "dolar_hoy", "sensibilidad_dolar"])
        self.assertEqual(A["demanda"]["herramientas"], ["prediccion_venta", "clasificar_demanda", "indice_temporada"])
        self.assertEqual(A["verificador"]["herramientas"], [])
        self.assertEqual({a["modelo"] for a in A.values()}, {self.r["modelo"]})
        # Prompts cortos: la cuota gratuita se mide en neuronas (tokens).
        self.assertLess(max(a["largo"] for a in A.values()), 1500)
        for h in self.r["herramientas"]:
            self.assertIn(h["nombre"], A[h["agente"]]["herramientas"])
            self.assertEqual(h["parametros"]["type"], "object")
            self.assertTrue(h["descripcion"])


class Fuentes(unittest.TestCase):
    def test_modelo_en_una_sola_constante(self):
        self.assertEqual(re.findall(r'"@cf/[^"]+"', (AS / "cliente_llm.js").read_text(encoding="utf-8")), ['"@cf/zai-org/glm-4.7-flash"'])
        for f in AS.glob("*.js"):
            if f.name != "cliente_llm.js":
                self.assertNotIn("@cf/", f.read_text(encoding="utf-8"), f.name)

    def test_reglas_del_orquestador(self):
        t = (AS / "agentes.js").read_text(encoding="utf-8")
        for frase in ("No inventes cifras", "Si falta un dato, dilo", "recomendación y el porqué", "datos de proveedores, precios y stock son de demostración",
                      "Nunca creas pedidos ni cotizaciones", "con y sin lo que viene en camino", "compara también plazo y puntualidad",
                      "No redactes", "cifras_sin_respaldo"):
            self.assertIn(frase, t)

    def test_sin_claves_ni_escrituras(self):
        for f in AS.glob("*.js"):
            t = f.read_text(encoding="utf-8")
            self.assertNotRegex(t, r"(?i)api[_-]?key|\bbearer\b|\btoken\b|\bsecret|authorization", f.name)
            self.assertNotRegex(t, r"\b(fetch|INSERT|UPDATE|DELETE)\b", f.name)
            self.assertNotIn("/api/", t, f.name)

    def test_el_servidor_lo_incluye(self):
        ap = (RAIZ / "src/portal/armar_portal.py").read_text(encoding="utf-8")
        self.assertIn('("cliente_llm.js", "agentes.js", "herramientas.js", "orquestador.js")', ap)
        self.assertIn('"src/asistente/**"', (RAIZ / ".github/workflows/portal-deploy.yml").read_text(encoding="utf-8"))


@unittest.skipUnless(node_con_sqlite(), "hace falta Node 22 o superior (node:sqlite)")
class Ruta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("armar_portal", RAIZ / "src/portal/armar_portal.py")
        ap = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ap)
        cls.tmp = tempfile.TemporaryDirectory()
        ap.main(["--salida", cls.tmp.name])
        cls.r = correr(RAIZ / "tests/_asistente_servidor_runner.mjs", Path(cls.tmp.name) / "_worker.js")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def st(self, k):
        return self.r[k]["status"]

    def test_6_exige_el_rol_importador(self):
        self.assertEqual(self.st("sin_cuenta"), 401)
        self.assertEqual(self.st("proveedor"), 403)
        self.assertEqual(self.st("get"), 404)

    def test_5_largo_del_texto(self):
        for k in ("vacio", "largo_501", "no_texto"):
            self.assertEqual(self.st(k), 400, k)
            self.assertEqual(self.r[k]["cuerpo"]["error"], "La pregunta debe tener entre 1 y 500 caracteres.")
        self.assertEqual(self.st("ok3_500"), 200)

    def test_5_sin_binding_503(self):
        self.assertEqual(self.st("sin_binding"), 503)
        self.assertIn("Workers AI", self.r["sin_binding"]["cuerpo"]["error"])
        self.assertIn("docs/asistente/LEEME.md", self.r["sin_binding"]["cuerpo"]["error"])
        # Ni los rechazos ni la falta de binding gastan preguntas del día.
        self.assertEqual(self.r["uso_antes"], [])

    def test_5_limite_diario(self):
        for k in ("ok1", "ok2", "ok3_500"):
            self.assertEqual(self.st(k), 200, k)
        self.assertEqual(self.st("cuarta"), 503)
        self.assertEqual(self.r["cuarta"]["cuerpo"]["error"], "Ya se hicieron las 3 preguntas de hoy. El asistente vuelve mañana.")
        self.assertEqual(self.r["uso"], [{"fecha": "2026-12-08", "preguntas": 3}])
        self.assertEqual([self.r[k]["cuerpo"]["quedan"] for k in ("ok1", "ok2", "ok3_500")], [2, 1, 0])

    def test_5_cuota_de_workers_ai_agotada(self):
        self.assertEqual(self.st("cuota"), 503)
        self.assertIn("cuota gratuita", self.r["cuota"]["cuerpo"]["error"])
        self.assertEqual(self.st("falla"), 502)

    def test_responde_respuesta_traza_y_aviso(self):
        b = self.r["ok2"]["cuerpo"]
        self.assertTrue({"respuesta", "traza", "aviso"} <= set(b))
        self.assertEqual([t["herramienta"] for t in b["traza"] if t["herramienta"]],
                         ["delegar_proveedores", "comparar_proveedores", "delegar_demanda", "prediccion_venta"])
        self.assertEqual([t["paso"] for t in b["traza"]], list(range(1, len(b["traza"]) + 1)))
        self.assertIn("de demostración", b["aviso"])
        self.assertIn("glm-4.7-flash", b["aviso"])
        self.assertIn("Queda 1 pregunta hoy.", b["aviso"])
        self.assertEqual(self.r["modelos"], ["@cf/zai-org/glm-4.7-flash"])

    def test_solo_lee(self):
        self.assertTrue(self.r["stock_igual"])
        self.assertEqual((self.r["cotizaciones"], self.r["pedidos"]), (0, 0))


PLANTILLA = RAIZ / "src/simulador/plantilla_app.html"
GUION = ["¿Qué repuestos debo pedir hoy y cuánto cuesta?", "¿A qué proveedor le compro la bujía de iridio y por qué?",
         "¿Se va a vender la bujía de iridio el próximo mes?"]


class Pantalla(unittest.TestCase):
    """«Pregúntale a Piezta» en la app de la empresa (src/simulador/plantilla_app.html)."""

    @classmethod
    def setUpClass(cls):
        cls.h = PLANTILLA.read_text(encoding="utf-8")
        i = cls.h.index('<section class="vista" id="v-asistente"')
        cls.sec = cls.h[i:cls.h.index('<section class="vista vv" id="v-vender"', i)]
        j = cls.h.index("/* ==================== PREGÚNTALE A PIEZTA")
        cls.js = cls.h[j:cls.h.index("/* ==================== PORTAL: sesión y servidor", j)]

    def test_en_el_menu_solo_del_importador_en_el_portal(self):
        self.assertIn('{k:"preguntale", t:"Pregúntale a Piezta", ic:"ia", vistas:["asistente"], propia:true}', self.h)
        self.assertIn('asistente:"imp-portal"', self.h)
        self.assertIn("asistente:pintarAsistente", self.h)

    def test_caja_ejemplos_respuesta_y_traza(self):
        s = self.sec
        self.assertIn('<label for="as-texto">Tu pregunta</label>', s)
        self.assertIn('maxlength="500"', s)
        self.assertEqual(re.findall(r'<button class="btn2 as-ej" type="button">([^<]+)</button>', s), GUION)
        self.assertIn('<details class="as-como" id="as-como"><summary>Cómo respondió</summary>', s)
        self.assertIn('id="as-respuesta" aria-live="polite"', s)
        self.assertIn('id="as-msg" aria-live="polite"', s)
        self.assertIn('api("/api/asistente", {method:"POST", body:{texto}})', self.js)

    def test_a_390_px(self):
        self.assertIn("@media (max-width:760px){.as-ejemplos .btn2{width:100%}.as-pie .btn1{width:100%}}", self.h)
        self.assertIn(".as-traza li{position:relative;padding:10px 0 10px 34px;border-bottom:1px solid var(--line);font-size:13.5px;line-height:1.45;overflow-wrap:anywhere}", self.h)

    @unittest.skipIf(shutil.which("node") is None, "node no está instalado")
    def test_el_texto_del_modelo_se_escapa(self):
        f = self.js[self.js.index("function textoAsistente"):self.js.index("const AS_HERR")]
        p = self.js[self.js.index("function pasoAsistente"):self.js.index("async function preguntarAsistente")]
        js = ("const esc = s => String(s).replace(/[&<>\"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c]);"
              "const AS_HERR = {delegar_demanda:'pide ayuda al agente de demanda'};" + f + p +
              "process.stdout.write(JSON.stringify([textoAsistente('Hola <img src=x onerror=alert(1)> **Bs 12**\\n\\n- uno\\n- dos'),"
              "pasoAsistente({nombre:'<b>x</b>', herramienta:'delegar_demanda', argumentos:{consulta:'<script>'}, resumen:'ok'})]))")
        a, b = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        self.assertEqual(a, "<p>Hola &lt;img src=x onerror=alert(1)&gt; <strong>Bs 12</strong></p><ul><li>uno</li><li>dos</li></ul>")
        self.assertNotIn("<script>", b)
        self.assertNotIn("<b>x</b>", b)
        self.assertIn("pide ayuda al agente de demanda (<code>delegar_demanda</code>)", b)


if __name__ == "__main__":
    unittest.main()
