"""Cada dato vive una sola vez y nada vuelve a ordenarse por historia de usuario.

- data/ no tiene dos archivos con el mismo contenido. La única excepción son las capturas diarias del BCB: cuando el
  BCB no publica (fines de semana y feriados) la página del día siguiente es idéntica y se guarda igual, como prueba
  de lo que se leyó.
- Ninguna carpeta del repositorio se llama hu-* o scrum-*: el repositorio se ordena por función (8-dic-2026).
"""
import hashlib
import re
import unittest
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CAPTURAS = RAIZ / "data/raw/bcb/capturas"
POR_HISTORIA = re.compile(r"^(hu|scrum)-?\d", re.IGNORECASE)


def duplicados(carpeta, excepto=None):
    """Grupos de archivos con el mismo contenido dentro de carpeta, sin contar los de la carpeta excepto."""
    por_huella = defaultdict(list)
    for ruta in sorted(Path(carpeta).rglob("*")):
        if ruta.is_file() and not (excepto and excepto in ruta.parents):
            por_huella[hashlib.sha256(ruta.read_bytes()).hexdigest()].append(ruta.relative_to(carpeta).as_posix())
    return [grupo for grupo in por_huella.values() if len(grupo) > 1]


class DatosUnicos(unittest.TestCase):
    def test_data_no_tiene_archivos_repetidos(self):
        self.assertEqual(duplicados(RAIZ / "data", excepto=CAPTURAS), [])

    def test_detecta_un_archivo_repetido(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a").mkdir()
            (Path(tmp) / "a/x.csv").write_text("1\n")
            (Path(tmp) / "y.csv").write_text("1\n")
            (Path(tmp) / "z.csv").write_text("2\n")
            self.assertEqual(duplicados(tmp), [["a/x.csv", "y.csv"]])

    def test_ninguna_carpeta_por_historia(self):
        carpetas = [p.relative_to(RAIZ).as_posix() for base in ("src", "data", "reports", "docs", "notebooks", "tests")
                    for p in (RAIZ / base).rglob("*") if p.is_dir() and POR_HISTORIA.match(p.name)]
        self.assertEqual(carpetas, [])


if __name__ == "__main__":
    unittest.main()
