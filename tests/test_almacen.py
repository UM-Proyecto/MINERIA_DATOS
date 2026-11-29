"""Piezta 3B: pantalla «¿Qué tengo en el almacén?», recibir, contar, historial y aviso al vender.

- Motor.almacen y Motor.avisoVenta (motor.js) dan lo mismo que almacen y aviso_venta (motor_ref.py), y sus cifras son
  las de Motor.reposicion: la pantalla no tiene números escritos a mano.
- La vista dibuja solo lo que devuelve el motor, sin términos del diccionario técnico (docs/piezta/REGLAS.md), con
  botones de al menos 44 px; va en el menú después de las alertas.
- El servidor: el conteo exige motivo en cada diferencia y deja el ajuste con motivo, usuario y fecha; el historial va
  del más nuevo al más viejo; recibir cambia stock, en camino y fechas; el aviso llega solo si la venta cambia el estado.
La prueba en el navegador (pedir, recibir, contar, historial, aviso y 390 px) está en tests/e2e/almacen.py.
"""
import copy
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
from test_lenguaje_simple import RX, visible  # noqa: E402

spec = importlib.util.spec_from_file_location("armar_portal", RAIZ / "src/portal/armar_portal.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)
DATOS = RAIZ / "data/processed/simulador/datos_app.json"
PLANTILLA = RAIZ / "src/simulador/plantilla_app.html"
CSS = RAIZ / "src/estilo/piezta.css"
MOTOR = RAIZ / "src/simulador/motor.js"
HOY, TC = "2026-11-27", 11.85
# Diccionario técnico de REGLAS.md: estas palabras no van en una pantalla de negocio.
DICCIONARIO = re.compile(r"[Cc]lase [ABC]\b|[Pp]unto de pedido|[Ss]tock de seguridad|[Rr]otaci[oó]n|[Cc]obertura|[Cc]apital inmovilizado|"
                         r"[Pp]robabilidad|Monte Carlo|[Rr]iesgo de quiebre|[Cc]osto puesto|[Dd]ólar de quiebre|[Íí]ndice estacional|\bSBA\b")


def cargar():
    return json.loads(DATOS.read_text(encoding="utf-8"))


def node():
    return shutil.which("node") is not None


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar()
        cls.a = ref.almacen(cls.d, TC, HOY)
        cls.r = ref.reposicion(cls.d, TC, HOY)

    def test_las_cifras_son_las_de_reposicion(self):
        R = self.a["resumen"]
        self.assertEqual(json.dumps(self.a["filas"]), json.dumps(self.r))
        self.assertEqual(R["piezas"], sum(f["stock"] for f in self.r))
        self.assertEqual(R["en_camino"], sum(f["en_camino"] for f in self.r))
        for e in ("pedir_ya", "pronto", "bien", "sin_ventas"):
            self.assertEqual(R[e], sum(1 for f in self.r if f["estado"] == e), e)
        prov = {p["proveedor_id"]: p for p in self.d["proveedores"]}
        valor = sum(r["stock_al_2026_11_10"] * ref.costo_puesto(r, prov[r["proveedor_id"]], TC)["total_bs"] for r in self.d["repuestos"])
        self.assertAlmostEqual(R["valor_bs"], valor, places=1)
        self.assertEqual(R["frase"], f"Tienes {ref.miles_txt(R['piezas'])} piezas guardadas y {ref.miles_txt(R['en_camino'])} en camino.")
        self.assertEqual(R["frase_valor"], f"Valen Bs {ref.miles_txt(R['valor_bs'])}.")
        self.assertEqual(R["frase_estado"], f"{R['pedir_ya']} repuesto hay que pedirlo ya." if R["pedir_ya"] == 1 else
                         f"{R['pedir_ya']} repuestos hay que pedirlos ya." if R["pedir_ya"] else "Nada se acaba esta semana.")

    def test_proximos_pedidos(self):
        fr = {f["id"]: f for f in self.r}
        prox = self.a["proximos"]
        self.assertEqual([p["id"] for p in prox], [f["id"] for f in self.r if f["fecha_limite"]])
        self.assertEqual([p["fecha_limite"] for p in prox], sorted(p["fecha_limite"] for p in prox))
        for p in prox:
            f = fr[p["id"]]
            self.assertEqual((p["cantidad_sugerida"], p["costo_bs"], p["texto"]), (f["cantidad_sugerida"], f["costo_bs"], f["texto"]))
            self.assertEqual(p["puede_pedir"], f["estado"] in ("pedir_ya", "pronto"))
            self.assertEqual(p["dias_restantes"], ref.dias_entre(HOY, f["fecha_limite"]))
            self.assertTrue(p["detalle"].endswith(f"el proveedor tarda {int(f['plazo'])} días"))
        self.assertFalse(any(p["estado"] == "sin_ventas" for p in prox))

    def test_duracion_y_sin_ventas(self):
        du = self.a["duracion"]
        con = [x for x in du if x["semanas"] is not None]
        self.assertEqual([x["semanas"] for x in con], sorted(x["semanas"] for x in con))
        self.assertTrue(all(x["semanas"] is None for x in du[len(con):]))   # los sin ventas, al final
        for x in con:
            self.assertAlmostEqual(x["pct_barra"], round(min(x["semanas"], 52) / 52 * 100, 1), places=6)
            self.assertEqual(x["color"], {"pedir_ya": "rojo", "pronto": "ambar"}.get(x["estado"], "verde"))
        sv = self.a["sin_ventas"]
        self.assertEqual([x["id"] for x in sv["repuestos"]], [f["id"] for f in self.r if f["estado"] == "sin_ventas"])
        self.assertEqual(sv["titulo"], f"{len(sv['repuestos'])} repuestos no se vendieron en todo el año")
        self.assertEqual(sv["frase"], "No vuelvas a pedirlos hasta que un cliente los busque.")
        self.assertGreater(sv["valor_parado_bs"], 0)

    def test_aviso_de_temporada(self):
        idx = ref.temporadas(self.d)["total"]["indice"]
        t = self.a["temporada"]                       # noviembre → diciembre, que vende más que un mes normal
        self.assertGreaterEqual(idx[11], 1.1)
        self.assertEqual((t["mes"], t["pct"]), (12, round((idx[11] - 1) * 100)))
        self.assertIn("en diciembre se vende un", t["texto"])
        self.assertLess(idx[3], 1.1)                  # marzo → abril, que vende menos: sin aviso
        self.assertIsNone(ref.almacen(self.d, TC, "2026-03-15")["temporada"])

    def test_aviso_venta(self):
        f = {x["id"]: x for x in self.r}
        self.assertEqual(ref.aviso_venta(2, "Disco", f["REP-0028"], HOY),
                         f"Vendiste 2 unidades de Disco. Ahora hay que pedirlo antes del {ref._fecha_txt(f['REP-0028']['fecha_limite'], HOY)}.")
        self.assertEqual(ref.aviso_venta(1, "Bujía", f["REP-0022"], HOY), "Vendiste 1 unidad de Bujía. Ahora hay que pedirlo ya.")
        self.assertEqual(ref.aviso_venta(3, "X", f["REP-0001"], HOY), "Vendiste 3 unidades de X. " + f["REP-0001"]["texto"])

    def test_sin_terminos_tecnicos_en_las_frases(self):
        textos = [self.a["resumen"][k] for k in ("frase", "frase_valor", "frase_estado")] + [self.a["temporada"]["texto"]]
        textos += [p["detalle"] for p in self.a["proximos"]] + [x["texto"] + x["semanas_txt"] for x in self.a["duracion"]]
        textos += [self.a["sin_ventas"][k] for k in ("titulo", "frase", "frase_parado")]
        for t in textos:
            self.assertIsNone(DICCIONARIO.search(t), t)
            self.assertIsNone(RX.search(t), t)

    def test_js_y_python_dan_lo_mismo(self):
        if not node():
            self.skipTest("hace falta Node")
        d2 = copy.deepcopy(self.d)
        d2["ventas_registradas"] = [["2026-11", "REP-0028", 3]]
        d2["repuestos"][1] = dict(d2["repuestos"][1], stock_al_2026_11_10="")
        casos = [(self.d, TC, HOY), (self.d, 11.75, "2026-03-15"), (d2, 12.2, "2027-01-31")]
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify(C.map(([D,tc,h])=>{const a=M.almacen(D,tc,h);"
                   "return {a:a, avisos:a.filas.filter(f=>f.estado!=='sin_datos').map(f=>M.avisoVenta(2,'Repuesto '+f.id,f,h))};})))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "c.json")
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(casos, fh)
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), ruta], capture_output=True, text=True, check=True).stdout)
        py = []
        for D, tc, h in casos:
            a = ref.almacen(D, tc, h)
            py.append({"a": a, "avisos": [ref.aviso_venta(2, "Repuesto " + f["id"], f, h) for f in a["filas"] if f["estado"] != "sin_datos"]})
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


