"""Piezta: «¿Qué tengo que comprar?» rediseñada sobre la regla «pide antes del…».

- Motor.queComprar, Motor.alcanzaPara y Motor.pedidoPorProveedor (motor.js) dan lo mismo que que_comprar, alcanza_para y
  pedido_por_proveedor (motor_ref.py) en casos fijos: los datos de hoy, con pedidos hechos hoy, con muchos repuestos por
  pedir (y uno sin datos), con otro dólar y otra fecha, y con presupuestos de todo tipo.
- Las cifras salen de reposicion: «Pedir hoy» son los «pedir_ya», los próximos son los «pronto», un repuesto sin
  ventas nunca aparece para pedir, y un pedido hecho hoy deja la tarjeta como «Pedido el … · llega el …».
- El presupuesto marca los primeros que entran, en el orden de las tarjetas; la descarga agrupa por proveedor y su
  CSV suma lo mismo.
- Ninguna frase usa términos técnicos.
- La plantilla: una sola sección nueva (v-comprar), las vistas de antes quedan en «Cómo funciona por dentro», gráficos
  con role="img" y aria-label, «Pedir» con la API de pedidos, «Descargar pedido», enlaces a «¿Cuánto pido y a quién?».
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


def escasez(d):
    """Sin stock ni en camino: casi todos hay que pedirlos; a uno le falta el stock (sin datos)."""
    d = copy.deepcopy(d)
    for r in d["repuestos"]:
        r["stock_al_2026_11_10"], r["en_transito_al_2026_11_10"] = 0, 0
    d["repuestos"][3]["stock_al_2026_11_10"] = None
    return d


def pronto(d):
    """Con algo más de stock en un par de repuestos que se venden, para que haya «pronto» (próximos 30 días)."""
    d = copy.deepcopy(d)
    filas = {f["id"]: f for f in ref.reposicion(d, TC, HOY)}
    for r in d["repuestos"]:
        f = filas[r["repuesto_id"]]
        if f["estado"] in ("pedir_ya", "bien") and f["venta_diaria"]:
            # posición para unos 90 días: plazo (≤ 60) + 15 de reserva + menos de 30 → «pronto»
            r["stock_al_2026_11_10"], r["en_transito_al_2026_11_10"] = int(f["venta_diaria"] * (f["plazo"] + 15 + 12)) + 1, 0
    return d


def pedidos_de(d, hoy=HOY):
    ya = [f for f in ref.reposicion(d, TC, hoy) if f["estado"] == "pedir_ya"]
    out = []
    for i, f in enumerate(ya[:2]):
        out.append({"numero": f"PED-000{i + 1}", "repuesto_id": f["id"], "proveedor_id": f["proveedor_id"], "cantidad": f["cantidad_sugerida"],
                    "costo_bs": f["costo_bs"], "fecha_pedido": hoy, "fecha_llegada_estimada": ref.fecha_mas(hoy, int(f["plazo"])), "estado": "en_camino"})
    # Uno recibido y uno de otro día: no cuentan como «pedido hoy».
    if ya:
        out.append(dict(out[0], numero="PED-0009", estado="recibido"))
        out.append(dict(out[0], numero="PED-0008", repuesto_id=ya[-1]["id"], fecha_pedido="2026-11-01"))
    return out


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()
        cls.q = ref.que_comprar(cls.d, TC, HOY, FTC)
        cls.r = ref.reposicion(cls.d, TC, HOY)

    def test_frase_con_lo_que_hay_que_pedir(self):
        ya = [f for f in self.r if f["estado"] == "pedir_ya"]
        self.assertEqual(self.q["n"], len(ya))
        self.assertAlmostEqual(self.q["costo_bs"], sum(f["costo_bs"] for f in ya), places=2)
        n = len(ya)
        self.assertEqual(self.q["frase"], f"Hoy hay que pedir {n} " + ("repuesto" if n == 1 else "repuestos") + f". Cuesta Bs {ref.miles_txt(self.q['costo_bs'])}.")
        self.assertTrue(self.q["sub"].startswith("Si no "))
        self.assertTrue(self.q["sub"].endswith("antes de que llegue el pedido."))
        self.assertEqual([x["id"] for x in self.q["pedir_hoy"]], [f["id"] for f in ya])   # del más urgente al menos urgente

    def test_tarjeta(self):
        x = self.q["pedir_hoy"][0]
        f = next(f for f in self.r if f["id"] == x["id"])
        self.assertEqual(x["quedan_txt"], f"Quedan {ref.miles_txt(f['stock'])} y vienen {ref.miles_txt(f['en_camino'])}")
        self.assertEqual(x["pide_txt"], f"Pide {ref.miles_txt(f['cantidad_sugerida'])} · Bs {ref.miles_txt(f['costo_bs'])}")
        self.assertEqual(x["llega_txt"], f"Llega en unos {ref.miles_txt(f['plazo'])} días")
        self.assertEqual(x["texto"], f["texto"])
        self.assertIsNone(x["pedido"])
        b = x["barra"]
        self.assertEqual(max(b["alcanza_pct"], b["tarda_pct"]), 100)
        self.assertIn(f"el pedido tarda {ref.miles_txt(f['plazo'])} días más 15 días de reserva", b["aria"])

    def test_nada_urgente(self):
        d = copy.deepcopy(self.d)
        for r in d["repuestos"]:
            r["en_transito_al_2026_11_10"] = 500
        q = ref.que_comprar(d, TC, HOY, FTC)
        self.assertEqual(q["n"], 0)
        self.assertIsNone(q["sub"])
        self.assertTrue(q["frase"].startswith("Hoy no hay nada urgente."))
        sig = sorted((f for f in ref.reposicion(d, TC, HOY) if f["fecha_limite"]), key=lambda f: (f["fecha_limite"], f["id"]))[0]
        self.assertIn(f"El próximo pedido es el {ref._fecha_txt(sig['fecha_limite'], HOY)}: ", q["frase"])

    def test_proximos_son_los_pronto(self):
        d = pronto(self.d)
        q, r = ref.que_comprar(d, TC, HOY, FTC), ref.reposicion(d, TC, HOY)
        self.assertGreater(len(q["proximos"]["lista"]), 0)
        self.assertEqual([x["id"] for x in q["proximos"]["lista"]], [f["id"] for f in r if f["estado"] == "pronto"])
        self.assertEqual(q["proximos"]["titulo"], "Próximos 30 días")
        for x in q["proximos"]["lista"]:
            self.assertTrue(x["costo_txt"].startswith("Bs "))

    def test_sin_ventas_nunca_para_pedir(self):
        for d in (self.d, escasez(self.d), pronto(self.d)):
            sv = {f["id"] for f in ref.reposicion(d, TC, HOY) if f["estado"] in ("sin_ventas", "sin_datos")}
            q = ref.que_comprar(d, TC, HOY, FTC)
            self.assertFalse(sv & {x["id"] for x in q["pedir_hoy"] + q["proximos"]["lista"]})

    def test_otros_estan_bien(self):
        cuenta = {e: sum(f["estado"] == e for f in self.r) for e in ("bien", "sin_ventas")}
        self.assertEqual(self.q["bien"]["n"], cuenta["bien"] + cuenta["sin_ventas"])
        self.assertEqual(self.q["bien"]["titulo"], f"Los otros {cuenta['bien'] + cuenta['sin_ventas']} repuestos están bien")
        self.assertIn(f"{cuenta['sin_ventas']} no se vendieron en todo el año", self.q["bien"]["texto"])
        q = ref.que_comprar(escasez(self.d), TC, HOY, FTC)
        self.assertIn("A 1 le falta el stock o el plazo para decidir.", q["bien"]["texto"])
        self.assertIn("15 días de reserva", self.q["como"]["texto"])

    def test_pedido_hecho_hoy(self):
        d = escasez(self.d)
        ped = pedidos_de(d)
        q = ref.que_comprar(d, TC, HOY, FTC, ped)
        hechos = [x for x in q["pedir_hoy"] if x["pedido"]]
        self.assertEqual({x["id"] for x in hechos}, {p["repuesto_id"] for p in ped[:2]})
        self.assertEqual(q["pedidos_hoy"], 2)
        self.assertEqual(q["n"], len([f for f in ref.reposicion(d, TC, HOY) if f["estado"] == "pedir_ya"]) - 2)
        p = ped[0]
        x = next(x for x in hechos if x["id"] == p["repuesto_id"])
        self.assertEqual(x["pedido"]["numero"], "PED-0001")   # el recibido (PED-0009) no cuenta
        self.assertEqual(x["pedido"]["texto"], f"Pedido el 27 de noviembre · llega el {ref._fecha_txt(p['fecha_llegada_estimada'], HOY)}")
        # El de otro día no deja la tarjeta como pedida.
        self.assertNotIn(ped[3]["repuesto_id"], {x["id"] for x in hechos})

    def test_ya_pediste_lo_urgente(self):
        ya = [f for f in self.r if f["estado"] == "pedir_ya"]
        ped = [{"numero": f"PED-00{i}", "repuesto_id": f["id"], "proveedor_id": f["proveedor_id"], "cantidad": 1, "costo_bs": 1,
                "fecha_pedido": HOY, "fecha_llegada_estimada": "2027-01-26", "estado": "en_camino"} for i, f in enumerate(ya)]
        q = ref.que_comprar(self.d, TC, HOY, FTC, ped)
        self.assertEqual(q["n"], 0)
        self.assertTrue(q["frase"].startswith("Ya pediste lo urgente de hoy."))

    def test_presupuesto(self):
        q = ref.que_comprar(escasez(self.d), TC, HOY, FTC)
        pend = q["pedir_hoy"]
        costos = [x["costo_bs"] for x in pend]
        self.assertIsNone(ref.alcanza_para(q, "")["frase"])
        self.assertIsNone(ref.alcanza_para(q, None)["frase"])
        self.assertIsNone(ref.alcanza_para(q, -5)["frase"])
        self.assertIsNone(ref.alcanza_para(q, "abc")["frase"])
        todo = ref.alcanza_para(q, sum(costos) + 1000)
        self.assertEqual(todo["frase"], f"Te alcanza para los {len(pend)} y te sobran Bs {ref.miles_txt(1000)}.")
        self.assertEqual(todo["fuera"], [])
        tres = ref.alcanza_para(q, sum(costos[:3]) + costos[3] / 2)
        self.assertEqual(tres["dentro"], [x["id"] for x in pend[:3]])   # los primeros, en el orden de las tarjetas
        self.assertTrue(tres["frase"].startswith("Te alcanza para los primeros 3. Quedan fuera "))
        self.assertIn(f"les faltan Bs {ref.miles_txt(sum(costos) - (sum(costos[:3]) + costos[3] / 2))}", tres["frase"])
        cero = ref.alcanza_para(q, costos[0] / 2)
        self.assertEqual(cero["frase"], f"No te alcanza ni para el primero: cuesta Bs {ref.miles_txt(costos[0])}.")
        self.assertAlmostEqual(sum(b["ancho_pct"] for b in tres["barra"]), 100, delta=0.1)
        self.assertIn(", queda fuera", tres["aria"])
        vacio = ref.que_comprar(self.d, TC, HOY, FTC, [{"numero": "PED-1", "repuesto_id": x["id"], "proveedor_id": x["proveedor_id"], "cantidad": 1,
                                                       "costo_bs": 1, "fecha_pedido": HOY, "fecha_llegada_estimada": HOY, "estado": "en_camino"}
                                                      for x in self.q["pedir_hoy"]])
        self.assertEqual(ref.alcanza_para(vacio, 100)["frase"], "Hoy no hace falta gastar: no hay nada urgente.")

    def test_descarga_por_proveedor(self):
        d = escasez(self.d)
        q = ref.que_comprar(d, TC, HOY, FTC)
        ids = [x["id"] for x in q["pedir_hoy"]] + ["REP-9999"]
        X = ref.pedido_por_proveedor(d, q, ids, TC)
        self.assertGreater(len(X["grupos"]), 1)
        self.assertEqual(sum(len(g["lineas"]) for g in X["grupos"]), len(q["pedir_hoy"]))
        self.assertEqual([g["proveedor"] for g in X["grupos"]], sorted(g["proveedor"] for g in X["grupos"]))
        for g in X["grupos"]:
            self.assertEqual(len({x["proveedor_id"] for x in q["pedir_hoy"] if x["id"] in {l["id"] for l in g["lineas"]}}), 1)
            self.assertAlmostEqual(g["subtotal_bs"], sum(l["costo_bs"] for l in g["lineas"]), places=2)
        self.assertAlmostEqual(X["total_bs"], q["costo_bs"], places=2)
        filas = X["csv"].split("\r\n")
        self.assertEqual(filas[0], "Fecha;Proveedor;Código;Repuesto;Cantidad;Costo por unidad (Bs);Costo (Bs)")
        self.assertEqual(filas[-2], f";Total;;;{X['unidades']};;" + f"{X['total_bs']:.2f}".replace(".", ","))
        self.assertEqual(sum(1 for f in filas if f.startswith(";Subtotal ")), len(X["grupos"]))
        self.assertEqual(X["titulo"], "Pedido de Piezta del 27 de noviembre de 2026")
        self.assertEqual(ref.pedido_por_proveedor(d, q, [], TC)["grupos"], [])

    def test_sin_terminos_tecnicos(self):
        textos = []
        for d in (self.d, escasez(self.d), pronto(self.d)):
            q = ref.que_comprar(d, TC, HOY, FTC, pedidos_de(d))
            textos += [q["frase"], q["sub"] or "", q["bien"]["titulo"], q["bien"]["texto"], q["como"]["texto"], q["proximos"]["titulo"], q["proximos"]["vacio"], q["pie"]]
            for x in q["pedir_hoy"]:
                textos += [x["quedan_txt"], x["llega_txt"], x["pide_txt"], x["texto"]] + ([x["barra"]["aria"], x["barra"]["alcanza_txt"], x["barra"]["tarda_txt"]] if x["barra"] else []) + \
                          ([x["pedido"]["texto"]] if x["pedido"] else [])
            for m in ("", 100, 5000, 10 ** 6):
                a = ref.alcanza_para(q, m)
                textos += [a["frase"] or "", a["aria"]]
            X = ref.pedido_por_proveedor(d, q, [x["id"] for x in q["pedir_hoy"]], TC)
            textos += [X["titulo"], X["nota"]]
        for s in textos:
            self.assertIsNone(DICCIONARIO.search(s), s)
            self.assertIsNone(RX.search(s), s)

    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("hace falta Node")
        d = self.d
        e, p = escasez(d), pronto(d)
        casos = [[d, TC, HOY, FTC, []], [e, TC, HOY, FTC, pedidos_de(e)], [p, TC, HOY, FTC, []], [d, 12.4, "2027-02-10", None, None],
                 [e, 11.75, "2026-03-15", FTC, pedidos_de(e, "2026-03-15")]]
        montos = [None, "", "abc", -5, 0, 100, 2500, 7000.5, 10 ** 6]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify(C.casos.map(c=>{const q=M.queComprar(...c);"
                   "return {q, a:C.montos.map(m=>M.alcanzaPara(q,m)), x:M.pedidoPorProveedor(c[0],q,q.pedir_hoy.concat(q.proximos.lista).map(t=>t.id).concat(['REP-9999']),c[1])};})))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump({"casos": casos, "montos": montos}, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = []
        for c in casos:
            q = ref.que_comprar(*c)
            py.append({"q": q, "a": [ref.alcanza_para(q, m) for m in montos],
                       "x": ref.pedido_por_proveedor(c[0], q, [t["id"] for t in q["pedir_hoy"] + q["proximos"]["lista"]] + ["REP-9999"], c[1])})
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = PLANTILLA.read_text(encoding="utf-8")
        cls.html = h
        i = h.index('<section class="vista qcomp" id="v-comprar"')
        cls.sec = h[i:h.index("<!-- ============ ALERTAS ============ -->", i)]
        j = h.index("/* ==================== ¿QUÉ TENGO QUE COMPRAR? (Piezta) ==================== */")
        cls.js = h[j:h.index("/* ==================== ALMACÉN (Piezta 3B) ==================== */", j)]

    def test_una_seccion_nueva(self):
        self.assertIn('{k:"comprar", t:"¿Qué tengo que comprar?", ic:"al", vistas:["comprar"], propia:true}', self.html)
        self.assertIn('alertas:"comprar", plan:"comprar"', self.html)
        for v in ("alertas", "plan"):   # siguen, en «Cómo funciona por dentro»
            self.assertIn(f'id="v-{v}"', self.html)
            self.assertRegex(self.html, r'prest:\[[^\]]*"' + v + '"')

    def test_partes(self):
        for id_ in ("h1-qc", "qc-sub", "qc-descargar", "qc-monto", "qc-alc", "qc-barra", "qc-hoy", "qc-prox", "qc-bien", "qc-como", "t-qc", "qc-pie",
                    "qc-desc-dlg", "qc-csv", "qc-pdf"):
            self.assertIn(f'id="{id_}"', self.html, id_)
        for t in ("¿Cuánto tienes para comprar?", "Pedir hoy", '<i class="punto rojo"', '<i class="punto ambar"', '<i class="punto verde"',
                  "Descargar pedido", "Ver en detalle cuánto y a quién →", 'href="#cuanto-y-a-quien/${x.id}"'):
            self.assertIn(t, self.sec + self.js, t)
        self.assertIn("Motor.queComprar(datosComprar(), tcHoy(), hoyBolivia(), OF.fecha, PEDIDOS)", self.js)
        self.assertIn("Motor.alcanzaPara(QC, S.qcMonto)", self.js)
        self.assertIn("Motor.pedidoPorProveedor(datosComprar(), QC, ids, tcHoy())", self.js)
        self.assertIn('api("/api/pedidos", {method:"POST", body:{repuesto_id: x.id, cantidad: x.cantidad, proveedor_id: x.proveedor_id}})', self.js)
        self.assertIn('imp ? api("/api/pedidos?estado=en_camino").catch(() => []) : null', self.html)

    def test_graficos_e_iconos(self):
        self.assertIn('role="img" aria-label="${esc(b.aria)}"', self.js)
        self.assertIn('role="img" aria-label="${esc(QC_A.aria)}"', self.js)
        for t in ('data-i="¿Cuánto tienes para comprar?|', 'data-i="Pedir hoy|', 'data-i="Próximos días|'):
            self.assertIn(t, self.sec)

    def test_la_pagina_no_calcula(self):
        pintado = self.js[self.js.index("function pintarComprar(){"):self.js.index("let tQc")]
        self.assertNotRegex(pintado, r"\.reduce\(|Math\.(round|floor|ceil)|/ *100\b")
        self.assertNotRegex(pintado, r"\b(Bs|%) *\$\{")

    def test_44_px(self):
        for r in (".qc-sel{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px",
                  ".qc-pide .btn1{min-height:44px", ".qc-ver{display:inline-flex;align-items:center;min-height:44px", ".qc-acc .btn1{min-height:44px",
                  ".qc-hecho{display:flex;align-items:center;gap:8px;min-height:44px", ".qc-campo input{border:0;background:transparent;font:inherit;font-size:1.125rem;width:12rem;min-height:44px"):
            self.assertIn(r, self.html)
        self.assertIn(".qc-prox li{grid-template-columns:44px minmax(0,1fr) auto}", self.html)   # 390 px


if __name__ == "__main__":
    unittest.main()
