"""Tienda pública de Piezta, una marca ficticia (desde el 28-11-2026; antes era una mejora del sitio de MULTIPARTES).

Comprueba que la tienda generada está al día, que dice que es un prototipo con datos de demostración, que no lleva
nada del sitio real (textos, sucursales, rubros, fotos, logotipo ni enlaces), que los datos que faltan van como
marcadores entre corchetes, que las fotos son las del catálogo con licencia libre y que la página no lleva datos de la
empresa. La prueba común de las tres páginas (tienda, empresa y cotización) está en tests/test_piezta.py.
"""
import csv
import hashlib
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("generar_tienda", RAIZ / "src/tienda/generar_tienda.py")
gt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gt)


class Tienda(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.html = gt.generar(Path(cls.tmp.name) / "t.html")
        cls.t = json.loads(re.search(r'<script type="application/json" id="datos">(.*?)</script>', cls.html, re.S).group(1))
        cls.visible = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", cls.html, flags=re.S)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_versionado_igual_al_generado(self):
        self.assertEqual(gt.SALIDA.read_text(encoding="utf-8"), self.html)

    def test_dice_que_es_prototipo_ficticio_y_no_se_indexa(self):
        self.assertIn('<meta name="robots" content="noindex, nofollow">', self.html)
        self.assertIn("<title>Piezta · ", self.html)
        self.assertIn('<b>Prototipo académico</b>', self.html)
        self.assertIn("Piezta es una marca ficticia", self.visible)
        self.assertIn("datos de demostración", self.visible)

    def test_estilo_y_logotipo_de_piezta_incrustados(self):
        for m in gt.MARCAS + (gt.MARCA_LOGO,):
            self.assertNotIn(m, self.html)
        self.assertIn(gt.ESTILO.read_text(encoding="utf-8"), self.html)
        logo = gt.LOGO.read_text(encoding="utf-8").strip()
        self.assertGreaterEqual(self.html.count(logo), 2)   # barra de arriba y pie
        self.assertNotIn("fonts.googleapis", self.html)      # fuente del sistema, nada de internet

    def test_sin_contenido_del_sitio_anterior(self):
        # Ni el JSON del sitio anterior, ni sus rubros, sucursales, WhatsApp, redes, distribuidores o catálogos PDF.
        self.assertEqual(set(self.t), {"imagenes", "catalogo", "repuestos", "proveedores", "tc", "aplicaciones"})
        for t in ("contenido_sitio", "Grigotá", "Paraguá", "Casa Matriz", "facebook.com", "instagram.com",
                  "catalogos/", "Bilstein", "Exedy", "Retenes, rodamientos", "07:45", "S.R.L."):
            self.assertNotIn(t, self.html, t)
        # Piezta tienda: WhatsApp con el mensaje ya escrito, pero sin un número real (Piezta es ficticia).
        self.assertNotRegex(self.html, r"wa\.me/\d")
        for i in ("sucs", "dist", "pdfs", "mision", "vision", "wa-fab", "wa-hero", "redes"):
            self.assertNotIn(f'id="{i}"', self.html, i)

    def test_marcadores_donde_faltan_datos(self):
        for m in ("[Dirección de la tienda]", "[Teléfono de ventas]", "[Correo de contacto]", "[Horario de atención]"):
            self.assertIn(m, self.visible)

    def test_solo_fotos_del_catalogo_con_licencia_libre(self):
        fuentes = {f["archivo"]: f for f in csv.DictReader(open(RAIZ / "data/raw/datos/catalogo/fuentes_imagenes.csv", encoding="utf-8"))}
        self.assertEqual(set(self.t["imagenes"]), {c["imagen"] for c in self.t["catalogo"]})
        for f in self.t["imagenes"]:
            self.assertIn(f, fuentes)
            self.assertRegex(fuentes[f]["licencia"], r"^CC BY")
            self.assertEqual(hashlib.sha256((gt.IMG_CATALOGO / f).read_bytes()).hexdigest(), fuentes[f]["sha256"])
        self.assertEqual(len(self.t["catalogo"]), 30)

    def test_categorias_y_marcas_salen_de_los_datos(self):
        # Las categorías son las del catálogo (SCRUM-74) y las marcas, las de la tabla de compatibilidades (D9): la
        # página las arma con el código, no hay listas escritas a mano.
        self.assertIn("const rubroDe = c => c.categoria;", self.html)
        self.assertIn('$("marcas").innerHTML = FV.marcas(APL)', self.html)
        self.assertNotIn("TOYOTA", self.visible)

    def test_no_lleva_datos_de_la_empresa(self):
        self.assertTrue(all(set(r) == set(gt.CAMPOS_REP) for r in self.t["repuestos"]))
        self.assertTrue(all(set(p) == set(gt.CAMPOS_PROV) for p in self.t["proveedores"]))
        self.assertNotIn("CLI-01", json.dumps(self.t, ensure_ascii=False))
        self.assertNotIn("demo-importador", self.html)

    def test_sin_voseo_ni_textos_prohibidos(self):
        texto = re.sub(r"<script.*?</script>", "", self.html, flags=re.S)
        self.assertIsNone(re.search(r"\b(tenés|podés|acá|querés|elegí)\b", texto, re.I))


if __name__ == "__main__":
    unittest.main()