class Vista(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PLANTILLA.read_text(encoding="utf-8")
        i = cls.html.index('<section class="vista alm" id="v-almacen"')
        cls.marcado = cls.html[i:cls.html.index("<!-- ============ SIMULADOR ============ -->", i)]
        j = cls.html.index("/* ==================== ALMACÉN (Piezta 3B) ==================== */")
        cls.codigo = cls.html[j:cls.html.index("/* ==================== SIMULADOR ==================== */", j)]
        k = cls.codigo.index("function pintarAlmacen(){")
        cls.pinta = cls.codigo[k:cls.codigo.index("\n}\n", k)]

    def test_dibuja_lo_del_motor(self):
        self.assertIn("Motor.almacen(Object.assign({}, DM(), {ventas_registradas: VENTAS_REG}), tcHoy(), hoyBolivia())", self.codigo)
        for k in ("R.frase", "R.frase_valor", "R.frase_estado", "x.detalle", "A.temporada.texto", "x.semanas_txt", "x.texto",
                  "x.pct_barra", "SV.titulo", "SV.frase", "SV.frase_parado"):
            self.assertIn(k, self.pinta, k)
        # Ninguna cuenta con los datos en la vista: ni sumas ni divisiones de stock.
        self.assertNotIn(".reduce(", self.pinta)
        self.assertNotRegex(self.pinta, r"stock_al_2026_11_10|/ 7\b|/ 52\b")

    def test_sin_terminos_tecnicos(self):
        for nombre, texto in (("marcado", visible("<body>" + self.marcado)), ("código", visible("<body><script>" + self.codigo))):
            self.assertEqual([m.group(0) for m in RX.finditer(texto)], [], nombre)
            self.assertEqual([m.group(0) for m in DICCIONARIO.finditer(re.sub(r"<[^>]+>", " ", texto))], [], nombre)
        # Control positivo: el patrón sí detecta un término del diccionario.
        self.assertTrue(DICCIONARIO.search("el punto de pedido"))

    def test_en_el_menu_despues_de_las_alertas_y_solo_importador(self):
        # Piezta fase 4: el almacén es la tercera pregunta del menú, después de «¿Qué tengo que comprar?».
        self.assertIn('{k:"comprar", t:"¿Qué tengo que comprar?", ic:"al", vistas:["comprar"], propia:true},\n  {k:"almacen", t:"¿Qué tengo en el almacén?", ic:"alm", vistas:["almacen"]}', self.html)
        self.assertIn('almacen:"imp"', self.html)
        self.assertIn('["almacen","¿Qué tengo en el almacén?","alm","nuevo"]', self.html)

    def test_botones_y_movimiento(self):
        for sel in (".alm-acc button{min-height:44px", ".alm-dlg-acc button{min-height:44px", ".alm-rep{background:none;border:0;padding:0;text-align:left;font-weight:600;color:var(--ink);min-height:44px",
                    ".alm-chips button{min-height:44px", ".aviso-cerrar{min-width:44px;min-height:44px", ".alm-panel-cab button{min-height:44px"):
            self.assertIn(sel, self.html, sel)
        self.assertIn(".info::after{inset:-14px}", CSS.read_text(encoding="utf-8"))   # zona táctil del «i»: 17 + 2 × 14 = 45 px
        # Los diálogos y el panel crecen desde lo que los abrió.
        self.assertIn('dlg.style.setProperty("--pz-origen"', self.codigo)

    def test_aviso_solo_si_cambia_el_estado(self):
        self.assertIn("if(r.cambio_estado && r.cambio_estado.aviso) mostrarAviso(r.cambio_estado.aviso);", self.html)
        self.assertIn("AVISO_T = setTimeout(cerrarAviso, 8000);", self.codigo)
        self.assertIn('<div class="aviso-venta" id="aviso-venta" role="status" aria-live="polite" hidden>', self.html)
        self.assertIn('<a href="#almacen" id="aviso-venta-ir">Ver pedido →</a>', self.html)
        self.assertNotIn("showModal", self.codigo[self.codigo.index("function mostrarAviso"):])   # no bloquea la pantalla


@unittest.skipUnless(node() and subprocess.run(["node", "-e", "require('node:sqlite')"], capture_output=True).returncode == 0, "hace falta Node 22")
class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        ap.main(["--salida", cls.tmp.name])
        out = subprocess.run(["node", "--no-warnings", str(RAIZ / "tests/_almacen_runner.mjs"), str(Path(cls.tmp.name) / "_worker.js")],
                             capture_output=True, text=True, check=True).stdout
        cls.r = json.loads(out)
        cls.d = cargar()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def st(self, k):
        return self.r[k]["status"]

    def test_conteo_exige_motivo(self):
        self.assertEqual(self.st("conteo_prov"), 403)
        for k in ("conteo_vacio", "conteo_rep_mal", "conteo_motivo_mal", "conteo_doble", "conteo_sin_motivo"):
            self.assertEqual(self.st(k), 400, k)
        self.assertEqual(self.r["conteo_sin_motivo"]["cuerpo"]["sin_motivo"], ["REP-0005", "REP-0006"])
        self.assertEqual(self.r["s_sin_motivo"], self.r["s_antes"])          # sin motivo no se guarda nada

    def test_conteo_deja_ajuste_con_motivo_usuario_y_fecha(self):
        c = self.r["conteo_ok"]["cuerpo"]
        self.assertEqual(self.st("conteo_ok"), 200)
        self.assertEqual((len(c["ajustes"]), c["sin_diferencia"]), (2, 1))
        self.assertEqual(self.r["s_despues"]["stock"], self.r["s_antes"]["stock"] - 1)
        aj = {a["repuesto_id"]: a for a in self.r["ajustes"]}
        self.assertEqual((aj["REP-0005"]["cantidad"], aj["REP-0005"]["usuario"]), (-1, "importador"))
        self.assertEqual(aj["REP-0005"]["nota"], "Conteo físico: Perdido (no está en la estantería)")
        self.assertEqual((aj["REP-0006"]["cantidad"], aj["REP-0006"]["nota"]), (2, "Conteo físico: Error de registro"))
        self.assertRegex(aj["REP-0005"]["fecha"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertNotIn("REP-0007", aj)                                     # sin diferencia, sin ajuste

    def test_historial(self):
        self.assertEqual(self.st("hist_prov"), 403)
        ev = self.r["hist"]["cuerpo"]["eventos"]
        self.assertEqual([e["fecha"] for e in ev], sorted((e["fecha"] for e in ev), reverse=True))
        self.assertEqual({e["tipo"] for e in ev}, {"pedido", "recepcion", "venta", "ajuste"})
        aj = next(e for e in ev if e["tipo"] == "ajuste")
        self.assertEqual((aj["motivo"], aj["usuario"]), ("Conteo físico: Dañado", "importador"))
        rec = next(e for e in ev if e["tipo"] == "recepcion")
        self.assertEqual((rec["cantidad"], rec["referencia"]), (3, "Pedido PED-001"))
        ped = next(e for e in ev if e["tipo"] == "pedido")
        self.assertEqual(ped["llegada"], ref.fecha_mas(HOY, 60))
        self.assertEqual(self.r["hist_otro"]["cuerpo"]["eventos"], [])

    def test_recibir_cambia_stock_en_camino_y_fechas(self):
        a, b = self.r["s22_antes"], self.r["s22_recibido"]
        self.assertEqual((b["stock"], b["en_camino"]), (a["stock"] + 3, a["en_camino"]))   # el pedido salió de «en camino»
        d0 = copy.deepcopy(self.d)
        d1 = copy.deepcopy(self.d)
        r1 = next(x for x in d1["repuestos"] if x["repuesto_id"] == "REP-0022")
        r1["stock_al_2026_11_10"] += 3
        f0 = next(x for x in ref.reposicion(d0, TC, HOY) if x["id"] == "REP-0022")
        f1 = next(x for x in ref.reposicion(d1, TC, HOY) if x["id"] == "REP-0022")
        self.assertGreater(f1["fecha_limite"], f0["fecha_limite"])              # con más stock, se pide más tarde

    def test_aviso_solo_cuando_cambia_el_estado(self):
        c = self.r["venta28"]["cuerpo"]["cambio_estado"]
        self.assertEqual((c["estado_anterior"], c["estado_nuevo"]), ("pronto", "pedir_ya"))
        d = copy.deepcopy(self.d)
        r = next(x for x in d["repuestos"] if x["repuesto_id"] == "REP-0028")
        r["stock_al_2026_11_10"] -= 2
        d["ventas_registradas"] = [[self.r["mes_venta"], "REP-0028", 2]]
        fila = next(x for x in ref.reposicion(d, self.d["tc"]["oficial"]["valor"], HOY) if x["id"] == "REP-0028")
        nombre = next(x["nombre"] for x in self.d["catalogo"]["repuestos"] if x["repuesto_id"] == "REP-0028")
        self.assertEqual(c["aviso"], ref.aviso_venta(2, nombre, fila, HOY))
        self.assertIsNone(self.r["venta"]["cuerpo"]["cambio_estado"])           # REP-0022 ya estaba «pedir ya»


if __name__ == "__main__":
    unittest.main()
