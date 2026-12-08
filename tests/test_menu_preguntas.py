"""Piezta fase 4: el menú de preguntas.

- Motor.respuestasMenu (motor.js) da lo mismo que respuestas_menu (motor_ref.py), con frases sin términos técnicos.
- Las rutas, evaluadas en Node con el código de la propia plantilla: cada dirección vieja (#alertas, #plan, …) lleva
  a su pregunta y a su sección; el menú del importador tiene exactamente las 7 preguntas y, al pie, «Cómo funciona por
  dentro»; el del proveedor, solo «Mis repuestos»; ninguna pantalla queda sin forma de llegar a ella.
- La plantilla: sin grupos ni títulos de grupo, la insignia en «¿Qué tengo que comprar?», el botón «Menú» del celular,
  la pregunta activa con aria-current y el tinte #E6EBFF, y los enlaces internos con la ruta nueva.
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
CSS = RAIZ / "src/estilo/piezta.css"
MOTOR = RAIZ / "src/simulador/motor.js"
HOY, TC = "2026-11-27", 11.85
PREGUNTAS = ["¿Cómo vamos?", "¿Qué tengo que comprar?", "¿Qué tengo en el almacén?", "¿Cuánto pido y a quién?",
             "¿Qué se vende más?", "¿Quién me compra?", "Cotizar y vender"]
CLAVES = ["como-vamos", "comprar", "almacen", "cuanto-y-a-quien", "que-se-vende", "quien-me-compra", "cotizar"]
# Dirección vieja -> (pregunta, ruta nueva). Las de una pregunta con varias secciones llevan la sección.
VIEJAS = {"dashboard": ("como-vamos", "#como-vamos"), "predicciones": ("que-se-vende", "#que-se-vende"),
          "alertas": ("comprar", "#comprar"), "simulador": ("cuanto-y-a-quien", "#cuanto-y-a-quien"),
          "proveedores": ("cuanto-y-a-quien", "#cuanto-y-a-quien"), "plan": ("comprar", "#comprar"),
          "rotacion": ("que-se-vende", "#que-se-vende"), "temporadas": ("que-se-vende", "#que-se-vende"),
          "clientes": ("quien-me-compra", "#quien-me-compra"), "catalogo": ("cotizar", "#cotizar"),
          "cotizaciones": ("cotizar", "#cotizar"),
          "cargar": ("cotizar", "#cotizar"), "mineria": ("como-funciona", "#como-funciona"),
          "almacen": ("almacen", "#almacen")}


def node():
    return shutil.which("node") is not None


class Respuestas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(DATOS.read_text(encoding="utf-8"))
        cls.r = ref.respuestas_menu(cls.d, TC, HOY)

    def test_una_frase_por_pregunta(self):
        self.assertEqual(list(self.r), CLAVES + ["como-funciona"])
        for k, frase in self.r.items():
            self.assertTrue(frase.endswith("."), (k, frase))
            self.assertIsNone(DICCIONARIO.search(frase), (k, frase))
            self.assertIsNone(RX.search(frase), (k, frase))
            self.assertNotIn("(ficticio)", frase)

    def test_las_cifras_salen_del_motor(self):
        rep = ref.reposicion(self.d, TC, HOY)
        ya = sum(1 for a in rep if a["estado"] == "pedir_ya")
        self.assertIn(f"pedir ya {ya} repuesto", self.r["comprar"])
        alm = ref.almacen(self.d, TC, HOY)["resumen"]
        self.assertIn(f"{int(alm['piezas'])} piezas", self.r["almacen"].replace(".", ""))
        self.assertIn("11,85", self.r["cotizar"])

    def test_js_y_python_dan_lo_mismo(self):
        if not node():
            self.skipTest("hace falta Node")
        d2 = copy.deepcopy(self.d)
        d2["ventas_registradas"] = [["2026-11", "REP-0028", 3]]
        casos = [(self.d, TC, HOY), (self.d, 11.75, "2026-03-15"), (d2, 12.2, "2027-01-31")]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify(C.map(([D,tc,h])=>M.respuestasMenu(D,tc,h))))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(casos, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, check=True).stdout)
        py = [ref.respuestas_menu(D, tc, h) for D, tc, h in casos]
        self.assertEqual(diferencias(js, py), [])


# Código de la plantilla, de los íconos al menú, evaluado en Node con lo mínimo del navegador.
RUTAS_JS = r"""
const fs = require("fs"), h = fs.readFileSync(process.argv[1], "utf8");
const codigo = h.slice(h.indexOf("const IC = {"), h.indexOf("// En el celular el menú se apila"));
const salida = {};
for (const [portal, rolSes] of [[true, "importador"], [true, "proveedor"], [true, null], [false, null]]) {
  const html = {};
  const ctx = {window: {PORTAL: portal}, S: {vista: null}, esc: s => String(s), repo: () => { throw new Error("sin datos"); },
    $: id => ({set innerHTML(v){ html[id] = v; }}), document: {querySelectorAll: () => [], body: {classList: {toggle(){}}}}};
  const f = new Function(...Object.keys(ctx), codigo + `; SES.rol = ${JSON.stringify(rolSes)}; pintarMenu();
    const viejas = {}; VISTAS.map(([v]) => v).concat(Object.keys(ALIAS)).forEach(v => { viejas[v] = {ruta: ruta(v), nueva: rutaDe(v)}; });
    const alcanzables = new Set(); PREGUNTAS.forEach(q => vistasDe(q.k).forEach(v => alcanzables.add(v)));
    Object.keys(SUELTAS).forEach(k => vistasDe(k).forEach(v => alcanzables.add(v)));
    return {viejas, puede: VISTAS.map(([v]) => v).filter(puede), alcanzables: [...alcanzables],
            nuevas: PREGUNTAS.map(q => q.vistas.map(v => [v, ruta(q.k + "/" + v)])), basura: ruta("no-existe")};`);
  const r = f(...Object.values(ctx));
  const enlaces = s => [...(s || "").matchAll(/data-p="([^"]+)"[^>]*>(?:<svg[\s\S]*?<\/svg><span>)?([^<]+)/g)].map(m => [m[1], m[2]]);
  r.menu = enlaces(html.menu); r.pie = enlaces(html["menu-pie"]);
  salida[(portal ? "portal-" : "archivo-") + (rolSes || "anon")] = r;
}
process.stdout.write(JSON.stringify(salida));
"""


@unittest.skipUnless(node(), "hace falta Node")
class Rutas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["node", "-e", RUTAS_JS, str(PLANTILLA)], capture_output=True, text=True, encoding="utf-8", check=True).stdout
        cls.r = json.loads(out)

    def test_menu_del_importador(self):
        imp = self.r["portal-importador"]
        # «Pregúntale a Piezta» (asistente con agentes) va al final y solo en el portal: el modelo corre en el servidor.
        self.assertEqual(imp["menu"], [[k, t] for k, t in zip(CLAVES, PREGUNTAS)] + [["preguntale", "Pregúntale a Piezta"]])
        self.assertEqual(imp["pie"], [["como-funciona", "Cómo funciona por dentro"]])

    def test_menu_del_proveedor_y_sin_sesion(self):
        self.assertEqual(self.r["portal-proveedor"]["menu"], [["miprov", "Mis repuestos"]])
        self.assertEqual(self.r["portal-proveedor"]["pie"], [])
        self.assertEqual(self.r["portal-anon"]["menu"], [["entrar", "Entrar"]])
        self.assertEqual(self.r["portal-anon"]["pie"], [])

    def test_archivo_abierto_sin_portal(self):
        # Fuera del portal se ven las preguntas del importador, sin las pantallas que necesitan el servidor.
        a = self.r["archivo-anon"]
        self.assertEqual([k for k, _ in a["menu"]], CLAVES)
        self.assertNotIn("asistente", a["alcanzables"])
        self.assertNotIn("cotizaciones", a["alcanzables"])

    def test_cada_direccion_vieja_lleva_a_su_pregunta_y_seccion(self):
        v = self.r["portal-importador"]["viejas"]
        for vieja, (pregunta, nueva) in VIEJAS.items():
            self.assertEqual(v[vieja]["ruta"]["p"], pregunta, vieja)
            self.assertEqual(v[vieja]["ruta"]["sec"], None if vieja in ("almacen", "cotizar", "catalogo", "cotizaciones", "cargar", "alertas", "plan", "simulador", "proveedores", "rotacion", "temporadas", "predicciones", "clientes") else vieja, vieja)
            if vieja != "cotizar":
                self.assertEqual(v[vieja]["nueva"], nueva, vieja)
        self.assertIsNone(self.r["portal-importador"]["basura"])

    def test_rutas_nuevas_con_seccion(self):
        for q in self.r["portal-importador"]["nuevas"]:
            for vista, r in q:
                self.assertEqual(r["sec"], vista)

    def test_ninguna_pantalla_inaccesible(self):
        # Una pantalla fuera de las preguntas cuenta si «Cómo funciona por dentro» la muestra (fase 6: el simulador).
        html = PLANTILLA.read_text(encoding="utf-8")
        prestadas = {v for g in re.findall(r"prest:\[([^\]]*)\]", html) for v in re.findall(r'"(\w+)"', g)}
        for clave, r in self.r.items():
            llega = set(r["alcanzables"]) | (prestadas if "mineria" in r["alcanzables"] else set())
            self.assertEqual(sorted(r["puede"]), sorted(set(r["puede"]) & llega), clave)
            self.assertEqual(sorted(set(r["puede"]) - set(r["alcanzables"])), sorted(set(r["puede"]) & prestadas - set(r["alcanzables"])), clave)
        self.assertIn("simulador", prestadas)
        self.assertEqual(len(self.r["portal-importador"]["puede"]), 16)   # fases 7 y 8: «vende» y «compra»; después, «comprar» y «vender» (junta 4); el asistente


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PLANTILLA.read_text(encoding="utf-8")
        cls.css = CSS.read_text(encoding="utf-8")

    def test_sin_grupos(self):
        self.assertNotIn("const GRUPOS", self.html)
        self.assertNotIn('class="navt"', self.html)
        self.assertNotIn("Funciones del portal", self.html)

    def test_insignia_en_comprar(self):
        self.assertIn('k === "comprar" ? pedirYa() : 0', self.html)
        self.assertIn('<b class="pz-num" aria-hidden="true">${n}</b>', self.html)

    def test_celular_y_pregunta_activa(self):
        self.assertIn('<button class="menu-tog" id="menu-tog" type="button" aria-expanded="false" aria-controls="menu">Menú</button>', self.html)
        self.assertIn('.side.abierto nav#menu{display:flex', self.html)
        self.assertIn('a.setAttribute("aria-current", "page")', self.html)
        self.assertIn("--pz-tinte:#E6EBFF", self.css)
        self.assertIn("--brand-soft:var(--pz-tinte)", self.css)
        self.assertIn('.menu-pie a[aria-current=page]{background:var(--brand-soft)', self.html)
        self.assertIn('<h1 id="preg-tit"></h1><p class="preg-frase" id="preg-frase"', self.html)

    def test_enlaces_internos_con_ruta_nueva(self):
        viejos = re.findall(r'href="#(dashboard|predicciones|alertas|simulador|proveedores|plan|rotacion|temporadas|clientes|catalogo|cotizar|cotizaciones|cargar|mineria)"', self.html)
        self.assertEqual(viejos, [])
        self.assertEqual(re.findall(r'location\.hash = "#(?!entrar|miprov|como-vamos|cuanto-y-a-quien/)', self.html), [])


if __name__ == "__main__":
    unittest.main()
