"""Piezta: «Cotizar y vender» rediseñada (junta Catálogo, Cotizar por cantidad, Cotizaciones guardadas y Registrar
repuestos y clientes).

- Motor.vitrina, Motor.panelCotizar y Motor.resumenCotizaciones (motor.js) dan lo mismo que vitrina, panel_cotizar y
  resumen_cotizaciones (motor_ref.py) en casos fijos: los datos de hoy, sin stock, con otro dólar, otros tramos y
  cantidades válidas e inválidas.
- Las cifras salen de cotizar: el precio de la tarjeta es el de lista, el total del panel es el de cotizar, el tramo
  marcado es el que corresponde; las frases dicen «desde 10 unidades, 5 % menos».
- La lista de cotizaciones: los conteos, la frase y los tres filtros.
- Ninguna frase usa términos técnicos.
- La plantilla: una sola sección nueva (v-vender), las direcciones de antes llevan a la pregunta, «Marcar como venta»
  con confirmación y aviso, «Ver PDF», «Descargar en Excel», «Agregar repuesto» y «Agregar cliente» con validación en
  línea, 44 px y la página no arma frases con cifras.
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
TC, FTC = 11.85, "2026-11-27"
TRAMOS2 = [{"desde": 5, "pct": 3}, {"desde": 20, "pct": 8}, {"desde": 100, "pct": 60}]   # el último pasa el costo: tope
CANTIDADES = [1, 4, 5, 9, 10, 19, 20, 49, 50, 99, 100, 250, 0, -3, 2.5, "", "x", None]
FILAS = [{"numero": 1, "convertida": 1, "total_bs": 100.5}, {"numero": 2, "convertida": 0, "total_bs": 30},
         {"numero": 3, "convertida": 1, "total_bs": 1999.99}, {"numero": 4, "convertida": 0, "total_bs": 12}]


def cargar():
    return json.loads(DATOS.read_text(encoding="utf-8"))


def sin_stock(d):
    d = copy.deepcopy(d)
    for i, r in enumerate(d["repuestos"]):
        r["stock_al_2026_11_10"] = 0 if i % 3 == 0 else None if i % 3 == 1 else r["stock_al_2026_11_10"]
    return d


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()
        cls.v = ref.vitrina(cls.d, TC, FTC)

    def test_vitrina(self):
        n, con = len(self.d["repuestos"]), sum(1 for r in self.d["repuestos"] if (r["stock_al_2026_11_10"] or 0) > 0)
        self.assertEqual(self.v["frase"], f"Tienes {n} repuestos para vender: {con} " + ("tiene" if con == 1 else "tienen") + " stock hoy.")
        self.assertEqual(self.v["sub"], "Precios con el dólar oficial de hoy, Bs 11,85. Desde 10 unidades, 5 % menos; desde 50 unidades, 10 % menos.")
        self.assertEqual(sum(x["n"] for x in self.v["tipos"]), n)
        self.assertEqual([x["tipo"] for x in self.v["tipos"]], sorted(x["tipo"] for x in self.v["tipos"]))
        for x in self.v["tarjetas"]:
            c = ref.cotizar(self.d, x["id"], 1, TC)
            self.assertEqual(x["precio_bs"], c["precio_lista_bs"])   # el mismo precio que cotiza el panel
            self.assertRegex(x["precio_txt"], r"^Bs \d{1,3}(\.\d{3})*,\d\d$")
            self.assertTrue(x["hay_txt"] == f"Hay {ref.miles_txt(x['stock'])}" if x["hay"] else x["hay_txt"].startswith(("Bajo pedido", "Stock sin dato")))
        self.assertIn("Dólar oficial del 27 de noviembre de 2026: Bs 11,85.", self.v["pie"])

    def test_sin_stock(self):
        v = ref.vitrina(sin_stock(self.d), TC, FTC)
        textos = {x["hay_txt"] for x in v["tarjetas"]}
        self.assertIn("Stock sin dato", textos)
        self.assertTrue(any(re.fullmatch(r"Bajo pedido: llega en unos \d+ días", t) for t in textos))

    def test_bs_dos(self):
        for x, s in ((0, "Bs 0,00"), (1234.5, "Bs 1.234,50"), (1234567.891, "Bs 1.234.567,89"), (0.999, "Bs 1,00"), (-12.3, "−Bs 12,30")):
            self.assertEqual(ref._bs_dos(x), s)

    def test_panel(self):
        P = ref.panel_cotizar(self.d, "REP-0022", 12, TC)
        c = ref.cotizar(self.d, "REP-0022", 12, TC)
        self.assertIsNone(P["error"])
        self.assertEqual(P["total_bs"], c["total_bs"])
        self.assertEqual(P["total_txt"], ref._bs_dos(c["total_bs"]))
        self.assertEqual([t["activo"] for t in P["tramos"]], [True, False])
        self.assertEqual([t["txt"] for t in P["tramos"]], ["Desde 10 unidades, 5 % menos", "Desde 50 unidades, 10 % menos"])
        self.assertEqual(P["descuento_txt"], "Por llevar 12 unidades, 5 % menos por unidad.")
        self.assertEqual(P["siguiente_txt"], "Si llevas 38 unidades más, pagas 10 % menos por unidad.")
        self.assertEqual(P["ahorro_txt"], f"Ahorras {ref._bs_dos(c['descuento_bs'])}.")
        uno = ref.panel_cotizar(self.d, "REP-0022", 1, TC)
        self.assertEqual(uno["descuento_txt"], "Precio de lista: el descuento empieza desde 10 unidades.")
        self.assertIsNone(uno["ahorro_txt"])
        self.assertEqual([t["activo"] for t in uno["tramos"]], [False, False])
        self.assertIsNone(ref.panel_cotizar(self.d, "REP-0022", 50, TC)["siguiente_txt"])
        for q in (0, -3, 2.5, "", "x", None):
            self.assertEqual(ref.panel_cotizar(self.d, "REP-0022", q, TC), {"error": "Escribe una cantidad entera de 1 o más."})

    def test_tope(self):
        P = ref.panel_cotizar(self.d, "REP-0022", 100, TC, TRAMOS2)
        self.assertTrue(P["tope"])
        self.assertTrue(P["descuento_txt"].endswith("es lo más que se puede sin vender por debajo del costo."))

    def test_stock_en_el_panel(self):
        st = next(r["stock_al_2026_11_10"] for r in self.d["repuestos"] if r["repuesto_id"] == "REP-0022")
        self.assertEqual(ref.panel_cotizar(self.d, "REP-0022", st, TC)["stock_txt"],
                         "Hay stock para entregar " + ("la unidad." if st == 1 else f"las {st} unidades."))
        self.assertIn("lo que tarda el proveedor", ref.panel_cotizar(self.d, "REP-0022", st + 2, TC)["stock_txt"])

    def test_resumen_cotizaciones(self):
        R = ref.resumen_cotizaciones(FILAS, "todas")
        self.assertEqual((R["todas"], R["vendidas"], R["sin_vender"]), (4, 2, 2))
        self.assertEqual(R["frase"], "4 cotizaciones: 2 se vendieron (Bs 2.100,49) y 2 siguen sin vender.")
        self.assertEqual([f["t"] for f in R["filtros"]], ["Todas (4)", "Sin vender (2)", "Vendidas (2)"])
        self.assertEqual(ref.resumen_cotizaciones(FILAS, "vendidas")["numeros"], [1, 3])
        self.assertEqual(ref.resumen_cotizaciones(FILAS, "sin_vender")["numeros"], [2, 4])
        self.assertEqual(ref.resumen_cotizaciones(FILAS, "otra")["filtro"], "todas")
        self.assertEqual(ref.resumen_cotizaciones([], "todas")["frase"], "Todavía no hay cotizaciones.")
        self.assertEqual(ref.resumen_cotizaciones(FILAS[1:2], "todas")["frase"], "1 cotización: ninguna se vendió todavía y 1 sigue sin vender.")

    def test_sin_terminos_tecnicos(self):
        textos = [self.v["frase"], self.v["sub"], self.v["pie"]] + [x["hay_txt"] for x in ref.vitrina(sin_stock(self.d), TC, FTC)["tarjetas"]]
        for q in CANTIDADES:
            P = ref.panel_cotizar(self.d, "REP-0022", q, TC, TRAMOS2 if q == 100 else None)
            textos += [P.get(k) or "" for k in ("error", "descuento_txt", "unit_txt", "ahorro_txt", "siguiente_txt", "stock_txt", "lista_txt")]
        R = ref.resumen_cotizaciones(FILAS, "todas")
        textos += [R["frase"], R["vacio"]] + [f["t"] for f in R["filtros"]]
        for s in textos:
            self.assertIsNone(DICCIONARIO.search(s), s)
            self.assertIsNone(RX.search(s), s)

    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("hace falta Node")
        d, s = self.d, sin_stock(self.d)
        casos = {"v": [[d, TC, FTC, None], [s, 12.4, None, TRAMOS2]],
                 "p": [[d, rid, q, TC, None] for rid in ("REP-0022", "REP-0001") for q in CANTIDADES] + [[d, "REP-0022", q, 12.4, TRAMOS2] for q in CANTIDADES] +
                      [[s, x["repuesto_id"], 3, TC, None] for x in s["repuestos"][:6]],
                 "r": [[FILAS, f] for f in ("todas", "sin_vender", "vendidas", "otra")] + [[[], "todas"], [FILAS[1:2], "vendidas"]]}
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify({v:C.v.map(c=>M.vitrina(...c)),p:C.p.map(c=>M.panelCotizar(...c)),r:C.r.map(c=>M.resumenCotizaciones(...c))}))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(casos, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = {"v": [ref.vitrina(*c) for c in casos["v"]], "p": [ref.panel_cotizar(*c) for c in casos["p"]], "r": [ref.resumen_cotizaciones(*c) for c in casos["r"]]}
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = PLANTILLA.read_text(encoding="utf-8")
        cls.html = h
        i = h.index('<section class="vista vv" id="v-vender"')
        cls.sec = h[i:h.index("<!-- ============ ENTRAR (SCRUM-78) ============ -->", i)]
        j = h.index("/* ==================== COTIZAR Y VENDER (Piezta) ==================== */")
        cls.js = h[j:h.index("/* ---- D8: editar un repuesto", j)]
        k = h.index("/* ---- «Cotizar y vender»: el panel «Cotizar»")
        cls.js2 = h[k:h.index("/* ---- D8: carga masiva por CSV", k)]

    def test_una_seccion_nueva(self):
        self.assertIn('{k:"cotizar", t:"Cotizar y vender", ic:"cot", vistas:["vender"], propia:true}', self.html)
        self.assertIn('const ALIAS = {catalogo:"vender", cotizaciones:"vender", cargar:"vender",', self.html)
        for v in ("catalogo", "cotizaciones", "cargar"):
            self.assertNotIn(f'id="v-{v}"', self.html)

    def test_partes(self):
        for id_ in ("h1-vv", "vv-sub", "vv-q", "vv-tipos", "vv-grid", "catv-ma", "vv-panel", "vv-cant", "vv-tramos", "vv-total", "vv-cli-q", "f-vv-cli",
                    "vv-correo", "vv-guardar", "vv-enviar", "vv-fil", "t-cz", "cz-csv", "vt-dlg", "vv-add-rep", "vv-add-cli", "vv-rep-dlg", "vv-cli-dlg",
                    "f-nuevo-rep", "f-cli", "csv-revisar", "ed-dlg", "vv-pie"):
            self.assertIn(f'id="{id_}"', self.html, id_)
        self.assertIn('<label class="vv-q-lab" id="vv-q-lab" for="vv-q">¿Qué repuesto buscas?</label>', self.sec)
        self.assertIn("Motor.vitrina(DM(), tcHoy(), OF.fecha)", self.js)
        self.assertIn("Motor.panelCotizar(DM(), VP.id, raw === \"\" ? NaN : Number(raw), tcHoy())", self.js2)
        self.assertIn("Motor.resumenCotizaciones(CZ_TODAS, S.czFil)", self.js2)
        self.assertIn('api("/api/cotizaciones", {method:"POST", body})', self.js2)
        self.assertIn("CotizacionDoc.correo(q, OP_DOC())", self.js2)   # «Enviar por correo»: el de demostración, como en la tienda
        self.assertIn('data-venta="${f.numero}">Marcar como venta</button>', self.js2)
        self.assertIn("if(r.cambio_estado && r.cambio_estado.aviso) mostrarAviso(r.cambio_estado.aviso);", self.js2)   # aviso de la fase 3B

    def test_validacion_en_linea(self):
        for f in ("cg-nom", "cg-costo", "cg-mar", "cg-stock", "cg-fecha", "cc-nom", "cc-zona", "vn-nom", "vn-zona"):
            self.assertRegex(self.html, rf'id="{f}"[^>]*data-err="[^"]+"[^>]*aria-describedby="{f}-err"')
            self.assertIn(f'<p class="err-in" id="{f}-err">', self.html)
        self.assertIn('f.addEventListener("blur", e => { if(e.target.matches("input[required]")) errCampo(e.target); }, true);', self.js2)

    def test_la_pagina_no_arma_frases_con_cifras(self):
        for bloque in (self.js[self.js.index("function pintarVender(){"):self.js.index("let tCat")],
                       self.js2[self.js2.index("function calcularPanel(){"):self.js2.index("let tPan")],
                       self.js2[self.js2.index("function pintarListaCz(){"):self.js2.index('$("vv-fil").addEventListener')]):
            self.assertNotRegex(bloque, r"\.reduce\(|Math\.(round|floor|ceil)|/ *100\b")
            self.assertNotRegex(bloque, r"\b(Bs|%) *\$\{")

    def test_44_px(self):
        for r in (".vv-chip{flex:none;min-height:44px", ".vv-card-acc button{min-height:44px", ".vv-cant button{min-width:44px;min-height:44px",
                  ".pz-seg.vv-fil button{min-height:44px}", ".vv-cz-acc button{min-height:44px", ".vv-form input,.vv-form select{min-height:44px}",
                  ".vv-cli-lista button{width:100%;min-height:44px", ".vv-acc .btn2{min-height:44px}"):
            self.assertIn(r, self.html)
        self.assertIn(".vv-tabla td[data-l]::before{content:attr(data-l)", self.html)   # 390 px: la lista se apila


if __name__ == "__main__":
    unittest.main()
