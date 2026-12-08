"""Las pruebas en el navegador no escriben en la base publicada (ver tests/e2e/LEEME.md).

- Cada prueba que escribe datos (marcar venta, pedir, recibir, cancelar, contar, carrito, cotizaciones, solicitudes,
  demanda) llama a portal_local() antes de importar Playwright, y con https://piezta-univalle.pages.dev,
  https://multipartes-univalle.pages.dev o cualquier dirección que no sea localhost termina con error sin abrir nada
  (se corre de verdad, sin Playwright).
- Ninguna prueba hace una acción que escribe sin estar protegida así: se buscan los botones que escriben en todas.
- Las de solo lectura pasan el navegador por sin_escrituras(): contra el sitio publicado, la página no puede mandar
  nada salvo leer y entrar.
"""
import importlib.util
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
E2E = RAIZ / "tests/e2e"
PUBLICADOS = ["https://piezta-univalle.pages.dev", "https://multipartes-univalle.pages.dev/", "https://piezta-univalle.pages.dev/#inicio"]
ESCRIBEN = {"almacen", "cuanto", "cotizacion_por_correo", "cotizar_vender", "tienda_catalogo", "que_comprar", "tienda_carrito", "asistente"}
# Botones y formularios que escriben en la base: vender, pedir, recibir, contar, emitir cotización, enviar el carrito,
# «Pídenos el repuesto», «mi auto no está», marcar respondida, preguntar al asistente (suma al tope del día).
ACCIONES = re.compile(r"data-venta|#vt-ok|data-pedir|data-qc-pedir|#b-cu-pedir|#cu-ped-ok|#alm-ped-ok|#alm-contar|#alm-recibir|#co-emitir|"
                      r"#car-enviar|#sol-enviar|#ne-auto|data-resp|#as-enviar|\.as-ej|\"POST\"")


def cargar_seguro():
    spec = importlib.util.spec_from_file_location("_seguro", E2E / "_seguro.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pruebas():
    return {p.stem: p.read_text(encoding="utf-8") for p in E2E.glob("*.py") if not p.stem.startswith("_")}


class Proteccion(unittest.TestCase):
    def test_las_que_escriben_se_niegan_con_el_sitio_publicado(self):
        for n in sorted(ESCRIBEN):
            for url in PUBLICADOS + ["http://example.com"]:
                r = subprocess.run([sys.executable, str(E2E / f"{n}.py"), url], capture_output=True, text=True, encoding="utf-8", timeout=60)
                self.assertNotEqual(r.returncode, 0, (n, url))
                self.assertIn("corre solo contra el portal local", r.stderr, (n, url, r.stderr[-300:]))
                self.assertNotIn("Traceback", r.stderr, (n, url))

    def test_la_guarda_va_antes_de_playwright(self):
        for n, t in pruebas().items():
            if n not in ESCRIBEN:
                continue
            self.assertIn("B, out = portal_local()", t, n)
            self.assertLess(t.index("B, out = portal_local()"), t.index("from playwright"), n)
            self.assertNotRegex(t, r"^B(, out)? = sys\.argv", n)

    def test_ninguna_escribe_sin_proteccion(self):
        T = pruebas()
        escriben = {n for n, t in T.items() if ACCIONES.search(t)}
        self.assertTrue(escriben <= ESCRIBEN, escriben - ESCRIBEN)
        self.assertEqual({n for n, t in T.items() if "portal_local()" in t}, ESCRIBEN)

    def test_las_de_solo_lectura_bloquean_escrituras(self):
        for n, t in pruebas().items():
            if n in ESCRIBEN:
                continue
            self.assertIn("sin_escrituras(br, B)", t, n)
            self.assertLess(t.index("br = p.chromium.launch()"), t.index("sin_escrituras(br, B)"), n)

    def test_direcciones(self):
        S = cargar_seguro()
        for u in PUBLICADOS + ["http://example.com", "https://localhost.piezta-univalle.pages.dev", "ftp://localhost"]:
            self.assertFalse(S.es_local(u), u)
            with self.assertRaises(SystemExit):
                S.portal_local(["x", u])
        for u in ("http://localhost:8790", "http://127.0.0.1:8790/", "http://localhost"):
            self.assertTrue(S.es_local(u), u)
            self.assertEqual(S.portal_local(["x", u, "c"]), (u.rstrip("/"), "c"))

    def test_sin_escrituras_deja_leer_y_entrar(self):
        S = cargar_seguro()

        class Pedido:
            def __init__(self, metodo, url):
                self.method, self.url = metodo, url

        class Ruta:
            def __init__(self, metodo, url):
                self.request, self.hecho = Pedido(metodo, url), None

            def continue_(self):
                self.hecho = "sigue"

            def abort(self):
                self.hecho = "bloqueada"

        class Contexto:
            def __init__(self):
                self.rutas = []

            def route(self, patron, f):
                self.rutas.append((patron, f))

        class Navegador:
            def new_context(self, **k):
                return Contexto()

            def new_page(self, **k):
                return type("P", (), {"context": Contexto()})()

        local = Navegador()
        self.assertIs(S.sin_escrituras(local, "http://localhost:8790"), local)
        self.assertEqual(local.new_context().rutas, [])           # contra el portal local no se toca nada
        nav = S.sin_escrituras(Navegador(), "https://piezta-univalle.pages.dev")
        for ctx in (nav.new_context(), nav.new_page().context):
            (patron, f), = ctx.rutas
            self.assertEqual(patron, "**/api/**")
            casos = {("GET", "/api/stock"): "sigue", ("POST", "/api/entrar"): "sigue", ("POST", "/api/demanda"): "bloqueada",
                     ("POST", "/api/cotizaciones"): "bloqueada", ("POST", "/api/cotizaciones/14/venta"): "bloqueada",
                     ("POST", "/api/solicitudes"): "bloqueada", ("POST", "/api/pedidos"): "bloqueada", ("POST", "/api/anular"): "bloqueada"}
            for (m, ruta), esperado in casos.items():
                r = Ruta(m, "https://piezta-univalle.pages.dev" + ruta)
                f(r)
                self.assertEqual(r.hecho, esperado, (m, ruta))


if __name__ == "__main__":
    unittest.main()
