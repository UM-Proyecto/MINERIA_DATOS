"""Piezta tienda: «Mi cotización» como carrito y el registro de demanda no atendida.

- Motor.cotizarCarrito y Motor.resumenDemanda (motor.js) dan lo mismo que cotizar_carrito y resumen_demanda
  (motor_ref.py) en casos fijos.
- El carrito: cada línea es la de cotizar (descuento por tramos, nunca bajo el costo), el total es la suma y el aviso
  dice cuántas unidades faltan para el descuento siguiente.
- El servidor guarda cotizaciones de varias líneas (y sigue aceptando las de un repuesto), las lista con sus líneas,
  la venta descuenta el stock de cada línea una sola vez y no vende nada si falta stock (salvo que se fuerce).
- La demanda se guarda sin datos personales: la tabla no tiene nombre ni correo, y un correo o teléfono escrito en el
  texto se tacha. Solo el importador la lee; las solicitudes se marcan como respondidas.
- La tienda guarda el carrito en el navegador, tiene la barra fija del celular, el aviso de privacidad y manda la
  demanda; el área de la empresa muestra «Lo que te piden y no tienes» y «Cotizaciones que no se cerraron».
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src" / "simulador"))
sys.path.insert(0, str(RAIZ / "tests"))
import motor_ref as ref  # noqa: E402
from test_temporadas_cotizar import diferencias  # noqa: E402
from test_lenguaje_simple import RX  # noqa: E402
from test_almacen import DICCIONARIO  # noqa: E402

DATOS = RAIZ / "data/processed/simulador/datos_app.json"
TIENDA = RAIZ / "src/tienda/plantilla_tienda.html"
APP = RAIZ / "src/simulador/plantilla_app.html"
MOTOR = RAIZ / "src/simulador/motor.js"
TC, HOY = 11.85, "2026-11-27"
CARRITOS = [[{"repuesto_id": "REP-0001", "cantidad": 3}, {"repuesto_id": "REP-0005", "cantidad": 12}, {"repuesto_id": "REP-0022", "cantidad": 50}],
            [{"repuesto_id": "REP-0002", "cantidad": 9}], [], [{"repuesto_id": "REP-0001", "cantidad": 0}, {"repuesto_id": "REP-9999", "cantidad": 2}, {"repuesto_id": "REP-0003", "cantidad": 10}]]
EVENTOS = [{"id": 1, "fecha": "2026-11-03T10:00:00Z", "tipo": "auto_sin_repuestos", "marca": "MAZDA", "modelo": "BT-50", "anio": "2015"},
           {"id": 2, "fecha": "2026-11-05T10:00:00Z", "tipo": "auto_sin_repuestos", "marca": "MAZDA", "modelo": "BT-50"},
           {"id": 3, "fecha": "2026-11-06T10:00:00Z", "tipo": "auto_no_esta", "auto": "Chery Tiggo 2019"},
           {"id": 4, "fecha": "2026-11-07T10:00:00Z", "tipo": "busqueda", "texto": "Filtro de aire"},
           {"id": 5, "fecha": "2026-11-08T10:00:00Z", "tipo": "busqueda", "texto": "filtro de áire"},
           {"id": 6, "fecha": "2026-11-09T10:00:00Z", "tipo": "agotado", "repuesto_id": "REP-0022"},
           {"id": 7, "fecha": "2026-10-30T10:00:00Z", "tipo": "busqueda", "texto": "del mes pasado"},
           {"id": 8, "fecha": "2026-11-10T10:00:00Z", "tipo": "solicitud", "texto": "Filtro de aire", "auto": "Mazda BT-50 2015"}]
SOLICITUDES = [{"id": 1, "fecha": "2026-11-10T10:00:00Z", "auto": "Mazda BT-50 2015", "repuesto": "Filtro de aire", "correo": "a@b.co", "estado": "nueva"},
               {"id": 2, "fecha": "2026-11-12T10:00:00Z", "auto": "Nissan March", "repuesto": "Bujías", "correo": "c@d.co", "estado": "respondida"}]
COTS = [{"numero": 1, "fecha": "2026-11-02T10:00:00Z", "total_bs": 100.5, "convertida": 0}, {"numero": 2, "fecha": "2026-11-03T10:00:00Z", "total_bs": 50, "convertida": 1},
        {"numero": 3, "fecha": "2026-11-20T10:00:00Z", "total_bs": 1200, "convertida": 0}, {"numero": 4, "fecha": "2026-10-20T10:00:00Z", "total_bs": 999, "convertida": 0}]


def cargar():
    return json.loads(DATOS.read_text(encoding="utf-8"))


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()

    def test_carrito(self):
        C = ref.cotizar_carrito(self.d, CARRITOS[0], TC)
        cs = [ref.cotizar(self.d, l["repuesto_id"], l["cantidad"], TC) for l in CARRITOS[0]]
        self.assertEqual([l["total_bs"] for l in C["lineas"]], [c["total_bs"] for c in cs])
        self.assertAlmostEqual(C["total_bs"], sum(c["total_bs"] for c in cs), places=2)
        self.assertEqual(C["unidades"], 65)
        self.assertEqual(C["lineas"][0]["aviso_txt"], "Agrega 7 unidades más y obtienes 5 % de descuento")
        self.assertEqual(C["lineas"][1]["aviso_txt"], "Agrega 38 unidades más y obtienes 10 % de descuento")
        self.assertIsNone(C["lineas"][2]["aviso_txt"])
        self.assertTrue(all(l["precio_unitario_bs"] >= l["costo_puesto_bs"] - 1e-9 for l in C["lineas"]))   # nunca bajo el costo
        self.assertEqual(C["resumen_txt"], f"3 repuestos · {ref._bs_dos(C['total_bs'])}")

    def test_carrito_con_errores(self):
        C = ref.cotizar_carrito(self.d, CARRITOS[3], TC)
        self.assertEqual([l["error"] for l in C["lineas"]], ["Escribe una cantidad entera de 1 o más.", "Ese repuesto ya no está en el catálogo.", None])
        self.assertEqual(C["errores"], 2)
        self.assertEqual(C["total_bs"], C["lineas"][2]["total_bs"])
        self.assertEqual(ref.cotizar_carrito(self.d, [], TC)["resumen_txt"], "Todavía no agregaste repuestos.")

    def test_resumen_demanda(self):
        R = ref.resumen_demanda(EVENTOS, SOLICITUDES, COTS, HOY, {"REP-0022": "Bujía de iridio"})
        self.assertEqual(R["frases"][0], "3 clientes buscaron repuestos para MAZDA BT-50 este mes.")   # dos eventos y la solicitud
        self.assertIn("«Filtro de aire»: 2 búsquedas sin resultado este mes.", R["frases"])            # con y sin tilde, juntas
        self.assertIn("1 consulta por Bujía de iridio mientras estaba agotado.", R["frases"])
        self.assertIn("1 pedido de repuesto espera respuesta.", R["frases"])
        self.assertNotIn("del mes pasado", " ".join(R["frases"]))
        self.assertEqual((R["n_total"], R["n_mes"]), (8, 7))
        self.assertEqual([s["etiqueta"] for s in R["solicitudes"]], ["Respondida", "Nueva"])
        N = R["no_cerradas"]
        self.assertEqual((N["n"], N["monto_bs"], N["del_mes"]), (2, 1300.5, 3))
        self.assertEqual(N["frase"], "Este mes, 2 cotizaciones no se cerraron: Bs 1.300,50.")
        vacio = ref.resumen_demanda([], [], [], HOY)
        self.assertEqual((vacio["frases"], vacio["vacio"], vacio["no_cerradas"]["frase"]), ([], "Este mes nadie buscó algo que no tengas.", "Todavía no hay cotizaciones este mes."))

    def test_sin_terminos_tecnicos(self):
        R = ref.resumen_demanda(EVENTOS, SOLICITUDES, COTS, HOY)
        textos = R["frases"] + [R["no_cerradas"]["frase"]] + [l.get("aviso_txt") or "" for l in ref.cotizar_carrito(self.d, CARRITOS[0], TC)["lineas"]]
        for s in textos:
            self.assertIsNone(DICCIONARIO.search(s), s)
            self.assertIsNone(RX.search(s), s)

    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("hace falta Node")
        js = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8')),D=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8'));"
              "process.stdout.write(JSON.stringify({c:C.c.map(x=>M.cotizarCarrito(D,x,C.tc)),r:[M.resumenDemanda(C.e,C.s,C.k,C.hoy,{'REP-0022':'Bujía'}),M.resumenDemanda([],[],[],C.hoy),M.resumenDemanda(C.e,[],C.k,'2026-10-15')]}))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "c.json"
            ruta.write_text(json.dumps({"c": CARRITOS, "tc": TC, "e": EVENTOS, "s": SOLICITUDES, "k": COTS, "hoy": HOY}, ensure_ascii=False), encoding="utf-8")
            a = json.loads(subprocess.run(["node", "-e", js, str(MOTOR), str(ruta), str(DATOS)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        b = {"c": [ref.cotizar_carrito(self.d, x, TC) for x in CARRITOS],
             "r": [ref.resumen_demanda(EVENTOS, SOLICITUDES, COTS, HOY, {"REP-0022": "Bujía"}), ref.resumen_demanda([], [], [], HOY), ref.resumen_demanda(EVENTOS, [], COTS, "2026-10-15")]}
        self.assertEqual(diferencias(a, json.loads(json.dumps(b))), [])


def node_con_sqlite():
    return shutil.which("node") is not None and subprocess.run(["node", "-e", "require('node:sqlite')"], capture_output=True).returncode == 0


@unittest.skipUnless(node_con_sqlite(), "hace falta Node 22 o superior (node:sqlite)")
class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("armar_portal", RAIZ / "src/portal/armar_portal.py")
        ap = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ap)
        cls.tmp = tempfile.TemporaryDirectory()
        ap.main(["--salida", cls.tmp.name])
        out = subprocess.run(["node", "--no-warnings", str(RAIZ / "tests/_carrito_runner.mjs"), str(Path(cls.tmp.name) / "_worker.js")],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        cls.r = json.loads(out)
        cls.d = cargar()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_cotizacion_de_varias_lineas(self):
        c = self.r["cot_varias"]
        self.assertEqual(c["status"], 201)
        L = c["cuerpo"]["lineas"]
        self.assertEqual([(l["repuesto_id"], l["cantidad"]) for l in L], [("REP-0001", 7), ("REP-0005", 2)])   # el repetido se suma
        C = ref.cotizar_carrito(self.d, [{"repuesto_id": "REP-0001", "cantidad": 7}, {"repuesto_id": "REP-0005", "cantidad": 2}], c["cuerpo"]["tc"])   # el dólar con que cotizó
        self.assertAlmostEqual(c["cuerpo"]["total_bs"], C["total_bs"], places=2)
        self.assertEqual(c["cuerpo"]["cantidad"], 9)
        una = self.r["cot_una"]["cuerpo"]
        self.assertEqual((una["id"], una["cantidad"], len(una["lineas"])), ("REP-0002", 3, 1))   # como antes, con su línea
        for k in ("cot_vacia", "cot_mala", "cot_noexiste", "cot_muchas"):
            self.assertEqual(self.r[k]["status"], 400, k)

    def test_listado_y_csv_con_lineas(self):
        filas = {f["numero"]: f for f in self.r["listar"]["cuerpo"]["filas"]}
        self.assertEqual(len(filas[self.r["cot_varias"]["cuerpo"]["numero"]]["lineas"]), 2)
        self.assertEqual(filas[self.r["cot_una"]["cuerpo"]["numero"]]["lineas_txt"], "REP-0002 x 3")
        self.assertIn("REP-0001 x 7; REP-0005 x 2", self.r["csv"])

    def test_venta_descuenta_cada_linea(self):
        a, d, f = self.r["stock_antes"], self.r["stock_despues"], self.r["stock_final"]
        self.assertEqual(self.r["venta_varias"]["status"], 200)
        self.assertEqual((d["REP-0001"], d["REP-0005"]), (a["REP-0001"] - 7, a["REP-0005"] - 2))
        self.assertEqual(self.r["venta_varias_otra_vez"]["status"], 404)   # no descuenta dos veces
        self.assertEqual(f, d)
        v = self.r["venta_varias"]["cuerpo"]
        self.assertEqual([(l["repuesto_id"], l["stock_antes"], l["stock_despues"]) for l in v["lineas"]],
                         [("REP-0001", a["REP-0001"], d["REP-0001"]), ("REP-0005", a["REP-0005"], d["REP-0005"])])
        nv = self.r["cot_varias"]["cuerpo"]["numero"]
        self.assertEqual(sorted((m["repuesto_id"], m["cantidad"]) for m in self.r["movs"] if m["cotizacion"] == nv), [("REP-0001", -7), ("REP-0005", -2)])
        ventas = self.r["ventas_clientes"]["cuerpo"]
        self.assertIn(["2026-11", "REP-0001", "CLI-WEB", 7], ventas)
        self.assertIn(["2026-11", "REP-0005", "CLI-WEB", 2], ventas)
        self.assertIn("una_venta_por_linea", self.r["indices"])

    def test_si_falta_stock_no_vende_nada(self):
        self.assertEqual(self.r["venta_falta"]["status"], 409)
        self.assertEqual(self.r["stock_falta_despues"], self.r["stock_falta_antes"])   # ninguna línea se descontó
        self.assertIn("REP-0004", self.r["venta_falta"]["cuerpo"]["error"])
        self.assertEqual(self.r["venta_falta_forzada"]["status"], 200)
        self.assertEqual(self.r["stock_forzada"]["REP-0003"], self.r["stock_falta_antes"]["REP-0003"] - 1)

    def test_demanda_sin_datos_personales(self):
        cols = self.r["columnas_demanda"]
        self.assertFalse({"correo", "nombre", "cliente", "cliente_nombre", "email"} & set(cols), cols)
        crudo = json.dumps(self.r["demanda_cruda"], ensure_ascii=False)
        for dato in ("ana@taller.com", "70012345", "luis@correo.bo"):
            self.assertNotIn(dato, crudo)
        b = next(x for x in self.r["demanda_cruda"] if x["tipo"] == "busqueda")
        self.assertEqual(b["texto"], "filtro de aire mi correo [correo] tel [número]")
        s = next(x for x in self.r["demanda_cruda"] if x["tipo"] == "solicitud")
        self.assertEqual((s["texto"], s["auto"]), ("Filtro de aire", "Mazda BT-50 2015"))   # la solicitud también, sin el correo

    def test_demanda_valida(self):
        for k in ("d_busqueda", "d_auto", "d_auto2", "d_no_esta", "d_agotado"):
            self.assertEqual(self.r[k]["status"], 201, k)
        for k in ("d_tipo_malo", "d_solicitud_directa", "d_sin_texto", "d_anio_malo", "d_rep_malo"):
            self.assertEqual(self.r[k]["status"], 400, k)

    def test_solo_el_importador_la_lee(self):
        self.assertEqual(self.r["dem_sin"]["status"], 401)
        self.assertEqual(self.r["dem_prov"]["status"], 403)
        d = self.r["dem_imp"]["cuerpo"]
        self.assertEqual(len(d["eventos"]), 6)
        self.assertEqual(d["solicitudes"][0]["estado"], "nueva")
        R = ref.resumen_demanda(d["eventos"], d["solicitudes"], d["cotizaciones"], HOY)
        self.assertEqual(R["frases"][0], "3 clientes buscaron repuestos para MAZDA BT-50 este mes.")
        self.assertEqual(R["no_cerradas"]["n"], 1)   # sin vender queda solo la de un repuesto (la de stock faltante se vendió forzada)
        self.assertEqual(self.r["resp"]["cuerpo"]["estado"], "respondida")
        self.assertEqual((self.r["resp_no"]["status"], self.r["resp_prov"]["status"]), (404, 403))
        self.assertEqual(self.r["dem_imp2"]["cuerpo"]["solicitudes"][0]["estado"], "respondida")


class Plantillas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = TIENDA.read_text(encoding="utf-8")
        cls.a = APP.read_text(encoding="utf-8")

    def test_carrito_en_la_tienda(self):
        for s in ('const carrito = () => Motor.cotizarCarrito(D, MIS.filter(x => CAT[x.id]).map(x => ({repuesto_id: x.id, cantidad: x.q})), TC.valor);',
                  'data-menos="${l.id}"', 'data-mas="${l.id}"', '<b class="car-st">', '<p class="car-av">${esc(l.aviso_txt)}</p>',
                  'body: JSON.stringify({lineas: C.lineas.map(l => ({repuesto_id: l.id, cantidad: l.cantidad})), cliente_nombre: $("car-nom").value || null, correo})',
                  '<label for="car-nom">Tu nombre o empresa (opcional)</label>', "Cotización N° ${String(d.numero).padStart(6, \"0\")} enviada a", 'id="car-pdf"'):
            self.assertIn(s, self.t, s)
        self.assertIn("function guardarMis(){ try { localStorage.setItem(CLAVE_COT, JSON.stringify(MIS)); } catch(e){} }", self.t)
        self.assertIn('let MIS = (() => { try { const x = JSON.parse(localStorage.getItem(CLAVE_COT) || "[]");', self.t)
        self.assertIn(".car-q button{min-width:44px;min-height:44px", self.t)
        self.assertIn('$("micot-barra").textContent = `Mi cotización · ${n} · ${C.total_txt}`;', self.t)
        self.assertIn(".micot-barra:not([hidden]){display:flex;position:fixed;", self.t)

    def test_demanda_en_la_tienda(self):
        for s in ('registrarDemanda({tipo: "busqueda", texto: qraw})', 'registrarDemanda({tipo: "auto_sin_repuestos", marca: V.marca',
                  'registrarDemanda({tipo: "auto_no_esta", auto: v})', 'registrarDemanda({tipo: "agotado", repuesto_id: id})', 'fetch("/api/demanda"'):
            self.assertIn(s, self.t, s)
        self.assertIn("guardamos, sin tu nombre ni tu correo, lo que buscas y no encuentras", self.t)
        # La demanda nunca lleva el correo ni el nombre del cliente.
        for m in re.findall(r"registrarDemanda\(\{[^}]*\}\)", self.t):
            self.assertNotRegex(m, r"correo|nombre", m)

    def test_empresa(self):
        for s in ('id="qc-dem"', ">Lo que te piden y no tienes</h2>", 'id="t-qc-sol"', 'data-resp="${s.id}">Marcar respondida</button>',
                  'id="qm-nc"', ">Cotizaciones que no se cerraron</h2>", '{k:"demanda", t:"Demanda no atendida", n:"8"}',
                  "Motor.resumenDemanda(d.eventos, d.solicitudes, d.cotizaciones, hoyBolivia()", "demanda censurada"):
            self.assertIn(s, self.a, s)
        self.assertIn('lineasCz(f).length > 1 ? `${nf(lineasCz(f).length)} repuestos', self.a)


if __name__ == "__main__":
    unittest.main()
