"""Datos de prueba: anularlos sin borrarlos (POST /api/anular) y el script src/portal/limpiar_pruebas.py.

- Servidor (tests/_anular_runner.mjs, D1 simulada): una venta de prueba de dos líneas, un pedido en camino, uno
  recibido, un conteo, una búsqueda y un pedido de la tienda; al anularlos el stock vuelve al de antes, las ventas y la
  demanda dejan de contar, el pedido en camino pasa a cancelado, el historial muestra la anulación, nada se borra, y
  queda quién, cuándo y por qué. Solo el importador; no se anula dos veces; una venta suelta o una reversión, no; una
  cotización anulada no se vende.
- Script: lista por origen probable (sin correos completos), simula sin escribir y para anular pide --confirmar y que
  se escriba el nombre del sitio.
"""
import importlib.util
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]


def modulo(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LP = modulo("limpiar_pruebas", RAIZ / "src/portal/limpiar_pruebas.py")


def node_con_sqlite():
    return shutil.which("node") is not None and subprocess.run(["node", "-e", "require('node:sqlite')"], capture_output=True).returncode == 0


@unittest.skipUnless(node_con_sqlite(), "hace falta Node 22 o superior (node:sqlite)")
class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ap = modulo("armar_portal", RAIZ / "src/portal/armar_portal.py")
        cls.tmp = tempfile.TemporaryDirectory()
        ap.main(["--salida", cls.tmp.name])
        out = subprocess.run(["node", "--no-warnings", str(RAIZ / "tests/_anular_runner.mjs"), str(Path(cls.tmp.name) / "_worker.js")],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        cls.r = json.loads(out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def st(self, k):
        return self.r[k]["status"]

    def test_el_stock_vuelve_al_de_antes(self):
        R = ("REP-0001", "REP-0003", "REP-0004", "REP-0005")
        self.assertNotEqual([self.r["stock_con_pruebas"][x] for x in R], [self.r["stock_inicial"][x] for x in R])
        self.assertEqual(self.r["stock_final"], self.r["stock_inicial"])
        self.assertEqual(self.r["a_cot"]["cuerpo"]["stock"], [{"repuesto_id": "REP-0001", "cantidad": 3}, {"repuesto_id": "REP-0005", "cantidad": 2}])
        self.assertEqual(self.r["a_ped_recibido"]["cuerpo"]["stock"], [{"repuesto_id": "REP-0003", "cantidad": -4}])

    def test_dejan_de_contar(self):
        self.assertEqual(len(self.r["ventas_antes"]["cuerpo"]), 2)
        self.assertEqual(self.r["ventas_despues"]["cuerpo"], [])                     # «¿Cómo vamos?» y «¿Quién me compra?»
        self.assertEqual((len(self.r["en_camino_antes"]["cuerpo"]), len(self.r["en_camino_despues"]["cuerpo"])), (1, 0))
        self.assertTrue(self.r["a_ped_camino"]["cuerpo"]["pedido_cancelado"])
        self.assertEqual(self.r["cots_lista"]["cuerpo"]["filas"], [])
        self.assertEqual(self.r["cots_lista"]["cuerpo"]["convertidas"], 0)
        self.assertEqual(self.r["dem_despues"]["cuerpo"]["eventos"], [])              # la búsqueda y la fila de la solicitud
        self.assertEqual(self.r["dem_despues"]["cuerpo"]["cotizaciones"], [])
        self.assertEqual(self.r["sols"]["cuerpo"], [])
        self.assertEqual(self.r["pedidos_lista"]["cuerpo"], [])
        # Las ventas registradas del motor tampoco: la venta original queda marcada como anulada.
        venta = [m for m in self.r["movs_final"] if m["motivo"] == "venta"]
        self.assertTrue(venta and all(m["anulada"] and m["anulada_por"] == "importador" for m in venta))

    def test_nada_se_borra_y_queda_quien_y_cuando(self):
        self.assertEqual(self.r["filas_total"], {"cotizaciones": 2, "pedidos": 2, "demanda": 2, "solicitudes": 1})
        self.assertEqual(len(self.r["cots_todas"]["cuerpo"]["filas"]), 2)
        self.assertEqual(len(self.r["pedidos_todos"]["cuerpo"]), 2)
        A = self.r["anulaciones"]["cuerpo"]
        self.assertEqual(sorted(a["tipo"] for a in A), ["cotizacion", "cotizacion", "demanda", "movimiento", "pedido", "pedido", "solicitud"])
        self.assertTrue(all(a["usuario"] == "importador" and a["fecha"] == "2026-11-27T16:00:00Z" and a["motivo"] for a in A))
        rev = [m for m in self.r["movs_final"] if m["anula"]]
        self.assertEqual(len(rev), 4)                                                  # 2 líneas vendidas, 1 recepción, 1 conteo
        self.assertTrue(all(m["motivo"] == "ajuste" and m["nota"].startswith("Anulación (") for m in rev))
        h = [(e["etiqueta"], e["cantidad"]) for e in self.r["hist_0001"]["cuerpo"]["eventos"]]
        self.assertEqual(h, [("Anulación", 3), ("Venta", -3)])
        self.assertIn(("Pedido anulado", 3), [(e["etiqueta"], e["cantidad"]) for e in self.r["hist_0022"]["cuerpo"]["eventos"]])

    def test_lo_que_no_se_puede(self):
        self.assertEqual((self.st("sin_cuenta"), self.st("proveedor"), self.st("anulaciones_prov")), (401, 403, 403))
        self.assertEqual((self.st("tipo_malo"), self.st("sin_motivo"), self.st("no_existe")), (400, 400, 404))
        self.assertEqual(self.r["sin_motivo"]["cuerpo"]["error"], "Falta el motivo.")
        self.assertEqual(self.st("a_cot_otra_vez"), 409)
        self.assertEqual((self.st("venta_suelta"), self.st("a_reversion")), (400, 400))
        self.assertEqual(self.st("vender_despues"), 409)


D = {"cotizaciones": [
        {"numero": 3, "fecha": "2026-11-16T19:02:40Z", "cliente_nombre": "Fabio", "correo": None, "repuesto_id": "REP-0001", "cantidad": 10,
         "convertida": 1, "fecha_venta": "2026-11-16T19:04:52Z", "lineas_txt": "REP-0001 x 10"},
        {"numero": 10, "fecha": "2026-11-24T00:36:26Z", "cliente_nombre": "univalle", "correo": None, "repuesto_id": "REP-0001", "cantidad": 10,
         "convertida": 1, "fecha_venta": "2026-11-24T00:36:38Z", "lineas_txt": "REP-0001 x 10"},
        {"numero": 13, "fecha": "2026-11-28T17:37:30Z", "cliente_nombre": "Ana", "correo": "ana.perez@correo.bo", "repuesto_id": "REP-0001",
         "cantidad": 5, "convertida": 0, "fecha_venta": None, "lineas_txt": "REP-0001 x 5"},
        {"numero": 14, "fecha": "2026-11-29T15:38:18Z", "cliente_nombre": None, "correo": None, "repuesto_id": "REP-0001", "cantidad": 1,
         "convertida": 1, "fecha_venta": "2026-11-29T15:38:46Z", "lineas_txt": "REP-0001 x 1"},
        {"numero": 15, "fecha": "2026-11-30T10:00:00Z", "cliente_nombre": "Taller", "correo": "compras@tallercarrito.com", "repuesto_id": "REP-0005",
         "cantidad": 2, "convertida": 0, "fecha_venta": None, "lineas_txt": "REP-0005 x 2"}],
     "movimientos": [{"id": 1, "repuesto_id": "REP-0001", "cantidad": -1, "motivo": "venta", "cotizacion": 14, "pedido": None,
                      "fecha": "2026-11-29T15:38:46Z", "usuario": "importador", "nota": None},
                     {"id": 2, "repuesto_id": "REP-0004", "cantidad": -5, "motivo": "ajuste", "cotizacion": None, "pedido": None,
                      "fecha": "2026-11-30T11:00:00Z", "usuario": "importador", "nota": "Conteo físico: Otro (prueba)"}],
     "pedidos": [{"id": 1, "numero": "PED-001", "repuesto_id": "REP-0022", "proveedor_id": "PROV-CN-02", "cantidad": 3, "fecha_pedido": "2026-11-30",
                  "estado": "en_camino", "usuario": "importador", "creado": "2026-11-30T18:41:57Z"}],
     "solicitudes": [],
     "demanda": [{"id": 1, "fecha": "2026-11-30T18:40:41Z", "tipo": "auto_sin_repuestos", "texto": "Kit de embrague", "marca": "DAIHATSU"}]}


class Script(unittest.TestCase):
    def test_listado_por_origen_sin_correos(self):
        rs = LP.registros(D, "2026-11-24")
        self.assertEqual([(r["tipo"], r["id"]) for r in rs],
                         [("cotizacion", 10), ("cotizacion", 13), ("cotizacion", 14), ("cotizacion", 15), ("movimiento", 2), ("demanda", 1), ("pedido", 1)])
        o = {(r["tipo"], r["id"]): r["origen"] for r in rs}
        self.assertEqual(o[("cotizacion", 15)], "prueba automática")
        self.assertEqual(o[("cotizacion", 10)], "prueba manual")                         # «univalle»
        self.assertEqual(o[("cotizacion", 14)], "prueba manual")                         # vendida 28 s después
        self.assertEqual(o[("cotizacion", 13)], "real")
        c13 = next(r for r in rs if r["id"] == 13)
        self.assertEqual(c13["cliente"], "Ana a***@correo.bo")
        f = io.StringIO()
        with redirect_stdout(f):
            LP.listar(rs)
        self.assertNotIn("ana.perez@", f.getvalue())
        self.assertNotIn("compras@tallercarrito", f.getvalue())
        self.assertEqual(next(r for r in rs if r["id"] == 10)["usuario"], "sin registro")   # venta sin movimiento de stock

    def test_plan(self):
        P = {(t, i): ef for t, i, _, ef in LP.plan(D, LP.elegir(["cotizacion:10,13,14,99", "pedido:PED-001", "movimiento:1,2", "demanda:1"], D))}
        self.assertTrue(P[("cotizacion", 10)].endswith("no toca el stock"))
        self.assertIn("deja de contar como venta", P[("cotizacion", 10)])
        self.assertEqual(P[("cotizacion", 13)], "deja de contar como cotización sin cerrar; no toca el stock")
        self.assertTrue(P[("cotizacion", 14)].endswith("devuelve al stock 1 de REP-0001"))
        self.assertEqual(P[("cotizacion", 99)], "no existe")
        self.assertEqual(P[("pedido", 1)], "pasa a cancelado y deja de sumar en camino")
        self.assertTrue(P[("movimiento", 1)].startswith("no se puede"))
        self.assertEqual(P[("movimiento", 2)], "revierte el ajuste: +5 de REP-0004")
        with self.assertRaises(SystemExit):
            LP.elegir(["cliente:1"], D)

    def test_simular_no_escribe_y_anular_pide_confirmacion(self):
        class Falso:
            def __init__(self, *a):
                self.posts = []

            def pedir(self, metodo, ruta, cuerpo=None):
                if metodo == "POST":
                    self.posts.append((ruta, cuerpo))
                    return {"referencia": f"{cuerpo['tipo']} {cuerpo['id']}", "usuario": "importador", "fecha": "f", "stock": []}
                return json.loads(json.dumps({"/api/cotizaciones?anuladas=1": {"filas": D["cotizaciones"]}, "/api/movimientos": D["movimientos"],
                                              "/api/pedidos?anuladas=1": D["pedidos"], "/api/solicitudes?anuladas=1": D["solicitudes"],
                                              "/api/demanda": {"eventos": D["demanda"]}}[ruta]))
        url = "https://piezta-univalle.pages.dev"
        for args, entrada, posts in ((["--anular", "cotizacion:10,14"], None, 0),
                                     (["--anular", "cotizacion:10,14", "--confirmar"], "otro-sitio", 0),
                                     (["--anular", "cotizacion:10,14", "--confirmar"], "piezta-univalle.pages.dev", 2)):
            F = Falso()
            with mock.patch.object(LP, "Portal", return_value=F), mock.patch("builtins.input", return_value=entrada or "") as inp, redirect_stdout(io.StringIO()):
                LP.main(["--url", url] + args)
            self.assertEqual(len(F.posts), posts, args)
            self.assertEqual(inp.called, entrada is not None, args)
        self.assertEqual(F.posts[0], ("/api/anular", {"tipo": "cotizacion", "id": 10, "motivo": "Dato de prueba"}))


if __name__ == "__main__":
    unittest.main()
