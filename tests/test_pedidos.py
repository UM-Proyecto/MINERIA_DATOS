"""Piezta 3A: pedidos a proveedores (D1) y la regla «pide antes del…» en el servidor (src/portal/worker_api.js).

Corre el servidor completo en Node contra una D1 simulada (tests/_pedidos_runner.mjs), con la fecha de hoy fija en el
27-11-2026, y revisa:
- crear, listar, recibir (también menos de lo pedido) y cancelar pedidos, con sus permisos por rol;
- que recibir sube el stock, saca el pedido de «en camino» y no suma dos veces;
- que el proveedor ve solo sus pedidos;
- que una venta que cruza el umbral devuelve el cambio de estado, y una que no lo cruza, no;
- que una base de antes de 3A se migra sin perder movimientos.
"""
import copy
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src" / "simulador"))
import motor_ref as ref  # noqa: E402

spec = importlib.util.spec_from_file_location("armar_portal", RAIZ / "src/portal/armar_portal.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)
HOY = "2026-11-27"


def node_con_sqlite():
    if shutil.which("node") is None:
        return False
    return subprocess.run(["node", "-e", "require('node:sqlite')"], capture_output=True).returncode == 0


@unittest.skipUnless(node_con_sqlite(), "hace falta Node 22 o superior (node:sqlite)")
class Pedidos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        ap.main(["--salida", cls.tmp.name])
        out = subprocess.run(["node", "--no-warnings", str(RAIZ / "tests/_pedidos_runner.mjs"), str(Path(cls.tmp.name) / "_worker.js")],
                             capture_output=True, text=True, check=True).stdout
        cls.r = json.loads(out)
        cls.d = json.loads(ap.DATOS.read_text(encoding="utf-8"))
        cls.rep = {r["repuesto_id"]: r for r in cls.d["repuestos"]}
        cls.prov = {p["proveedor_id"]: p for p in cls.d["proveedores"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def st(self, k):
        return self.r[k]["status"]

    def c(self, k):
        return self.r[k]["cuerpo"]

    def test_permisos(self):
        self.assertEqual(self.st("crear_sin_sesion"), 401)
        for k in ("crear_prov", "listar_prov", "recibir_prov"):
            self.assertEqual(self.st(k), 403, k)

    def test_datos_malos(self):
        for k in ("crear_cero", "crear_rep_mal", "crear_prov_mal", "listar_raro", "recibir_mas"):
            self.assertEqual(self.st(k), 400, k)

    def test_crear_con_costo_y_llegada_del_servidor(self):
        self.assertEqual(self.st("crear_1"), 201)
        p = self.c("crear_1")
        self.assertEqual((p["numero"], p["estado"], p["repuesto_id"], p["proveedor_id"], p["cantidad"]),
                         ("PED-001", "en_camino", "REP-0022", "PROV-CN-03", 4))
        prov = self.prov["PROV-CN-03"]
        self.assertEqual(p["fecha_pedido"], HOY)
        self.assertEqual(p["fecha_llegada_estimada"], ref.fecha_mas(HOY, int(prov["plazo_normal_dias"])))
        tc = self.d["tc"]["oficial"]["valor"]
        self.assertAlmostEqual(p["costo_bs"], ref.redondear(4 * ref.costo_puesto(self.rep["REP-0022"], prov, tc)["total_bs"], 2), places=2)
        # Sin proveedor, va el asignado al repuesto.
        self.assertEqual(self.c("crear_2")["proveedor_id"], self.rep["REP-0002"]["proveedor_id"])
        self.assertEqual(self.c("crear_2")["numero"], "PED-002")

    def test_en_camino_suma_los_pedidos(self):
        base = int(self.rep["REP-0022"]["en_transito_al_2026_11_10"])
        self.assertEqual(self.r["stock_0022_antes"]["en_camino"], base)
        self.assertEqual(self.r["stock_0022_pedido"]["en_camino"], base + 4)
        self.assertEqual(len(self.c("listar_camino")), 2)

    def test_recibir_sube_stock_y_no_suma_dos_veces(self):
        antes = self.r["stock_0022_pedido"]
        p = self.c("recibir_1")
        self.assertEqual(self.st("recibir_1"), 200)
        self.assertEqual((p["estado"], p["cantidad_recibida"], p["incompleto"]), ("recibido", 3, True))
        self.assertEqual(p["stock_despues"], p["stock_antes"] + 3)
        self.assertEqual(self.r["stock_0022_recibido"]["stock"], antes["stock"] + 3)
        self.assertEqual(self.r["stock_0022_recibido"]["en_camino"], antes["en_camino"] - 4)   # salió de «en camino»
        self.assertEqual(self.st("recibir_1_otra_vez"), 409)
        self.assertEqual(self.r["stock_0022_final"], self.r["stock_0022_recibido"])
        self.assertEqual(self.r["entradas"], [{"repuesto_id": "REP-0022", "cantidad": 3, "pedido": 1}])

    def test_cancelar(self):
        self.assertEqual(self.st("cancelar_2"), 200)
        self.assertEqual(self.c("cancelar_2")["estado"], "cancelado")
        for k in ("cancelar_2_otra_vez", "recibir_cancelado"):
            self.assertEqual(self.st(k), 409, k)
        self.assertEqual(self.st("recibir_no_existe"), 404)
        self.assertEqual(self.r["stock_0002_final"]["en_camino"], int(self.rep["REP-0002"]["en_transito_al_2026_11_10"]))
        estados = {p["numero"]: p["estado"] for p in self.c("listar_todos")}
        self.assertEqual(estados, {"PED-001": "recibido", "PED-002": "cancelado"})

    def test_proveedor_ve_solo_sus_pedidos(self):
        m = self.c("miprov")
        self.assertEqual([p["numero"] for p in m["pedidos"]], ["PED-001"])
        self.assertTrue(all(a["proveedor_id"] == "PROV-CN-03" for a in m["repuestos"]))
        self.assertTrue(all("texto" in a and "estado" in a for a in m["repuestos"]))

    def test_venta_que_cruza_el_umbral_devuelve_el_cambio(self):
        self.assertEqual(self.st("venta_cruza"), 200)
        c = self.c("venta_cruza")["cambio_estado"]
        self.assertEqual((c["repuesto_id"], c["estado_anterior"], c["estado_nuevo"]), ("REP-0028", "pronto", "pedir_ya"))
        # El servidor da lo mismo que el motor de referencia con el stock bajado y la venta registrada en su mes.
        d = copy.deepcopy(self.d)
        r = next(x for x in d["repuestos"] if x["repuesto_id"] == "REP-0028")
        r["stock_al_2026_11_10"] = r["stock_al_2026_11_10"] - 2
        d["ventas_registradas"] = [[self.r["mes_venta"], "REP-0028", 2]]
        fila = next(x for x in ref.reposicion(d, self.d["tc"]["oficial"]["valor"], HOY) if x["id"] == "REP-0028")
        self.assertEqual((c["fecha_limite"], c["texto"]), (fila["fecha_limite"], fila["texto"]))
        self.assertTrue(c["texto"].startswith("Pide ya"))

    def test_venta_que_no_cambia_el_estado(self):
        v = self.c("venta_igual")
        self.assertEqual(self.st("venta_igual"), 200)
        self.assertIsNone(v["cambio_estado"])
        self.assertEqual(v["reposicion"]["estado"], "bien")

    def test_migracion_de_una_base_anterior(self):
        m = self.r["migracion"]
        self.assertIn("'entrada'", m["sql"])
        self.assertIn("pedido INTEGER", m["sql"])
        self.assertEqual(m["filas"][0], {"id": 1, "repuesto_id": "REP-0005", "cantidad": -2, "motivo": "ajuste", "pedido": None})
        self.assertEqual(m["filas"][1], {"id": 2, "repuesto_id": "REP-0005", "cantidad": 2, "motivo": "entrada", "pedido": 1})
        for i in ("movimientos_por_repuesto", "una_venta_por_cotizacion", "una_entrada_por_pedido"):
            self.assertIn(i, m["indices"])
        self.assertEqual(self.st("m_recibir"), 200)
        self.assertEqual(self.r["m_stock"]["stock"], int(self.rep["REP-0005"]["stock_al_2026_11_10"]))   # −2 + 2


if __name__ == "__main__":
    unittest.main()
