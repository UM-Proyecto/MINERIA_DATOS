"""Referencia en Python del motor del simulador (src/simulador/motor.js).

Repite cada cálculo de motor.js en el mismo orden y con las mismas operaciones, para que la prueba
tests/test_simulador_motor.py compruebe que los dos motores dan lo mismo. La app usa solo motor.js;
este archivo existe para las pruebas. Si cambias una fórmula en uno, cámbiala igual en el otro.

Detalles que importan para la equivalencia bit a bit:
- mulberry32 con aritmética uint32 (máscara 0xFFFFFFFF), igual que Math.imul y >>> en JavaScript;
- la normal es la suma de 12 uniformes menos 6, y la exponencial sale de la serie de exp_serie;
- Python redondea «al par» con round(); aquí se usa floor(x + 0,5), como en JavaScript.
Solo biblioteca estándar.
"""
import math
import re

Z_CLASE = {"A": 1.65, "B": 1.28, "C": 0.84}
ALFA_SBA = 0.1
ADI_CORTE = 1.32
CV2_CORTE = 0.49
ALTERNATIVAS = ["A", "B", "C", "D"]
ORDEN_CLASE = {"A": 0, "B": 1, "C": 2}
ETIQUETAS = ["Pedir ya", "Vigilar", "Cubierto", "Sin datos"]
EPS = 1e-9
ATRASO_EXTRA_MIN = 5
ATRASO_EXTRA_RANGO = 15
TC_FIJO = 6.96
INICIO_TCO = "2026-06-27"
QUIEBRE_PASOS = 120
N_ANALISIS = 400
M32 = 0xFFFFFFFF


def num(x):
    return float(x)


# ------------------------------------------------------------------ utilidades numéricas

def _imul(a, b):
    return (a * b) & M32


