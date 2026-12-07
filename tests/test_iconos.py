"""Las dos páginas del portal llevan el favicon de Piezta (su logotipo) y el ícono táctil, una sola vez y en el <head>."""
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
PAGINAS = [BASE / "reports/tienda/MULTIPARTES_Tienda.html", BASE / "reports/simulador/MULTIPARTES_Simulador_Compras.html"]


def test_favicon_en_el_head_de_cada_pagina():
    for p in PAGINAS:
        html = p.read_text(encoding="utf-8")
        head = html[: html.index("</head>")]
        assert "__ICONOS__" not in html, p.name
        assert head.count('<link rel="icon" type="image/svg+xml" href=\'data:image/svg+xml,') == 1, p.name
        assert head.count('<link rel="apple-touch-icon" href="data:image/png;base64,') == 1, p.name
        # El color de la marca y el punto ámbar del logotipo están en el favicon.
        assert "%233451C7" in head and "%23FFB547" in head, p.name
