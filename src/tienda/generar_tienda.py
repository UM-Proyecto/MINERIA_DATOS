"""Arma la tienda pública de Piezta en un solo HTML (reports/tienda/MULTIPARTES_Tienda.html).

Piezta es una importadora de repuestos ficticia (docs/piezta/REGLAS.md). Hasta el 28-11-2026 la tienda era una mejora
del sitio de MULTIPARTES y llevaba sus textos, sucursales, rubros, fotos y logotipo (data/raw/tienda/, que queda como
historia y ya no se lee aquí). El nombre del archivo de salida no cambia. Incrusta en plantilla_tienda.html:
- el sistema visual de Piezta (src/estilo/piezta.css) y su logotipo en SVG (src/estilo/logo.svg);
- el catálogo de SCRUM-74 (nombres ILUSTRATIVOS, fotos con licencia libre) con lo justo para cotizar: precio de
  venta, costo, stock y proveedor de cada repuesto (SINTÉTICOS, SCRUM-55);
- las aplicaciones ILUSTRATIVAS repuesto ↔ vehículo (decisión D9) para filtrar por marca, modelo y año;
- el dólar oficial del BCB (SCRUM-54) y el motor del simulador (motor.js), del que usa solo Motor.cotizar.
No incluye ventas, clientes ni nada de la parte de la empresa.

Uso, desde la raíz del repositorio (después de preparar_datos.py):
    python3 src/tienda/generar_tienda.py [--salida RUTA]

Solo usa la biblioteca estándar.
"""
import argparse
import base64
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
PLANTILLA = BASE / "src/tienda/plantilla_tienda.html"
ESTILO = BASE / "src/estilo/piezta.css"
ICONOS = BASE / "src/estilo/iconos.html"  # favicon e ícono táctil, sacados de logo.svg (va en el <head>)
LOGO = BASE / "src/estilo/logo.svg"
IMG_CATALOGO = BASE / "data/raw/datos/catalogo/imagenes"
DATOS = BASE / "data/processed/simulador/datos_app.json"
MOTOR = BASE / "src/simulador/motor.js"
COTDOC = BASE / "src/portal/cotizacion_doc.js"  # cotización imprimible y correo simulado (SCRUM-83), va después del motor
FILTRO = BASE / "src/portal/filtro_vehiculo.js"  # filtro marca → modelo → año (D9), va después de COTDOC
SALIDA = BASE / "reports/tienda/MULTIPARTES_Tienda.html"

MARCAS = ("__TIENDA__", "__MOTOR__", "__ESTILO__", "__ICONOS__")  # una vez cada una
MARCA_LOGO = "__LOGO_PIEZTA__"  # una o más veces (barra de arriba y pie)
# WhatsApp de Piezta: solo dígitos, con el código de país (por ejemplo "59170000000"). Piezta es ficticia: mientras
# esté vacío, la tienda muestra el marcador [Número de WhatsApp] y los botones avisan que son de demostración.
WHATSAPP = ""
CAMPOS_REP = ("repuesto_id", "proveedor_id", "precio_venta_usd", "costo_unitario_usd", "stock_al_2026_11_10", "en_transito_al_2026_11_10")
CAMPOS_PROV = ("proveedor_id", "incoterm", "flete_pct_aplicado", "gastos_pct_cif", "plazo_normal_dias")


def uri(ruta):
    return "data:image/jpeg;base64," + base64.b64encode(ruta.read_bytes()).decode()


def seguro_en_script(texto):
    return re.sub(r"</(script)", r"<\\/\1", texto, flags=re.IGNORECASE)


def datos_tienda():
    d = json.loads(DATOS.read_text(encoding="utf-8"))
    catalogo = sorted(d["catalogo"]["repuestos"], key=lambda c: c["repuesto_id"])
    # Solo las fotos del catálogo, con licencia libre (data/raw/datos/catalogo/fuentes_imagenes.csv).
    imagenes = {}
    for f in sorted({c["imagen"] for c in catalogo}):
        imagenes[f] = uri(IMG_CATALOGO / f)
    return {
        "imagenes": imagenes,
        "catalogo": [{k: c[k] for k in ("repuesto_id", "nombre", "categoria", "descripcion", "imagen")} for c in catalogo],
        "repuestos": [{k: r[k] for k in CAMPOS_REP} for r in d["repuestos"]],
        "proveedores": [{k: p[k] for k in CAMPOS_PROV} for p in d["proveedores"]],
        "tc": {"valor": d["tc"]["oficial"]["valor"], "fecha": d["tc"]["oficial"]["fecha"]},
        "aplicaciones": d["catalogo"]["aplicaciones"],
    }


def generar(salida=SALIDA):
    plantilla = PLANTILLA.read_text(encoding="utf-8")
    for m in MARCAS:
        if plantilla.count(m) != 1:
            raise SystemExit(f"La plantilla debe tener una única marca {m}")
    if MARCA_LOGO not in plantilla:
        raise SystemExit(f"La plantilla no tiene la marca {MARCA_LOGO}")
    motor = MOTOR.read_text(encoding="utf-8")
    if "module.exports = Motor" not in motor:
        raise SystemExit("motor.js no tiene la forma esperada")
    t = seguro_en_script(json.dumps(datos_tienda(), ensure_ascii=False, separators=(",", ":")))
    html = plantilla.replace("__ESTILO__", ESTILO.read_text(encoding="utf-8")).replace(MARCA_LOGO, LOGO.read_text(encoding="utf-8").strip())
    html = html.replace("__ICONOS__", ICONOS.read_text(encoding="utf-8").strip())
    html = html.replace("__WHATSAPP__", "".join(ch for ch in WHATSAPP if ch.isdigit()))
    html = html.replace("__TIENDA__", t).replace("__MOTOR__", seguro_en_script(motor + "\n" + COTDOC.read_text(encoding="utf-8") + "\n" + FILTRO.read_text(encoding="utf-8")))
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(html, encoding="utf-8")
    return html


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    generar(a.salida.resolve())
    print(f"{a.salida}: {a.salida.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1:])