def mulberry32(semilla):
    estado = [int(semilla) & M32]

    def r():
        a = (estado[0] + 0x6D2B79F5) & M32
        estado[0] = a
        t = _imul(a ^ (a >> 15), a | 1)
        t = ((t + _imul(t ^ (t >> 7), t | 61)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296

    return r


def normal_ih(r):
    s = 0.0
    for _ in range(12):
        s += r()
    return s - 6


def exp_serie(x):
    y = x / 16
    s = 1.0
    for k in range(20, 0, -1):
        s = 1 + s * y / k
    s = s * s
    s = s * s
    s = s * s
    s = s * s
    return s


def redondear(x, dec):
    f = 10 ** dec
    return math.floor(x * f + 0.5 + EPS) / f


def techo(x):
    return math.ceil(x - EPS)


def media(v):
    if not v:
        return 0
    s = 0
    for x in v:
        s += x
    return s / len(v)


def desvio(v):
    if not v:
        return 0
    m = media(v)
    s = 0
    for x in v:
        s += (x - m) * (x - m)
    return math.sqrt(s / len(v))


def volatilidad_diaria(serie):
    c = [num(serie[i][1]) / num(serie[i - 1][1]) - 1 for i in range(1, len(serie))]
    return desvio(c)


# ------------------------------------------------------------------ búsquedas

def buscar_repuesto(datos, rid):
    for r in datos["repuestos"]:
        if r["repuesto_id"] == rid:
            return r
    raise KeyError("Repuesto desconocido: " + rid)


def buscar_proveedor(datos, pid):
    for p in datos["proveedores"]:
        if p["proveedor_id"] == pid:
            return p
    raise KeyError("Proveedor desconocido: " + pid)


def valores(ventas):
    return [num(v[1]) if isinstance(v, (list, tuple)) else num(v) for v in ventas]


def ultimos(v, n):
    return v[len(v) - n:] if len(v) > n else list(v)


# ------------------------------------------------------------------ costo puesto

def costo_puesto(rep, prov, tc):
    usd = num(rep["costo_unitario_usd"])
    tc = num(tc)
    incluido = prov["incoterm"] == "CIF"
    fp = 0 if incluido else num(prov["flete_pct_aplicado"])
    g = num(prov["gastos_pct_cif"])
    total_usd = redondear(usd * ((1 + fp / 100) * (1 + g / 100)), 2)
    total = redondear(total_usd * tc, 2)
    fabrica = redondear(usd * tc, 2)
    flete = redondear(usd * fp / 100 * tc, 2)
    return {"fabrica_bs": fabrica, "flete_bs": flete, "gastos_bs": redondear(total - fabrica - flete, 2),
            "total_bs": total, "total_usd": total_usd, "incoterm": prov["incoterm"], "flete_incluido": incluido}


# ------------------------------------------------------------------ pronóstico

def pronostico(ventas, tipo=None):
    v = valores(ventas)
    if tipo is None:
        con_venta = sum(1 for x in v if x > 0)
        tipo = "suave" if con_venta > 0 and len(v) / con_venta <= ADI_CORTE else "intermitente"
    if tipo in ("intermitente", "irregular"):
        z = p = None
        q = 0
        for x in v:
            q += 1
            if x > 0:
                if z is None:
                    z, p = x, q
                else:
                    z = z + ALFA_SBA * (x - z)
                    p = p + ALFA_SBA * (q - p)
                q = 0
        return {"metodo": "SBA", "unidades_mes": 0 if z is None else (1 - ALFA_SBA / 2) * z / p}
    return {"metodo": "media", "unidades_mes": media(ultimos(v, 12))}


def necesidad(tasa_dia, sigma_mes, clase, plazo, posicion):
    reserva = Z_CLASE[clase] * sigma_mes * math.sqrt(plazo / 30)
    return {"reserva": reserva, "cantidad": max(0, techo(tasa_dia * plazo + reserva - posicion))}


# ------------------------------------------------------------------ simulación de 90 días

def plazo_sorteado(r, prov, atraso):
    z = normal_ih(r)
    u = r()
    extra = ATRASO_EXTRA_MIN + ATRASO_EXTRA_RANGO * r()
    dias = num(prov["plazo_normal_dias"]) + num(atraso) + num(prov["desvio_plazo_dias"]) * z
    if u < (100 - num(prov["pct_entregas_a_tiempo"])) / 100:
        dias += extra
    return max(1, math.floor(dias + 0.5))


def simular(datos, rep_id, prov_id, sup, opc=None):
    opc = opc or {}
    par = datos["parametros"]
    n = int(opc["n"]) if opc.get("n") is not None else int(num(par["simulaciones"]))
    semilla = opc["semilla"] if opc.get("semilla") is not None else int(num(par["semilla"]))
    H = opc["horizonte_dias"] if opc.get("horizonte_dias") is not None else 90
    rep = buscar_repuesto(datos, rep_id)
    prov = buscar_proveedor(datos, prov_id or rep["proveedor_id"])
    tcb, tc90 = num(sup["tc_base"]), num(sup["tc_90"])
    f = 1 + num(sup["venta_pct"]) / 100
    atraso = num(sup["atraso_dias"])
    sigue = bool(sup.get("precio_sigue_dolar"))
    cped, tasa_cap = num(par["costo_pedido_bs"]), num(par["costo_capital_mensual"])

    hist = valores(datos["ventas"][rep_id])
    ult = ultimos(hist, 24)
    pr = pronostico(datos["ventas"][rep_id], rep["tipo_demanda"])
    tasa = pr["unidades_mes"] * f / 30
    sigma = desvio(ult) * f
    plazo_esp = num(prov["plazo_normal_dias"]) + atraso
    stock, camino = num(rep["stock_al_2026_11_10"]), num(rep["en_transito_al_2026_11_10"])
    pos = stock + camino
    nec = necesidad(tasa, sigma, rep["clase_abc"], plazo_esp, pos)
    # A es la cantidad de «¿Qué tengo que comprar?» (reposicion) con el plazo de este proveedor más el atraso.
    vd_r = venta_diaria_repo(datos, rep_id, opc["hoy"] if opc.get("hoy") is not None else datos["corte"]) * f
    q_a = cantidad_repo(par, vd_r, plazo_esp, pos)
    q_b = q_a + techo(30 * vd_r)
    q_c = q_a + techo(60 * vd_r)
    mitad = (q_c + 1) // 2
    cant = {"A": [q_a, 0], "B": [q_b, 0], "C": [q_c, 0], "D": [mitad, q_c - mitad]}
    cp = costo_puesto(rep, prov, tcb)
    cu = cp["total_usd"]
    precio = num(rep["precio_venta_bs"])
    dia_camino = math.floor(num(rep["plazo_normal_dias"]) / 2)
    s90 = volatilidad_diaria(datos["tc"]["serie"]) * math.sqrt(90)
    n_meses = math.ceil(H / 30)

    acum = {L: {"gan": [], "sum_gan": 0.0, "perd": 0.0, "quiebres": 0, "cap": 0.0, "gana": 0} for L in ALTERNATIVAS}
    r = mulberry32(semilla)
    meses = [0.0] * n_meses
    for _ in range(n):
        for m in range(n_meses):
            meses[m] = ult[math.floor(r() * len(ult))] * f
        zd = normal_ih(r)
        p1 = plazo_sorteado(r, prov, atraso)
        p2 = plazo_sorteado(r, prov, atraso)
        tc_fin = tc90 * exp_serie(s90 * zd - s90 * s90 / 2)
        tc30 = tcb + (tc_fin - tcb) * 30 / H
        mejor_gan, mejor_alt = 0.0, -1
        for a, L in enumerate(ALTERNATIVAS):
            q1, q2 = cant[L]
            c1, c2 = cu * tcb, cu * tc30
            viejo, nuevo, vend_nuevo, perd, ingreso, cap_sum = stock, 0.0, 0.0, 0.0, 0.0, 0.0
            for d in range(H):
                if d == dia_camino:
                    viejo += camino
                if d == p1:
                    nuevo += q1
                if q2 > 0 and d == 30 + p2:
                    nuevo += q2
                mi = min(math.floor(d / 30), n_meses - 1)
                dem = meses[mi] / 30
                vv = min(viejo, dem)
                viejo -= vv
                resto = dem - vv
                vn = min(nuevo, resto)
                nuevo -= vn
                vend_nuevo += vn
                resto -= vn
                perd += resto
                precio_dia = precio * (tcb + (tc_fin - tcb) * d / H) / tcb if sigue else precio
                ingreso += (vv + vn) * precio_dia
                pagado2 = q2 > 0 and d >= 30
                if vend_nuevo <= q1:
                    cap = (q1 - vend_nuevo) * c1 + (q2 * c2 if pagado2 else 0)
                else:
                    cap = (q1 + q2 - vend_nuevo) * c2
                cap_sum += cap
            pedidos = (1 if q1 > 0 else 0) + (1 if q2 > 0 else 0)
            residual = (q1 + q2 - vend_nuevo) * cu * tc_fin
            gan = ingreso - (q1 * c1 + q2 * c2) - cped * pedidos - cap_sum * tasa_cap / 30 + residual
            ac = acum[L]
            ac["gan"].append(gan)
            ac["sum_gan"] += gan
            ac["perd"] += perd
            if perd > 1e-6:
                ac["quiebres"] += 1
            ac["cap"] += cap_sum / H
            if mejor_alt < 0 or gan > mejor_gan:
                mejor_gan, mejor_alt = gan, a
        acum[ALTERNATIVAS[mejor_alt]]["gana"] += 1

    puntajes = repartir_cien([acum[L]["gana"] for L in ALTERNATIVAS], n)
    res = {}
    mejor = "A"
    for a, L in enumerate(ALTERNATIVAS):
        ac = acum[L]
        q = cant[L][0] + cant[L][1]
        nped = (1 if cant[L][0] > 0 else 0) + (1 if cant[L][1] > 0 else 0)
        orden = sorted(ac["gan"])
        capital = ac["cap"] / n if n else 0
        res[L] = {
            "cantidad": q, "cantidad_hoy": cant[L][0], "cantidad_30_dias": cant[L][1], "pedidos": nped,
            "costo": {"fabrica_bs": redondear(cp["fabrica_bs"] * q, 2), "flete_bs": redondear(cp["flete_bs"] * q, 2),
                      "gastos_bs": redondear(cp["gastos_bs"] * q, 2), "total_bs": redondear(cp["total_bs"] * q, 2),
                      "pedidos_bs": cped * nped, "flete_incluido": cp["flete_incluido"]},
            "margen_dias": redondear((pos + q - tasa * plazo_esp) / tasa, 0) if tasa > 0 else None,
            "riesgo_quiebre": redondear(100 * ac["quiebres"] / n, 0) if n else 0,
            "unidades_perdidas": ac["perd"] / n if n else 0,
            "capital_inmovilizado_bs": capital,
            "dias_venta_capital": redondear(capital / (tasa * cu * tcb), 0) if tasa > 0 and cu > 0 else None,
            "ganancia_media_bs": ac["sum_gan"] / n if n else 0,
            "ganancia_p10_bs": orden[math.floor(0.1 * (n - 1))] if n else 0,
            "futuros_ganados": ac["gana"],
            "puntaje": puntajes[a],
        }
        if ac["gana"] > acum[mejor]["gana"]:
            mejor = L
    res["mejor"] = mejor
    res["info"] = {"metodo": pr["metodo"], "unidades_mes": pr["unidades_mes"], "venta_dia": tasa,
                   "plazo_esperado": plazo_esp, "reserva": nec["reserva"], "stock": stock, "en_camino": camino,
                   "costo_unitario_bs": cp["total_bs"], "precio_bs": precio, "volatilidad_90": s90, "n": n,
                   "semilla": semilla}
    return res


def repartir_cien(cuentas, n):
    if not n:
        return [0 for _ in cuentas]
    crudo = [100 * c / n for c in cuentas]
    base = [math.floor(x + EPS) for x in crudo]
    falta = 100 - sum(base)
    idx = sorted(range(len(crudo)), key=lambda i: (-(crudo[i] - base[i]), i))
    for k in range(min(falta, len(idx))):
        base[idx[k]] += 1
    return base


def _opc_analisis(opc):
    opc = opc or {}
    return {"n": opc.get("n", N_ANALISIS), "semilla": opc.get("semilla"), "horizonte_dias": opc.get("horizonte_dias"), "hoy": opc.get("hoy")}


# ------------------------------------------------------------------ dólar de quiebre y sensibilidad

def quiebre_dolar(datos, rep_id, prov_id, sup, opc=None):
    o = _opc_analisis(opc)
    memo = {}

    def mejor_en(k):
        if k not in memo:
            memo[k] = simular(datos, rep_id, prov_id, dict(sup, tc_90=(900 + 5 * k) / 100), o)["mejor"]
        return memo[k]

    antes, al_final = mejor_en(0), mejor_en(QUIEBRE_PASOS)
    if antes == al_final:
        return None
    lo, hi, despues = 0, QUIEBRE_PASOS, al_final
    while hi - lo > 1:
        mid = (lo + hi) // 2
        m = mejor_en(mid)
        if m == antes:
            lo = mid
        else:
            hi, despues = mid, m
    return {"valor": (900 + 5 * hi) / 100, "antes": antes, "despues": despues}


def sensibilidad(datos, rep_id, prov_id, sup, opc=None):
    o = _opc_analisis(opc)
    alt = simular(datos, rep_id, prov_id, sup, o)["mejor"]
    casos = [("dolar", "tc_90", 9, 15), ("venta", "venta_pct", -30, 30), ("atraso", "atraso_dias", 0, 30)]
    filas = []
    for i, (nombre, clave, minimo, maximo) in enumerate(casos):
        de = simular(datos, rep_id, prov_id, dict(sup, **{clave: minimo}), o)[alt]["ganancia_media_bs"]
        a = simular(datos, rep_id, prov_id, dict(sup, **{clave: maximo}), o)[alt]["ganancia_media_bs"]
        filas.append((i, {"supuesto": nombre, "rango_bs": abs(a - de), "de": de, "a": a, "alternativa": alt}))
    filas.sort(key=lambda x: (-x[1]["rango_bs"], x[0]))
    return [f for _, f in filas]


# ------------------------------------------------------------------ alertas y presupuesto

def dato_valido(x):
    """Número finito y no negativo, o None. Un dato vacío no se convierte en cero (criterio de HU-09)."""
    if x is None or (isinstance(x, str) and x.strip() == ""):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if v != v or v in (float("inf"), float("-inf")) or v < 0:
        return None
    return v


def alertas(datos, tc):
    """Lógica única de alertas (SCRUM-66 unida con HU-09).

    Estados: 0 «Pedir ya» (stock + en camino en o bajo el punto de pedido), 1 «Vigilar» (llega al punto de pedido
    antes de que el proveedor pueda entregar), 2 «Cubierto», 3 «Sin datos» (falta stock, plazo o historial de venta;
    no se rellena con cero). Demanda durante la entrega = venta diaria pronosticada × plazo, sin redondear antes de
    comparar. Faltante previsto = max(0, demanda durante la entrega − (stock + en camino)); la igualdad no es faltante.
    """
    filas = []
    for rep in datos["repuestos"]:
        prov = next((p for p in datos["proveedores"] if p["proveedor_id"] == rep.get("proveedor_id")), None)
        ventas = datos["ventas"].get(rep["repuesto_id"]) or []
        stock, camino = dato_valido(rep.get("stock_al_2026_11_10")), dato_valido(rep.get("en_transito_al_2026_11_10"))
        s, S = dato_valido(rep.get("punto_pedido_s")), dato_valido(rep.get("nivel_maximo_S"))
        plazo = dato_valido(prov.get("plazo_normal_dias")) if prov else None
        motivos = []
        if stock is None or camino is None:
            motivos.append("STOCK_FALTANTE")
        if plazo is None:
            motivos.append("PLAZO_FALTANTE")
        if len(ventas) == 0 or any(dato_valido(v[1]) is None for v in ventas):
            motivos.append("DEMANDA_FALTANTE")
        if s is None or S is None:
            motivos.append("REGLA_FALTANTE")
        base = {"id": rep["repuesto_id"], "clase": rep["clase_abc"], "tipo_demanda": rep["tipo_demanda"],
                "proveedor_id": rep["proveedor_id"]}
        if motivos:
            base.update({"est": 3, "etiqueta": ETIQUETAS[3], "motivos": motivos, "stock": stock, "en_camino": camino,
                         "punto_pedido": s, "nivel_maximo": S, "plazo": plazo, "margen_dias": None,
                         "demanda_entrega": None, "faltante_previsto": None, "cantidad_sugerida": 0,
                         "costo_bs": None, "venta_mes": None, "_m": None, "_f": 0})
            filas.append(base)
            continue
        pr = pronostico(ventas, rep["tipo_demanda"])
        tasa = pr["unidades_mes"] / 30
        pos = stock + camino
        demanda = tasa * plazo
        faltante = demanda - pos if demanda > pos else 0
        margen = (pos - s) / tasa if tasa > 0 else None
        est = 0 if pos <= s else (1 if margen is not None and margen < plazo else 2)
        cantidad = max(math.floor(S - pos + 0.5), 0)
        if est < 2:
            cantidad = max(cantidad, 1)
        cp = costo_puesto(rep, prov, tc)
        base.update({
            "est": est, "etiqueta": ETIQUETAS[est], "motivos": [], "stock": stock, "en_camino": camino,
            "punto_pedido": s, "nivel_maximo": S, "plazo": plazo,
            "margen_dias": None if margen is None else math.floor(margen + EPS),
            "demanda_entrega": demanda, "faltante_previsto": faltante,
            "cantidad_sugerida": cantidad, "costo_bs": redondear(cantidad * cp["total_bs"], 2),
            "venta_mes": pr["unidades_mes"], "_m": margen, "_f": faltante})
        filas.append(base)
    filas.sort(key=lambda x: (x["est"], -x["_f"], x["_m"] is None, x["_m"] if x["_m"] is not None else 0, x["id"]))
    for x in filas:
        del x["_m"]
        del x["_f"]
    return filas


# ------------------------------------------------------------------ reposición «pide antes del…» (ver motor.js: reposicion)

REPO_ESTADOS = ["pedir_ya", "pronto", "bien", "sin_ventas", "sin_datos"]
REPO_ETIQUETAS = {"pedir_ya": "Pedir ya", "pronto": "Pronto", "bien": "Bien", "sin_ventas": "Sin ventas", "sin_datos": "Sin datos"}
MESES_TXT = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
             "noviembre", "diciembre"]


def dias_desde_civil(y, m, d):
    y -= 1 if m <= 2 else 0
    era = y // 400
    yoe = y - era * 400
    mp = (m + 9) % 12
    doy = (153 * mp + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_desde_dias(z):
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return yoe + era * 400 + (1 if m <= 2 else 0), m, d


def fecha_mas(iso, n):
    y, m, d = civil_desde_dias(dias_desde_civil(int(iso[:4]), int(iso[5:7]), int(iso[8:10])) + n)
    return f"{y}-{m:02d}-{d:02d}"


def _fecha_txt(iso, hoy):
    return f"{int(iso[8:10])} de {MESES_TXT[int(iso[5:7]) - 1]}" + (f" de {iso[:4]}" if iso[:4] != hoy[:4] else "")


def _num_txt(x):
    return str(int(x)) if float(x) == int(x) else repr(float(x))


def _parametro_repo(p, k):
    v = None if p is None else p.get(k)
    try:
        f = float(v)
    except (TypeError, ValueError):
        f = float("nan")
    if v is None or f != f or f in (float("inf"), float("-inf")) or f < 0:
        raise ValueError(f"Falta el parámetro {k} en datos.parametros")
    return f


def _alcanza_txt(posicion, dias):
    if posicion <= 0:
        return "no tienes stock"
    s = math.floor(dias / 7 + EPS)
    return "lo que tienes alcanza para " + ("menos de una semana" if s < 1 else "1 semana" if s == 1 else f"{s} semanas")


def cantidad_repo(p, vd, plazo, pos):
    """Lo que reposicion pediría con este plazo: 0 si todavía no hace falta, si no al menos 1 (ver motor.js)."""
    if not vd > 0:
        return 0
    reserva = _parametro_repo(p, "reserva_dias")
    dp = pos / vd - (plazo + reserva)
    if dp > _parametro_repo(p, "umbral_pronto_dias") + EPS:
        return 0
    return max(techo(vd * (plazo + reserva + _parametro_repo(p, "cobertura_dias") + max(dp, 0)) - pos), 1)


def venta_diaria_repo(datos, rep_id, hoy):
    for x in reposicion(datos, 1, hoy):
        if x["id"] == rep_id:
            return x["venta_diaria"] or 0
    return 0


def reposicion(datos, tc, hoy):
    """Regla «pide antes del…» por repuesto (ver motor.js: reposicion)."""
    hoy = str(hoy)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", hoy):
        raise ValueError("La fecha de hoy va como AAAA-MM-DD")
    p = datos.get("parametros")
    reserva = _parametro_repo(p, "reserva_dias")
    cobertura = _parametro_repo(p, "cobertura_dias")
    umbral = _parametro_repo(p, "umbral_pronto_dias")
    indice = temporadas(datos)["total"]["indice"]
    reg = {}
    for v in datos.get("ventas_registradas") or []:
        u, mes = dato_valido(v[2]), str(v[0])
        if u is None or not re.fullmatch(r"\d{4}-\d{2}", mes):
            continue
        r = reg.setdefault(v[1], {})
        r[mes] = r.get(mes, 0) + u
    filas = []
    for rep in datos["repuestos"]:
        rid = rep["repuesto_id"]
        prov = next((q for q in datos["proveedores"] if q["proveedor_id"] == rep["proveedor_id"]), None)
        stock, camino = dato_valido(rep.get("stock_al_2026_11_10")), dato_valido(rep.get("en_transito_al_2026_11_10"))
        plazo = dato_valido(prov["plazo_normal_dias"]) if prov else None
        serie = datos["ventas"].get(rid) or []
        fin = str(serie[-1][0]) if serie else hoy[:7]
        desde = mes_menos(fin, 11)
        u12 = 0
        for m, x in serie:
            u = dato_valido(x)
            if u is not None and str(m) >= desde:
                u12 += u
        registradas = 0
        for m in sorted(reg.get(rid, {})):
            if m >= desde:
                registradas += reg[rid][m]
        u12 += registradas
        motivos = []
        if stock is None or camino is None:
            motivos.append("STOCK_FALTANTE")
        if plazo is None or plazo <= 0:
            motivos.append("PLAZO_FALTANTE")
        base = {"id": rid, "proveedor_id": rep["proveedor_id"], "stock": stock, "en_camino": camino,
                "posicion": None if motivos else stock + camino, "plazo": plazo, "unidades_12m": u12,
                "registradas_12m": registradas, "desde_mes": desde}
        vacio = {"venta_diaria": None, "indice_temporada": None, "dias_que_alcanza": None, "semanas_que_alcanza": None,
                 "dias_para_pedir": None, "fecha_limite": None, "cantidad_sugerida": 0, "costo_bs": 0}
        if motivos:
            texto = ("Faltan datos para decidir: " + ("el stock" if "STOCK_FALTANTE" in motivos else "") +
                     (" y " if len(motivos) == 2 else "") + ("el plazo del proveedor" if "PLAZO_FALTANTE" in motivos else "") + ".")
            filas.append({**base, **vacio, "estado": "sin_datos", "motivos": motivos, "texto": texto})
            continue
        if not u12 > 0:
            filas.append({**base, **vacio, "estado": "sin_ventas", "motivos": [],
                          "texto": "No se vendió en los últimos 12 meses: no hace falta pedir."})
            continue
        suma, k = 0, 0
        while k < plazo:
            ix = indice[int(fecha_mas(hoy, k)[5:7]) - 1]
            suma += 1 if ix is None else ix
            k += 1
        factor = suma / plazo
        vd = u12 / 365 * factor
        pos = stock + camino
        dq = pos / vd
        dp = dq - (plazo + reserva)
        estado = "pedir_ya" if dp <= EPS else "pronto" if dp <= umbral + EPS else "bien"
        fecha = fecha_mas(hoy, max(0, math.floor(dp + EPS)))
        # Se pide el día de la fecha límite: para entonces se habrá vendido vd · dp de lo que hay hoy.
        cantidad = cantidad_repo(p, vd, plazo, pos)
        cp = costo_puesto(rep, prov, tc)["total_bs"]
        texto = (("Pide ya: " if estado == "pedir_ya" else f"Pide antes del {_fecha_txt(fecha, hoy)}: ") +
                 _alcanza_txt(pos, dq) + f" y el proveedor tarda {_num_txt(plazo)} días.")
        filas.append({**base, "estado": estado, "motivos": [], "venta_diaria": vd, "indice_temporada": factor,
                      "dias_que_alcanza": dq, "semanas_que_alcanza": dq / 7, "dias_para_pedir": dp, "fecha_limite": fecha,
                      "cantidad_sugerida": cantidad, "costo_bs": redondear(cantidad * cp, 2), "texto": texto})
    for x in filas:
        x["orden"] = REPO_ESTADOS.index(x["estado"])
        x["etiqueta"] = REPO_ETIQUETAS[x["estado"]]
    filas.sort(key=lambda x: (x["orden"], x["dias_para_pedir"] is None,
                              x["dias_para_pedir"] if x["dias_para_pedir"] is not None else 0, x["id"]))
    return filas


def plan_presupuesto(filas_reposicion, presupuesto):
    """Plan sobre las filas de reposicion, por estado y fecha límite (ver motor.js: planPresupuesto)."""
    presupuesto = num(presupuesto)
    filas = [dict(x) for x in filas_reposicion if x["cantidad_sugerida"] > 0]
    filas.sort(key=lambda x: (x["orden"], x["fecha_limite"], x["id"]))
    acum, sigue = 0, True
    for x in filas:
        acum = redondear(acum + x["costo_bs"], 2)
        sigue = sigue and acum <= presupuesto + EPS
        x["acumulado_bs"] = acum
        x["alcanza"] = sigue
    return filas


# ------------------------------------------------------------------ almacén (ver motor.js: almacen, Piezta 3B)

MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
SEMANAS_BARRA = 52
TEMPORADA_ALTA = 1.1


def miles_txt(x):
    n = int(redondear(abs(x), 0))
    return ("−" if x < 0 and n != 0 else "") + f"{n:,}".replace(",", ".")


def _plural(n, uno, varios):
    return uno if n == 1 else varios


def dias_entre(desde, hasta):
    a = [int(x) for x in desde.split("-")]
    b = [int(x) for x in hasta.split("-")]
    return dias_desde_civil(*b) - dias_desde_civil(*a)


def almacen(datos, tc, hoy):
    """Cifras y frases de «¿Qué tengo en el almacén?» (ver motor.js: almacen)."""
    filas = reposicion(datos, tc, hoy)
    prov = {p["proveedor_id"]: p for p in datos["proveedores"]}
    rep = {r["repuesto_id"]: r for r in datos["repuestos"]}
    piezas, camino, valor, parado = 0, 0, 0, 0
    cuenta = {"pedir_ya": 0, "pronto": 0, "bien": 0, "sin_ventas": 0, "sin_datos": 0}
    for f in filas:
        cuenta[f["estado"]] += 1
        if f["stock"] is not None:
            piezas += f["stock"]
        if f["en_camino"] is not None:
            camino += f["en_camino"]
        p = prov.get(rep[f["id"]]["proveedor_id"])
        if f["stock"] is not None and p:
            v = f["stock"] * costo_puesto(rep[f["id"]], p, tc)["total_bs"]
            valor += v
            if f["estado"] == "sin_ventas":
                parado += v
    valor, parado = redondear(valor, 2), redondear(parado, 2)
    k = cuenta["pedir_ya"]
    resumen = {
        "piezas": piezas, "en_camino": camino, "valor_bs": valor, "pedir_ya": k, "pronto": cuenta["pronto"],
        "bien": cuenta["bien"], "sin_ventas": cuenta["sin_ventas"], "sin_datos": cuenta["sin_datos"],
        "frase": f"Tienes {miles_txt(piezas)} {_plural(piezas, 'pieza guardada', 'piezas guardadas')} y {miles_txt(camino)} en camino.",
        "frase_valor": f"{_plural(piezas, 'Vale', 'Valen')} Bs {miles_txt(valor)}.",
        "frase_estado": (f"{k} " + _plural(k, "repuesto hay que pedirlo ya.", "repuestos hay que pedirlos ya.")) if k > 0
                        else "Nada se acaba esta semana.",
    }
    proximos = []
    for f in filas:
        if f["fecha_limite"] is None:
            continue
        dias = dias_entre(hoy, f["fecha_limite"])
        detalle = ("hoy" if f["estado"] == "pedir_ya" else f"en {dias} {_plural(dias, 'día', 'días')}") + \
            f" · el proveedor tarda {_num_txt(f['plazo'])} {_plural(f['plazo'], 'día', 'días')}"
        proximos.append({"id": f["id"], "estado": f["estado"], "etiqueta": f["etiqueta"], "fecha_limite": f["fecha_limite"],
                         "dia": int(f["fecha_limite"][8:10]), "mes": MESES_CORTOS[int(f["fecha_limite"][5:7]) - 1],
                         "anio": int(f["fecha_limite"][:4]), "dias_restantes": dias, "plazo": f["plazo"], "detalle": detalle,
                         "puede_pedir": f["estado"] in ("pedir_ya", "pronto"), "cantidad_sugerida": f["cantidad_sugerida"],
                         "costo_bs": f["costo_bs"], "proveedor_id": f["proveedor_id"], "texto": f["texto"]})
    duracion = []
    for f in filas:
        if f["estado"] == "sin_datos":
            continue
        s = f["semanas_que_alcanza"]
        if s is None:
            stx = "no se vendió en el año"
        elif f["posicion"] <= 0:
            stx = "sin stock"
        elif s < 1:
            stx = "menos de 1 semana"
        elif math.floor(s + EPS) >= SEMANAS_BARRA:
            stx = "más de un año"
        else:
            w = math.floor(s + EPS)
            stx = f"{w} {_plural(w, 'semana', 'semanas')}"
        color = {"pedir_ya": "rojo", "pronto": "ambar", "sin_ventas": "gris"}.get(f["estado"], "verde")
        duracion.append({"id": f["id"], "estado": f["estado"], "semanas": s,
                         "pct_barra": 100 if s is None else redondear(min(s, SEMANAS_BARRA) / SEMANAS_BARRA * 100, 1),
                         "color": color, "hay": f["stock"], "vienen": f["en_camino"],
                         "texto": f"hay {miles_txt(f['stock'])}, " + _plural(f["en_camino"], "viene ", "vienen ") + miles_txt(f["en_camino"]),
                         "semanas_txt": stx})
    duracion.sort(key=lambda x: (x["semanas"] is None, x["semanas"] if x["semanas"] is not None else 0, x["id"]))
    sin_v = [{"id": f["id"], "stock": f["stock"]} for f in filas if f["estado"] == "sin_ventas"]
    n = len(sin_v)
    sin_ventas = {"repuestos": sin_v, "valor_parado_bs": parado,
                  "titulo": f"{n} " + _plural(n, "repuesto no se vendió", "repuestos no se vendieron") + " en todo el año",
                  "frase": "No vuelvas a " + _plural(n, "pedirlo", "pedirlos") + " hasta que un cliente " + _plural(n, "lo busque.", "los busque."),
                  "frase_parado": f"Hay Bs {miles_txt(parado)} parados en " + _plural(n, "él", "ellos") + "."}
    idx = temporadas(datos)["total"]["indice"]
    mes_sig = int(fecha_mas(hoy[:8] + "01", 32)[5:7])
    ix = idx[mes_sig - 1]
    temporada = None
    if ix is not None and ix >= TEMPORADA_ALTA - EPS:
        pct = redondear((ix - 1) * 100, 0)
        temporada = {"mes": mes_sig, "indice": ix, "pct": pct,
                     "texto": f"Se viene temporada alta: en {MESES_TXT[mes_sig - 1]} se vende un {_num_txt(pct)} % más que un mes normal. "
                              "Revisa tus pedidos antes de que empiece."}
    return {"hoy": hoy, "filas": filas, "resumen": resumen, "proximos": proximos, "duracion": duracion,
            "sin_ventas": sin_ventas, "temporada": temporada}


def _sin_ficticio(s):
    return str(s).replace(" (ficticio)", "", 1)


def _dos_decimales(x):
    return f"{redondear(num(x), 2):.2f}".replace(".", ",")


def respuestas_menu(datos, tc, hoy):
    """Frase-respuesta de cada pregunta del menú (ver motor.js: respuestasMenu, Piezta fase 4)."""
    tc = num(tc)
    nom = {c["repuesto_id"]: c["nombre"] for c in ((datos.get("catalogo") or {}).get("repuestos") or [])}
    nombre = lambda i: nom.get(i) or i  # noqa: E731
    t = dashboard(datos, tc, hoy)
    a = almacen(datos, tc, hoy)
    r = a["filas"]
    umbral = _parametro_repo(datos.get("parametros"), "umbral_pronto_dias")
    frase_cv = como_vamos(datos, tc, hoy, "12m")["frase"]   # la misma frase de arriba de la pantalla (fase 5)
    k, p = a["resumen"]["pedir_ya"], a["resumen"]["pronto"]
    if k:
        comprar = f"Hay que pedir ya {k} " + _plural(k, "repuesto", "repuestos") + (f" y pronto {p} más." if p else ".")
    elif p:
        comprar = (f"Nada que pedir hoy; {p} " + _plural(p, "repuesto hay que pedirlo", "repuestos hay que pedirlos") +
                   f" en los próximos {_num_txt(umbral)} días.")
    else:
        comprar = f"Nada que pedir en los próximos {_num_txt(umbral)} días."
    urg = next((f for f in r if f["fecha_limite"] is not None), None)
    cuanto = "Compara proveedores y prueba cuánto pedir antes de comprar."
    if urg:
        lista = comparar_proveedores(datos, urg["id"], tc)
        barato = lista[0]
        rapido = sorted(lista, key=lambda x: (x["plazo_normal_dias"], x["total_bs"], x["proveedor_id"]))[0]
        cuanto = (f"Para {nombre(urg['id'])}, el más barato es {_sin_ficticio(barato['nombre'])} (Bs {miles_txt(barato['total_bs'])} por unidad)" +
                  (f" y también el más rápido ({_num_txt(rapido['plazo_normal_dias'])} días)." if rapido["proveedor_id"] == barato["proveedor_id"]
                   else f" y el más rápido, {_sin_ficticio(rapido['nombre'])} ({_num_txt(rapido['plazo_normal_dias'])} días)."))
    con_venta = sorted((f for f in r if f["unidades_12m"] > 0), key=lambda f: (-f["unidades_12m"], f["id"]))
    if con_venta:
        top = con_venta[0]
        que = (f"Lo que más se vendió en los últimos 12 meses: {nombre(top['id'])}, {miles_txt(top['unidades_12m'])} " +
               _plural(top["unidades_12m"], "unidad", "unidades") + ".")
    else:
        que = "En los últimos 12 meses no hubo ventas."
    cli = t["clientes"][0] if t["clientes"] else None
    quien = (f"Tu mejor cliente es {_sin_ficticio(cli['nombre'])}: {miles_txt(cli['pct_total'])} % de todo lo vendido." if cli
             else "Todavía no hay compras de clientes.")
    return {"como-vamos": frase_cv, "comprar": comprar, "almacen": a["resumen"]["frase"] + " " + a["resumen"]["frase_valor"],
            "cuanto-y-a-quien": cuanto, "que-se-vende": que, "quien-me-compra": quien,
            "cotizar": f"Cotiza con el dólar oficial de hoy, Bs {_dos_decimales(tc)}, y registra cada venta.",
            "como-funciona": "Las técnicas de minería de datos que hay detrás de cada respuesta, con sus cuentas."}


def aviso_venta(cantidad, nombre, fila, hoy):
    """Aviso al vender (ver motor.js: avisoVenta)."""
    q = num(cantidad)
    if fila["estado"] == "pedir_ya":
        ahora = "Ahora hay que pedirlo ya."
    elif fila["estado"] == "pronto":
        ahora = f"Ahora hay que pedirlo antes del {_fecha_txt(fila['fecha_limite'], hoy)}."
    else:
        ahora = fila["texto"]
    return f"Vendiste {_num_txt(q)} {_plural(q, 'unidad', 'unidades')} de {nombre}. {ahora}"


# ------------------------------------------------------------------ proveedores

def comparar_proveedores(datos, rep_id, tc):
    rep = buscar_repuesto(datos, rep_id)
    filas = []
    for p in datos["proveedores"]:
        c = costo_puesto(rep, p, tc)
        filas.append({
            "proveedor_id": p["proveedor_id"], "nombre": p["nombre"], "origen": p["origen"], "incoterm": p["incoterm"],
            "plazo_normal_dias": num(p["plazo_normal_dias"]), "desvio_plazo_dias": num(p["desvio_plazo_dias"]),
            "pct_entregas_a_tiempo": num(p["pct_entregas_a_tiempo"]), "asignado": p["proveedor_id"] == rep["proveedor_id"],
            "fabrica_bs": c["fabrica_bs"], "flete_bs": c["flete_bs"], "gastos_bs": c["gastos_bs"],
            "total_bs": c["total_bs"], "total_usd": c["total_usd"], "flete_incluido": c["flete_incluido"]})
    filas.sort(key=lambda x: (x["total_bs"], not x["asignado"], x["proveedor_id"]))  # a igual costo, el asignado
    return filas


PARECIDO_PCT = 1


def proveedores_parecidos(datos, rep_id, tc):
    """Asistente: los que cuestan menos de PARECIDO_PCT % más que el más barato (ahí deciden plazo y puntualidad)."""
    lista = comparar_proveedores(datos, rep_id, tc)
    mn = lista[0]["total_bs"] if lista else None
    filas = []
    for p in lista:
        d = (p["total_bs"] - mn) / mn * 100 if mn is not None and mn > 0 else None
        filas.append(dict(p, diferencia_pct=None if d is None else redondear(d, 2), casi_igual=d is not None and d < PARECIDO_PCT - EPS))
    par = [p for p in filas if p["casi_igual"]]
    return {"umbral_pct": PARECIDO_PCT, "proveedores": filas, "n_parecidos": len(par),
            "parecidos": [p["proveedor_id"] for p in par], "decide_costo": len(par) <= 1}


def cobertura_repuesto(datos, tc, hoy, rep_id):
    """Asistente: cuánto alcanza un repuesto con y sin lo que viene en camino (fila de reposicion). None si no está."""
    f = next((x for x in reposicion(datos, tc, hoy) if x["id"] == rep_id), None)
    if f is None:
        return None
    vd = f["venta_diaria"]
    sin = f["stock"] / vd if vd is not None and vd > 0 and f["stock"] is not None else None
    return {"id": f["id"], "estado": f["estado"], "etiqueta": f["etiqueta"], "stock": f["stock"], "en_camino": f["en_camino"],
            "posicion": f["posicion"], "venta_diaria": vd, "plazo": f["plazo"], "dias_con_camino": f["dias_que_alcanza"],
            "dias_sin_camino": sin, "semanas_con_camino": f["semanas_que_alcanza"], "semanas_sin_camino": None if sin is None else sin / 7,
            "fecha_limite": f["fecha_limite"], "cantidad_sugerida": f["cantidad_sugerida"], "costo_bs": f["costo_bs"], "texto": f["texto"]}


# ------------------------------------------------------------------ ¿qué hubiera pasado?

def dias_del_mes(anio, mes):
    if mes == 2:
        return 29 if (anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0)) else 28
    return 30 if mes in (4, 6, 9, 11) else 31


def calendario_pasado():
    dias = []
    anio, mes = 2025, 11
    for _ in range(12):
        dm = dias_del_mes(anio, mes)
        for d in range(1, dm + 1):
            dias.append(("%04d-%02d-%02d" % (anio, mes, d), "%04d-%02d" % (anio, mes), dm))
        mes += 1
        if mes > 12:
            mes, anio = 1, anio + 1
    return dias


def tc_del_dia(fecha, tabla, serie):
    if fecha < INICIO_TCO:
        return TC_FIJO
    if fecha in tabla:
        return tabla[fecha]
    v = TC_FIJO
    for f, x in serie:
        if f <= fecha:
            v = num(x)
    return v


def pasado(datos, politica):
    if politica not in ("lo_justo", "cubrir_60", "dos_pedidos"):
        raise ValueError("Política desconocida: " + politica)
    par = datos["parametros"]
    cped, tasa_cap = num(par["costo_pedido_bs"]), num(par["costo_capital_mensual"])
    dias = calendario_pasado()
    nd = len(dias)
    serie = datos["tc"]["serie"]
    tabla = {f: num(x) for f, x in serie}
    tcs = [tc_del_dia(x[0], tabla, serie) for x in dias]
    total = {"politica": politica, "ventas_perdidas": 0.0, "ventas_atendidas": 0.0, "capital_promedio_bs": 0.0,
             "pedidos": 0, "ganancia_bs": 0.0, "ordenes": []}

    for rep in datos["repuestos"]:
        prov = buscar_proveedor(datos, rep["proveedor_id"])
        plazo = num(prov["plazo_normal_dias"])
        plazo_i = int(plazo)
        cu = costo_puesto(rep, prov, 1)["total_usd"]
        precio, tc_ref = num(rep["precio_venta_bs"]), num(rep["tc_referencia_bs_por_usd"])
        ventas = datos["ventas"][rep["repuesto_id"]]
        por_mes = {m: num(u) for m, u in ventas}
        stock = num(rep["nivel_maximo_S"])
        llegadas, programadas = [], []
        st = {"compras": 0.0, "pedidos": 0}
        ingreso = cap_sum = perdidas = atendidas = 0.0
        valor_inicial = stock * cu * tcs[0]

        def pedir(idx, q):
            st["compras"] += q * cu * tcs[idx]
            st["pedidos"] += 1
            llegadas.append((idx + plazo_i, q))
            total["ordenes"].append({"repuesto_id": rep["repuesto_id"], "fecha": dias[idx][0], "cantidad": q,
                                     "tc": tcs[idx]})

        for di in range(nd):
            fecha, mes_actual, dm = dias[di]
            for dia_l, q in llegadas:
                if dia_l == di:
                    stock += q
            for dia_p, q in programadas:
                if dia_p == di:
                    pedir(di, q)
            if fecha[8:] == "01":
                hist = [v for v in ventas if v[0] < mes_actual]
                pr = pronostico(hist, rep["tipo_demanda"])
                tasa = pr["unidades_mes"] / 30
                sigma = desvio(ultimos(valores(hist), 24))
                pos = stock
                for dia_l, q in llegadas:
                    if dia_l > di:
                        pos += q
                for dia_p, q in programadas:
                    if dia_p > di:
                        pos += q
                qa = necesidad(tasa, sigma, rep["clase_abc"], plazo, pos)["cantidad"]
                if qa > 0:
                    if politica == "lo_justo":
                        pedir(di, qa)
                    else:
                        qc = qa + techo(60 * tasa)
                        if politica == "cubrir_60":
                            pedir(di, qc)
                        else:
                            q1 = (qc + 1) // 2
                            q2 = qc - q1
                            pedir(di, q1)
                            if q2 > 0 and di + 30 < nd:
                                programadas.append((di + 30, q2))
            dem = por_mes.get(mes_actual, 0) / dm
            vend = min(stock, dem)
            stock -= vend
            perdidas += dem - vend
            atendidas += vend
            ingreso += vend * precio * tcs[di] / tc_ref
            cap_sum += stock * cu * tcs[di]
        en_camino = 0
        for dia_l, q in llegadas:
            if dia_l >= nd:
                en_camino += q
        valor_final = (stock + en_camino) * cu * tcs[nd - 1]
        total["ventas_perdidas"] += perdidas
        total["ventas_atendidas"] += atendidas
        total["capital_promedio_bs"] += cap_sum / nd
        total["pedidos"] += st["pedidos"]
        total["ganancia_bs"] += (ingreso - st["compras"] - cped * st["pedidos"] - cap_sum * tasa_cap / 30
                                 + valor_final - valor_inicial)
    return total


# ------------------------------------------------------------------ temporadas (SCRUM-75)

def perfil_mensual(serie):
    """Venta promedio por mes del año (ver motor.js: perfilMensual). Un mes no válido no entra a su promedio."""
    suma, obs = [0] * 12, [0] * 12
    for mes, u in serie:
        u = dato_valido(u)
        if u is None:
            continue
        try:
            m = int(str(mes)[5:7]) - 1
        except ValueError:
            continue
        if not 0 <= m < 12:
            continue
        suma[m] += u
        obs[m] += 1
    prom, acum, con_dato = [], 0, 0
    for i in range(12):
        prom.append(suma[i] / obs[i] if obs[i] else None)
        if obs[i]:
            acum += prom[i]
            con_dato += 1
    media = acum / con_dato if con_dato else None
    indice, fuertes, pico, flojo = [], [], None, None
    for i in range(12):
        indice.append(None if prom[i] is None or not media else prom[i] / media)
        if prom[i] is None:
            continue
        if media is not None and prom[i] > media + EPS:
            fuertes.append(i + 1)
        if pico is None or prom[i] > prom[pico - 1] + EPS:
            pico = i + 1
        if flojo is None or prom[i] < prom[flojo - 1] - EPS:
            flojo = i + 1
    return {"promedio_mes": prom, "observaciones": obs, "media": media, "indice": indice,
            "meses_fuertes": fuertes, "mes_pico": pico, "mes_flojo": flojo}


def temporadas(datos):
    por_mes, claves, repuestos = {}, [], []
    for r in datos["repuestos"]:
        rid = r["repuesto_id"]
        serie = datos["ventas"].get(rid, [])
        for mes, u in serie:
            u = dato_valido(u)
            if u is None:
                continue
            if mes not in por_mes:
                por_mes[mes] = 0
                claves.append(mes)
            por_mes[mes] += u
        p = perfil_mensual(serie)
        p["id"] = rid
        repuestos.append(p)
    claves.sort()
    return {"repuestos": repuestos, "total": perfil_mensual([[k, por_mes[k]] for k in claves])}


# ------------------------------------------------------------------ cotización (SCRUM-72)

TRAMOS_EJEMPLO = [{"desde": 10, "pct": 5}, {"desde": 50, "pct": 10}]


def cotizar(datos, rep_id, cantidad, tc, tramos=None):
    """Precio de una cantidad con descuento por volumen (ver motor.js: cotizar)."""
    rep = buscar_repuesto(datos, rep_id)
    try:
        q = float(cantidad)
    except (TypeError, ValueError):
        q = float("nan")
    if q != q or q in (float("inf"), float("-inf")) or q < 1 or math.floor(q) != q:
        raise ValueError("La cantidad debe ser un número entero de 1 o más")
    q = int(q)
    tc = num(tc)
    if tc != tc or tc in (float("inf"), float("-inf")) or tc <= 0:
        raise ValueError("El dólar debe ser un número mayor que cero")
    t = sorted(tramos or TRAMOS_EJEMPLO, key=lambda x: x["desde"])
    prov = buscar_proveedor(datos, rep["proveedor_id"])
    costo = costo_puesto(rep, prov, tc)["total_bs"]
    lista = redondear(num(rep["precio_venta_usd"]) * tc, 2)
    pct, siguiente = 0, None
    for x in t:
        if q >= x["desde"]:
            pct = x["pct"]
        elif siguiente is None:
            siguiente = {"desde": x["desde"], "pct": x["pct"], "faltan": x["desde"] - q}
    max_pct = max(0, (1 - costo / lista) * 100) if lista > 0 else 0
    tope = pct > max_pct + EPS
    unitario = costo if tope else redondear(lista * (1 - pct / 100), 2)
    subtotal, total = redondear(lista * q, 2), redondear(unitario * q, 2)
    stock = dato_valido(rep.get("stock_al_2026_11_10"))
    en_stock = None if stock is None else min(stock, q)
    return {
        "id": rep["repuesto_id"], "cantidad": q, "tc": tc, "precio_lista_bs": lista, "costo_puesto_bs": costo,
        "pct_tramo": pct, "pct_aplicado": redondear(max_pct, 2) if tope else pct, "tope": tope,
        "precio_unitario_bs": unitario, "subtotal_bs": subtotal, "descuento_bs": redondear(subtotal - total, 2),
        "total_bs": total, "siguiente_tramo": siguiente, "stock": stock, "en_stock": en_stock,
        "por_pedir": None if en_stock is None else q - en_stock, "plazo_dias": num(prov["plazo_normal_dias"])}


# ------------------------------------------------------------------ clientes (SCRUM-76)

def tablero_clientes(datos, tc, hoy=None):
    """Tablero de clientes SINTÉTICOS (ver motor.js: tableroClientes). Con hoy, sin las compras del mes en curso."""
    tc = num(tc)
    mes_hoy = str(hoy)[:7] if hoy else None
    temporada = temporadas(datos)["total"]["meses_fuertes"]
    en_temp = set(temporada)
    precio = {r["repuesto_id"]: redondear(num(r["precio_venta_usd"]) * tc, 2) for r in datos["repuestos"]}
    C, orden = {}, []
    for c in datos["clientes"]["lista"]:
        C[c["cliente_id"]] = {"id": c["cliente_id"], "nombre": c["nombre"], "tipo": c["tipo"], "zona": c["zona"],
                              "unidades": 0, "monto_bs": 0, "unid_temp": 0, "unid_fuera": 0,
                              "monto_temp_bs": 0, "monto_fuera_bs": 0, "_rep": {}}
        orden.append(c["cliente_id"])
    total = {"unidades": 0, "monto_bs": 0, "monto_temp_bs": 0, "monto_fuera_bs": 0}
    for mes, rep, cli, u in datos["clientes"]["ventas"]:
        c, u = C.get(cli), dato_valido(u)
        if c is None or u is None or rep not in precio or (mes_hoy is not None and str(mes) >= mes_hoy):
            continue
        monto = u * precio[rep]
        try:
            t = int(str(mes)[5:7]) in en_temp
        except ValueError:
            t = False
        c["unidades"] += u
        c["monto_bs"] += monto
        if t:
            c["unid_temp"] += u
            c["monto_temp_bs"] += monto
            total["monto_temp_bs"] += monto
        else:
            c["unid_fuera"] += u
            c["monto_fuera_bs"] += monto
            total["monto_fuera_bs"] += monto
        c["_rep"][rep] = c["_rep"].get(rep, 0) + u
        total["unidades"] += u
        total["monto_bs"] += monto
    lista = []
    for cid in orden:
        c = C[cid]
        c["pct_temp"] = c["monto_temp_bs"] / c["monto_bs"] * 100 if c["monto_bs"] > 0 else None
        c["pct_total"] = c["monto_bs"] / total["monto_bs"] * 100 if total["monto_bs"] > 0 else None
        c["top"] = [{"id": r, "unidades": n} for r, n in sorted(c["_rep"].items(), key=lambda x: (-x[1], x[0]))][:3]
        del c["_rep"]
        lista.append(c)
    lista.sort(key=lambda c: (-c["monto_bs"], c["id"]))
    tipos, orden_tipos = {}, []
    for c in lista:
        if c["tipo"] not in tipos:
            tipos[c["tipo"]] = {"tipo": c["tipo"], "clientes": 0, "monto_bs": 0, "monto_temp_bs": 0}
            orden_tipos.append(c["tipo"])
        tipos[c["tipo"]]["clientes"] += 1
        tipos[c["tipo"]]["monto_bs"] += c["monto_bs"]
        tipos[c["tipo"]]["monto_temp_bs"] += c["monto_temp_bs"]
    por_tipo = sorted((tipos[t] for t in orden_tipos), key=lambda x: (-x["monto_bs"], x["tipo"]))
    return {"temporada": temporada, "clientes": lista, "por_tipo": por_tipo, "total": total}


# ------------------------------------------------------------------ dashboard (SCRUM-79)

def mes_menos(mes, k):
    a, m = int(str(mes)[:4]), int(str(mes)[5:7]) - 1 - k
    a += m // 12
    m %= 12
    return f"{a}-{m + 1:02d}"


def trimestre(mes):
    return f"{str(mes)[:4]}-T{(int(str(mes)[5:7]) - 1) // 3 + 1}"


def filas_venta(datos, tc):
    """Compras por cliente válidas, a precio de lista con el dólar de hoy (ver motor.js: filasVenta)."""
    import re
    precio = {r["repuesto_id"]: redondear(num(r["precio_venta_usd"]) * tc, 2) for r in datos["repuestos"]}
    cli = {c["cliente_id"] for c in datos["clientes"]["lista"]}
    filas = []
    for v in datos["clientes"]["ventas"]:
        u, mes = dato_valido(v[3]), str(v[0])
        if u is None or v[1] not in precio or v[2] not in cli or not re.fullmatch(r"\d{4}-\d{2}", mes):
            continue
        filas.append({"mes": mes, "rep": v[1], "cli": v[2], "u": u, "bs": u * precio[v[1]]})
    return filas


def dashboard(datos, tc, hoy=None):
    """Dashboard de ventas (ver motor.js: dashboard). Todo sale de las compras por cliente. Con hoy, las ventas del mes
    en curso quedan aparte (en_curso) y todo lo demás sale de los meses completos."""
    tc = num(tc)
    nombre = {c["cliente_id"]: c["nombre"] for c in datos["clientes"]["lista"]}
    mes_hoy = str(hoy)[:7] if hoy else None
    en_curso, filas = None, []
    for f in filas_venta(datos, tc):
        if mes_hoy is None or f["mes"] < mes_hoy:
            filas.append(f)
            continue
        if en_curso is None:
            en_curso = {"mes": mes_hoy, "unidades": 0, "monto_bs": 0}
        en_curso["unidades"] += f["u"]
        en_curso["monto_bs"] += f["bs"]
    total = {"unidades": 0, "monto_bs": 0}
    if not filas:
        return {"meses": [], "demanda_mes": [], "por_anio": [], "total": total, "repuestos": [], "clientes": [],
                "trimestres": [], "ultimo_mes": None, "ult12_bs": 0, "prev12_bs": 0, "top5_pct": None, "en_curso": en_curso}
    meses = sorted(f["mes"] for f in filas)
    desde, ultimo = meses[0], meses[-1]
    lista, k = [], 0
    while True:
        m = mes_menos(ultimo, k)
        lista.insert(0, m)
        if m == desde:
            break
        k += 1
    dm = {m: {"mes": m, "unidades": 0, "monto_bs": 0} for m in lista}
    trims = []
    for m in lista:
        if not trims or trims[-1] != trimestre(m):
            trims.append(trimestre(m))
    r6, p6, r12, p12 = mes_menos(ultimo, 5), mes_menos(ultimo, 11), mes_menos(ultimo, 11), mes_menos(ultimo, 23)
    ult12 = prev12 = 0
    anios, reps, clis = {}, {}, {}
    for f in filas:
        total["unidades"] += f["u"]
        total["monto_bs"] += f["bs"]
        dm[f["mes"]]["unidades"] += f["u"]
        dm[f["mes"]]["monto_bs"] += f["bs"]
        a = anios.setdefault(f["mes"][:4], {"anio": f["mes"][:4], "unidades": 0, "monto_bs": 0, "meses": set()})
        a["unidades"] += f["u"]
        a["monto_bs"] += f["bs"]
        a["meses"].add(f["mes"])
        r = reps.setdefault(f["rep"], {"id": f["rep"], "unidades": 0, "monto_bs": 0})
        r["unidades"] += f["u"]
        r["monto_bs"] += f["bs"]
        c = clis.setdefault(f["cli"], {"id": f["cli"], "nombre": nombre[f["cli"]], "unidades": 0, "monto_bs": 0,
                                       "ult6_bs": 0, "prev6_bs": 0, "ultima_compra": f["mes"], "_t": {}})
        c["unidades"] += f["u"]
        c["monto_bs"] += f["bs"]
        c["_t"][trimestre(f["mes"])] = c["_t"].get(trimestre(f["mes"]), 0) + f["bs"]
        c["ultima_compra"] = max(c["ultima_compra"], f["mes"])
        if f["mes"] >= r6:
            c["ult6_bs"] += f["bs"]
        elif f["mes"] >= p6:
            c["prev6_bs"] += f["bs"]
        if f["mes"] >= r12:
            ult12 += f["bs"]
        elif f["mes"] >= p12:
            prev12 += f["bs"]
    por_anio = [{"anio": a, "unidades": x["unidades"], "monto_bs": x["monto_bs"], "meses": len(x["meses"])}
                for a, x in sorted(anios.items())]
    for r in reps.values():
        r["pct_unidades"] = r["unidades"] / total["unidades"] * 100
    repuestos = sorted(reps.values(), key=lambda r: (-r["unidades"], -r["monto_bs"], r["id"]))
    clientes = []
    for c in clis.values():
        c["trimestres"] = [c["_t"].get(t, 0) for t in trims]
        c["pct_total"] = c["monto_bs"] / total["monto_bs"] * 100
        c["variacion_pct"] = (c["ult6_bs"] - c["prev6_bs"]) / c["prev6_bs"] * 100 if c["prev6_bs"] > 0 else None
        if c["ult6_bs"] == 0 and c["prev6_bs"] == 0:
            c["tendencia"] = "sin compras"
        elif c["prev6_bs"] == 0:
            c["tendencia"] = "nuevo"
        else:
            c["tendencia"] = "sube" if c["variacion_pct"] >= 10 else "baja" if c["variacion_pct"] <= -10 else "estable"
        del c["_t"]
        clientes.append(c)
    clientes.sort(key=lambda c: (-c["monto_bs"], c["id"]))
    top5 = sum(c["monto_bs"] for c in clientes[:5])
    return {"meses": lista, "demanda_mes": [dm[m] for m in lista], "por_anio": por_anio, "total": total,
            "repuestos": repuestos, "clientes": clientes, "trimestres": trims, "ultimo_mes": ultimo,
            "ult12_bs": ult12, "prev12_bs": prev12, "top5_pct": top5 / total["monto_bs"] * 100 if total["monto_bs"] > 0 else None,
            "en_curso": en_curso}


# ------------------------------------------------------------------ rotación e importancia (SCRUM-81)

ROT_ALTA_MESES = 3
ROT_MEDIA_MESES = 12
ACUM_MESES = 24
ABC_CORTES = [0.80, 0.95]


def rotacion(datos, tc):
    """ABC por valor de los últimos 12 meses cruzado con la rotación (ver motor.js: rotacion)."""
    tc = num(tc)
    filas = []
    for r in datos["repuestos"]:
        rid = r["repuesto_id"]
        v = [dato_valido(x[1] if isinstance(x, (list, tuple)) else x) for x in datos["ventas"].get(rid, [])]
        stock = dato_valido(r.get("stock_al_2026_11_10"))
        transito = dato_valido(r.get("en_transito_al_2026_11_10")) or 0
        smax = dato_valido(r.get("nivel_maximo_S"))
        pv = redondear(num(r["precio_venta_usd"]) * tc, 2)
        cp = num(r["costo_puesto_usd"]) * tc
        validos = [x for x in v if x is not None]
        if len(validos) < 12 or stock is None:
            filas.append({"id": rid, "sin_datos": True,
                          "motivo": "no tiene 12 meses de ventas" if len(validos) < 12 else "no tiene stock registrado",
                          "u12": None, "valor12_bs": 0, "stock": stock, "transito": transito, "nivel_maximo": smax})
            continue
        u12 = sum(ultimos(validos, 12))
        sin = 0
        for x in reversed(validos):
            if x != 0:
                break
            sin += 1
        cob = stock / (u12 / 12) if u12 > 0 else None
        rot = u12 / stock if stock > 0 else None
        if u12 == 0:
            clase = "baja"
        elif cob <= ROT_ALTA_MESES + EPS:
            clase = "alta"
        elif cob <= ROT_MEDIA_MESES + EPS:
            clase = "media"
        else:
            clase = "baja"
        motivos = []
        if smax is not None and stock + transito > smax:
            motivos.append("stock y tránsito superan el nivel máximo")
        if cob is not None and cob > ACUM_MESES + EPS:
            motivos.append(f"stock para más de {ACUM_MESES} meses")
        if u12 == 0 and stock > 0:
            motivos.append("sin ventas en 12 meses y con stock")
        filas.append({"id": rid, "sin_datos": False, "u12": u12, "valor12_bs": u12 * pv, "stock": stock,
                      "transito": transito, "nivel_maximo": smax, "cobertura_meses": cob, "rotacion_anual": rot,
                      "meses_sin_venta": sin, "clase_rot": clase,
                      "baja_rotacion": u12 == 0 or (rot is not None and rot < 1 - EPS),
                      "acumulacion": len(motivos) > 0, "motivos_acumulacion": motivos, "valor_stock_bs": stock * cp})
    total = sum(f["valor12_bs"] for f in filas)
    acum = 0
    for f in sorted(filas, key=lambda f: (-f["valor12_bs"], f["id"])):
        if f["sin_datos"]:
            f["clase_abc"] = None
            continue
        previo = acum / total if total > 0 else 1
        f["clase_abc"] = "A" if previo < ABC_CORTES[0] - EPS else "B" if previo < ABC_CORTES[1] - EPS else "C"
        f["pct_valor"] = f["valor12_bs"] / total * 100 if total > 0 else 0
        acum += f["valor12_bs"]
        f["pct_acumulado"] = acum / total * 100 if total > 0 else 0
    matriz = {a: {"alta": 0, "media": 0, "baja": 0} for a in "ABC"}
    for f in filas:
        if not f["sin_datos"]:
            matriz[f["clase_abc"]][f["clase_rot"]] += 1
    orden = {"A": 0, "B": 1, "C": 2}
    filas.sort(key=lambda f: (f["sin_datos"], orden.get(f["clase_abc"], 0), -f["valor12_bs"], f["id"]))
    con = [f for f in filas if not f["sin_datos"]]
    return {"repuestos": filas, "matriz": matriz, "valor12_total_bs": total,
            "acumulacion": sum(1 for f in con if f["acumulacion"]),
            "baja_rotacion": sum(1 for f in con if f["baja_rotacion"]),
            "valor_acumulado_bs": sum(f["valor_stock_bs"] for f in con if f["acumulacion"]),
            "umbrales": {"rot_alta_meses": ROT_ALTA_MESES, "rot_media_meses": ROT_MEDIA_MESES,
                         "acum_meses": ACUM_MESES, "abc": ABC_CORTES}}


# ---------------------------------------------------------------- ¿Cómo vamos? (Piezta, fase 5)
COLORES_DONA = ["#3451C7", "#7B93F0", "#B7C5FA", "#DFE4F2", "#5E6272"]
PORCIONES_DONA = 5
BARRAS_TIPO = 5


def _pct_txt(x):
    r = redondear(num(x), 1)
    return (str(int(r)) if r % 1 == 0 else f"{r:.1f}".replace(".", ",")) + " %"


def _mayuscula(s):
    s = str(s)
    return s[:1].upper() + s[1:]


def _mes_largo(m):
    return MESES_TXT[int(m[5:7]) - 1] + " de " + m[:4]


def _fecha_corta(iso):
    """«27 de noviembre de 2026» (ver motor.js: fechaCorta)."""
    a, m, d = str(iso).split("-")
    return f"{int(d)} de {MESES_TXT[int(m) - 1]} de {a}"


def plural_nombre(s):
    """«Taller mecánico» → «talleres mecánicos» (ver motor.js: pluralNombre)."""
    import re
    t = str(s).lower()
    i = t.find(" de ")
    cab, resto = (t, "") if i < 0 else (t[:i], t[i:])

    def pl(w):
        if w == "y" or w.endswith("s"):
            return w
        if w.endswith("ón"):
            return w[:-2] + "ones"
        if w.endswith("z"):
            return w[:-1] + "ces"
        return w + "es" if re.search(r"[lrndj]$", w) else w + "s"
    cab = " ".join(pl(w) for w in cab.split(" "))
    return {"texto": cab + resto, "articulo": "las" if cab.split(" ")[0].endswith("as") else "los"}


def pie_texto(ultimo_mes, tc, fecha_dolar):
    """Pie de las pantallas de negocio (ver motor.js: pieTexto)."""
    return ((f"Ventas hasta {_mes_largo(ultimo_mes)}; clientes, precios y stock de demostración." if ultimo_mes
             else "Sin ventas registradas.") +
            (f" Dólar oficial del {_fecha_corta(fecha_dolar)}: Bs {_dos_decimales(tc)}." if fecha_dolar else ""))


def dona_tipos(cl):
    """Dona por tipo de cliente (ver motor.js: donaTipos)."""
    tot = 0
    for x in cl:
        tot += x["monto_bs"]
    if len(cl) > PORCIONES_DONA:
        otros = 0
        for x in cl[PORCIONES_DONA - 1:]:
            otros += x["monto_bs"]
        cl = cl[:PORCIONES_DONA - 1] + [{"tipo": "Otros", "monto_bs": otros}]
    porciones = []
    for i, x in enumerate(cl):
        pc = x["monto_bs"] / tot * 100 if tot > 0 else 0
        porciones.append({"tipo": x["tipo"], "etiqueta": _mayuscula(plural_nombre(x["tipo"])["texto"]), "monto_bs": redondear(x["monto_bs"], 2),
                          "pct": redondear(pc, 1), "pct_txt": _pct_txt(pc), "color": COLORES_DONA[i]})
    p0 = plural_nombre(cl[0]["tipo"]) if porciones else None
    if not p0:
        titulo = "Todavía no hay compras de clientes"
    elif porciones[0]["pct"] > 50:
        titulo = _mayuscula(p0["articulo"] + " " + p0["texto"]) + " son más de la mitad de tus ventas"
    else:
        titulo = _mayuscula(p0["articulo"] + " " + p0["texto"]) + " son los que más te compran"
    return {"titulo": titulo, "porciones": porciones, "centro_pct": porciones[0]["pct_txt"] if porciones else "",
            "centro_txt": p0["texto"].split(" ")[0] if porciones else "", "aria": ", ".join(x["etiqueta"] + " " + x["pct_txt"] for x in porciones)}


def como_vamos(datos, tc, hoy, periodo="12m", fecha_dolar=None):
    """Pantalla «¿Cómo vamos?» (ver motor.js: comoVamos)."""
    tc = num(tc)
    periodo = "todo" if periodo == "todo" else "12m"
    T = dashboard(datos, tc, hoy)
    C = T["en_curso"]
    pie = pie_texto(C["mes"] if C else T["ultimo_mes"], tc, fecha_dolar)
    if not T["meses"]:
        return {"vacio": True, "periodo": periodo, "pie": pie, "periodos": [],
                "frase": "Este mes va en curso: todavía no hay un mes completo para comparar." if C else "Todavía no hay ventas registradas."}
    ult = T["ultimo_mes"]
    d12, d24 = mes_menos(ult, 11), mes_menos(ult, 23)
    desde = d12 if periodo == "12m" else T["meses"][0]
    meses = [m for m in T["demanda_mes"] if m["mes"] >= desde]
    bs = u = prev_u = 0
    for m in meses:
        bs += m["monto_bs"]
        u += m["unidades"]
    for m in T["demanda_mes"]:
        if d24 <= m["mes"] < d12:
            prev_u += m["unidades"]
    cmp = (bs - T["prev12_bs"]) / T["prev12_bs"] * 100 if periodo == "12m" and T["prev12_bs"] > 0 else None
    cmp_u = (u - prev_u) / prev_u * 100 if periodo == "12m" and prev_u > 0 else None

    def mas_menos(v):
        if redondear(abs(v), 0) == 0:
            return "lo mismo que el año pasado"
        return f"{miles_txt(abs(v))} % {'más' if v > 0 else 'menos'} que el año pasado"
    if periodo == "12m":
        # Compara los últimos 12 meses COMPLETOS con los 12 anteriores: el mes en curso no cuenta.
        frase = f"En los últimos 12 meses completos vendiste Bs {miles_txt(bs)}" + (
            "." if cmp is None else ", lo mismo que en los 12 anteriores." if redondear(abs(cmp), 0) == 0
            else f", un {miles_txt(abs(cmp))} % {'más' if cmp > 0 else 'menos'} que en los 12 anteriores.")
    else:
        frase = f"Desde {_mes_largo(T['meses'][0])} vendiste Bs {miles_txt(bs)} en {len(meses)} " + _plural(len(meses), "mes", "meses") + "."
    # Las tarjetas «Para comprar hoy» y «Dinero parado» son de hoy: no cambian con el período.
    R = reposicion(datos, tc, hoy)
    ya = [a for a in R if a["estado"] == "pedir_ya"]
    costo_ya = 0
    for a in ya:
        costo_ya += num(a.get("costo_bs") or 0)
    costo_ya = redondear(costo_ya, 2)
    SV = almacen(datos, tc, hoy)["sin_ventas"]
    n_sv = len(SV["repuestos"])
    plazo_max = 0
    for a in R:
        if a.get("plazo") is not None and num(a["plazo"]) > plazo_max:
            plazo_max = num(a["plazo"])
    pico = 0
    for i, m in enumerate(meses):
        if m["monto_bs"] >= meses[pico]["monto_bs"]:
            pico = i
    prom = bs / len(meses)
    alto = meses[pico]["monto_bs"]

    def nom_mes(m):
        return MESES_TXT[int(m[5:7]) - 1] if periodo == "12m" else _mes_largo(m)
    barras = [{"mes": m["mes"],
               "etiqueta": MESES_CORTOS[int(m["mes"][5:7]) - 1] if periodo == "12m" else (m["mes"][:4] if m["mes"][5:] == "01" or i == 0 else ""),
               "monto_bs": redondear(m["monto_bs"], 2), "alto_pct": redondear(m["monto_bs"] / alto * 100 if alto > 0 else 0, 1),
               "mayor": i == pico, "en_curso": False} for i, m in enumerate(meses)]
    # El mes en curso va al final, con otro tono y «(en curso)»: no es el mejor mes ni entra en el promedio.
    curso = None
    if C:
        nom_c = _mayuscula(MESES_TXT[int(C["mes"][5:7]) - 1])
        curso = {"mes": C["mes"], "monto_bs": redondear(C["monto_bs"], 2), "unidades": C["unidades"], "etiqueta": nom_c + " (en curso)",
                 "texto": f"{nom_c} va en curso (Bs {miles_txt(C['monto_bs'])} hasta hoy): no cuenta para el mejor mes, el promedio ni la comparación."}
        barras.append({"mes": C["mes"], "etiqueta": MESES_CORTOS[int(C["mes"][5:7]) - 1] if periodo == "12m" else "", "monto_bs": curso["monto_bs"],
                       "alto_pct": redondear(min(100, C["monto_bs"] / alto * 100) if alto > 0 else 0, 1), "mayor": False, "en_curso": True})
    # Temporada: el mes que más se vende en un año normal, si pasa del 10 % más.
    ind = temporadas(datos)["total"]["indice"]
    mt = -1
    for i, x in enumerate(ind):
        if x is not None and (mt < 0 or x > ind[mt]):
            mt = i
    temporada = None
    if mt >= 0 and ind[mt] >= TEMPORADA_ALTA:
        temporada = (f"En {MESES_TXT[mt]} se vende {miles_txt((ind[mt] - 1) * 100)} % más que en un mes normal." +
                     (f" Haz tus pedidos con tiempo: los proveedores tardan hasta {miles_txt(plazo_max)} días." if plazo_max > 0 else ""))
    tipo_cli = {c["cliente_id"]: c.get("tipo") or "Sin tipo" for c in datos["clientes"]["lista"]}
    tipo_rep = {c["repuesto_id"]: c.get("categoria") or "Sin tipo" for c in ((datos.get("catalogo") or {}).get("repuestos") or [])}
    por_cli, por_rep = {}, {}
    for f in filas_venta(datos, tc):
        if f["mes"] < desde or f["mes"] > ult:
            continue
        a, b = tipo_cli[f["cli"]], tipo_rep.get(f["rep"]) or "Sin tipo"
        por_cli[a] = por_cli.get(a, 0) + f["bs"]
        por_rep[b] = por_rep.get(b, 0) + f["bs"]

    def orden(o):
        return sorted(({"tipo": k, "monto_bs": v} for k, v in o.items()), key=lambda x: (-x["monto_bs"], x["tipo"]))
    DC = dona_tipos(orden(por_cli))
    rp = orden(por_rep)
    mx_r = rp[0]["monto_bs"] if rp else 0
    r0 = plural_nombre(rp[0]["tipo"]) if rp else None
    tipos = [{"tipo": x["tipo"], "monto_bs": redondear(x["monto_bs"], 2), "monto_txt": miles_txt(x["monto_bs"]),
              "ancho_pct": redondear(x["monto_bs"] / mx_r * 100 if mx_r > 0 else 0, 1)} for x in rp]
    return {
        "vacio": False, "periodo": periodo,
        "periodos": [{"k": "12m", "t": "Últimos 12 meses"}, {"k": "todo", "t": "Desde " + T["meses"][0][:4]}],
        "frase": frase, "ventas_bs": redondear(bs, 2), "cambio_pct": None if cmp is None else redondear(cmp, 1),
        "piezas": {"valor": u, "cambio_pct": None if cmp_u is None else redondear(cmp_u, 1),
                   "baja": cmp_u is not None and redondear(cmp_u, 0) < 0,
                   "texto": f"en {len(meses)} " + _plural(len(meses), "mes", "meses") if cmp_u is None else _mayuscula(mas_menos(cmp_u))},
        "comprar": {"n": len(ya), "valor_txt": f"{len(ya)} " + _plural(len(ya), "repuesto", "repuestos"), "costo_bs": costo_ya,
                    "texto": "Bs " + miles_txt(costo_ya) if ya else "Nada que pedir hoy"},
        "parado": {"valor_bs": redondear(SV["valor_parado_bs"], 2), "valor_txt": "Bs " + miles_txt(SV["valor_parado_bs"]), "n": n_sv,
                   "texto": (f"en {n_sv} " + _plural(n_sv, "repuesto que no se vendió", "repuestos que no se vendieron") + " en todo el año")
                   if n_sv else "Ningún repuesto lleva un año sin venderse"},
        "meses": {
            # Si el mejor mes se llama igual que el mes en curso (dos «dic» en el gráfico), va con el año.
            "titulo": _mayuscula(_mes_largo(meses[pico]["mes"]) if curso and curso["mes"][5:] == meses[pico]["mes"][5:] else nom_mes(meses[pico]["mes"])) + " fue tu mejor mes",
            "sub": f"Ventas de cada mes en bolivianos. La línea es tu promedio: Bs {miles_txt(prom)} al mes.",
            "promedio_bs": redondear(prom, 2), "promedio_pct": redondear(prom / alto * 100 if alto > 0 else 0, 1), "barras": barras,
            "aria": (f"Ventas de cada mes de {_mes_largo(meses[0]['mes'])} a {_mes_largo(ult)}. El más alto es {_mes_largo(meses[pico]['mes'])}, "
                     f"con Bs {miles_txt(alto)}; el promedio es Bs {miles_txt(prom)} al mes." +
                     (f" {_mes_largo(curso['mes'])} va en curso, con Bs {miles_txt(curso['monto_bs'])} hasta hoy." if curso else "")),
            "en_curso": curso},
        "temporada": temporada,
        "clientes": {"titulo": DC["titulo"], "sub": "Quién te compra, en bolivianos.", "porciones": DC["porciones"],
                     "centro_pct": DC["centro_pct"], "centro_txt": DC["centro_txt"], "aria": DC["aria"]},
        "tipos": {"titulo": _mayuscula(r0["articulo"] + " " + r0["texto"]) + " son lo que más vendes" if r0 else "Todavía no hay ventas",
                  "sub": "Ventas por tipo de repuesto, en bolivianos.", "lista": tipos, "primeros": BARRAS_TIPO,
                  "ver_todos": f"Ver los {len(tipos)} tipos" if len(tipos) > BARRAS_TIPO else None,
                  "aria": ", ".join(x["tipo"] + " Bs " + x["monto_txt"] for x in tipos)},
        "pie": pie,
    }


# ---------------------------------------------------------------- ¿Qué se vende más? (Piezta, fase 7)
CLASES_SIMPLES = {"A": "Imprescindibles", "B": "Importantes", "C": "Ocasionales"}
COLORES_ABC = {"A": "#3451C7", "B": "#7B93F0", "C": "#B7C5FA"}
CHIPS = {"alta": "Muy probable", "media": "Posible", "baja": "Poco probable"}
PRIMEROS_PRED = 10


def accion_venta(nivel, a, hoy):
    """Acción sugerida según el nivel de la predicción y el estado de reposicion (ver motor.js: accionVenta)."""
    if not a or a["estado"] == "sin_datos":
        return "Falta el stock o el plazo para decidir."
    if a["estado"] == "sin_ventas":
        return "No lo pidas: no se vendió en todo el año."
    if a["estado"] == "pedir_ya":
        if nivel == "baja":
            return "Pide lo justo: te queda poco, aunque es poco probable que se venda."
        return "Pídelo ya: te queda poco" + (" y es muy probable que se venda." if nivel == "alta" else ".")
    if a["estado"] == "pronto":
        return "Pídelo antes del " + _fecha_txt(a["fecha_limite"], hoy) + (": es muy probable que se venda." if nivel == "alta" else ".")
    return "Tienes para venderlo: no hace falta pedir." if nivel == "alta" else "No hace falta pedir."


def que_se_vende(datos, tc, hoy, fecha_dolar=None):
    """Pantalla «¿Qué se vende más?» (ver motor.js: queSeVende)."""
    tc = num(tc)
    nom = {c["repuesto_id"]: c["nombre"] for c in ((datos.get("catalogo") or {}).get("repuestos") or [])}

    def nombre(i):
        return nom.get(i) or i
    RT = rotacion(datos, tc)
    filas = [r for r in RT["repuestos"] if not r["sin_datos"] and r.get("clase_abc")]
    clases = []
    for k in ("A", "B", "C"):
        de = [r for r in filas if r["clase_abc"] == k]
        pct = 0
        for r in de:
            pct += r["pct_valor"]
        clases.append({"k": k, "nombre": CLASES_SIMPLES[k], "n": len(de), "pct": redondear(pct, 1), "pct_txt": miles_txt(pct) + " %",
                       "color": COLORES_ABC[k], "texto": f"{len(de)} " + _plural(len(de), "repuesto", "repuestos") + f" · {miles_txt(pct)} % de tus ventas",
                       "repuestos": [{"id": r["id"], "nombre": nombre(r["id"])} for r in de]})
    A = clases[0]
    frase = (f"{A['n']} " + _plural(A["n"], "repuesto no puede faltar: deja", "repuestos no pueden faltar: dejan") + f" el {A['pct_txt']} de tus ventas."
             if A["n"] else "Todavía no hay ventas para ordenar tus repuestos.")
    ind = temporadas(datos)["total"]["indice"]
    mx, pico = 0, -1
    for i, x in enumerate(ind):
        if x is not None and x > mx:
            mx, pico = x, i

    def vs_normal(x):
        v = redondear((x - 1) * 100, 0)
        return "igual" if v == 0 else ("+" if v > 0 else "−") + miles_txt(abs(v)) + " %"

    def cambio(x):
        v = redondear((x - 1) * 100, 0)
        return "como un mes normal" if v == 0 else f"{miles_txt(abs(v))} % " + ("más" if v > 0 else "menos")
    meses = [{"mes": MESES_CORTOS[i], "nombre": MESES_TXT[i], "indice": None if x is None else redondear(x, 3),
              "alto_pct": 0 if x is None or not mx else redondear(x / mx * 100, 1),
              "alta": x is not None and x >= TEMPORADA_ALTA, "pico": i == pico, "vs_normal": "—" if x is None else vs_normal(x)} for i, x in enumerate(ind)]
    partes = []
    for i, x in enumerate(ind):
        if x is None:
            continue
        partes.append(MESES_TXT[i] + " " + vs_normal(x))
    temporada = {"frase": "Todavía no hay meses para comparar." if pico < 0 else _mayuscula(MESES_TXT[pico]) + " se vende " + cambio(ind[pico]) + " que un mes normal.",
                 "normal_pct": redondear(100 / mx, 1) if mx else 0, "meses": meses, "nota": "El calendario de ventas viene de la base pública carparts.",
                 "aria": "Cuánto se vende cada mes comparado con un mes normal: " + ", ".join(partes) + "."}
    P = datos.get("prediccion") or {"predicciones": []}
    R = {a["id"]: a for a in reposicion(datos, tc, hoy)}
    lista = []
    for p in sorted(P.get("predicciones") or [], key=lambda x: (-x["probabilidad"], x["repuesto_id"])):
        a = R.get(p["repuesto_id"])
        cien = int(redondear(p["probabilidad"] * 100, 0))
        lista.append({"id": p["repuesto_id"], "nombre": nombre(p["repuesto_id"]), "nivel": p["nivel"], "chip": CHIPS.get(p["nivel"], p["nivel"]),
                      "de_cada_100": cien, "info": f"En {cien} de cada 100 casos como este, el repuesto se vendió el mes siguiente.",
                      "estado": a["estado"] if a else None, "accion": accion_venta(p["nivel"], a, hoy)})

    def cuenta(n):
        return sum(1 for x in lista if x["nivel"] == n)
    if lista:
        resumen = (f"Para {_mes_largo(P['mes_predicho'])}: {cuenta('alta')} muy " + _plural(cuenta("alta"), "probable", "probables") + ", " +
                   f"{cuenta('media')} " + _plural(cuenta("media"), "posible", "posibles") + f" y {cuenta('baja')} poco " +
                   _plural(cuenta("baja"), "probable", "probables") + ".")
    else:
        resumen = "Todavía no hay predicción."
    acu = RT["acumulacion"]
    return {
        "frase": frase, "clases": clases, "barra_aria": "; ".join(c["nombre"] + ": " + c["texto"] for c in clases) + ".",
        "acumulan": {"n": acu, "valor_bs": redondear(RT["valor_acumulado_bs"], 2), "valor_txt": "Bs " + miles_txt(RT["valor_acumulado_bs"]),
                     "texto": (f"{acu} " + _plural(acu, "repuesto se está acumulando", "repuestos se están acumulando") +
                               f": hay Bs {miles_txt(RT['valor_acumulado_bs'])} parados en ellos.") if acu else "Ningún repuesto se está acumulando."},
        "temporada": temporada,
        "prediccion": {"mes": _mes_largo(P["mes_predicho"]) if P.get("mes_predicho") else "", "lista": lista, "primeros": PRIMEROS_PRED,
                       "ver_todos": f"Ver los {len(lista)}" if len(lista) > PRIMEROS_PRED else None, "resumen": resumen},
        "pie": pie_texto(dashboard(datos, tc)["ultimo_mes"], tc, fecha_dolar),
    }


# ---------------------------------------------------------------- ¿Quién me compra? (Piezta, fase 8)
BAJA_CLIENTE_PCT = 30
MEJORES_CLIENTES = 5
CHIP_CLIENTE = {"sube": ["mas", "Compra más"], "baja": ["menos", "Compra menos"], "estable": ["igual", "Igual"],
                "nuevo": ["nuevo", "Cliente nuevo"], "sin compras": ["sin", "Sin compras"]}


def _trimestre_txt(t):
    q = int(t[6:])
    return MESES_CORTOS[(q - 1) * 3] + "–" + MESES_CORTOS[q * 3 - 1] + " " + t[:4]


def quien_me_compra(datos, tc, fecha_dolar=None, hoy=None):
    """Pantalla «¿Quién me compra?» (ver motor.js: quienMeCompra). Con hoy, el mes en curso no cuenta."""
    tc = num(tc)
    T = dashboard(datos, tc, hoy)
    TC = tablero_clientes(datos, tc, hoy)
    pie = pie_texto(T["ultimo_mes"], tc, fecha_dolar)
    nota = "Los clientes son de demostración: sus nombres y compras se inventaron sobre las ventas reales de carparts."
    if not T["clientes"]:
        return {"vacio": True, "frase": "Todavía no hay compras de clientes.", "nota": nota, "pie": pie}
    nom = {c["repuesto_id"]: c["nombre"] for c in ((datos.get("catalogo") or {}).get("repuestos") or [])}
    info = {c["id"]: c for c in TC["clientes"]}
    ac, n = 0, 0
    while n < len(T["clientes"]) and ac < 50 - EPS:
        ac += T["clientes"][n]["pct_total"]
        n += 1
    frase = f"La mitad de tus ventas viene de {n} " + _plural(n, "cliente", "clientes") + "."
    k = min(MEJORES_CLIENTES, len(T["clientes"]))
    sub = f"Tus {k} mejores clientes dejan el {miles_txt(T['top5_pct'])} % de lo vendido desde {_mes_largo(T['meses'][0])}."

    def ultima(c):
        return "Última compra: " + _mes_largo(c["ultima_compra"])

    def chip(c):
        x = CHIP_CLIENTE.get(c["tendencia"], ["igual", c["tendencia"]])
        return {"k": x[0], "txt": x[1], "info": f"Últimos 6 meses: Bs {miles_txt(c['ult6_bs'])}; los 6 anteriores: Bs {miles_txt(c['prev6_bs'])}."}
    mx = T["clientes"][0]["monto_bs"]
    mejores = [{"id": c["id"], "nombre": _sin_ficticio(c["nombre"]), "monto_bs": redondear(c["monto_bs"], 2), "monto_txt": "Bs " + miles_txt(c["monto_bs"]),
                "ancho_pct": redondear(c["monto_bs"] / mx * 100 if mx > 0 else 0, 1), "chip": chip(c), "ultima": ultima(c)} for c in T["clientes"][:k]]
    bajan = []
    for c in sorted((c for c in T["clientes"] if c["variacion_pct"] is not None and c["variacion_pct"] <= -BAJA_CLIENTE_PCT + EPS),
                    key=lambda c: (c["variacion_pct"], c["id"])):
        bajan.append({"id": c["id"], "nombre": _sin_ficticio(c["nombre"]), "tipo": info[c["id"]]["tipo"] if c["id"] in info else "", "ultima": ultima(c),
                      "sugerencia": "Llámale: no te compró nada en los últimos 6 meses." if c["ult6_bs"] <= 0
                      else f"Llámale: compró {miles_txt(abs(c['variacion_pct']))} % menos que antes."})
    dona = dona_tipos(sorted(({"tipo": x["tipo"], "monto_bs": x["monto_bs"]} for x in TC["por_tipo"]), key=lambda x: (-x["monto_bs"], x["tipo"])))
    fichas = {}
    for c in T["clientes"]:
        i = info.get(c["id"], {})
        mx_t = max(c["trimestres"] + [0])
        tri = [{"t": t, "etiqueta": _trimestre_txt(t), "monto_bs": redondear(c["trimestres"][j], 2),
                "alto_pct": redondear(c["trimestres"][j] / mx_t * 100 if mx_t > 0 else 0, 1)} for j, t in enumerate(T["trimestres"])]
        fichas[c["id"]] = {
            "id": c["id"], "nombre": _sin_ficticio(c["nombre"]), "tipo": i.get("tipo") or "", "zona": i.get("zona") or "",
            "monto_txt": "Bs " + miles_txt(c["monto_bs"]), "pct_txt": miles_txt(c["pct_total"]) + " % de tus ventas", "ultima": ultima(c), "chip": chip(c),
            "trimestres": tri,
            "trim_aria": f"Compras por trimestre de {_sin_ficticio(c['nombre'])}: " + ", ".join(x["etiqueta"] + " Bs " + miles_txt(x["monto_bs"]) for x in tri) + ".",
            "top": [{"id": r["id"], "nombre": nom.get(r["id"]) or r["id"], "texto": miles_txt(r["unidades"]) + " " + _plural(num(r["unidades"]), "unidad", "unidades")}
                    for r in (i.get("top") or [])]}
    return {
        "vacio": False, "frase": frase, "sub": sub, "dona": dona, "mejores": mejores,
        "mejores_aria": ", ".join(x["nombre"] + " " + x["monto_txt"] for x in mejores) + ".",
        "bajan": bajan,
        "bajan_titulo": (f"{len(bajan)} " + _plural(len(bajan), "cliente bajó", "clientes bajaron") + f" sus compras un {BAJA_CLIENTE_PCT} % o más")
        if bajan else "Ningún cliente bajó sus compras",
        "fichas": fichas, "nota": nota, "pie": pie,
    }


# ---------------------------------------------------------------- ¿Qué tengo que comprar? (ver motor.js: queComprar)

def _hecho_hoy(pedidos, hoy):
    o = {}
    for p in pedidos or []:
        if p.get("estado") != "en_camino" or str(p.get("fecha_pedido"))[:10] != hoy:
            continue
        r = p["repuesto_id"]
        if r not in o or str(o[r]["numero"]) < str(p["numero"]):
            o[r] = p
    return o


def que_comprar(datos, tc, hoy, fecha_dolar=None, pedidos=None):
    """Todo lo que muestra «¿Qué tengo que comprar?» (ver motor.js: queComprar)."""
    tc, hoy = num(tc), str(hoy)
    R = reposicion(datos, tc, hoy)
    P = datos.get("parametros")
    reserva, umbral = _parametro_repo(P, "reserva_dias"), _parametro_repo(P, "umbral_pronto_dias")
    hechos = _hecho_hoy(pedidos, hoy)
    nom = {c["repuesto_id"]: c["nombre"] for c in ((datos.get("catalogo") or {}).get("repuestos") or [])}
    prov = {p["proveedor_id"]: p for p in datos["proveedores"]}

    def nombre(i):
        return nom.get(i) or i

    def dias(n):
        return miles_txt(n) + " " + _plural(redondear(n, 0), "día", "días")

    def tarjeta(f):
        p, h, necesita = prov.get(f["proveedor_id"]), hechos.get(f["id"]), f["plazo"] + reserva
        alcanza = None if f["dias_que_alcanza"] is None else max(0, math.floor(f["dias_que_alcanza"] + EPS))
        escala = max(alcanza or 0, necesita)
        x = {
            "id": f["id"], "nombre": nombre(f["id"]), "proveedor_id": f["proveedor_id"],
            "proveedor": _sin_ficticio(p["nombre"]) if p else f["proveedor_id"],
            "stock": f["stock"], "en_camino": f["en_camino"], "plazo": f["plazo"], "cantidad": f["cantidad_sugerida"], "costo_bs": f["costo_bs"],
            "quedan_txt": ("Quedan " + miles_txt(f["stock"]) if f["stock"] > 0 else "No queda ninguno") +
                          (" y vienen " + miles_txt(f["en_camino"]) if f["en_camino"] > 0 else " y no viene ninguno"),
            "llega_txt": "Llega en unos " + dias(f["plazo"]),
            "pide_txt": "Pide " + miles_txt(f["cantidad_sugerida"]) + " · Bs " + miles_txt(f["costo_bs"]),
            "texto": f["texto"],
            "barra": None if alcanza is None else {
                "alcanza_pct": redondear(alcanza / escala * 100 if escala > 0 else 0, 1),
                "tarda_pct": redondear(necesita / escala * 100 if escala > 0 else 0, 1),
                "alcanza_txt": "Te alcanza para " + dias(alcanza),
                "tarda_txt": "El pedido tarda " + dias(f["plazo"]) + ", más " + miles_txt(reserva) + " de reserva",
                "aria": "Lo que tienes alcanza para " + dias(alcanza) + "; el pedido tarda " + dias(f["plazo"]) + " más " + dias(reserva) + " de reserva."},
            "pedido": None,
        }
        if h:
            x["pedido"] = {"numero": h["numero"], "cantidad": num(h["cantidad"]), "fecha_pedido": h["fecha_pedido"],
                           "fecha_llegada": h["fecha_llegada_estimada"],
                           "texto": "Pedido el " + _fecha_txt(str(h["fecha_pedido"])[:10], hoy) + " · llega el " +
                                    _fecha_txt(str(h["fecha_llegada_estimada"])[:10], hoy)}
        return x

    pendientes = [f for f in R if f["estado"] == "pedir_ya" and f["id"] not in hechos]
    ya_pedidos = [f for f in R if f["id"] in hechos and f["estado"] != "sin_datos"]
    hoy_l = [tarjeta(f) for f in pendientes] + [tarjeta(f) for f in ya_pedidos]
    n = len(pendientes)
    costo = redondear(sum(f["costo_bs"] for f in pendientes), 2)
    prox = []
    for f in R:
        if f["estado"] != "pronto" or f["id"] in hechos:
            continue
        p = prov.get(f["proveedor_id"])
        prox.append({"id": f["id"], "nombre": nombre(f["id"]), "fecha_limite": f["fecha_limite"], "fecha_txt": _fecha_txt(f["fecha_limite"], hoy),
                     "cantidad": f["cantidad_sugerida"], "costo_bs": f["costo_bs"], "costo_txt": "Bs " + miles_txt(f["costo_bs"]),
                     "proveedor_id": f["proveedor_id"], "proveedor": _sin_ficticio(p["nombre"]) if p else f["proveedor_id"],
                     "plazo": f["plazo"], "texto": f["texto"]})
    cand = sorted((f for f in R if f["fecha_limite"] is not None and f["estado"] != "pedir_ya" and f["id"] not in hechos),
                  key=lambda f: (f["fecha_limite"], f["id"]))
    sig = cand[0] if cand else None
    if n:
        frase = f"Hoy hay que pedir {n} " + _plural(n, "repuesto", "repuestos") + f". Cuesta Bs {miles_txt(costo)}."
    else:
        frase = ("Ya pediste lo urgente de hoy." if ya_pedidos else "Hoy no hay nada urgente.") + \
                (f" El próximo pedido es el {_fecha_txt(sig['fecha_limite'], hoy)}: {nombre(sig['id'])}." if sig
                 else " Ningún repuesto hay que pedirlo por ahora.")
    cuenta = {"bien": 0, "sin_ventas": 0, "sin_datos": 0}
    for f in R:
        if f["id"] not in hechos and f["estado"] in cuenta:
            cuenta[f["estado"]] += 1
    otros = cuenta["bien"] + cuenta["sin_ventas"]
    bien_txt = (("En " + miles_txt(cuenta["bien"]) + " lo que tienes alcanza más allá de los próximos " + dias(umbral)) if cuenta["bien"] else "") + \
        (", y " if cuenta["bien"] and cuenta["sin_ventas"] else "") + \
        ((miles_txt(cuenta["sin_ventas"]) + " no se " + _plural(cuenta["sin_ventas"], "vendió", "vendieron") + " en todo el año") if cuenta["sin_ventas"] else "") + \
        (": no hace falta pedirlos." if otros else "") + \
        (((" " if otros else "") + "A " + miles_txt(cuenta["sin_datos"]) + " " + _plural(cuenta["sin_datos"], "le falta", "les falta") +
          " el stock o el plazo para decidir.") if cuenta["sin_datos"] else "")
    return {
        "hoy": hoy, "n": n, "costo_bs": costo, "frase": frase,
        "sub": ("Si no " + _plural(n, "lo pides", "los pides") + " ahora, se " + _plural(n, "acaba", "acaban") + " antes de que llegue el pedido.") if n else None,
        "pedir_hoy": hoy_l, "pedidos_hoy": len(ya_pedidos),
        "proximos": {"titulo": "Próximos " + miles_txt(umbral) + " días", "lista": prox, "vacio": "Nada que pedir en los próximos " + dias(umbral) + "."},
        "bien": {"n": otros,
                 "titulo": ("Los otros " + miles_txt(otros) + " " + _plural(otros, "repuesto está bien", "repuestos están bien")) if otros else "Ningún otro repuesto para revisar",
                 "texto": bien_txt},
        "como": {"titulo": "¿Cómo lo sabe Piezta?",
                 "texto": "Mira cuánto vendiste por día en el último año, cuánto tienes y cuánto tarda el proveedor: si lo que tienes no alcanza para esperar el pedido más " +
                          dias(reserva) + " de reserva, te avisa que lo pidas."},
        "pie": pie_texto(dashboard(datos, tc)["ultimo_mes"], tc, fecha_dolar),
    }


def alcanza_para(Q, presupuesto):
    """Lo que entra en el presupuesto (ver motor.js: alcanzaPara)."""
    pend = [x for x in Q["pedir_hoy"] if not x["pedido"]]
    try:
        pr = float(presupuesto) if presupuesto is not None and str(presupuesto).strip() != "" else None
    except (TypeError, ValueError):
        pr = None
    if pr is None or pr != pr or pr in (float("inf"), float("-inf")) or pr < 0:
        return {"frase": None, "dentro": [], "fuera": [], "barra": [], "aria": ""}
    pr = redondear(pr, 2)
    acum, sigue, dentro, fuera = 0, True, [], []
    for x in pend:
        acum = redondear(acum + x["costo_bs"], 2)
        sigue = sigue and acum <= pr + EPS
        (dentro if sigue else fuera).append(x["id"])
    usado = redondear(sum(x["costo_bs"] for x in pend if x["id"] in dentro), 2)
    k, n, total = len(dentro), len(pend), max(acum, pr)
    if not n:
        frase = "Hoy no hace falta gastar: no hay nada urgente."
    elif k == n:
        frase = "Te alcanza para " + _plural(n, "el repuesto", f"los {n}") + f" y te sobran Bs {miles_txt(pr - usado)}."
    elif k == 0:
        frase = f"No te alcanza ni para el primero: cuesta Bs {miles_txt(pend[0]['costo_bs'])}."
    else:
        frase = "Te alcanza para " + _plural(k, "el primero", f"los primeros {k}") + ". " + _plural(n - k, "Queda fuera 1", f"Quedan fuera {n - k}") + \
            ": " + _plural(n - k, "le faltan", "les faltan") + f" Bs {miles_txt(acum - pr)}."
    barra, x0 = [], 0
    for x in pend:
        w = x["costo_bs"] / total * 100 if total > 0 else 0
        barra.append({"id": x["id"], "nombre": x["nombre"], "desde_pct": redondear(x0, 2), "ancho_pct": redondear(w, 2), "entra": x["id"] in dentro})
        x0 += w
    return {"frase": frase, "dentro": dentro, "fuera": fuera, "usado_bs": usado, "sobra_bs": redondear(max(0, pr - usado), 2),
            "presupuesto_pct": redondear(pr / total * 100 if total > 0 else 0, 2), "barra": barra,
            "aria": f"Presupuesto Bs {miles_txt(pr)}. " + "; ".join(x["nombre"] + " Bs " + miles_txt(x["costo_bs"]) + (", entra" if x["id"] in dentro else ", queda fuera")
                                                                for x in pend) + "."}


def _csv_campo(s):
    s = str(s)
    return '"' + s.replace('"', '""') + '"' if re.search(r'[";\n]', s) else s


def _decimal_csv(x):
    return f"{redondear(num(x), 2):.2f}".replace(".", ",")


def pedido_por_proveedor(datos, Q, ids, tc):
    """«Descargar pedido»: lo elegido, por proveedor, y su CSV (ver motor.js: pedidoPorProveedor)."""
    prov = {p["proveedor_id"]: p for p in datos["proveedores"]}
    fil = {}
    for x in Q["pedir_hoy"] + Q["proximos"]["lista"]:
        if x["id"] not in fil and not x.get("pedido"):
            fil[x["id"]] = x
    grupos, por = [], {}
    for i in ids or []:
        x = fil.get(i)
        if not x or not x["cantidad"] > 0:
            continue
        if x["proveedor_id"] not in por:
            p = prov.get(x["proveedor_id"])
            por[x["proveedor_id"]] = {"proveedor_id": x["proveedor_id"], "proveedor": x["proveedor"], "origen": p["origen"] if p else "", "plazo": x["plazo"],
                                      "llega_txt": "Llega en unos " + miles_txt(x["plazo"]) + " " + _plural(x["plazo"], "día", "días"),
                                      "lineas": [], "unidades": 0, "subtotal_bs": 0}
            grupos.append(por[x["proveedor_id"]])
        g = por[x["proveedor_id"]]
        g["lineas"].append({"id": x["id"], "nombre": x["nombre"], "cantidad": x["cantidad"], "costo_unit_bs": redondear(x["costo_bs"] / x["cantidad"], 2),
                            "costo_bs": x["costo_bs"]})
        g["unidades"] += x["cantidad"]
        g["subtotal_bs"] = redondear(g["subtotal_bs"] + x["costo_bs"], 2)
    grupos.sort(key=lambda g: g["proveedor"])
    for g in grupos:
        g["lineas"].sort(key=lambda l: l["id"])
    total = redondear(sum(g["subtotal_bs"] for g in grupos), 2)
    uds = sum(g["unidades"] for g in grupos)
    filas = [["Fecha", "Proveedor", "Código", "Repuesto", "Cantidad", "Costo por unidad (Bs)", "Costo (Bs)"]]
    for g in grupos:
        for l in g["lineas"]:
            filas.append([Q["hoy"], g["proveedor"], l["id"], l["nombre"], _num_txt(l["cantidad"]), _decimal_csv(l["costo_unit_bs"]), _decimal_csv(l["costo_bs"])])
        filas.append(["", "Subtotal " + g["proveedor"], "", "", _num_txt(g["unidades"]), "", _decimal_csv(g["subtotal_bs"])])
    filas.append(["", "Total", "", "", _num_txt(uds), "", _decimal_csv(total)])
    return {"fecha": Q["hoy"], "fecha_txt": _fecha_corta(Q["hoy"]), "grupos": grupos, "unidades": uds, "total_bs": total,
            "titulo": "Pedido de Piezta del " + _fecha_corta(Q["hoy"]),
            "nota": f"Costo final en Santa Cruz, con flete y aduana, con el dólar oficial de Bs {_dos_decimales(tc)}.",
            "csv": "\r\n".join(";".join(_csv_campo(c) for c in f) for f in filas) + "\r\n"}


# ---------------------------------------------------------------- Cotizar y vender (ver motor.js: vitrina, panelCotizar, resumenCotizaciones)

def _bs_dos(x):
    """«Bs 1.234,50» (ver motor.js: bsDos)."""
    r = redondear(abs(num(x)), 2)
    e = math.floor(r + EPS)
    d = int(_redondeo_js((r - e) * 100))
    if d == 100:
        e, d = e + 1, 0
    return ("−" if num(x) < 0 and r > 0 else "") + "Bs " + f"{e:,}".replace(",", ".") + "," + f"{d:02d}"


def _redondeo_js(x):
    """Math.round de JavaScript: la mitad sube."""
    return math.floor(x + 0.5)


def tramos_texto(tramos=None):
    return [{"desde": t["desde"], "pct": t["pct"], "txt": f"Desde {miles_txt(t['desde'])} unidades, {_pct_txt(t['pct'])} menos"}
            for t in sorted(tramos or TRAMOS_EJEMPLO, key=lambda t: t["desde"])]


def _minus(s):
    return s[:1].lower() + s[1:]


def vitrina(datos, tc, fecha_dolar=None, tramos=None):
    """El buscador de «Cotizar y vender» (ver motor.js: vitrina)."""
    tc = num(tc)
    cat = {c["repuesto_id"]: c for c in ((datos.get("catalogo") or {}).get("repuestos") or [])}
    prov = {p["proveedor_id"]: p for p in datos["proveedores"]}
    tipos, con, tarjetas = {}, 0, []
    for r in datos["repuestos"]:
        c = cat.get(r["repuesto_id"]) or {}
        st = dato_valido(r.get("stock_al_2026_11_10"))
        p = prov.get(r["proveedor_id"])
        plazo = dato_valido(p.get("plazo_normal_dias")) if p else None
        precio = redondear(num(r["precio_venta_usd"]) * tc, 2)
        tipo = c.get("categoria") or "Sin tipo"
        tipos[tipo] = tipos.get(tipo, 0) + 1
        if st is not None and st > 0:
            con += 1
        tarjetas.append({"id": r["repuesto_id"], "nombre": c.get("nombre") or r["repuesto_id"], "tipo": tipo, "imagen": c.get("imagen") or None,
                         "descripcion": c.get("descripcion") or "", "precio_bs": precio, "precio_txt": _bs_dos(precio), "stock": st,
                         "hay": st is not None and st > 0,
                         "hay_txt": "Stock sin dato" if st is None else ("Hay " + miles_txt(st)) if st > 0 else
                         "Bajo pedido" + ((": llega en unos " + miles_txt(plazo) + " " + _plural(plazo, "día", "días")) if plazo else "")})
    n, T = len(tarjetas), tramos_texto(tramos)
    return {
        "frase": (f"Tienes {miles_txt(n)} " + _plural(n, "repuesto", "repuestos") + f" para vender: {miles_txt(con)} " + _plural(con, "tiene", "tienen") + " stock hoy.")
        if n else "Todavía no hay repuestos para vender.",
        "sub": f"Precios con el dólar oficial de hoy, Bs {_dos_decimales(tc)}. " + "; ".join(_minus(t["txt"]) if i else t["txt"] for i, t in enumerate(T)) + ".",
        "tarjetas": tarjetas, "con_stock": con,
        "tipos": [{"tipo": k, "n": tipos[k]} for k in sorted(tipos)],
        "tramos": T,
        "pie": pie_texto(dashboard(datos, tc)["ultimo_mes"], tc, fecha_dolar),
    }


def panel_cotizar(datos, rep_id, cantidad, tc, tramos=None):
    """El panel «Cotizar» (ver motor.js: panelCotizar)."""
    try:
        c = cotizar(datos, rep_id, cantidad, tc, tramos)
    except (ValueError, TypeError):
        return {"error": "Escribe una cantidad entera de 1 o más."}
    q = c["cantidad"]

    def unid(n):
        return miles_txt(n) + " " + _plural(n, "unidad", "unidades")
    T = [dict(t, activo=c["pct_tramo"] > 0 and t["pct"] == c["pct_tramo"]) for t in tramos_texto(tramos)]
    sig = c["siguiente_tramo"]
    if c["en_stock"] is None:
        stock_txt = "No hay dato de stock: hay que confirmarlo."
    elif c["por_pedir"] == 0:
        stock_txt = "Hay stock para entregar " + _plural(q, "la unidad", "las " + unid(q)) + "."
    else:
        stock_txt = (("Hay " + miles_txt(c["en_stock"]) + " en el almacén; " + _plural(c["por_pedir"], "la otra llega", "las otras " + miles_txt(c["por_pedir"]) + " llegan")) if c["en_stock"] > 0
                     else "No hay en el almacén; " + _plural(q, "llega", "llegan")) +             " en unos " + miles_txt(c["plazo_dias"]) + " " + _plural(c["plazo_dias"], "día", "días") + ", lo que tarda el proveedor."
    import re as _re
    out = dict(c)
    out.update({
        "error": None, "tramos": T,
        "lista_txt": _bs_dos(c["precio_lista_bs"]) + " por unidad",
        "descuento_txt": ("Por llevar " + unid(q) + ", " + _pct_txt(c["pct_aplicado"]) + " menos por unidad" +
                          (": es lo más que se puede sin vender por debajo del costo." if c["tope"] else ".")) if c["pct_aplicado"] > 0 else
        "Precio de lista: el descuento empieza " + (_re.sub(r", .*$", "", _minus(T[0]["txt"])) if T else "con más unidades") + ".",
        "unit_txt": _bs_dos(c["precio_unitario_bs"]) + " por unidad",
        "total_txt": _bs_dos(c["total_bs"]),
        "ahorro_txt": ("Ahorras " + _bs_dos(c["descuento_bs"]) + ".") if c["descuento_bs"] > 0 else None,
        "siguiente_txt": ("Si llevas " + unid(sig["faltan"]) + " más, pagas " + _pct_txt(sig["pct"]) + " menos por unidad.") if sig else None,
        "stock_txt": stock_txt,
    })
    return out


FILTROS_COT = [["todas", "Todas"], ["sin_vender", "Sin vender"], ["vendidas", "Vendidas"]]


def resumen_cotizaciones(filas, filtro=None):
    """La lista «Cotizaciones» (ver motor.js: resumenCotizaciones)."""
    filas = filas or []
    vend = [f for f in filas if num(f.get("convertida")) == 1]
    n, v = len(filas), len(vend)
    s = n - v
    bs = redondear(sum(num(f["total_bs"]) for f in vend), 2)
    cuenta = {"todas": n, "sin_vender": s, "vendidas": v}
    filtro = filtro if filtro in cuenta else "todas"
    if n:
        frase = f"{miles_txt(n)} " + _plural(n, "cotización", "cotizaciones") + ": " +             ((f"{miles_txt(v)} " + _plural(v, "se vendió", "se vendieron") + f" ({_bs_dos(bs)})") if v else "ninguna se vendió todavía") +             ((f" y {miles_txt(s)} " + _plural(s, "sigue", "siguen") + " sin vender.") if s else ".")
    else:
        frase = "Todavía no hay cotizaciones."
    return {
        "frase": frase, "todas": n, "sin_vender": s, "vendidas": v, "vendidas_bs": bs, "filtro": filtro,
        "filtros": [{"k": k, "t": f"{t} ({miles_txt(cuenta[k])})"} for k, t in FILTROS_COT],
        "numeros": [f["numero"] for f in filas if filtro == "todas" or (filtro == "vendidas") == (num(f.get("convertida")) == 1)],
        "vacio": "Ninguna cotización se vendió todavía." if filtro == "vendidas" else "Todas las cotizaciones se vendieron." if filtro == "sin_vender"
        else "Todavía no hay cotizaciones.",
    }

# ---------------------------------------------------------------- Tienda: buscador, stock en palabras y WhatsApp (ver motor.js)

def normal_txt(s):
    import unicodedata
    t = unicodedata.normalize("NFD", "" if s is None else str(s).lower())
    t = "".join(c for c in t if not ("̀" <= c <= "ͯ"))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def distancia(a, b):
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i]
        for j in range(1, len(b) + 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if a[i - 1] == b[j - 1] else 1)))
        prev = cur
    return prev[len(b)]


