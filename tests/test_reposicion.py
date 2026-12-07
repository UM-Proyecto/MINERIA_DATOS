"""Piezta 3A: regla «pide antes del…» (Motor.reposicion en motor.js y su copia reposicion en motor_ref.py).

- JavaScript y Python dan lo mismo en casos fijos (fechas en distintas temporadas, ventas registradas, datos faltantes).
- Las fórmulas: venta diaria, días que alcanza, días para pedir, fecha límite, cantidad y costo.
- Ningún repuesto «sin_ventas» se sugiere para pedir; el plan con presupuesto los deja afuera.
- Con los datos actuales: REP-0030 ya no sale «pedir ya»; REP-0023 y REP-0029 salen «sin ventas»; REP-0022 sale
  «pedir ya» con el índice estacional general (decisión del equipo del 28-11-2026; sin temporada saldría «pronto»
  unos 6 días después).
- La temporada adelanta la fecha cuando el índice es mayor que 1.
- Los parámetros salen de datos.parametros, no del código.
"""
import copy
import datetime as dt
import json
import math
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
from test_temporadas_cotizar import diferencias  # noqa: E402

DATOS = os.path.join(RAIZ, "data", "processed", "simulador", "datos_app.json")
MOTOR = os.path.join(RAIZ, "src", "simulador", "motor.js")
HOY = "2026-11-27"
TC = 11.85


def cargar():
    with open(DATOS, encoding="utf-8") as f:
        return json.load(f)


def por_id(filas):
    return {f["id"]: f for f in filas}


def casos(d):
    """Casos fijos para la equivalencia: fechas en distintas temporadas, ventas registradas y datos faltantes."""
    d2 = copy.deepcopy(d)
    d2["ventas_registradas"] = [["2026-11", "REP-0028", 5], ["2026-10", "REP-0009", 2], ["2025-01", "REP-0009", 9],
                                ["mal", "REP-0001", 3], ["2026-12", "REP-NUEVO", 4]]
    d2["repuestos"][1] = dict(d2["repuestos"][1], stock_al_2026_11_10="")
    d2["repuestos"][2] = dict(d2["repuestos"][2], en_transito_al_2026_11_10=40)
    d2["repuestos"][3] = dict(d2["repuestos"][3], proveedor_id="PROV-NO-EXISTE")
    d2["parametros"] = dict(d2["parametros"], reserva_dias=20, cobertura_dias=45, umbral_pronto_dias=14)
    return [(d, TC, HOY), (d, TC, "2026-06-01"), (d2, 12.5, "2026-12-30"), (d, 11.75, "2027-02-27"), (d2, 11.0, "2028-02-29")]


RUNNER = r"""
const fs = require("fs");
const M = require(process.argv[2]);
const C = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
process.stdout.write(JSON.stringify({
  casos: C.map(([D, tc, h]) => { const r = M.reposicion(D, tc, h); return {r: r, p: M.planPresupuesto(r, 1000)}; }),
  fechas: [["2026-11-27", 0], ["2026-11-27", 35], ["2026-12-31", 1], ["2028-02-28", 1], ["2028-02-28", 2], ["2026-03-01", -1],
           ["1999-12-31", 10000], ["2026-11-27", -400]].map(([f, n]) => M._interno.fechaMas(f, n))
}));
"""


class Equivalencia(unittest.TestCase):
    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("node no está instalado")
        d = cargar()
        cs = casos(d)
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(cs, f)
            run = os.path.join(tmp, "r.js")
            with open(run, "w", encoding="utf-8") as f:
                f.write(RUNNER)
            js = json.loads(subprocess.run(["node", run, MOTOR, ruta], capture_output=True, text=True, check=True).stdout)
        py = []
        for D, tc, h in cs:
            r = ref.reposicion(D, tc, h)
            py.append({"r": r, "p": ref.plan_presupuesto(r, 1000)})
        self.assertEqual(diferencias(js["casos"], json.loads(json.dumps(py))), [])
        # El calendario propio da lo mismo que datetime, en los dos lenguajes.
        esperado = [str(dt.date.fromisoformat(f) + dt.timedelta(days=n)) for f, n in
                    [("2026-11-27", 0), ("2026-11-27", 35), ("2026-12-31", 1), ("2028-02-28", 1), ("2028-02-28", 2),
                     ("2026-03-01", -1), ("1999-12-31", 10000), ("2026-11-27", -400)]]
        self.assertEqual(js["fechas"], esperado)
        self.assertEqual([ref.fecha_mas(f, n) for f, n in [("2026-11-27", 35), ("2028-02-28", 1), ("2026-03-01", -1)]],
                         [esperado[1], esperado[3], esperado[5]])


