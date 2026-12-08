"""Protección de la base publicada en las pruebas en el navegador (ver tests/e2e/LEEME.md).

- Las pruebas que ESCRIBEN datos (marcar venta, pedir, recibir, cancelar, contar, carrito, solicitudes, demanda) llaman
  a portal_local() ANTES de importar Playwright: con una dirección publicada (piezta-univalle o multipartes-univalle
  .pages.dev), o con cualquiera que no sea localhost, terminan sin abrir el navegador. Sin dirección (o con «local»)
  arrancan src/portal/servir_local.mjs en un puerto libre, con una base temporal en memoria, y lo apagan al terminar.
  Con la variable PIEZTA_E2E_IA_FALSA=1 (la fija tests/e2e/asistente.py) lo arrancan con --ia-falsa: «Pregúntale a
  Piezta» responde con el modelo falso de las pruebas, sin Workers AI.
- Las pruebas que solo LEEN pueden ir contra el sitio publicado; ahí llaman a sin_escrituras(navegador, url), que
  hace que la página no pueda mandar nada que escriba (la tienda anota demanda sola, por ejemplo al elegir un auto sin
  repuestos). Entrar (/api/entrar) sí se permite.
"""
import atexit
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PUBLICADOS = ("piezta-univalle.pages.dev", "multipartes-univalle.pages.dev")
LOCAL = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?(/.*)?$", re.I)
BLOQUEADAS = []


def es_publicado(url):
    return any(h in str(url).lower() for h in PUBLICADOS)


def es_local(url):
    return LOCAL.match(str(url)) is not None and not es_publicado(url)


def portal_local(argv=None):
    """(url, carpeta de capturas) para una prueba que escribe datos. Se niega con un sitio publicado o no local."""
    argv = sys.argv if argv is None else argv
    url = argv[1] if len(argv) > 1 else "local"
    out = argv[2] if len(argv) > 2 else tempfile.mkdtemp(prefix="e2e_")
    if url == "local":
        return arrancar(), out
    if not es_local(url):
        sys.exit(f"Esta prueba escribe datos: corre solo contra el portal local, nunca contra {url}. "
                 "Sin dirección (o con «local») arranca uno con una base temporal.")
    return url.rstrip("/"), out


def arrancar():
    """servir_local.mjs en un puerto libre, con la base en memoria (se pierde al apagarlo)."""
    if not (RAIZ / "build/portal/_worker.js").exists():
        sys.exit("Falta build/portal: corre antes python src/portal/armar_portal.py")
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    puerto = s.getsockname()[1]
    s.close()
    extra = ["--ia-falsa"] if os.environ.get("PIEZTA_E2E_IA_FALSA") == "1" else []
    proc = subprocess.Popen(["node", "src/portal/servir_local.mjs", "--puerto", str(puerto), *extra], cwd=RAIZ,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    atexit.register(proc.terminate)
    url = f"http://localhost:{puerto}"
    for _ in range(150):
        try:
            with urllib.request.urlopen(url + "/api/salud", timeout=2):
                return url
        except OSError:
            time.sleep(0.2)
    sys.exit("No arrancó el portal local.")


def sin_escrituras(navegador, url):
    """Contra un sitio que no es local, cada contexto nuevo del navegador bloquea lo que no sea leer (o entrar)."""
    if es_local(url):
        return navegador

    def ruta(r):
        q = r.request
        if q.method in ("GET", "HEAD", "OPTIONS") or q.url.split("?")[0].endswith("/api/entrar"):
            return r.continue_()
        BLOQUEADAS.append(q.method + " " + q.url)
        return r.abort()

    nc, np_ = navegador.new_context, navegador.new_page

    def new_context(*a, **k):
        ctx = nc(*a, **k)
        ctx.route("**/api/**", ruta)
        return ctx

    def new_page(*a, **k):
        pg = np_(*a, **k)
        pg.context.route("**/api/**", ruta)
        return pg

    navegador.new_context, navegador.new_page = new_context, new_page
    atexit.register(lambda: print(f"Escrituras bloqueadas: {len(BLOQUEADAS)}"))
    return navegador