PALABRAS_VACIAS = ["de", "del", "la", "el", "los", "las", "y", "para", "con", "en", "a", "un", "una", "por", "mi"]


def _parecido(t, d):
    if t == d:
        return 0
    if len(t) >= 3 and d.startswith(t):
        return 0
    if len(d) >= 4 and t.startswith(d):
        return 0
    tol = 0 if re.search(r"\d", t) or len(t) < 4 else 1 if len(t) < 7 else 2
    if not tol:
        return None
    x = min(distancia(t, d), distancia(t, d[:len(t)]) + 1 if len(t) < len(d) else float("inf"))
    return x if x <= tol else None


def buscar_repuestos(items, texto):
    """Buscador de la tienda (ver motor.js: buscarRepuestos)."""
    q = normal_txt(texto)
    todas = q.split(" ") if q else []
    toks = [t for t in todas if t not in PALABRAS_VACIAS] or todas
    if not toks:
        return [x["id"] for x in items]
    cod = q.replace(" ", "")
    if re.fullmatch(r"(rep)?\d+", cod):
        n = int(cod.replace("rep", ""))
        out = []
        for x in items:
            m = re.search(r"(\d+)$", normal_txt(x["id"]).replace(" ", ""))
            if m and int(m.group(1)) == n:
                out.append(x["id"])
        return out
    res = []
    for i, x in enumerate(items):
        idn = normal_txt(x["id"]).replace(" ", "")
        pal = normal_txt(f"{x['nombre']} {x['categoria']} {x['id']}").split(" ") + [idn]
        suma, ok = 0, True
        for t in toks:
            vs = [v for v in (_parecido(t, d) for d in pal) if v is not None]
            if not vs:
                ok = False
                break
            suma += min(vs)
        if ok:
            res.append((suma, i, x["id"]))
    res.sort(key=lambda r: (r[0], r[1]))
    return [r[2] for r in res]


