"""Piezta tienda: catálogo, ficha del repuesto, buscador que perdona errores, WhatsApp y «¿No encuentras tu auto o el
repuesto?».

- Motor.buscarRepuestos, Motor.stockTienda y Motor.enlaceWhatsapp (motor.js) dan lo mismo que buscar_repuestos,
  stock_tienda y enlace_whatsapp (motor_ref.py) en casos fijos.
- El buscador encuentra con y sin tildes, en mayúsculas y con pequeños errores («bujia», «pastilla», «filtro aseite»),
  busca por código y no inventa resultados («xyz»).
- El stock en palabras: «Hay 10 en almacén», «Queda 1 · llegan 5 hacia el …», «Agotado · llega el …».
- El mensaje y el enlace de WhatsApp; sin número, avisa que es de demostración.
- El servidor guarda «Pídenos el repuesto» como solicitud (valida los tres datos) y /api/stock dice cuándo llega el
  pedido en camino más cercano.
- La plantilla: sellos de compatibilidad según el auto, filtros como botones, título «Para tu …», ficha, «Mi auto no
  está en la lista» en marcas y modelos, nunca una página vacía, el formulario valida en línea.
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
from urllib.parse import unquote

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src" / "simulador"))
sys.path.insert(0, str(RAIZ / "tests"))
import motor_ref as ref  # noqa: E402
from test_temporadas_cotizar import diferencias  # noqa: E402

DATOS = RAIZ / "data/processed/simulador/datos_app.json"
PLANTILLA = RAIZ / "src/tienda/plantilla_tienda.html"
TIENDA = RAIZ / "reports/tienda/MULTIPARTES_Tienda.html"
MOTOR = RAIZ / "src/simulador/motor.js"
HOY = "2026-11-29"
BUSQUEDAS = ["bujia", "Bujía", "BUJIAS", "pastilla", "pastillas freno", "Filtro aseite", "fitro de aceite", "amortiguadr", "embrage",
             "disco ventilado", "correa diesel", "rep-0022", "REP 22", "0022", "xyz", "", "de", "kit embrague 1.6"]
STOCKS = [[10, 0, None, 60], [4, 2, "2026-12-04", 60], [1, 5, "2026-12-04", 60], [1, 5, None, 60], [1, 1, None, 60], [2, 0, None, 60],
          [0, 5, "2027-01-10", 60], [0, 1, None, 45], [0, 3, None, 45], [0, 0, None, 45], [0, 0, None, None], [None, 0, None, 45], [3, 1, "2026-12-01", 30]]
WAS = [["", "Bujía de encendido de iridio", "Toyota Corolla 2015"], ["+591 700-00000", "Filtro de aceite", "Nissan March"], ["", None, None], ["abc", "Correa & polea", ""]]


def cargar():
    return json.loads(DATOS.read_text(encoding="utf-8"))


class Motor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = cargar()
        cls.items = [{"id": c["repuesto_id"], "nombre": c["nombre"], "categoria": c["categoria"]} for c in d["catalogo"]["repuestos"]]
        cls.cat = {i["id"]: i["categoria"] for i in cls.items}

    def busca(self, q):
        return ref.buscar_repuestos(self.items, q)

    def test_busqueda_tolerante(self):
        for q, cat in (("bujia", "Bujía de encendido"), ("Bujía", "Bujía de encendido"), ("BUJIAS", "Bujía de encendido"), ("pastilla", "Pastillas de freno"),
                       ("filtro aseite", "Filtro de aceite"), ("fitro de aceite", "Filtro de aceite"), ("embrage", "Kit de embrague"), ("amortiguadr", "Amortiguador")):
            r = self.busca(q)
            todos = [i["id"] for i in self.items if i["categoria"] == cat]
            self.assertEqual(sorted(r), sorted(todos), q)
        self.assertEqual(self.busca("bujia"), self.busca("BUJÍA"))   # tildes y mayúsculas no cambian nada
        self.assertEqual(self.busca("xyz"), [])
        self.assertEqual(len(self.busca("")), len(self.items))

    def test_codigo(self):
        for q in ("rep-0022", "REP 22", "0022", "Rep0022"):
            self.assertEqual(self.busca(q), ["REP-0022"], q)
        self.assertEqual(self.busca("REP-9999"), [])

    def test_mas_parecido_primero(self):
        r = self.busca("disco ventilado")
        self.assertTrue(r and all("ventilado" in next(i["nombre"] for i in self.items if i["id"] == x).lower() for x in r))
        self.assertEqual(ref.buscar_repuestos([{"id": "A", "nombre": "Filtro de aseite", "categoria": "X"}, {"id": "B", "nombre": "Filtro de aceite", "categoria": "X"}], "filtro aceite"), ["B", "A"])

    def test_stock_en_palabras(self):
        s = [ref.stock_tienda(*x, HOY) for x in STOCKS]
        self.assertEqual(s[0], {"txt": "Hay 10 en almacén", "tono": "si"})
        self.assertEqual(s[1], {"txt": "Hay 4 en almacén", "tono": "si"})
        self.assertEqual(s[2], {"txt": "Queda 1 · llegan 5 hacia el 4 de diciembre", "tono": "poco"})
        self.assertEqual(s[3], {"txt": "Queda 1 · vienen 5 en camino", "tono": "poco"})
        self.assertEqual(s[4]["txt"], "Queda 1 · viene 1 en camino")
        self.assertEqual(s[5], {"txt": "Quedan 2 en almacén", "tono": "poco"})
        self.assertEqual(s[6], {"txt": "Agotado · llega el 10 de enero de 2027", "tono": "no"})
        self.assertEqual(s[9], {"txt": "Agotado · si lo pides hoy, llega hacia el " + ref._fecha_txt(ref.fecha_mas(HOY, 45), HOY), "tono": "no"})
        self.assertEqual(s[10], {"txt": "Agotado", "tono": "no"})
        self.assertEqual(s[11], {"txt": "Stock por confirmar", "tono": "poco"})

    def test_whatsapp(self):
        w = ref.enlace_whatsapp("", "Bujía de encendido de iridio", "Toyota Corolla 2015")
        self.assertEqual(w["mensaje"], "Hola Piezta, busco Bujía de encendido de iridio para mi Toyota Corolla 2015. ¿Lo tienen?")
        self.assertTrue(w["demo"])
        self.assertTrue(w["url"].startswith("https://wa.me/?text="))
        self.assertEqual(unquote(w["url"].split("?text=", 1)[1]), w["mensaje"])
        x = ref.enlace_whatsapp("+591 700-00000", "Filtro", None)
        self.assertFalse(x["demo"])
        self.assertTrue(x["url"].startswith("https://wa.me/59170000000?text="))
        self.assertEqual(x["mensaje"], "Hola Piezta, busco Filtro para mi auto. ¿Lo tienen?")
        self.assertEqual(ref.enlace_whatsapp("", None, None)["mensaje"], "Hola Piezta, busco un repuesto para mi auto. ¿Lo tienen?")
        self.assertNotIn(" ", ref.enlace_whatsapp("", "Correa & polea", "")["url"])
        self.assertIn("%26", ref.enlace_whatsapp("", "Correa & polea", "")["url"])

    def test_js_y_python_dan_lo_mismo(self):
        if shutil.which("node") is None:
            self.skipTest("hace falta Node")
        js_code = ("const M=require(process.argv[1]),C=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                   "process.stdout.write(JSON.stringify({b:C.b.map(q=>M.buscarRepuestos(C.items,q)),s:C.s.map(x=>M.stockTienda(x[0],x[1],x[2],x[3],C.hoy)),w:C.w.map(x=>M.enlaceWhatsapp(...x))}))")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "c.json"
            ruta.write_text(json.dumps({"items": self.items, "b": BUSQUEDAS, "s": STOCKS, "w": WAS, "hoy": HOY}, ensure_ascii=False), encoding="utf-8")
            js = json.loads(subprocess.run(["node", "-e", js_code, str(MOTOR), str(ruta)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        py = {"b": [self.busca(q) for q in BUSQUEDAS], "s": [ref.stock_tienda(*x, HOY) for x in STOCKS], "w": [ref.enlace_whatsapp(*x) for x in WAS]}
        self.assertEqual(diferencias(js, json.loads(json.dumps(py))), [])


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
        out = subprocess.run(["node", "--no-warnings", str(RAIZ / "tests/_solicitudes_runner.mjs"), str(Path(cls.tmp.name) / "_worker.js")],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        cls.r = json.loads(out)
        cls.prov = {p["proveedor_id"]: p for p in cargar()["proveedores"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_solicitud(self):
        ok = self.r["sol_ok"]
        self.assertEqual(ok["status"], 201)
        self.assertEqual((ok["cuerpo"]["auto"], ok["cuerpo"]["repuesto"], ok["cuerpo"]["correo"]), ("Toyota Corolla 2015", "Filtro de aire", "ana@taller.com"))
        for k, msg in (("sol_sin_auto", "Falta el auto."), ("sol_sin_rep", "Falta el repuesto que buscas."), ("sol_sin_correo", "Falta el correo.")):
            self.assertEqual((self.r[k]["status"], self.r[k]["cuerpo"]["error"]), (400, msg), k)
        self.assertEqual(self.r["sol_correo_mal"]["status"], 400)
        self.assertIn("forma válida", self.r["sol_correo_mal"]["cuerpo"]["error"])
        self.assertEqual(self.r["sol_largo"]["status"], 400)

    def test_solo_el_importador_las_lista(self):
        self.assertEqual(self.r["listar_sin"]["status"], 401)
        self.assertEqual(self.r["listar_prov"]["status"], 403)
        l = self.r["listar_imp"]["cuerpo"]
        self.assertEqual([x["repuesto"] for x in l], ["Bujías", "Filtro de aire"])   # la más nueva primero
        self.assertTrue(all(x["estado"] == "nueva" and x["origen"] == "tienda" for x in l))

    def test_stock_con_la_llegada(self):
        self.assertIsNone(self.r["st_antes"]["llega"])
        cercano = min(self.prov["PROV-CN-02"]["plazo_normal_dias"], self.prov["PROV-CN-03"]["plazo_normal_dias"])
        self.assertEqual(self.r["st_pedido"]["llega"], ref.fecha_mas("2026-11-27", cercano))
        self.assertEqual(self.r["st_pedido"]["en_camino"], self.r["st_antes"]["en_camino"] + 6)
        self.assertIsNone(self.r["st_recibido"]["llega"])


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = PLANTILLA.read_text(encoding="utf-8")

    def test_tarjeta(self):
        for s in ('<span class="fi-cat k">${esc(rubroDe(c))}</span>', '<span class="sello ${se.cl}">${esc(se.txt)}</span>',
                  '<p class="d1">${esc(unaLinea(c.descripcion))}</p>', '<span class="st ${s.tono}">${esc(s.txt)}</span>',
                  'data-wa="${id}"', '>Agregar</button>', 'Motor.stockTienda(r.stock_al_2026_11_10, r.en_transito_al_2026_11_10, LLEGA[id] || null, pv.plazo_normal_dias, hoyBo())'):
            self.assertIn(s, self.h, s)
        self.assertIn(".fi-foto{position:relative;background:var(--c-f)", self.h)   # la foto sobre el fondo de su categoría

    def test_sellos_segun_el_auto(self):
        self.assertIn("function selloDe(id){ if(!AUTO.marca) return null; const ap = APL_DE[id];", self.h)
        self.assertIn('return ap && FV.coincide(ap, AUTO) ? {cl: "si", txt: `Le sirve a tu ${AUTO.modelo || AUTO.marca}`} : {cl: "conf", txt: "Confírmalo con nosotros"}; }', self.h)
        self.assertIn(".sello.si{background:var(--pz-verde-f);color:var(--pz-verde-t)}", self.h)
        self.assertIn(".sello.conf{background:var(--pz-ambar-f);color:var(--pz-ambar-t)}", self.h)

    def test_filtros_y_titulo(self):
        for v, t in (("todos", "Todos"), ("stock", "Hay en almacén"), ("precio", "Menor precio")):
            self.assertRegex(self.h, rf'data-vista="{v}" aria-pressed="(true|false)">{t}</button>')
        self.assertIn('$("ca-tit").textContent = veh ? `Para tu ${veh}` : "Catálogo con precios";', self.h)

    def test_buscador(self):
        self.assertIn("const orden = Motor.buscarRepuestos(T.catalogo.map(c => ({id: c.repuesto_id, nombre: c.nombre, categoria: c.categoria})), qraw);", self.h)
        self.assertIn("No encontramos ‘${esc(qraw)}’", self.h)

    def test_nunca_vacia(self):
        self.assertIn("Todavía no tenemos repuestos registrados para tu ${esc(veh)}", self.h)
        self.assertEqual(self.h.count('opt(NO_ESTA, "Mi auto no está en la lista")'), 4)   # marcas y modelos, en la portada y en el catálogo
        self.assertIn("No pasa nada: te mostramos todos los repuestos.", self.h)
        for b in ("data-pedir>Pídenos el repuesto</button>", "Escribir por WhatsApp</a>", "data-todos>Ver todos los repuestos</button>"):
            self.assertIn(b, self.h)
        # Cada «no hay» del catálogo lleva las tres salidas.
        i = self.h.index("if(!lista.length){\n    // Nunca una página vacía")
        self.assertIn("${AYUDA()}", self.h[i:i + 1500])

    def test_ficha(self):
        for s in ("<h3>Qué es</h3>", "<h3>Cuándo cambiarlo</h3>", 'Autos compatibles <span class="demo-tag">de demostración</span>', "<h3>Descuentos por cantidad</h3>",
                  "Motor.panelCotizar(D, id, 1, TC.valor).tramos", 'data-agregar="${id}">Agregar</button>', "Consultar por WhatsApp</a>", 'abrirDesde($("ficha-dlg"), desde);'):
            self.assertIn(s, self.h, s)
        self.assertEqual(len(re.findall(r'^  (pastillas|discos|bujias|filtros|correas|embrague|amortiguadores|cubos|otra): \[', self.h, re.M)), 9)

    def test_whatsapp_de_demostracion(self):
        self.assertIn('const WA_NUMERO = "__WHATSAPP__";', self.h)
        self.assertIn('<span class="marcador">[Número de WhatsApp]</span>', self.h)
        self.assertIn("const w = wa(a.dataset.wa || null); if(!w.demo) return;", self.h)
        t = TIENDA.read_text(encoding="utf-8")
        self.assertIn('const WA_NUMERO = "";', t)   # sin número real todavía
        g = (RAIZ / "src/tienda/generar_tienda.py").read_text(encoding="utf-8")
        self.assertIn('WHATSAPP = ""', g)

    def test_formulario_valida_en_linea(self):
        for f in ("sol-auto", "sol-rep", "sol-correo"):
            self.assertRegex(self.h, rf'id="{f}"[^>]*required[^>]*aria-describedby="{f}-err"')
            self.assertIn(f'<div class="err-in" id="{f}-err" aria-live="polite"></div>', self.h)
        self.assertIn('el.addEventListener("blur", () => { if(el.value || el.getAttribute("aria-invalid") === "true") errCampo(el); });', self.h)
        self.assertIn('fetch("/api/solicitudes", {method: "POST"', self.h)
        self.assertIn("<h3>Te escribimos en 24 horas</h3>", self.h)

    def test_44_px(self):
        for r in (".pz-seg.ca-vista button{min-height:44px}", ".fi-acc>*{min-height:44px}", ".wa-b{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:44px",
                  ".ayuda-b>*{min-height:44px}", ".fx-acc>*{min-height:44px", ".fi-n{display:block;width:100%;padding:0;border:0;background:none;text-align:left;font:inherit;font-weight:700;font-size:.9375rem;line-height:1.3;color:var(--pz-texto);min-height:44px}"):
            self.assertIn(r, self.h, r)


if __name__ == "__main__":
    unittest.main()
