"""Los enlaces de la documentación apuntan a archivos que existen.

El 8-12-2026 el repositorio pasó de carpetas por historia (src/hu-09, docs/scrum-54…) a carpetas por función. La prueba
recorre todos los .md y comprueba cada enlace relativo y cada enlace a github.com/UM-Proyecto/MINERIA_DATOS/(tree|blob)/main:
un enlace que siga apuntando a una carpeta vieja falla.
"""
import re
import unittest
from pathlib import Path
from urllib.parse import unquote

RAIZ = Path(__file__).resolve().parents[1]
OMITIR = {".git", ".venv", "build", "node_modules", "__pycache__"}
ENLACE = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
GITHUB = re.compile(r"https://github\.com/UM-Proyecto/MINERIA_DATOS/(?:tree|blob)/main/(.+)")


def markdowns():
    for p in RAIZ.rglob("*.md"):
        if not OMITIR & set(p.relative_to(RAIZ).parts):
            yield p


def destino(md, enlace):
    """Ruta local a la que apunta el enlace, o None si es externo o un ancla de la misma página."""
    enlace = unquote(enlace.split("#")[0])
    g = GITHUB.match(enlace)
    if g:
        return RAIZ / g.group(1).rstrip("/")
    if not enlace or re.match(r"^[a-z]+:", enlace):
        return None
    return (md.parent / enlace).resolve()


class EnlacesDeLaDocumentacion(unittest.TestCase):
    def test_hay_enlaces_que_revisar(self):
        # control positivo: si el patrón dejara de encontrar enlaces, la prueba de abajo pasaría sin revisar nada
        total = sum(1 for p in markdowns() for e in ENLACE.findall(p.read_text(encoding="utf-8")) if destino(p, e))
        self.assertGreater(total, 50)

    def test_destino_inexistente_se_detecta(self):
        md = RAIZ / "README.md"
        self.assertFalse(destino(md, "src/hu-09/generar_alertas.py").exists())
        self.assertFalse(destino(md, "https://github.com/UM-Proyecto/MINERIA_DATOS/blob/main/docs/hu-33/CRITERIOS_APROBADOS.md").exists())

    def test_todos_los_enlaces_llevan_a_un_archivo(self):
        self.maxDiff = None
        rotos = []
        for p in markdowns():
            for e in ENLACE.findall(p.read_text(encoding="utf-8")):
                d = destino(p, e)
                if d is not None and not d.exists():
                    rotos.append(f"{p.relative_to(RAIZ)}: {e}")
        self.assertEqual(rotos, [])


if __name__ == "__main__":
    unittest.main()