STOCK_POCO = 3


def stock_tienda(stock, en_camino, llega, plazo, hoy):
    """El stock de la tienda en palabras y su color (ver motor.js: stockTienda)."""
    stock, en_camino, plazo = dato_valido(stock), dato_valido(en_camino) or 0, dato_valido(plazo)

    def f(iso):
        return _fecha_txt(str(iso)[:10], hoy)

    def viene(pre):
        if llega:
            return pre + ("llega 1" if en_camino == 1 else "llegan " + miles_txt(en_camino)) + " hacia el " + f(llega)
        return pre + ("viene 1" if en_camino == 1 else "vienen " + miles_txt(en_camino)) + " en camino"
    if stock is None:
        return {"txt": "Stock por confirmar", "tono": "poco"}
    if stock > STOCK_POCO:
        return {"txt": f"Hay {miles_txt(stock)} en almacén", "tono": "si"}
    if stock > 0:
        q = "Queda 1" if stock == 1 else "Quedan " + miles_txt(stock)
        return {"txt": viene(q + " · ") if en_camino > 0 else q + " en almacén", "tono": "poco"}
    if en_camino > 0:
        return {"txt": ("Agotado · llega el " + f(llega)) if llega else viene("Agotado · "), "tono": "no"}
    return {"txt": ("Agotado · si lo pides hoy, llega hacia el " + f(fecha_mas(hoy, int(plazo)))) if plazo else "Agotado", "tono": "no"}


