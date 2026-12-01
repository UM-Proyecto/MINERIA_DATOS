"""Datos de prueba en la base del portal: listarlos y anularlos (nunca se borran).

Tres modos, de menos a más:

  1. Listar (por defecto). Muestra todo lo registrado desde --desde: cotizaciones (y si se marcaron como venta),
     movimientos de stock (ventas, recepciones, ajustes y conteos), pedidos, solicitudes y demanda, con fecha,
     usuario, cliente, repuesto y cantidad, agrupado por origen probable (prueba automática, prueba manual, real).
     Solo lee.

       python src/portal/limpiar_pruebas.py --url https://piezta-univalle.pages.dev

  2. Simular (--anular, sin --confirmar). Dice qué haría con cada operación elegida: qué deja de contar como venta,
     qué stock devuelve o quita y qué pedido cancela. Solo lee.

       python src/portal/limpiar_pruebas.py --url … --anular cotizacion:10,11,14 --anular pedido:1 --anular demanda:1

  3. Anular (--anular … --confirmar). Pide escribir el nombre del sitio para seguir y llama a POST /api/anular por cada
     operación: el servidor la marca como anulada (con el usuario, la fecha y el motivo), revierte su efecto en el stock
     con un movimiento «Anulación» que se ve en el historial del repuesto, y lo deja en /api/anulaciones.

Tipos: cotizacion (número), pedido (id o PED-…), movimiento (id de un ajuste o conteo), demanda (id), solicitud (id).
La clave del importador sale de --clave o de la variable PIEZTA_CLAVE (por defecto, la de demostración).
Los correos se muestran tapados (a***@dominio).
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import OrderedDict

PUBLICADOS = ("piezta-univalle.pages.dev", "multipartes-univalle.pages.dev")
TIPOS = ("cotizacion", "pedido", "movimiento", "demanda", "solicitud")

# Huellas de las pruebas automáticas (tests/e2e y tests/_*_runner.mjs): correos, nombres y textos que escriben.
HUELLAS_E2E = re.compile(r"tallercarrito|@taller\.com|compras@taller|Taller Prueba|luis@correo\.bo|\((1440|390|1920)\)|pieza inexistente|^zzzz$|"
                         r"Toyota Corolla 2015 \(|prueba-e2e", re.I)
# Huellas de pruebas a mano: correos con dominios mal escritos, nombres de prueba y del equipo.
HUELLAS_MANUAL = re.compile(r"gmaiil|gnmail|gmial|hotmial|@example|@prueba|^test|^prueba|univalle|^edew$|^asd|^qwe|^x+$", re.I)


class Portal:
    def __init__(self, url, usuario, clave):
        self.url, self.tok = url.rstrip("/"), None
        self.tok = self.pedir("POST", "/api/entrar", {"usuario": usuario, "clave": clave})["token"]

    def pedir(self, metodo, ruta, cuerpo=None):
        h = {"User-Agent": "limpiar-pruebas", "content-type": "application/json"}
        if self.tok:
            h["authorization"] = "Bearer " + self.tok
        r = urllib.request.Request(self.url + ruta, method=metodo, headers=h, data=json.dumps(cuerpo).encode() if cuerpo is not None else None)
        try:
            with urllib.request.urlopen(r, timeout=60) as x:
                return json.loads(x.read())
        except urllib.error.HTTPError as e:
            cuerpo = e.read().decode("utf-8", "replace")
            try:
                cuerpo = json.loads(cuerpo).get("error", cuerpo)
            except ValueError:
                pass
            raise RuntimeError(f"{metodo} {ruta}: {e.code} {cuerpo}") from None


def tapar(correo):
    """a***@dominio: el listado no muestra correos completos."""
    if not correo or "@" not in str(correo):
        return correo or ""
    u, d = str(correo).split("@", 1)
    return (u[:1] + "***@" + d) if u else "***@" + d


def leer(p):
    """Todo lo que hace falta, por las rutas de lectura del importador (con ?anuladas=1 donde existe)."""
    cot = p.pedir("GET", "/api/cotizaciones?anuladas=1")
    return {"cotizaciones": cot["filas"], "movimientos": p.pedir("GET", "/api/movimientos"),
            "pedidos": p.pedir("GET", "/api/pedidos?anuladas=1"), "solicitudes": p.pedir("GET", "/api/solicitudes?anuladas=1"),
            "demanda": p.pedir("GET", "/api/demanda")["eventos"]}


def origen(texto, segundos_hasta_venta=None):
    """Origen probable de un registro, por sus textos y por cómo se hizo. Es una pista: decide una persona."""
    if HUELLAS_E2E.search(texto or ""):
        return "prueba automática", "textos de las pruebas en el navegador"
    if HUELLAS_MANUAL.search(texto or ""):
        return "prueba manual", "nombre o correo de prueba"
    if segundos_hasta_venta is not None and segundos_hasta_venta < 300:
        return "prueba manual", f"vendida {segundos_hasta_venta:.0f} s después de cotizar"
    return "real", "sin huellas de prueba"


def _seg(a, b):
    from datetime import datetime
    f = lambda s: datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")  # noqa: E731
    return (f(b) - f(a)).total_seconds()


def registros(D, desde):
    """Una fila por operación desde la fecha dada: tipo, id, fecha, usuario, cliente, repuesto, cantidad, origen."""
    movs = D["movimientos"]
    out = []
    for c in D["cotizaciones"]:
        if c["fecha"][:10] < desde and not (c.get("fecha_venta") or "")[:10] >= desde:
            continue
        ventas = [m for m in movs if m.get("cotizacion") == c["numero"] and m["motivo"] == "venta"]
        txt = " ".join(str(c.get(k) or "") for k in ("cliente_nombre", "correo"))
        seg = _seg(c["fecha"], c["fecha_venta"]) if c.get("convertida") and c.get("fecha_venta") else None
        o, por = origen(txt, seg)
        out.append({"tipo": "cotizacion", "id": c["numero"], "fecha": c["fecha"], "usuario": (ventas[0]["usuario"] if ventas else "sin registro" if c.get("convertida") else "tienda (sin cuenta)"),
                    "cliente": " ".join(x for x in (c.get("cliente_nombre") or "", tapar(c.get("correo"))) if x) or "—",
                    "repuesto": c.get("lineas_txt") or f"{c['repuesto_id']} x {c['cantidad']}", "cantidad": c["cantidad"],
                    "estado": ("ANULADA · " if c.get("anulada") else "") + (f"vendida el {c['fecha_venta'][:16]}" if c.get("convertida") else "sin vender"),
                    "efecto": ("descontó stock" if ventas else "no descontó stock (venta anterior a los movimientos)") if c.get("convertida") else "—",
                    "origen": o, "por": por})
    for m in movs:
        if m["fecha"][:10] < desde or m["motivo"] == "venta":   # las ventas van con su cotización
            continue
        o, por = origen(m.get("nota") or "")
        out.append({"tipo": "movimiento", "id": m["id"], "fecha": m["fecha"], "usuario": m["usuario"], "cliente": "—", "repuesto": m["repuesto_id"],
                    "cantidad": m["cantidad"], "estado": ("ANULADO · " if m.get("anulada") else "") + (m["motivo"] if not m.get("anula") else "reversión"),
                    "efecto": (m.get("nota") or "")[:60], "origen": o if m["motivo"] == "ajuste" else "con su pedido", "por": por})
    for p in D["pedidos"]:
        f = p.get("creado") or p["fecha_pedido"]
        if f[:10] < desde:
            continue
        out.append({"tipo": "pedido", "id": p["id"], "fecha": f, "usuario": p["usuario"], "cliente": p["proveedor_id"], "repuesto": p["repuesto_id"],
                    "cantidad": p["cantidad"], "estado": ("ANULADO · " if p.get("anulada") else "") + p["estado"].replace("_", " ") + f" ({p['numero']})",
                    "efecto": "suma en camino" if p["estado"] == "en_camino" else "sumó stock" if p["estado"] == "recibido" else "—",
                    "origen": "prueba manual", "por": "pedido del importador sin compra real (Piezta es ficticia)"})
    for s in D["solicitudes"]:
        if s["fecha"][:10] < desde:
            continue
        o, por = origen(" ".join((s["auto"], s["repuesto"], s["correo"])))
        out.append({"tipo": "solicitud", "id": s["id"], "fecha": s["fecha"], "usuario": "tienda (sin cuenta)", "cliente": tapar(s["correo"]),
                    "repuesto": s["repuesto"] + " · " + s["auto"], "cantidad": "—", "estado": ("ANULADA · " if s.get("anulada") else "") + s["estado"],
                    "efecto": "—", "origen": o, "por": por})
    for e in D["demanda"]:
        if e["fecha"][:10] < desde:
            continue
        txt = " ".join(str(e.get(k) or "") for k in ("texto", "auto", "marca", "modelo", "anio"))
        o, por = origen(txt)
        out.append({"tipo": "demanda", "id": e["id"], "fecha": e["fecha"], "usuario": "tienda (sin cuenta)", "cliente": "—",
                    "repuesto": e.get("repuesto_id") or txt.strip(), "cantidad": "—", "estado": e["tipo"], "efecto": "—", "origen": o, "por": por})
    return sorted(out, key=lambda r: (r["fecha"], r["tipo"], str(r["id"])))


def listar(rs):
    grupos = OrderedDict((k, []) for k in ("prueba automática", "prueba manual", "con su pedido", "real"))
    for r in rs:
        grupos.setdefault(r["origen"], []).append(r)
    for g, filas in grupos.items():
        if not filas:
            continue
        print(f"\n== {g.upper()} ({len(filas)})")
        for r in filas:
            print(f"  {r['tipo']:<10} {str(r['id']):>4}  {r['fecha'][:16].replace('T', ' ')}  {r['usuario']:<20} {r['cliente'][:34]:<34} "
                  f"{str(r['repuesto'])[:34]:<34} {str(r['cantidad']):>4}  {r['estado']}  [{r['por']}]")


def elegir(args, D):
    """--anular tipo:id,id … → [(tipo, id, fila)]; los pedidos se pueden dar como PED-…"""
    out = []
    for a in args or []:
        if ":" not in a:
            sys.exit(f"«{a}»: va como tipo:id,id (tipos: {', '.join(TIPOS)}).")
        tipo, ids = a.split(":", 1)
        if tipo not in TIPOS:
            sys.exit(f"Tipo desconocido «{tipo}» (tipos: {', '.join(TIPOS)}).")
        for x in filter(None, ids.split(",")):
            x = x.strip()
            if tipo == "pedido" and x.upper().startswith("PED-"):
                p = next((p for p in D["pedidos"] if p["numero"] == x.upper()), None)
                if not p:
                    sys.exit(f"No existe el pedido {x}.")
                x = p["id"]
            out.append((tipo, int(x)))
    return out


def plan(D, elegidas):
    """Qué haría cada anulación, con los datos leídos: lo mismo que hace POST /api/anular (ver worker_api.js)."""
    movs, pasos = D["movimientos"], []
    for tipo, i in elegidas:
        if tipo == "cotizacion":
            c = next((c for c in D["cotizaciones"] if c["numero"] == i), None)
            if not c:
                pasos.append((tipo, i, None, "no existe")); continue
            v = [m for m in movs if m.get("cotizacion") == i and m["motivo"] == "venta" and not m.get("anulada")]
            ef = ("deja de contar como venta en «¿Cómo vamos?», «¿Quién me compra?» y el historial de ventas; " if c.get("convertida") else "deja de contar como cotización sin cerrar; ")
            ef += ("devuelve al stock " + ", ".join(f"{-m['cantidad']} de {m['repuesto_id']}" for m in v)) if v else "no toca el stock"
        elif tipo == "pedido":
            c = next((p for p in D["pedidos"] if p["id"] == i), None)
            if not c:
                pasos.append((tipo, i, None, "no existe")); continue
            e = [m for m in movs if m.get("pedido") == i and m["motivo"] == "entrada" and not m.get("anulada")]
            ef = ("pasa a cancelado y deja de sumar en camino" if c["estado"] == "en_camino" else
                  "quita del stock " + ", ".join(f"{m['cantidad']} de {m['repuesto_id']}" for m in e) if e else "no toca el stock")
        elif tipo == "movimiento":
            c = next((m for m in movs if m["id"] == i), None)
            if not c:
                pasos.append((tipo, i, None, "no existe")); continue
            if c["motivo"] != "ajuste" or c.get("anula"):
                pasos.append((tipo, i, c, "no se puede: aquí van ajustes y conteos (una venta va con su cotización, una recepción con su pedido)")); continue
            ef = f"revierte el ajuste: {'+' if -c['cantidad'] > 0 else ''}{-c['cantidad']} de {c['repuesto_id']}"
        else:
            lista = D["demanda"] if tipo == "demanda" else D["solicitudes"]
            c = next((x for x in lista if x["id"] == i), None)
            if not c:
                pasos.append((tipo, i, None, "no existe")); continue
            ef = "deja de contar en «Lo que te piden y no tienes»"
        if c.get("anulada"):
            ef = f"ya estaba anulada ({c['anulada']}, {c.get('anulada_por')})"
        pasos.append((tipo, i, c, ef))
    return pasos


def main(argv=None):
    ap = argparse.ArgumentParser(description="Lista y anula (sin borrar) los datos de prueba del portal.")
    ap.add_argument("--url", required=True, help="dirección del portal, p. ej. https://piezta-univalle.pages.dev o http://localhost:8790")
    ap.add_argument("--desde", default="2026-11-24", help="listar desde esta fecha (AAAA-MM-DD)")
    ap.add_argument("--usuario", default="importador")
    ap.add_argument("--clave", default=os.environ.get("PIEZTA_CLAVE", "demo-importador"))
    ap.add_argument("--anular", action="append", metavar="TIPO:ID,ID", help="operaciones a anular (se puede repetir)")
    ap.add_argument("--motivo", default="Dato de prueba", help="motivo que queda registrado")
    ap.add_argument("--confirmar", action="store_true", help="anular de verdad (sin esto, solo simula)")
    a = ap.parse_args(argv)
    p = Portal(a.url, a.usuario, a.clave)
    D = leer(p)
    if not a.anular:
        listar(registros(D, a.desde))
        print("\nSolo lectura: no se cambió nada.")
        return 0
    pasos = plan(D, elegir(a.anular, D))
    print(("ANULAR" if a.confirmar else "SIMULACIÓN (no se cambia nada)") + f" en {a.url}, motivo «{a.motivo}»:")
    for tipo, i, _, ef in pasos:
        print(f"  {tipo} {i}: {ef}")
    if not a.confirmar:
        print("\nPara anular de verdad, repite el comando con --confirmar.")
        return 0
    validos = [(t, i) for t, i, c, ef in pasos if c is not None and not ef.startswith(("no se puede", "ya estaba"))]
    if not validos:
        print("Nada que anular.")
        return 0
    host = re.sub(r"^https?://", "", a.url.rstrip("/"))
    print(f"\nVas a anular {len(validos)} operaciones en {host}. Escribe «{host}» para seguir:")
    if input("> ").strip() != host:
        print("No coincide: no se anuló nada.")
        return 1
    hechas = 0
    for t, i in validos:
        try:
            r = p.pedir("POST", "/api/anular", {"tipo": t, "id": i, "motivo": a.motivo})
            print(f"  anulada: {r['referencia']} · {r['usuario']} · {r['fecha']}" + ("".join(f" · stock {x['repuesto_id']} {x['cantidad']:+d}" for x in r["stock"])))
            hechas += 1
        except RuntimeError as e:
            print(f"  {t} {i}: {e}")
    print(f"\n{hechas} de {len(validos)} anuladas. Registro: GET {a.url.rstrip('/')}/api/anulaciones")
    return 0 if hechas == len(validos) else 1


if __name__ == "__main__":
    sys.exit(main())