class Regla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()
        cls.f = por_id(ref.reposicion(cls.d, TC, HOY))
        cls.cl = {a["id"]: a for a in ref.alertas(cls.d, TC)}
        cls.idx = ref.temporadas(cls.d)["total"]["indice"]

    def test_formulas_fila_por_fila(self):
        P = self.d["parametros"]
        prov = {p["proveedor_id"]: p for p in self.d["proveedores"]}
        for r in self.d["repuestos"]:
            f = self.f[r["repuesto_id"]]
            serie = self.d["ventas"][r["repuesto_id"]]
            u12 = sum(u for m, u in serie if m >= ref.mes_menos(serie[-1][0], 11))
            self.assertEqual(f["unidades_12m"], u12)
            if not u12:
                continue
            plazo = prov[r["proveedor_id"]]["plazo_normal_dias"]
            dias = [dt.date.fromisoformat(HOY) + dt.timedelta(days=k) for k in range(plazo)]
            factor = sum(self.idx[x.month - 1] for x in dias) / plazo
            vd = u12 / 365 * factor
            pos = r["stock_al_2026_11_10"] + r["en_transito_al_2026_11_10"]
            self.assertAlmostEqual(f["indice_temporada"], factor, places=9)
            self.assertAlmostEqual(f["venta_diaria"], vd, places=12)
            self.assertAlmostEqual(f["dias_que_alcanza"], pos / vd, places=6)
            self.assertAlmostEqual(f["semanas_que_alcanza"], pos / vd / 7, places=6)
            dp = pos / vd - (plazo + P["reserva_dias"])
            self.assertAlmostEqual(f["dias_para_pedir"], dp, places=6)
            self.assertEqual(f["fecha_limite"], str(dt.date.fromisoformat(HOY) + dt.timedelta(days=max(0, math.floor(dp + 1e-9)))))
            estado = "pedir_ya" if dp <= 0 else "pronto" if dp <= P["umbral_pronto_dias"] else "bien"
            self.assertEqual(f["estado"], estado, r["repuesto_id"])
            if estado == "bien":
                self.assertEqual((f["cantidad_sugerida"], f["costo_bs"]), (0, 0))
            else:
                q = max(math.ceil(vd * (plazo + P["reserva_dias"] + P["cobertura_dias"] + max(dp, 0)) - pos - 1e-9), 1)
                self.assertEqual(f["cantidad_sugerida"], q)
                cp = ref.costo_puesto(r, prov[r["proveedor_id"]], TC)["total_bs"]
                self.assertAlmostEqual(f["costo_bs"], round(q * cp, 2), places=2)

    def test_simulacion_pide_lo_mismo_que_que_comprar(self):
        """Regresión (7-dic): Simulación armaba «lo justo» con la venta del plazo menos el stock (mínimo 1), y daba 1
        unidad donde «¿Qué tengo que comprar?» pedía 9 o 17. Ahora A es la misma cantidad, en JavaScript y en Python."""
        from test_que_comprar import pronto
        sup = {"tc_base": TC, "tc_90": TC, "venta_pct": 0, "atraso_dias": 0, "precio_sigue_dolar": True}
        js = ("const M=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0,'utf8'));"
              "process.stdout.write(JSON.stringify(d.repuestos.map(r=>M.simular(d,r.repuesto_id,null,"
              + json.dumps(sup) + ",{n:5,hoy:'" + HOY + "'}).A.cantidad)))")
        pedidos = 0
        for d in (self.d, pronto(self.d)):
            esperado = {f["id"]: f["cantidad_sugerida"] for f in ref.reposicion(d, TC, HOY)}
            py = [ref.simular(d, r["repuesto_id"], None, sup, {"n": 5, "hoy": HOY})["A"]["cantidad"] for r in d["repuestos"]]
            out = subprocess.run(["node", "-e", js, MOTOR], input=json.dumps(d), capture_output=True, text=True, check=True).stdout
            for r, q_py, q_js in zip(d["repuestos"], py, json.loads(out)):
                self.assertEqual(q_py, esperado[r["repuesto_id"]], r["repuesto_id"])
                self.assertEqual(q_js, esperado[r["repuesto_id"]], r["repuesto_id"])
            pedidos += sum(1 for q in esperado.values() if q > 1)
        self.assertGreaterEqual(pedidos, 5)  # que la prueba compare pedidos de verdad, no sólo ceros

    def test_a_igual_costo_cuanto_pido_abre_con_el_proveedor_asignado(self):
        """Regresión (7-dic): REP-0022 cuesta lo mismo con Brasil Gama (35 días) y con China Beta, su proveedor (60 días).
        «¿Cuánto pido?» abría con Brasil Gama y pedía 15, mientras «¿Qué tengo que comprar?» pedía 16."""
        filas = ref.comparar_proveedores(self.d, "REP-0022", TC)
        self.assertEqual(filas[0]["total_bs"], filas[1]["total_bs"])  # el empate que hace falta para la prueba
        self.assertTrue(filas[0]["asignado"])
        js = "const M=require(process.argv[1]),d=require(process.argv[2]);process.stdout.write(M.compararProveedores(d,'REP-0022'," + str(TC) + ")[0].proveedor_id)"
        self.assertEqual(subprocess.run(["node", "-e", js, MOTOR, DATOS], capture_output=True, text=True, check=True).stdout,
                         filas[0]["proveedor_id"])

    def test_pedido_cubre_la_cobertura_el_dia_que_se_hace(self):
        """Regresión (7-dic): un repuesto «pronto» con 80 a 105 días de stock pedía 1 unidad, porque la cantidad se
        calculaba con el stock de hoy y no con el del día del pedido, y cada pedido cubría sólo 30 días de venta."""
        self.assertGreaterEqual(self.d["parametros"]["cobertura_dias"], 180)
        from test_que_comprar import pronto
        filas = [f for f in ref.reposicion(pronto(self.d), TC, HOY) if f["estado"] in ("pedir_ya", "pronto")]
        self.assertGreaterEqual(len([f for f in filas if f["estado"] == "pronto"]), 5)
        cob = self.d["parametros"]["cobertura_dias"]
        for f in filas:
            vd = f["venta_diaria"]
            # El día de la fecha límite: lo que quede más lo que se pide alcanza para plazo + reserva + cobertura.
            queda = f["posicion"] - vd * max(f["dias_para_pedir"], 0)
            self.assertGreaterEqual(queda + f["cantidad_sugerida"], vd * (f["plazo"] + self.d["parametros"]["reserva_dias"] + cob) - 1e-6, f["id"])
            self.assertGreaterEqual(f["cantidad_sugerida"], math.ceil(vd * cob - 1e-9), f["id"])
            self.assertLessEqual(f["cantidad_sugerida"], math.ceil(vd * 365) + 1, f["id"])  # nunca más de un año de venta

    def test_sin_ventas_nunca_se_pide(self):
        for d in (self.d, casos(self.d)[2][0]):
            filas = ref.reposicion(d, TC, HOY)
            sin = [f for f in filas if f["estado"] == "sin_ventas"]
            self.assertTrue(sin)
            for f in sin:
                self.assertEqual((f["cantidad_sugerida"], f["costo_bs"], f["fecha_limite"]), (0, 0, None))
                self.assertEqual(f["texto"], "No se vendió en los últimos 12 meses: no hace falta pedir.")
            plan = ref.plan_presupuesto(filas, 10 ** 9)
            self.assertFalse({f["id"] for f in plan} & {f["id"] for f in sin})
            self.assertTrue(all(f["estado"] in ("pedir_ya", "pronto") for f in plan))

    def test_los_tres_ejemplos_de_la_regla_clasica(self):
        # REP-0030: vendió 1 en 12 meses; la clásica lo daba «Pedir ya».
        self.assertEqual((self.cl["REP-0030"]["etiqueta"], self.f["REP-0030"]["unidades_12m"]), ("Pedir ya", 1))
        self.assertNotEqual(self.f["REP-0030"]["estado"], "pedir_ya")
        # REP-0023 y REP-0029: sin ventas en 12 meses; la clásica los daba «Vigilar».
        for rid in ("REP-0023", "REP-0029"):
            self.assertEqual(self.cl[rid]["etiqueta"], "Vigilar")
            self.assertEqual(self.f[rid]["estado"], "sin_ventas")
        # REP-0022: vendió 27 y el SBA de la clásica estimaba menos de medio por mes.
        f = self.f["REP-0022"]
        self.assertEqual(f["unidades_12m"], 27)
        self.assertLess(self.cl["REP-0022"]["venta_mes"], 0.5)
        self.assertAlmostEqual(f["venta_diaria"] * 30, 27 / 365 * 30 * f["indice_temporada"], places=9)
        # Con el índice general (noviembre a enero vende más que un mes normal) sale «pedir ya».
        self.assertGreater(f["indice_temporada"], 1)
        self.assertEqual(f["estado"], "pedir_ya")
        self.assertTrue(f["texto"].startswith("Pide ya: lo que tienes alcanza para"))
        # Sin temporada saldría «pronto», unos 6 días después de la fecha base, como esperaba el pedido de 3A.
        sin_temporada = f["posicion"] / (27 / 365) - (f["plazo"] + self.d["parametros"]["reserva_dias"])
        self.assertTrue(5 <= sin_temporada <= 7, sin_temporada)

    def test_la_temporada_adelanta_la_fecha(self):
        P = self.d["parametros"]
        n = 0
        for f in self.f.values():
            if f["estado"] in ("sin_ventas", "sin_datos"):
                continue
            plana = f["posicion"] / (f["unidades_12m"] / 365) - (f["plazo"] + P["reserva_dias"])
            if f["indice_temporada"] > 1:
                self.assertLess(f["dias_para_pedir"], plana, f["id"])
                n += 1
            elif f["indice_temporada"] < 1:
                self.assertGreater(f["dias_para_pedir"], plana, f["id"])
        self.assertGreater(n, 0)
        # La misma fila, en dos fechas: la de índice más alto pide antes (relativo a hoy).
        a, b = por_id(ref.reposicion(self.d, TC, "2026-11-27")), por_id(ref.reposicion(self.d, TC, "2026-04-01"))
        x, y = a["REP-0022"], b["REP-0022"]
        self.assertGreater(x["indice_temporada"], y["indice_temporada"])
        self.assertLess(x["dias_para_pedir"], y["dias_para_pedir"])

    def test_ventas_registradas_suman_sin_tocar_el_historico(self):
        d = copy.deepcopy(self.d)
        antes = json.dumps(d["ventas"])
        d["ventas_registradas"] = [["2026-11", "REP-0028", 2], ["2026-10", "REP-0028", 1], ["2024-01", "REP-0028", 50]]
        f = por_id(ref.reposicion(d, TC, HOY))["REP-0028"]
        self.assertEqual(json.dumps(d["ventas"]), antes)
        self.assertEqual(f["registradas_12m"], 3)                # la de 2024 queda fuera de los 12 meses
        self.assertEqual(f["unidades_12m"], self.f["REP-0028"]["unidades_12m"] + 3)
        self.assertLess(f["dias_para_pedir"], self.f["REP-0028"]["dias_para_pedir"])

    def test_parametros_de_datos(self):
        d = copy.deepcopy(self.d)
        d["parametros"]["reserva_dias"] = self.d["parametros"]["reserva_dias"] + 10
        g = por_id(ref.reposicion(d, TC, HOY))
        for i, f in self.f.items():
            if f["dias_para_pedir"] is not None:
                self.assertAlmostEqual(g[i]["dias_para_pedir"], f["dias_para_pedir"] - 10, places=9)
        for k in ("reserva_dias", "cobertura_dias", "umbral_pronto_dias"):
            d = copy.deepcopy(self.d)
            del d["parametros"][k]
            with self.assertRaises(ValueError):
                ref.reposicion(d, TC, HOY)
        with self.assertRaises(ValueError):
            ref.reposicion(self.d, TC, "27/11/2026")

    def test_textos(self):
        for f in self.f.values():
            if f["estado"] in ("pronto", "bien"):
                self.assertRegex(f["texto"], r"^Pide antes del \d{1,2} de [a-z]+( de \d{4})?: lo que tienes alcanza para .+ y el proveedor tarda \d+ días\.$")
        self.assertEqual(ref._fecha_txt("2026-12-04", HOY), "4 de diciembre")
        self.assertEqual(ref._fecha_txt("2027-01-08", HOY), "8 de enero de 2027")
        self.assertEqual(ref._alcanza_txt(0, 0), "no tienes stock")
        self.assertEqual(ref._alcanza_txt(3, 5), "lo que tienes alcanza para menos de una semana")
        self.assertEqual(ref._alcanza_txt(3, 84), "lo que tienes alcanza para 12 semanas")

    def test_sin_datos(self):
        d = casos(self.d)[2][0]
        f = por_id(ref.reposicion(d, TC, HOY))
        self.assertEqual(f[d["repuestos"][1]["repuesto_id"]]["estado"], "sin_datos")
        self.assertEqual(f[d["repuestos"][3]["repuesto_id"]]["motivos"], ["PLAZO_FALTANTE"])
        self.assertEqual(f[d["repuestos"][3]["repuesto_id"]]["cantidad_sugerida"], 0)

    def test_plan_por_estado_y_fecha(self):
        filas = ref.reposicion(casos(self.d)[2][0], 12.5, "2026-12-30")
        plan = ref.plan_presupuesto(filas, 3000)
        self.assertEqual([(f["orden"], f["fecha_limite"]) for f in plan], sorted((f["orden"], f["fecha_limite"]) for f in plan))
        acum = [f["acumulado_bs"] for f in plan]
        self.assertEqual(acum, sorted(acum))
        primero = next((i for i, f in enumerate(plan) if f["acumulado_bs"] > 3000 + 1e-9), len(plan))
        self.assertEqual([f["alcanza"] for f in plan], [i < primero for i in range(len(plan))])


if __name__ == "__main__":
    unittest.main()