def enlace_whatsapp(numero, repuesto, auto):
    """Enlace de WhatsApp con el mensaje ya escrito (ver motor.js: enlaceWhatsapp)."""
    from urllib.parse import quote
    n = re.sub(r"\D+", "", str(numero or ""))
    m = f"Hola Piezta, busco {repuesto or 'un repuesto'} para mi {auto or 'auto'}. ¿Lo tienen?"
    return {"mensaje": m, "demo": not n, "url": f"https://wa.me/{n}?text=" + quote(m, safe="-_.!~*'()")}

# ---------------------------------------------------------------- Tienda: «Mi cotización» y demanda no atendida (ver motor.js)

def cotizar_carrito(datos, lineas, tc, tramos=None):
    """«Mi cotización» como carrito (ver motor.js: cotizarCarrito)."""
    out, total, sub, uds, errores = [], 0, 0, 0, 0
    for l in lineas or []:
        if not any(r["repuesto_id"] == l.get("repuesto_id") for r in datos["repuestos"]):
            out.append({"id": l.get("repuesto_id"), "cantidad": l.get("cantidad"), "error": "Ese repuesto ya no está en el catálogo."})
            errores += 1
            continue
        try:
            c = cotizar(datos, l["repuesto_id"], l.get("cantidad"), tc, tramos)
        except (ValueError, TypeError):
            out.append({"id": l["repuesto_id"], "cantidad": l.get("cantidad"), "error": "Escribe una cantidad entera de 1 o más."})
            errores += 1
            continue
        s = c["siguiente_tramo"]
        c["aviso_txt"] = (f"Agrega {miles_txt(s['faltan'])} " + _plural(s["faltan"], "unidad", "unidades") + f" más y obtienes {_pct_txt(s['pct'])} de descuento") if s else None
        c["error"] = None
        out.append(c)
        total = redondear(total + c["total_bs"], 2)
        sub = redondear(sub + c["subtotal_bs"], 2)
        uds += c["cantidad"]
    n = len(out)
    return {"lineas": out, "n": n, "unidades": uds, "subtotal_bs": sub, "descuento_bs": redondear(sub - total, 2), "total_bs": total,
            "total_txt": _bs_dos(total), "errores": errores,
            "resumen_txt": (f"{miles_txt(n)} " + _plural(n, "repuesto", "repuestos") + f" · {_bs_dos(total)}") if n else "Todavía no agregaste repuestos."}


DEMANDA_TOP = 3


def _contar(xs, clave, rotulo):
    o, orden = {}, []
    for x in xs:
        k = clave(x)
        if not k:
            continue
        if k not in o:
            o[k] = {"rotulo": rotulo(x), "n": 0}
            orden.append(k)
        o[k]["n"] += 1
    return sorted(({"clave": k, "rotulo": o[k]["rotulo"], "n": o[k]["n"]} for k in orden), key=lambda a: (-a["n"], a["clave"]))


def resumen_demanda(eventos, solicitudes, cotizaciones, hoy, nombres=None):
    """«Lo que te piden y no tienes» y «Cotizaciones que no se cerraron» (ver motor.js: resumenDemanda)."""
    hoy, nombres = str(hoy), nombres or {}
    mes = hoy[:7]
    del_mes = sorted((e for e in eventos or [] if str(e.get("fecha"))[:7] == mes), key=lambda e: (str(e.get("fecha")), num(e.get("id") or 0)))

    def auto_de(e):
        return " ".join(x for x in (e.get("marca"), e.get("modelo")) if x) if e.get("marca") else (e.get("auto") or "")
    autos = _contar([e for e in del_mes if e.get("tipo") in ("auto_sin_repuestos", "auto_no_esta", "solicitud")],
                    lambda e: " ".join(re.sub(r"\b(19|20)\d\d\b", " ", normal_txt(auto_de(e))).split()), auto_de)
    busq = _contar([e for e in del_mes if e.get("tipo") == "busqueda"], lambda e: normal_txt(e.get("texto")), lambda e: str(e.get("texto")))
    agot = _contar([e for e in del_mes if e.get("tipo") == "agotado"], lambda e: e.get("repuesto_id"), lambda e: nombres.get(e.get("repuesto_id")) or e.get("repuesto_id"))
    sols = [{"id": s["id"], "fecha": s["fecha"], "fecha_txt": _fecha_txt(str(s["fecha"])[:10], hoy), "auto": s.get("auto"), "repuesto": s.get("repuesto"),
             "correo": s.get("correo"), "estado": "respondida" if s.get("estado") == "respondida" else "nueva",
             "etiqueta": "Respondida" if s.get("estado") == "respondida" else "Nueva"}
            for s in sorted(solicitudes or [], key=lambda s: -s["id"])]
    nuevas = sum(1 for s in sols if s["estado"] == "nueva")
    frases = []
    for a in autos[:DEMANDA_TOP]:
        frases.append(f"{miles_txt(a['n'])} " + _plural(a["n"], "cliente buscó", "clientes buscaron") + f" repuestos para {a['rotulo']} este mes.")
    for b in busq[:DEMANDA_TOP]:
        frases.append(f"«{b['rotulo']}»: {miles_txt(b['n'])} " + _plural(b["n"], "búsqueda", "búsquedas") + " sin resultado este mes.")
    for a in agot[:DEMANDA_TOP]:
        frases.append(f"{miles_txt(a['n'])} " + _plural(a["n"], "consulta", "consultas") + f" por {a['rotulo']} mientras estaba agotado.")
    if nuevas:
        frases.append(f"{miles_txt(nuevas)} " + _plural(nuevas, "pedido de repuesto espera", "pedidos de repuestos esperan") + " respuesta.")
    cot_mes = [c for c in cotizaciones or [] if str(c.get("fecha"))[:7] == mes]
    abiertas = [c for c in cot_mes if num(c.get("convertida")) != 1]
    monto = redondear(sum(num(c["total_bs"]) for c in abiertas), 2)
    na = len(abiertas)
    if na:
        frase = f"Este mes, {miles_txt(na)} " + _plural(na, "cotización no se cerró", "cotizaciones no se cerraron") + f": {_bs_dos(monto)}."
    else:
        frase = "Este mes se cerraron todas las cotizaciones." if cot_mes else "Todavía no hay cotizaciones este mes."
    return {"mes": mes, "n_total": len(eventos or []), "n_mes": len(del_mes), "frases": frases, "vacio": None if frases else "Este mes nadie buscó algo que no tengas.",
            "autos": autos, "busquedas": busq, "agotados": agot, "solicitudes": sols, "nuevas": nuevas,
            "no_cerradas": {"n": na, "monto_bs": monto, "monto_txt": _bs_dos(monto), "del_mes": len(cot_mes), "frase": frase}}

# ---------------------------------------------------------------- Cómo funciona por dentro (Piezta, fase 9)
ABC_PARETO = [80, 95]
CF_EJEMPLO = "REP-0022"
CF_COMPARA = ["REP-0022", "REP-0023", "REP-0029", "REP-0030"]
CLASICA_EQUIV = {"pedir_ya": "Pedir ya", "pronto": "Vigilar", "bien": "Cubierto"}
FUNCIONES_MOTOR = ["costoPuesto", "pronostico", "simular", "quiebreDolar", "sensibilidad", "alertas", "reposicion", "planPresupuesto", "queComprar", "alcanzaPara", "pedidoPorProveedor", "vitrina", "panelCotizar", "resumenCotizaciones", "buscarRepuestos", "stockTienda", "enlaceWhatsapp", "cotizarCarrito", "resumenDemanda", "almacen",
                   "avisoVenta", "respuestasMenu", "comoVamos", "queSeVende", "quienMeCompra", "comoFunciona", "compararProveedores", "pasado",
                   "temporadas", "cotizar", "tableroClientes", "dashboard", "rotacion", "proveedoresParecidos", "coberturaRepuesto"]


def _unicos(xs):
    o = []
    for x in xs:
        if x and x not in o:
            o.append(x)
    return o


def como_funciona(datos, tc, hoy, fecha_dolar=None, con_simulacion=True):
    """Cifras de «Cómo funciona por dentro» (ver motor.js: comoFunciona)."""
    import math
    import re
    tc = num(tc)
    nom = {c["repuesto_id"]: c["nombre"] for c in ((datos.get("catalogo") or {}).get("repuestos") or [])}
    rid = CF_EJEMPLO
    rep = next((r for r in datos["repuestos"] if r["repuesto_id"] == rid), None)
    if rep is None:
        raise ValueError("Falta el repuesto de ejemplo " + rid)
    ej = {"id": rid, "nombre": nom.get(rid) or rid}
    meses_v = [x[0] for x in datos["ventas"][rid] if isinstance(x, list)]
    serie_tc = (datos.get("tc") or {}).get("serie") or []
    stock_clave = next((k for k in rep if re.fullmatch(r"stock_al_\d{4}_\d{2}_\d{2}", k)), None)
    flete = []
    for o in _unicos([p["origen"] for p in datos["proveedores"]]):
        ps = [p for p in datos["proveedores"] if p["origen"] == o]
        f = str(ps[0].get("flete_fuente") or "")
        per = re.search(r"(\d{4}-\d{2}) a (\d{4}-\d{2})", f)
        flete.append({"origen": o, "real": f.startswith("REAL"), "pct": num(ps[0]["flete_pct_fob_origen"]),
                      "desde": per.group(1) if per else None, "hasta": per.group(2) if per else None, "proveedores": len(ps)})
    sec_datos = {
        "ventas": {"repuestos": len(datos["ventas"]), "desde": meses_v[0], "hasta": meses_v[-1], "meses": len(meses_v),
                   "fuente": "carparts (Hyndman, Koehler, Ord y Snyder, 2008)"},
        "dolar": {"valor": num(datos["tc"]["oficial"]["valor"]), "fecha": datos["tc"]["oficial"]["fecha"], "fuente": datos["tc"]["oficial"]["fuente"],
                  "dias": len(serie_tc), "desde": serie_tc[0][0] if serie_tc else None, "hasta": serie_tc[-1][0] if serie_tc else None,
                  "fecha_dolar": fecha_dolar or None},
        "flete": flete,
        "gastos_pct": [num(x) for x in _unicos([str(p["gastos_pct_cif"]) for p in datos["proveedores"]])],
        "demo": {"clientes": len(datos["clientes"]["lista"]), "proveedores": len(datos["proveedores"]),
                 "stock_fecha": stock_clave[9:].replace("_", "-") if stock_clave else None, "corte": datos["corte"], "generado": datos["generado"]},
    }
    RT = rotacion(datos, tc)
    filas = sorted((r for r in RT["repuestos"] if not r["sin_datos"] and r.get("clase_abc")), key=lambda r: r["pct_acumulado"])

    def de_clase(k):
        return [r for r in filas if r["clase_abc"] == k]
    clase_a = de_clase("A")
    cuenta55 = {"A": 0, "B": 0, "C": 0}
    tipos = {}
    for r in datos["repuestos"]:
        if r["clase_abc"] in cuenta55:
            cuenta55[r["clase_abc"]] += 1
        tipos[r["tipo_demanda"]] = tipos.get(r["tipo_demanda"], 0) + 1
    a_pct = 0
    for r in clase_a:
        a_pct += r["pct_valor"]
    sec_clas = {
        "abc": {"cortes": ABC_PARETO, "primeros": [{"id": r["id"], "nombre": nom.get(r["id"]) or r["id"], "valor_bs": redondear(r["valor12_bs"], 2),
                                                     "pct": redondear(r["pct_valor"], 2), "acumulado": redondear(r["pct_acumulado"], 2)} for r in filas[:2]],
                "a": len(clase_a), "b": len(de_clase("B")), "c": len(de_clase("C")), "a_pct": redondear(a_pct, 2), "total12_bs": redondear(RT["valor12_total_bs"], 2)},
        "abc55": cuenta55,
        "demanda": {"adi_corte": ADI_CORTE, "cv2_corte": CV2_CORTE, "tipos": tipos,
                    "ejemplo": {"id": rid, "adi": redondear(num(rep["adi"]), 4), "cv2": redondear(num(rep["cv2"]), 4), "meses_con_venta": num(rep["meses_con_venta"]),
                                "meses_con_dato": num(rep["meses_con_dato"]), "tipo": rep["tipo_demanda"]}},
    }
    serie = [num(x[1] if isinstance(x, list) else x) for x in datos["ventas"][rid]]
    z = p = None
    q = 0
    for v in serie:
        q += 1
        if v > 0:
            if z is None:
                z, p = v, q
            else:
                z += ALFA_SBA * (v - z)
                p += ALFA_SBA * (q - p)
            q = 0
    pr = pronostico(datos["ventas"][rid], rep["tipo_demanda"])
    ult12 = serie[-12:]
    u12 = 0
    for x in ult12:
        u12 += x
    tot = 0
    for x in serie:
        tot += x
    RP = reposicion(datos, tc, hoy)
    R = {a["id"]: a for a in RP}
    r22 = R[rid]
    sec_pron = {
        "sba": {"alfa": ALFA_SBA, "factor": redondear(1 - ALFA_SBA / 2, 4), "z": redondear(z, 4), "p": redondear(p, 4), "mensual": redondear(pr["unidades_mes"], 4),
                "metodo": pr["metodo"]},
        "ultimos12": ult12, "u12": u12, "promedio12": redondear(u12 / 12, 4), "promedio_todo": redondear(tot / len(serie), 4), "meses": len(serie),
        "nueva": {"venta_diaria": redondear(r22["venta_diaria"], 6), "indice": redondear(r22["indice_temporada"], 4),
                  "venta_mes": redondear(r22["venta_diaria"] * 30, 4), "unidades_12m": r22["unidades_12m"]},
    }
    A = {a["id"]: a for a in alertas(datos, tc)}
    P = datos["parametros"]
    sec_repo = {
        "clasica": {"s": num(rep["punto_pedido_s"]), "S": num(rep["nivel_maximo_S"]), "stock": A[rid]["stock"], "en_camino": A[rid]["en_camino"],
                    "posicion": A[rid]["stock"] + A[rid]["en_camino"], "etiqueta": A[rid]["etiqueta"], "venta_mes": redondear(A[rid]["venta_mes"], 4)},
        "nueva": {"reserva": num(P["reserva_dias"]), "cobertura": num(P["cobertura_dias"]), "umbral": num(P["umbral_pronto_dias"]), "plazo": r22["plazo"],
                  "posicion": r22["posicion"], "dias_que_alcanza": redondear(r22["dias_que_alcanza"], 2), "dias_para_pedir": redondear(r22["dias_para_pedir"], 2),
                  "fecha_limite": r22["fecha_limite"], "etiqueta": r22["etiqueta"],
                  "sin_temporada": redondear(r22["posicion"] / (r22["unidades_12m"] / 365) - (r22["plazo"] + num(P["reserva_dias"])), 2)},
        "tabla": [{"id": k, "nombre": nom.get(k) or k, "u12": R[k]["unidades_12m"], "clasica": A[k]["etiqueta"], "nueva": R[k]["etiqueta"],
                   "dias": None if R[k]["dias_para_pedir"] is None else redondear(R[k]["dias_para_pedir"], 1), "venta_mes_sba": redondear(A[k]["venta_mes"], 2)}
                  for k in CF_COMPARA],
        "cambian": sum(1 for x in RP if CLASICA_EQUIV.get(x["estado"]) != A[x["id"]]["etiqueta"]), "total": len(RP),
    }
    sec_mc = {"n": num(P["simulaciones"]), "semilla": num(P["semilla"]), "horizonte": 90}
    if con_simulacion is not False:
        sup = {"tc_base": tc, "tc_90": tc, "venta_pct": 0, "atraso_dias": 0, "precio_sigue_dolar": True}
        o = {"n": num(P["simulaciones"]), "semilla": num(P["semilla"]), "horizonte_dias": 90, "hoy": hoy}
        S = simular(datos, rid, rep["proveedor_id"], sup, o)
        Q = quiebre_dolar(datos, rid, rep["proveedor_id"], sup, o)
        SE = sensibilidad(datos, rid, rep["proveedor_id"], sup, o)
        sec_mc["proveedor"] = rep["proveedor_id"]
        sec_mc["alternativas"] = [{"k": k, "cantidad": S[k]["cantidad"], "puntaje": S[k]["puntaje"], "riesgo": S[k]["riesgo_quiebre"],
                                   "ganancia": redondear(S[k]["ganancia_media_bs"], 2), "ganancia_p10": redondear(S[k]["ganancia_p10_bs"], 2)} for k in "ABCD"]
        sec_mc["mejor"] = S["mejor"]
        sec_mc["quiebre"] = {"valor": Q["valor"], "antes": Q["antes"], "despues": Q["despues"]} if Q else None
        sec_mc["sensibilidad"] = [{"supuesto": x["supuesto"], "rango_bs": redondear(x["rango_bs"], 2)} for x in SE]
    PR = datos["prediccion"]
    co = PR["coeficientes"]
    pe = next(x for x in PR["predicciones"] if x["repuesto_id"] == rid)
    zz = co["constante"]
    terminos = []
    for i, v in enumerate(PR["variables"]):
        x = num(pe["variables"][v["clave"]])
        s = (x - co["medias"][i]) / co["desvios"][i]
        b = next(e for e in co["estandarizados"] if e["clave"] == v["clave"])["coef"]
        zz += b * s
        terminos.append({"clave": v["clave"], "nombre": v["nombre"], "x": x, "media": co["medias"][i], "desvio": co["desvios"][i], "s": redondear(s, 4), "b": b, "aporte": redondear(b * s, 4)})
    V = PR["validacion"]
    sec_log = {
        "terminos": terminos, "constante": co["constante"], "z": redondear(zz, 4), "p": redondear(1 / (1 + math.exp(-zz)), 4), "p_portal": pe["probabilidad"],
        "lambda": PR["lambda_l2"], "corte": PR["corte"], "corte_youden": PR["corte_youden"], "mes_predicho": PR["mes_predicho"], "entreno": V["entreno"],
        "prueba": V["prueba"], "modelo": V["modelo"], "youden": V["modelo_corte_youden"], "regla": V["regla_mes_anterior"], "brier_base": V["brier_tasa_base"],
        "tasa_base": V["tasa_base_entreno"], "calibracion": V["calibracion"],
        "fuerte": sorted(terminos, key=lambda t: -abs(t["b"]))[0]["nombre"],
    }
    sec_cal = {"funciones": list(FUNCIONES_MOTOR), "n_funciones": len(FUNCIONES_MOTOR), "dolar_dias": len(serie_tc),
               "dolar_desde": sec_datos["dolar"]["desde"], "dolar_hasta": sec_datos["dolar"]["hasta"], "generado": datos["generado"]}
    return {"ejemplo": ej, "datos": sec_datos, "clasificacion": sec_clas, "pronostico": sec_pron, "reposicion": sec_repo, "montecarlo": sec_mc,
            "logistica": sec_log, "calidad": sec_cal, "pie": pie_texto(dashboard(datos, tc)["ultimo_mes"], tc, fecha_dolar)}
