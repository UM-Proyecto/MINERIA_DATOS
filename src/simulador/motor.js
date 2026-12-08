/*
 * Motor del simulador de compras de Piezta, marca ficticia (SCRUM-53, 56 a 63, 66, 67, 69 y 70).
 *
 * Un solo motor para la app y para las pruebas: no toca el DOM y corre igual en el navegador y en Node.
 * motor_ref.py repite cada cálculo en Python, paso por paso, para la prueba de equivalencia. Por eso:
 *  - el azar sale de mulberry32 (aritmética uint32, igual en los dos lenguajes);
 *  - la normal se arma sumando 12 sorteos uniformes (Irwin-Hall), sin logaritmos ni cosenos;
 *  - la exponencial del dólar lognormal se calcula con una serie propia (expSerie), no con Math.exp,
 *    porque Math.exp de V8 y math.exp de Python pueden diferir en el último bit;
 *  - las sumas se hacen siempre en el mismo orden y los redondeos son «mitad hacia arriba».
 * Si cambias una fórmula aquí, cámbiala igual en motor_ref.py: la prueba lo exige.
 *
 * Los supuestos marcados SINTÉTICO están explicados en docs/simulador/MOTOR.md.
 */
"use strict";

var Motor = (function () {
  // Stock de seguridad: los mismos z por clase que usa la regla (s, S) de SCRUM-55.
  var Z_CLASE = { A: 1.65, B: 1.28, C: 0.84 };
  var ALFA_SBA = 0.1;
  var ALTERNATIVAS = ["A", "B", "C", "D"];
  var ORDEN_CLASE = { A: 0, B: 1, C: 2 };
  var ETIQUETAS = ["Pedir ya", "Vigilar", "Cubierto", "Sin datos"];
  var EPS = 1e-9;
  // Atraso extra cuando el proveedor no cumple (SINTÉTICO): uniforme entre 5 y 20 días.
  var ATRASO_EXTRA_MIN = 5;
  var ATRASO_EXTRA_RANGO = 15;
  // Dólar oficial fijo antes de que el BCB publicara el TCO diario.
  var TC_FIJO = 6.96;
  var INICIO_TCO = "2026-06-27";
  // Rango de búsqueda del dólar de quiebre: 9,00 a 15,00 Bs en pasos de 0,05 (121 puntos).
  var QUIEBRE_PASOS = 120;
  var N_ANALISIS = 400;

  function num(x) { return Number(x); }

  // ---------------------------------------------------------------- utilidades numéricas

  function mulberry32(semilla) {
    var a = semilla >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = Math.imul(a ^ (a >>> 15), a | 1);
      t = (t + Math.imul(t ^ (t >>> 7), t | 61)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // Normal estándar aproximada: suma de 12 uniformes menos 6 (media 0, desvío 1, cola cortada en ±6).
  function normalIH(r) {
    var s = 0;
    for (var i = 0; i < 12; i++) s += r();
    return s - 6;
  }

  // e^x con serie de Taylor sobre x/16 y cuatro cuadrados. Exacta a 1e-15 para |x| < 2.
  function expSerie(x) {
    var y = x / 16;
    var s = 1;
    for (var k = 20; k >= 1; k--) s = 1 + s * y / k;
    s = s * s; s = s * s; s = s * s; s = s * s;
    return s;
  }

  function redondear(x, dec) {
    var f = Math.pow(10, dec);
    return Math.floor(x * f + 0.5 + EPS) / f;
  }

  function techo(x) { return Math.ceil(x - EPS); }

  function media(v) {
    if (!v.length) return 0;
    var s = 0;
    for (var i = 0; i < v.length; i++) s += v[i];
    return s / v.length;
  }

  function desvio(v) {
    if (!v.length) return 0;
    var m = media(v), s = 0;
    for (var i = 0; i < v.length; i++) s += (v[i] - m) * (v[i] - m);
    return Math.sqrt(s / v.length);
  }

  // Desvío de los cambios diarios relativos del TCO real (sin logaritmos, ver encabezado).
  function volatilidadDiaria(serie) {
    var c = [];
    for (var i = 1; i < serie.length; i++) c.push(num(serie[i][1]) / num(serie[i - 1][1]) - 1);
    return desvio(c);
  }

  // ---------------------------------------------------------------- búsquedas

  function buscarRepuesto(datos, id) {
    for (var i = 0; i < datos.repuestos.length; i++) if (datos.repuestos[i].repuesto_id === id) return datos.repuestos[i];
    throw new Error("Repuesto desconocido: " + id);
  }

  function buscarProveedor(datos, id) {
    for (var i = 0; i < datos.proveedores.length; i++) if (datos.proveedores[i].proveedor_id === id) return datos.proveedores[i];
    throw new Error("Proveedor desconocido: " + id);
  }

  function valores(ventas) {
    var v = [];
    for (var i = 0; i < ventas.length; i++) v.push(Array.isArray(ventas[i]) ? num(ventas[i][1]) : num(ventas[i]));
    return v;
  }

  function ultimos(v, n) { return v.length > n ? v.slice(v.length - n) : v.slice(); }

  // ---------------------------------------------------------------- costo puesto

  // Costo por unidad puesto en Santa Cruz. Igual que SCRUM-55: el costo puesto en USD se redondea a centavos
  // y recién después se pasa a bolivianos; así reproduce costo_puesto_bs de repuestos.csv.
  function costoPuesto(rep, prov, tc) {
    var usd = num(rep.costo_unitario_usd);
    tc = num(tc);
    var incluido = prov.incoterm === "CIF";
    var fp = incluido ? 0 : num(prov.flete_pct_aplicado);
    var g = num(prov.gastos_pct_cif);
    var totalUsd = redondear(usd * ((1 + fp / 100) * (1 + g / 100)), 2);
    var total = redondear(totalUsd * tc, 2);
    var fabrica = redondear(usd * tc, 2);
    var flete = redondear(usd * fp / 100 * tc, 2);
    return {
      fabrica_bs: fabrica, flete_bs: flete, gastos_bs: redondear(total - fabrica - flete, 2), total_bs: total,
      total_usd: totalUsd, incoterm: prov.incoterm, flete_incluido: incluido
    };
  }

  // ---------------------------------------------------------------- pronóstico

  function pronostico(ventas, tipo) {
    var v = valores(ventas);
    if (tipo === undefined || tipo === null) {
      var conVenta = 0;
      for (var i = 0; i < v.length; i++) if (v[i] > 0) conVenta++;
      tipo = conVenta > 0 && v.length / conVenta <= ADI_CORTE ? "suave" : "intermitente";
    }
    if (tipo === "intermitente" || tipo === "irregular") {
      var z = null, p = null, q = 0;
      for (var j = 0; j < v.length; j++) {
        q += 1;
        if (v[j] > 0) {
          if (z === null) { z = v[j]; p = q; }
          else { z = z + ALFA_SBA * (v[j] - z); p = p + ALFA_SBA * (q - p); }
          q = 0;
        }
      }
      return { metodo: "SBA", unidades_mes: z === null ? 0 : (1 - ALFA_SBA / 2) * z / p };
    }
    return { metodo: "media", unidades_mes: media(ultimos(v, 12)) };
  }

  // Cantidad «lo justo»: venta esperada en el plazo + reserva − (stock + en camino), mínimo 0.
  function necesidad(tasaDia, sigmaMes, clase, plazo, posicion) {
    var reserva = Z_CLASE[clase] * sigmaMes * Math.sqrt(plazo / 30);
    return { reserva: reserva, cantidad: Math.max(0, techo(tasaDia * plazo + reserva - posicion)) };
  }

  // ---------------------------------------------------------------- simulación de 90 días

  function plazoSorteado(r, prov, atraso) {
    var z = normalIH(r);
    var u = r();
    var extra = ATRASO_EXTRA_MIN + ATRASO_EXTRA_RANGO * r();
    var dias = num(prov.plazo_normal_dias) + num(atraso) + num(prov.desvio_plazo_dias) * z;
    if (u < (100 - num(prov.pct_entregas_a_tiempo)) / 100) dias += extra;
    return Math.max(1, Math.floor(dias + 0.5));
  }

  function simular(datos, repId, provId, sup, opc) {
    opc = opc || {};
    var par = datos.parametros;
    var n = opc.n !== undefined ? opc.n : num(par.simulaciones);
    var semilla = opc.semilla !== undefined ? opc.semilla : num(par.semilla);
    var H = opc.horizonte_dias !== undefined ? opc.horizonte_dias : 90;
    var rep = buscarRepuesto(datos, repId);
    var prov = buscarProveedor(datos, provId || rep.proveedor_id);
    var tcb = num(sup.tc_base), tc90 = num(sup.tc_90);
    var f = 1 + num(sup.venta_pct) / 100;
    var atraso = num(sup.atraso_dias);
    var sigue = !!sup.precio_sigue_dolar;
    var cped = num(par.costo_pedido_bs), tasaCap = num(par.costo_capital_mensual);

    var hist = valores(datos.ventas[repId]);
    var ult = ultimos(hist, 24);
    var pr = pronostico(datos.ventas[repId], rep.tipo_demanda);
    var tasa = pr.unidades_mes * f / 30;
    var sigma = desvio(ult) * f;
    var plazoEsp = num(prov.plazo_normal_dias) + atraso;
    var stock = num(rep.stock_al_2026_11_10), camino = num(rep.en_transito_al_2026_11_10);
    var pos = stock + camino;
    var nec = necesidad(tasa, sigma, rep.clase_abc, plazoEsp, pos);
    // A es la cantidad de «¿Qué tengo que comprar?» (reposicion): la misma venta diaria, el día del pedido y los
    // días de cobertura, con el plazo de este proveedor más el atraso supuesto. B y C suman 30 y 60 días de esa venta.
    var vdR = ventaDiariaRepo(datos, repId, opc.hoy !== undefined ? opc.hoy : datos.corte) * f;
    var qA = cantidadRepo(datos.parametros, vdR, plazoEsp, pos);
    var qB = qA + techo(30 * vdR);
    var qC = qA + techo(60 * vdR);
    var cant = { A: [qA, 0], B: [qB, 0], C: [qC, 0], D: [Math.floor((qC + 1) / 2), qC - Math.floor((qC + 1) / 2)] };
    var cp = costoPuesto(rep, prov, tcb);
    var cu = cp.total_usd;
    var precio = num(rep.precio_venta_bs);
    var diaCamino = Math.floor(num(rep.plazo_normal_dias) / 2);
    var s90 = volatilidadDiaria(datos.tc.serie) * Math.sqrt(90);
    var nMeses = Math.ceil(H / 30);

    var acum = {};
    for (var a = 0; a < 4; a++) acum[ALTERNATIVAS[a]] = { gan: [], sumGan: 0, perd: 0, quiebres: 0, cap: 0, gana: 0 };
    var r = mulberry32(semilla);
    var meses = [];
    for (var i = 0; i < n; i++) {
      // Sorteos en orden fijo: no dependen de los supuestos, así cada futuro es el mismo al mover el dólar.
      for (var m = 0; m < nMeses; m++) meses[m] = ult[Math.floor(r() * ult.length)] * f;
      var zd = normalIH(r);
      var p1 = plazoSorteado(r, prov, atraso);
      var p2 = plazoSorteado(r, prov, atraso);
      var tcFin = tc90 * expSerie(s90 * zd - s90 * s90 / 2);
      var tc30 = tcb + (tcFin - tcb) * 30 / H;
      var mejorGan = 0, mejorAlt = -1;
      for (a = 0; a < 4; a++) {
        var L = ALTERNATIVAS[a];
        var q1 = cant[L][0], q2 = cant[L][1];
        var c1 = cu * tcb, c2 = cu * tc30;
        var viejo = stock, nuevo = 0, vendNuevo = 0, perd = 0, ingreso = 0, capSum = 0;
        for (var d = 0; d < H; d++) {
          if (d === diaCamino) viejo += camino;
          if (d === p1) nuevo += q1;
          if (q2 > 0 && d === 30 + p2) nuevo += q2;
          var mi = Math.floor(d / 30);
          if (mi > nMeses - 1) mi = nMeses - 1;
          var dem = meses[mi] / 30;
          var vv = Math.min(viejo, dem);
          viejo -= vv;
          var resto = dem - vv;
          var vn = Math.min(nuevo, resto);
          nuevo -= vn;
          vendNuevo += vn;
          resto -= vn;
          perd += resto;
          var precioDia = sigue ? precio * (tcb + (tcFin - tcb) * d / H) / tcb : precio;
          ingreso += (vv + vn) * precioDia;
          var pagado2 = q2 > 0 && d >= 30;
          var cap;
          if (vendNuevo <= q1) cap = (q1 - vendNuevo) * c1 + (pagado2 ? q2 * c2 : 0);
          else cap = (q1 + q2 - vendNuevo) * c2;
          capSum += cap;
        }
        var pedidos = (q1 > 0 ? 1 : 0) + (q2 > 0 ? 1 : 0);
        var residual = (q1 + q2 - vendNuevo) * cu * tcFin;
        var gan = ingreso - (q1 * c1 + q2 * c2) - cped * pedidos - capSum * tasaCap / 30 + residual;
        var ac = acum[L];
        ac.gan.push(gan);
        ac.sumGan += gan;
        ac.perd += perd;
        if (perd > 1e-6) ac.quiebres += 1;
        ac.cap += capSum / H;
        if (mejorAlt < 0 || gan > mejorGan) { mejorGan = gan; mejorAlt = a; }
      }
      acum[ALTERNATIVAS[mejorAlt]].gana += 1;
    }

    var puntajes = repartirCien(ALTERNATIVAS.map(function (L) { return acum[L].gana; }), n);
    var res = {};
    var mejor = "A";
    for (a = 0; a < 4; a++) {
      L = ALTERNATIVAS[a];
      ac = acum[L];
      var q = cant[L][0] + cant[L][1];
      var nped = (cant[L][0] > 0 ? 1 : 0) + (cant[L][1] > 0 ? 1 : 0);
      var orden = ac.gan.slice().sort(function (x, y) { return x - y; });
      var capital = n ? ac.cap / n : 0;
      res[L] = {
        cantidad: q, cantidad_hoy: cant[L][0], cantidad_30_dias: cant[L][1], pedidos: nped,
        costo: {
          fabrica_bs: redondear(cp.fabrica_bs * q, 2), flete_bs: redondear(cp.flete_bs * q, 2),
          gastos_bs: redondear(cp.gastos_bs * q, 2), total_bs: redondear(cp.total_bs * q, 2),
          pedidos_bs: cped * nped, flete_incluido: cp.flete_incluido
        },
        margen_dias: tasa > 0 ? redondear((pos + q - tasa * plazoEsp) / tasa, 0) : null,
        riesgo_quiebre: n ? redondear(100 * ac.quiebres / n, 0) : 0,
        unidades_perdidas: n ? ac.perd / n : 0,
        capital_inmovilizado_bs: capital,
        dias_venta_capital: tasa > 0 && cu > 0 ? redondear(capital / (tasa * cu * tcb), 0) : null,
        ganancia_media_bs: n ? ac.sumGan / n : 0,
        ganancia_p10_bs: n ? orden[Math.floor(0.1 * (n - 1))] : 0,
        futuros_ganados: ac.gana,
        puntaje: puntajes[a]
      };
      if (ac.gana > acum[mejor].gana) mejor = L;
    }
    res.mejor = mejor;
    res.info = {
      metodo: pr.metodo, unidades_mes: pr.unidades_mes, venta_dia: tasa, plazo_esperado: plazoEsp,
      reserva: nec.reserva, stock: stock, en_camino: camino, costo_unitario_bs: cp.total_bs,
      precio_bs: precio, volatilidad_90: s90, n: n, semilla: semilla
    };
    return res;
  }

  // Reparte 100 puntos según los futuros ganados (resto mayor), para que la suma dé siempre 100.
  function repartirCien(cuentas, n) {
    if (!n) return cuentas.map(function () { return 0; });
    var crudo = cuentas.map(function (c) { return 100 * c / n; });
    var base = crudo.map(function (x) { return Math.floor(x + EPS); });
    var falta = 100 - base.reduce(function (s, x) { return s + x; }, 0);
    var idx = crudo.map(function (x, i) { return i; });
    idx.sort(function (i, j) { var di = crudo[i] - base[i], dj = crudo[j] - base[j]; return di !== dj ? dj - di : i - j; });
    for (var k = 0; k < falta && k < idx.length; k++) base[idx[k]] += 1;
    return base;
  }

  function conSupuesto(sup, clave, valor) {
    var s = {};
    for (var k in sup) if (Object.prototype.hasOwnProperty.call(sup, k)) s[k] = sup[k];
    s[clave] = valor;
    return s;
  }

  function opcAnalisis(opc) {
    opc = opc || {};
    return { n: opc.n !== undefined ? opc.n : N_ANALISIS, semilla: opc.semilla, horizonte_dias: opc.horizonte_dias, hoy: opc.hoy };
  }

  // ---------------------------------------------------------------- dólar de quiebre y sensibilidad

  function quiebreDolar(datos, repId, provId, sup, opc) {
    var o = opcAnalisis(opc);
    var memo = {};
    function mejorEn(k) {
      if (memo[k] === undefined) memo[k] = simular(datos, repId, provId, conSupuesto(sup, "tc_90", (900 + 5 * k) / 100), o).mejor;
      return memo[k];
    }
    var antes = mejorEn(0), alFinal = mejorEn(QUIEBRE_PASOS);
    if (antes === alFinal) return null;
    var lo = 0, hi = QUIEBRE_PASOS, despues = alFinal;
    while (hi - lo > 1) {
      var mid = Math.floor((lo + hi) / 2);
      var m = mejorEn(mid);
      if (m === antes) lo = mid;
      else { hi = mid; despues = m; }
    }
    return { valor: (900 + 5 * hi) / 100, antes: antes, despues: despues };
  }

  function sensibilidad(datos, repId, provId, sup, opc) {
    var o = opcAnalisis(opc);
    var alt = simular(datos, repId, provId, sup, o).mejor;
    var casos = [["dolar", "tc_90", 9, 15], ["venta", "venta_pct", -30, 30], ["atraso", "atraso_dias", 0, 30]];
    var filas = casos.map(function (c, i) {
      var de = simular(datos, repId, provId, conSupuesto(sup, c[1], c[2]), o)[alt].ganancia_media_bs;
      var a = simular(datos, repId, provId, conSupuesto(sup, c[1], c[3]), o)[alt].ganancia_media_bs;
      return { supuesto: c[0], rango_bs: Math.abs(a - de), de: de, a: a, alternativa: alt, _i: i };
    });
    filas.sort(function (x, y) { return x.rango_bs !== y.rango_bs ? y.rango_bs - x.rango_bs : x._i - y._i; });
    filas.forEach(function (x) { delete x._i; });
    return filas;
  }

  // ---------------------------------------------------------------- alertas y presupuesto

  // Número finito y no negativo, o null. Un dato vacío no se convierte en cero (criterio de HU-09).
  function datoValido(x) {
    if (x === null || x === undefined || (typeof x === "string" && x.trim() === "")) return null;
    var v = Number(x);
    if (!isFinite(v) || v < 0) return null;
    return v;
  }

  // Lógica única de alertas (SCRUM-66 unida con HU-09). Ver motor_ref.alertas para el detalle.
  function alertas(datos, tc) {
    var filas = [];
    for (var i = 0; i < datos.repuestos.length; i++) {
      var rep = datos.repuestos[i];
      var prov = null;
      for (var j = 0; j < datos.proveedores.length; j++) if (datos.proveedores[j].proveedor_id === rep.proveedor_id) { prov = datos.proveedores[j]; break; }
      var ventas = datos.ventas[rep.repuesto_id] || [];
      var stock = datoValido(rep.stock_al_2026_11_10), camino = datoValido(rep.en_transito_al_2026_11_10);
      var s = datoValido(rep.punto_pedido_s), S = datoValido(rep.nivel_maximo_S);
      var plazo = prov ? datoValido(prov.plazo_normal_dias) : null;
      var motivos = [];
      if (stock === null || camino === null) motivos.push("STOCK_FALTANTE");
      if (plazo === null) motivos.push("PLAZO_FALTANTE");
      if (ventas.length === 0 || ventas.some(function (v) { return datoValido(v[1]) === null; })) motivos.push("DEMANDA_FALTANTE");
      if (s === null || S === null) motivos.push("REGLA_FALTANTE");
      var base = {id: rep.repuesto_id, clase: rep.clase_abc, tipo_demanda: rep.tipo_demanda, proveedor_id: rep.proveedor_id};
      if (motivos.length) {
        filas.push(Object.assign(base, {
          est: 3, etiqueta: ETIQUETAS[3], motivos: motivos, stock: stock, en_camino: camino,
          punto_pedido: s, nivel_maximo: S, plazo: plazo, margen_dias: null,
          demanda_entrega: null, faltante_previsto: null, cantidad_sugerida: 0,
          costo_bs: null, venta_mes: null, _m: null, _f: 0
        }));
        continue;
      }
      var pr = pronostico(ventas, rep.tipo_demanda);
      var tasa = pr.unidades_mes / 30;
      var pos = stock + camino;
      var demanda = tasa * plazo;
      var faltante = demanda > pos ? demanda - pos : 0;
      var margen = tasa > 0 ? (pos - s) / tasa : null;
      var est = pos <= s ? 0 : (margen !== null && margen < plazo ? 1 : 2);
      var cantidad = Math.max(Math.floor(S - pos + 0.5), 0);
      if (est < 2) cantidad = Math.max(cantidad, 1);
      var cp = costoPuesto(rep, prov, tc);
      filas.push(Object.assign(base, {
        est: est, etiqueta: ETIQUETAS[est], motivos: [], stock: stock, en_camino: camino,
        punto_pedido: s, nivel_maximo: S, plazo: plazo,
        margen_dias: margen === null ? null : Math.floor(margen + EPS),
        demanda_entrega: demanda, faltante_previsto: faltante,
        cantidad_sugerida: cantidad, costo_bs: redondear(cantidad * cp.total_bs, 2),
        venta_mes: pr.unidades_mes, _m: margen, _f: faltante
      }));
    }
    filas.sort(function (x, y) {
      if (x.est !== y.est) return x.est - y.est;
      if (x._f !== y._f) return y._f - x._f;
      if (x._m !== y._m) {
        if (x._m === null) return 1;
        if (y._m === null) return -1;
        return x._m - y._m;
      }
      return x.id < y.id ? -1 : x.id > y.id ? 1 : 0;
    });
    filas.forEach(function (x) { delete x._m; delete x._f; });
    return filas;
  }

  // ---------------------------------------------------------------- reposición «pide antes del…» (Piezta, fase 3A)

  // Regla nueva, en lenguaje simple (docs/simulador/MOTOR.md). Por repuesto:
  //   venta_diaria = unidades de los últimos 12 meses ÷ 365 × índice estacional general promedio de los días del plazo;
  //   posición = stock vigente + en camino; días que alcanza = posición ÷ venta_diaria;
  //   días para pedir = días que alcanza − (plazo + reserva); fecha límite = hoy + días para pedir.
  // Estados: pedir_ya (≤ 0 días), pronto (≤ umbral), bien, sin_ventas (nada en 12 meses: nunca se sugiere pedir) y
  // sin_datos (falta el stock o el plazo). Los parámetros (reserva, cobertura, umbral) están en datos.parametros.
  // Las ventas registradas en el portal llegan en datos.ventas_registradas ([[mes, repuesto, unidades], …]) y se suman
  // a las del histórico sin tocarlo. La ventana de 12 meses termina en el último mes del histórico del repuesto; las
  // ventas registradas después de ese mes también cuentan (son las más recientes).
  var REPO_ESTADOS = ["pedir_ya", "pronto", "bien", "sin_ventas", "sin_datos"];
  var REPO_ETIQUETAS = { pedir_ya: "Pedir ya", pronto: "Pronto", bien: "Bien", sin_ventas: "Sin ventas", sin_datos: "Sin datos" };
  var MESES_TXT = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

  // Calendario civil con enteros (H. Hinnant): igual en JavaScript y en Python, sin Date ni husos horarios.
  function diasDesdeCivil(y, m, d) {
    y -= m <= 2 ? 1 : 0;
    var era = Math.floor(y / 400), yoe = y - era * 400, mp = (m + 9) % 12;
    var doy = Math.floor((153 * mp + 2) / 5) + d - 1;
    var doe = yoe * 365 + Math.floor(yoe / 4) - Math.floor(yoe / 100) + doy;
    return era * 146097 + doe - 719468;
  }
  function civilDesdeDias(z) {
    z += 719468;
    var era = Math.floor(z / 146097), doe = z - era * 146097;
    var yoe = Math.floor((doe - Math.floor(doe / 1460) + Math.floor(doe / 36524) - Math.floor(doe / 146096)) / 365);
    var doy = doe - (365 * yoe + Math.floor(yoe / 4) - Math.floor(yoe / 100));
    var mp = Math.floor((5 * doy + 2) / 153), d = doy - Math.floor((153 * mp + 2) / 5) + 1, m = mp < 10 ? mp + 3 : mp - 9;
    return [yoe + era * 400 + (m <= 2 ? 1 : 0), m, d];
  }
  function fechaMas(iso, n) {
    var c = civilDesdeDias(diasDesdeCivil(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)), Number(iso.slice(8, 10))) + n);
    return c[0] + "-" + dos(c[1]) + "-" + dos(c[2]);
  }
  function fechaTxt(iso, hoy) {
    return Number(iso.slice(8, 10)) + " de " + MESES_TXT[Number(iso.slice(5, 7)) - 1] + (iso.slice(0, 4) !== hoy.slice(0, 4) ? " de " + iso.slice(0, 4) : "");
  }
  function parametroRepo(P, k) {
    var v = P ? Number(P[k]) : NaN;
    if (P === undefined || P === null || P[k] === undefined || P[k] === null || !isFinite(v) || v < 0) throw new Error("Falta el parámetro " + k + " en datos.parametros");
    return v;
  }
  function alcanzaTxt(posicion, dias) {
    if (posicion <= 0) return "no tienes stock";
    var s = Math.floor(dias / 7 + EPS);
    return "lo que tienes alcanza para " + (s < 1 ? "menos de una semana" : s === 1 ? "1 semana" : s + " semanas");
  }

  // Lo que reposicion pediría con este plazo: 0 si todavía no hace falta (estado «bien»), si no al menos 1.
  function cantidadRepo(P, vd, plazo, pos) {
    if (!(vd > 0)) return 0;
    var reserva = parametroRepo(P, "reserva_dias"), dp = pos / vd - (plazo + reserva);
    if (dp > parametroRepo(P, "umbral_pronto_dias") + EPS) return 0;
    return Math.max(techo(vd * (plazo + reserva + parametroRepo(P, "cobertura_dias") + Math.max(dp, 0)) - pos), 1);
  }
  function ventaDiariaRepo(datos, repId, hoy) {
    var R = reposicion(datos, 1, hoy);
    for (var i = 0; i < R.length; i++) if (R[i].id === repId) return R[i].venta_diaria || 0;
    return 0;
  }

  function reposicion(datos, tc, hoy) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(hoy))) throw new Error("La fecha de hoy va como AAAA-MM-DD");
    hoy = String(hoy);
    var P = datos.parametros, reserva = parametroRepo(P, "reserva_dias"), cobertura = parametroRepo(P, "cobertura_dias"),
        umbral = parametroRepo(P, "umbral_pronto_dias");
    var indice = temporadas(datos).total.indice;
    var reg = {};
    (datos.ventas_registradas || []).forEach(function (v) {
      var u = datoValido(v[2]), mes = String(v[0]);
      if (u === null || !/^\d{4}-\d{2}$/.test(mes)) return;
      if (!reg[v[1]]) reg[v[1]] = {};
      reg[v[1]][mes] = (reg[v[1]][mes] || 0) + u;
    });
    var filas = datos.repuestos.map(function (rep) {
      var id = rep.repuesto_id, prov = null;
      for (var j = 0; j < datos.proveedores.length; j++) if (datos.proveedores[j].proveedor_id === rep.proveedor_id) { prov = datos.proveedores[j]; break; }
      var stock = datoValido(rep.stock_al_2026_11_10), camino = datoValido(rep.en_transito_al_2026_11_10);
      var plazo = prov ? datoValido(prov.plazo_normal_dias) : null;
      var serie = datos.ventas[id] || [], fin = serie.length ? String(serie[serie.length - 1][0]) : hoy.slice(0, 7);
      var desde = mesMenos(fin, 11), u12 = 0, k;
      for (k = 0; k < serie.length; k++) {
        var u = datoValido(serie[k][1]);
        if (u !== null && String(serie[k][0]) >= desde) u12 += u;
      }
      var r = reg[id] || {}, regMeses = Object.keys(r).sort(), registradas = 0;
      regMeses.forEach(function (m) { if (m >= desde) registradas += r[m]; });
      u12 += registradas;
      var motivos = [];
      if (stock === null || camino === null) motivos.push("STOCK_FALTANTE");
      if (plazo === null || plazo <= 0) motivos.push("PLAZO_FALTANTE");
      var base = { id: id, proveedor_id: rep.proveedor_id, stock: stock, en_camino: camino, posicion: motivos.length ? null : stock + camino,
        plazo: plazo, unidades_12m: u12, registradas_12m: registradas, desde_mes: desde };
      var vacio = { venta_diaria: null, indice_temporada: null, dias_que_alcanza: null, semanas_que_alcanza: null,
        dias_para_pedir: null, fecha_limite: null, cantidad_sugerida: 0, costo_bs: 0 };
      if (motivos.length) {
        return Object.assign(base, vacio, { estado: "sin_datos", motivos: motivos,
          texto: "Faltan datos para decidir: " + (motivos.indexOf("STOCK_FALTANTE") >= 0 ? "el stock" : "") +
            (motivos.length === 2 ? " y " : "") + (motivos.indexOf("PLAZO_FALTANTE") >= 0 ? "el plazo del proveedor" : "") + "." });
      }
      if (!(u12 > 0)) {
        return Object.assign(base, vacio, { estado: "sin_ventas", motivos: [],
          texto: "No se vendió en los últimos 12 meses: no hace falta pedir." });
      }
      // Índice estacional general, promedio de los días que tarda el proveedor desde hoy (sin dato, cuenta 1).
      var suma = 0;
      for (k = 0; k < plazo; k++) { var ix = indice[Number(fechaMas(hoy, k).slice(5, 7)) - 1]; suma += ix === null || ix === undefined ? 1 : ix; }
      var factor = suma / plazo, vd = u12 / 365 * factor, pos = stock + camino;
      var dq = pos / vd, dp = dq - (plazo + reserva);
      var estado = dp <= EPS ? "pedir_ya" : dp <= umbral + EPS ? "pronto" : "bien";
      var fecha = fechaMas(hoy, Math.max(0, Math.floor(dp + EPS)));
      // Se pide el día de la fecha límite: para entonces se habrá vendido vd · dp de lo que hay hoy.
      var cantidad = cantidadRepo(P, vd, plazo, pos);
      var cp = costoPuesto(rep, prov, tc).total_bs;
      return Object.assign(base, {
        estado: estado, motivos: [], venta_diaria: vd, indice_temporada: factor, dias_que_alcanza: dq, semanas_que_alcanza: dq / 7,
        dias_para_pedir: dp, fecha_limite: fecha, cantidad_sugerida: cantidad, costo_bs: redondear(cantidad * cp, 2),
        texto: (estado === "pedir_ya" ? "Pide ya: " : "Pide antes del " + fechaTxt(fecha, hoy) + ": ") + alcanzaTxt(pos, dq) +
          " y el proveedor tarda " + plazo + " días."
      });
    });
    filas.forEach(function (x) { x.orden = REPO_ESTADOS.indexOf(x.estado); x.etiqueta = REPO_ETIQUETAS[x.estado]; });
    filas.sort(function (x, y) {
      if (x.orden !== y.orden) return x.orden - y.orden;
      if (x.dias_para_pedir !== y.dias_para_pedir) {
        if (x.dias_para_pedir === null) return 1;
        if (y.dias_para_pedir === null) return -1;
        return x.dias_para_pedir - y.dias_para_pedir;
      }
      return porClave(x.id, y.id);
    });
    return filas;
  }

  // Plan con presupuesto sobre las filas de reposicion: solo lo que hay que pedir (pedir_ya y pronto), ordenado por
  // estado y fecha límite. Va sumando el costo y marca «alcanza» mientras el acumulado no pase el presupuesto.
  function planPresupuesto(filasReposicion, presupuesto) {
    presupuesto = num(presupuesto);
    var filas = filasReposicion.filter(function (x) { return x.cantidad_sugerida > 0; }).map(function (x) {
      var c = {};
      for (var k in x) if (Object.prototype.hasOwnProperty.call(x, k)) c[k] = x[k];
      return c;
    });
    filas.sort(function (x, y) {
      if (x.orden !== y.orden) return x.orden - y.orden;
      if (x.fecha_limite !== y.fecha_limite) return porClave(x.fecha_limite, y.fecha_limite);
      return porClave(x.id, y.id);
    });
    var acum = 0, sigue = true;
    filas.forEach(function (x) {
      acum = redondear(acum + x.costo_bs, 2);
      sigue = sigue && acum <= presupuesto + EPS;
      x.acumulado_bs = acum;
      x.alcanza = sigue;
    });
    return filas;
  }

  // ---------------------------------------------------------------- almacén (Piezta, fase 3B)

  // Todo lo que muestra la pantalla «¿Qué tengo en el almacén?», sobre las mismas filas de reposicion: así las cifras
  // son las mismas en todas las pantallas. Devuelve también las frases, armadas con esas cifras.
  var MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var SEMANAS_BARRA = 52, TEMPORADA_ALTA = 1.1;
  function milesTxt(x) {
    var n = redondear(Math.abs(x), 0), s = String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (x < 0 && n !== 0 ? "−" : "") + s;
  }
  function plural(n, uno, varios) { return n === 1 ? uno : varios; }
  function diasEntre(desde, hasta) {
    var a = desde.split("-").map(Number), b = hasta.split("-").map(Number);
    return diasDesdeCivil(b[0], b[1], b[2]) - diasDesdeCivil(a[0], a[1], a[2]);
  }

  function almacen(datos, tc, hoy) {
    var filas = reposicion(datos, tc, hoy);
    var prov = {}, rep = {};
    datos.proveedores.forEach(function (p) { prov[p.proveedor_id] = p; });
    datos.repuestos.forEach(function (r) { rep[r.repuesto_id] = r; });
    var piezas = 0, camino = 0, valor = 0, parado = 0, cuenta = { pedir_ya: 0, pronto: 0, bien: 0, sin_ventas: 0, sin_datos: 0 };
    filas.forEach(function (f) {
      cuenta[f.estado] += 1;
      if (f.stock !== null) piezas += f.stock;
      if (f.en_camino !== null) camino += f.en_camino;
      var p = prov[rep[f.id].proveedor_id];
      if (f.stock !== null && p) {
        var v = f.stock * costoPuesto(rep[f.id], p, tc).total_bs;
        valor += v;
        if (f.estado === "sin_ventas") parado += v;
      }
    });
    valor = redondear(valor, 2); parado = redondear(parado, 2);
    var k = cuenta.pedir_ya;
    var resumen = {
      piezas: piezas, en_camino: camino, valor_bs: valor, pedir_ya: k, pronto: cuenta.pronto, bien: cuenta.bien,
      sin_ventas: cuenta.sin_ventas, sin_datos: cuenta.sin_datos,
      frase: "Tienes " + milesTxt(piezas) + " " + plural(piezas, "pieza guardada", "piezas guardadas") + " y " + milesTxt(camino) + " en camino.",
      frase_valor: plural(piezas, "Vale", "Valen") + " Bs " + milesTxt(valor) + ".",
      frase_estado: k > 0 ? k + " " + plural(k, "repuesto hay que pedirlo ya.", "repuestos hay que pedirlos ya.") : "Nada se acaba esta semana."
    };
    // Próximos pedidos: los que tienen fecha límite, del más cercano al más lejano.
    var proximos = filas.filter(function (f) { return f.fecha_limite !== null; }).map(function (f) {
      var dias = diasEntre(hoy, f.fecha_limite);
      return { id: f.id, estado: f.estado, etiqueta: f.etiqueta, fecha_limite: f.fecha_limite, dia: Number(f.fecha_limite.slice(8, 10)),
        mes: MESES_CORTOS[Number(f.fecha_limite.slice(5, 7)) - 1], anio: Number(f.fecha_limite.slice(0, 4)), dias_restantes: dias, plazo: f.plazo,
        detalle: (f.estado === "pedir_ya" ? "hoy" : "en " + dias + " " + plural(dias, "día", "días")) + " · el proveedor tarda " + f.plazo + " " + plural(f.plazo, "día", "días"),
        puede_pedir: f.estado === "pedir_ya" || f.estado === "pronto", cantidad_sugerida: f.cantidad_sugerida, costo_bs: f.costo_bs,
        proveedor_id: f.proveedor_id, texto: f.texto };
    });
    // ¿Cuánto te dura cada repuesto? Semanas que alcanza; la barra llena son 52 semanas. Los sin ventas van al final.
    var duracion = filas.filter(function (f) { return f.estado !== "sin_datos"; }).map(function (f) {
      var s = f.semanas_que_alcanza;
      return { id: f.id, estado: f.estado, semanas: s, pct_barra: s === null ? 100 : redondear(Math.min(s, SEMANAS_BARRA) / SEMANAS_BARRA * 100, 1),
        color: f.estado === "pedir_ya" ? "rojo" : f.estado === "pronto" ? "ambar" : f.estado === "sin_ventas" ? "gris" : "verde",
        hay: f.stock, vienen: f.en_camino,
        texto: "hay " + milesTxt(f.stock) + ", " + plural(f.en_camino, "viene ", "vienen ") + milesTxt(f.en_camino),
        semanas_txt: s === null ? "no se vendió en el año" : f.posicion <= 0 ? "sin stock" : s < 1 ? "menos de 1 semana" :
          Math.floor(s + EPS) >= SEMANAS_BARRA ? "más de un año" : Math.floor(s + EPS) + " " + plural(Math.floor(s + EPS), "semana", "semanas") };
    }).sort(function (a, b) {
      if ((a.semanas === null) !== (b.semanas === null)) return a.semanas === null ? 1 : -1;
      if (a.semanas !== b.semanas) return a.semanas - b.semanas;
      return porClave(a.id, b.id);
    });
    // Lo que no se vendió en todo el año: nunca se sugiere pedirlo.
    var sinV = filas.filter(function (f) { return f.estado === "sin_ventas"; }).map(function (f) { return { id: f.id, stock: f.stock }; });
    var sinVentas = { repuestos: sinV, valor_parado_bs: parado,
      titulo: sinV.length + " " + plural(sinV.length, "repuesto no se vendió", "repuestos no se vendieron") + " en todo el año",
      frase: "No vuelvas a " + plural(sinV.length, "pedirlo", "pedirlos") + " hasta que un cliente " + plural(sinV.length, "lo busque.", "los busque."),
      frase_parado: "Hay Bs " + milesTxt(parado) + " parados en " + plural(sinV.length, "él", "ellos") + "." };
    // Aviso de temporada: si el mes que viene vende más que un mes normal (índice general de Motor.temporadas).
    var idx = temporadas(datos).total.indice, mesSig = Number(fechaMas(hoy.slice(0, 8) + "01", 32).slice(5, 7));
    var ix = idx[mesSig - 1], temporada = null;
    if (ix !== null && ix !== undefined && ix >= TEMPORADA_ALTA - EPS) {
      var pct = redondear((ix - 1) * 100, 0);
      temporada = { mes: mesSig, indice: ix, pct: pct,
        texto: "Se viene temporada alta: en " + MESES_TXT[mesSig - 1] + " se vende un " + pct + " % más que un mes normal. Revisa tus pedidos antes de que empiece." };
    }
    return { hoy: hoy, filas: filas, resumen: resumen, proximos: proximos, duracion: duracion, sin_ventas: sinVentas, temporada: temporada };
  }

  // ---------------------------------------------------------------- menú de preguntas (Piezta, fase 4)

  // La frase-respuesta que va debajo de cada pregunta del menú, armada con los mismos cálculos de cada pantalla.
  function sinFicticio(s) { return String(s).replace(" (ficticio)", ""); }
  function dosDecimales(x) { return redondear(num(x), 2).toFixed(2).replace(".", ","); }
  function respuestasMenu(datos, tc, hoy) {
    tc = num(tc);
    var nom = {};
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { nom[c.repuesto_id] = c.nombre; });
    var nombre = function (id) { return nom[id] || id; };
    var T = dashboard(datos, tc, hoy), A = almacen(datos, tc, hoy), R = A.filas, umbral = parametroRepo(datos.parametros, "umbral_pronto_dias");
    var fraseCV = comoVamos(datos, tc, hoy, "12m").frase;   // la misma frase de arriba de la pantalla (fase 5)
    var k = A.resumen.pedir_ya, p = A.resumen.pronto;
    var comprar = k ? "Hay que pedir ya " + k + " " + plural(k, "repuesto", "repuestos") + (p ? " y pronto " + p + " más." : ".") :
      p ? "Nada que pedir hoy; " + p + " " + plural(p, "repuesto hay que pedirlo", "repuestos hay que pedirlos") + " en los próximos " + umbral + " días." :
      "Nada que pedir en los próximos " + umbral + " días.";
    // ¿Cuánto pido y a quién?: el repuesto más urgente, con el proveedor más barato y el más rápido para él.
    var urg = R.filter(function (f) { return f.fecha_limite !== null; })[0], cuanto = "Compara proveedores y prueba cuánto pedir antes de comprar.";
    if (urg) {
      var lista = compararProveedores(datos, urg.id, tc), barato = lista[0], rapido = lista.slice().sort(function (a, b) {
        return a.plazo_normal_dias - b.plazo_normal_dias || a.total_bs - b.total_bs || porClave(a.proveedor_id, b.proveedor_id); })[0];
      cuanto = "Para " + nombre(urg.id) + ", el más barato es " + sinFicticio(barato.nombre) + " (Bs " + milesTxt(barato.total_bs) + " por unidad)" +
        (rapido.proveedor_id === barato.proveedor_id ? " y también el más rápido (" + rapido.plazo_normal_dias + " días)." :
          " y el más rápido, " + sinFicticio(rapido.nombre) + " (" + rapido.plazo_normal_dias + " días).");
    }
    // ¿Qué se vende más?: el repuesto con más unidades en los últimos 12 meses (empate: el código menor).
    var top = R.filter(function (f) { return f.unidades_12m > 0; }).sort(function (a, b) { return b.unidades_12m - a.unidades_12m || porClave(a.id, b.id); })[0];
    var queSeVende = top ? "Lo que más se vendió en los últimos 12 meses: " + nombre(top.id) + ", " + milesTxt(top.unidades_12m) + " " + plural(top.unidades_12m, "unidad", "unidades") + "."
      : "En los últimos 12 meses no hubo ventas.";
    var cli = T.clientes[0];
    var quien = cli ? "Tu mejor cliente es " + sinFicticio(cli.nombre) + ": " + milesTxt(cli.pct_total) + " % de todo lo vendido." : "Todavía no hay compras de clientes.";
    return {
      "como-vamos": fraseCV, comprar: comprar, almacen: A.resumen.frase + " " + A.resumen.frase_valor, "cuanto-y-a-quien": cuanto,
      "que-se-vende": queSeVende, "quien-me-compra": quien,
      cotizar: "Cotiza con el dólar oficial de hoy, Bs " + dosDecimales(tc) + ", y registra cada venta.",
      "como-funciona": "Las técnicas de minería de datos que hay detrás de cada respuesta, con sus cuentas."
    };
  }

  // ---------------------------------------------------------------- ¿Cómo vamos? (Piezta, fase 5)

  // Todo lo que muestra la pantalla «¿Cómo vamos?»: la frase de arriba, las tres tarjetas, las ventas de cada mes, la
  // temporada, quién compra (por tipo de cliente) y qué se vende (por tipo de repuesto). periodo: "12m" (los últimos
  // 12 meses con datos, contra los 12 anteriores) o "todo" (desde el primer mes con ventas). Las cifras salen de
  // dashboard (ventas por cliente a precio de lista con el dólar de hoy), reposicion, almacen y temporadas.
  var COLORES_DONA = ["#3451C7", "#7B93F0", "#B7C5FA", "#DFE4F2", "#5E6272"], PORCIONES_DONA = 5, BARRAS_TIPO = 5;
  function pctTxt(x) { var r = redondear(num(x), 1); return (r % 1 === 0 ? String(r) : r.toFixed(1).replace(".", ",")) + " %"; }
  function mayuscula(s) { s = String(s); return s.charAt(0).toUpperCase() + s.slice(1); }
  function mesLargo(m) { return MESES_TXT[num(m.slice(5, 7)) - 1] + " de " + m.slice(0, 4); }
  // «27 de noviembre de 2026» (formato de fechas de Piezta).
  function fechaCorta(iso) { var p = String(iso).split("-"); return num(p[2]) + " de " + MESES_TXT[num(p[1]) - 1] + " de " + p[0]; }
  // «Taller mecánico» → «talleres mecánicos», «Flota de empresa» → «flotas de empresa»: plural de las palabras antes
  // de « de » (la «y» queda igual), y el artículo según la primera palabra.
  function pluralNombre(s) {
    var t = String(s).toLowerCase(), i = t.indexOf(" de "), cab = i < 0 ? t : t.slice(0, i), resto = i < 0 ? "" : t.slice(i);
    cab = cab.split(" ").map(function (w) {
      if (w === "y" || /s$/.test(w)) return w;
      if (/ón$/.test(w)) return w.slice(0, -2) + "ones";
      if (/z$/.test(w)) return w.slice(0, -1) + "ces";
      return /[lrndj]$/.test(w) ? w + "es" : w + "s";   // «kit» → «kits», «taller» → «talleres»
    }).join(" ");
    return { texto: cab + resto, articulo: /as$/.test(cab.split(" ")[0]) ? "las" : "los" };
  }
  // El pie de las pantallas de negocio: hasta qué mes hay ventas y la fecha y el valor del dólar.
  function pieTexto(ultimoMes, tc, fechaDolar) {
    return (ultimoMes ? "Ventas hasta " + mesLargo(ultimoMes) + "; clientes, precios y stock de demostración." : "Sin ventas registradas.") +
      (fechaDolar ? " Dólar oficial del " + fechaCorta(fechaDolar) + ": Bs " + dosDecimales(tc) + "." : "");
  }
  // Dona por tipo de cliente: 5 porciones como máximo (de la quinta en adelante se juntan en «Otros»), el % mayor al
  // centro y el título como conclusión. cl: [{tipo, monto_bs}] de mayor a menor. La usan comoVamos y quienMeCompra.
  function donaTipos(cl) {
    var tot = cl.reduce(function (s, x) { return s + x.monto_bs; }, 0);
    if (cl.length > PORCIONES_DONA) {
      var otros = cl.slice(PORCIONES_DONA - 1).reduce(function (s, x) { return s + x.monto_bs; }, 0);
      cl = cl.slice(0, PORCIONES_DONA - 1).concat([{ tipo: "Otros", monto_bs: otros }]);
    }
    var porciones = cl.map(function (x, i) {
      var p = pluralNombre(x.tipo), pc = tot > 0 ? x.monto_bs / tot * 100 : 0;
      return { tipo: x.tipo, etiqueta: mayuscula(p.texto), monto_bs: redondear(x.monto_bs, 2), pct: redondear(pc, 1), pct_txt: pctTxt(pc), color: COLORES_DONA[i] };
    });
    var p0 = porciones.length ? pluralNombre(cl[0].tipo) : null;
    return {
      titulo: !p0 ? "Todavía no hay compras de clientes" : porciones[0].pct > 50 ? mayuscula(p0.articulo + " " + p0.texto) + " son más de la mitad de tus ventas"
        : mayuscula(p0.articulo + " " + p0.texto) + " son los que más te compran",
      porciones: porciones, centro_pct: porciones.length ? porciones[0].pct_txt : "", centro_txt: porciones.length ? p0.texto.split(" ")[0] : "",
      aria: porciones.map(function (x) { return x.etiqueta + " " + x.pct_txt; }).join(", ")
    };
  }
  function comoVamos(datos, tc, hoy, periodo, fechaDolar) {
    tc = num(tc); periodo = periodo === "todo" ? "todo" : "12m";
    var T = dashboard(datos, tc, hoy), C = T.en_curso;
    var pie = pieTexto(C ? C.mes : T.ultimo_mes, tc, fechaDolar);
    if (!T.meses.length) return { vacio: true, periodo: periodo, frase: C ? "Este mes va en curso: todavía no hay un mes completo para comparar." : "Todavía no hay ventas registradas.", pie: pie, periodos: [] };
    var ult = T.ultimo_mes, d12 = mesMenos(ult, 11), d24 = mesMenos(ult, 23), desde = periodo === "12m" ? d12 : T.meses[0];
    var meses = T.demanda_mes.filter(function (m) { return m.mes >= desde; });
    var bs = 0, u = 0, prevU = 0;
    meses.forEach(function (m) { bs += m.monto_bs; u += m.unidades; });
    T.demanda_mes.forEach(function (m) { if (m.mes >= d24 && m.mes < d12) prevU += m.unidades; });
    var cmp = periodo === "12m" && T.prev12_bs > 0 ? (bs - T.prev12_bs) / T.prev12_bs * 100 : null;
    var cmpU = periodo === "12m" && prevU > 0 ? (u - prevU) / prevU * 100 : null;
    var masMenos = function (v) { return redondear(Math.abs(v), 0) === 0 ? "lo mismo que el año pasado" : milesTxt(Math.abs(v)) + " % " + (v > 0 ? "más" : "menos") + " que el año pasado"; };
    // La frase compara los últimos 12 meses COMPLETOS con los 12 anteriores: el mes en curso no cuenta.
    var frase = periodo === "12m" ? "En los últimos 12 meses completos vendiste Bs " + milesTxt(bs) + (cmp === null ? "." : redondear(Math.abs(cmp), 0) === 0 ? ", lo mismo que en los 12 anteriores." :
        ", un " + milesTxt(Math.abs(cmp)) + " % " + (cmp > 0 ? "más" : "menos") + " que en los 12 anteriores.")
      : "Desde " + mesLargo(T.meses[0]) + " vendiste Bs " + milesTxt(bs) + " en " + meses.length + " " + plural(meses.length, "mes", "meses") + ".";
    // Las tarjetas «Para comprar hoy» y «Dinero parado» son de hoy: no cambian con el período.
    var R = reposicion(datos, tc, hoy), ya = R.filter(function (a) { return a.estado === "pedir_ya"; });
    var costoYa = redondear(ya.reduce(function (s, a) { return s + num(a.costo_bs || 0); }, 0), 2);
    var SV = almacen(datos, tc, hoy).sin_ventas, nSV = SV.repuestos.length;
    var plazoMax = R.reduce(function (m, a) { return a.plazo !== null && a.plazo !== undefined && num(a.plazo) > m ? num(a.plazo) : m; }, 0);
    // Ventas de cada mes: el mes más alto (empate: el más reciente) y el promedio.
    var pico = 0; meses.forEach(function (m, i) { if (m.monto_bs >= meses[pico].monto_bs) pico = i; });
    var prom = bs / meses.length, nomMes = function (m) { return periodo === "12m" ? MESES_TXT[num(m.slice(5, 7)) - 1] : mesLargo(m); };
    var barras = meses.map(function (m, i) {
      return { mes: m.mes, etiqueta: periodo === "12m" ? MESES_CORTOS[num(m.mes.slice(5, 7)) - 1] : (m.mes.slice(5) === "01" || i === 0 ? m.mes.slice(0, 4) : ""),
        monto_bs: redondear(m.monto_bs, 2), alto_pct: redondear(meses[pico].monto_bs > 0 ? m.monto_bs / meses[pico].monto_bs * 100 : 0, 1), mayor: i === pico, en_curso: false };
    });
    // El mes en curso va al final, con otro tono y «(en curso)»: no es el mejor mes ni entra en el promedio.
    var curso = null;
    if (C) {
      var nomC = mayuscula(MESES_TXT[num(C.mes.slice(5, 7)) - 1]);
      curso = { mes: C.mes, monto_bs: redondear(C.monto_bs, 2), unidades: C.unidades, etiqueta: nomC + " (en curso)",
        texto: nomC + " va en curso (Bs " + milesTxt(C.monto_bs) + " hasta hoy): no cuenta para el mejor mes, el promedio ni la comparación." };
      barras.push({ mes: C.mes, etiqueta: periodo === "12m" ? MESES_CORTOS[num(C.mes.slice(5, 7)) - 1] : "", monto_bs: curso.monto_bs,
        alto_pct: redondear(meses[pico].monto_bs > 0 ? Math.min(100, C.monto_bs / meses[pico].monto_bs * 100) : 0, 1), mayor: false, en_curso: true });
    }
    // Temporada: el mes que más se vende en un año normal (todas las ventas de carparts), si pasa del 10 % más.
    var ind = temporadas(datos).total.indice, mt = -1;
    ind.forEach(function (x, i) { if (x !== null && (mt < 0 || x > ind[mt])) mt = i; });
    var temporada = mt >= 0 && ind[mt] >= TEMPORADA_ALTA ? "En " + MESES_TXT[mt] + " se vende " + milesTxt((ind[mt] - 1) * 100) + " % más que en un mes normal." +
      (plazoMax > 0 ? " Haz tus pedidos con tiempo: los proveedores tardan hasta " + milesTxt(plazoMax) + " días." : "") : null;
    // Quién te compra (tipo de cliente) y qué vendes (tipo de repuesto), en el período.
    var tipoCli = {}, tipoRep = {};
    datos.clientes.lista.forEach(function (c) { tipoCli[c.cliente_id] = c.tipo || "Sin tipo"; });
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { tipoRep[c.repuesto_id] = c.categoria || "Sin tipo"; });
    var porCli = {}, porRep = {};
    filasVenta(datos, tc).forEach(function (f) {
      if (f.mes < desde || f.mes > ult) return;
      var a = tipoCli[f.cli], b = tipoRep[f.rep] || "Sin tipo";
      porCli[a] = (porCli[a] || 0) + f.bs; porRep[b] = (porRep[b] || 0) + f.bs;
    });
    var orden = function (o) { return Object.keys(o).map(function (k) { return { tipo: k, monto_bs: o[k] }; })
      .sort(function (a, b) { return b.monto_bs - a.monto_bs || porClave(a.tipo, b.tipo); }); };
    var DC = donaTipos(orden(porCli));
    var rp = orden(porRep), mxR = rp.length ? rp[0].monto_bs : 0, r0 = rp.length ? pluralNombre(rp[0].tipo) : null;
    var tipos = rp.map(function (x) {
      return { tipo: x.tipo, monto_bs: redondear(x.monto_bs, 2), monto_txt: milesTxt(x.monto_bs), ancho_pct: redondear(mxR > 0 ? x.monto_bs / mxR * 100 : 0, 1) };
    });
    return {
      vacio: false, periodo: periodo,
      periodos: [{ k: "12m", t: "Últimos 12 meses" }, { k: "todo", t: "Desde " + T.meses[0].slice(0, 4) }],
      frase: frase, ventas_bs: redondear(bs, 2), cambio_pct: cmp === null ? null : redondear(cmp, 1),
      piezas: { valor: u, cambio_pct: cmpU === null ? null : redondear(cmpU, 1), baja: cmpU !== null && redondear(cmpU, 0) < 0,
        texto: cmpU === null ? "en " + meses.length + " " + plural(meses.length, "mes", "meses") : mayuscula(masMenos(cmpU)) },
      comprar: { n: ya.length, valor_txt: ya.length + " " + plural(ya.length, "repuesto", "repuestos"), costo_bs: costoYa,
        texto: ya.length ? "Bs " + milesTxt(costoYa) : "Nada que pedir hoy" },
      parado: { valor_bs: redondear(SV.valor_parado_bs, 2), valor_txt: "Bs " + milesTxt(SV.valor_parado_bs), n: nSV,
        texto: nSV ? "en " + nSV + " " + plural(nSV, "repuesto que no se vendió", "repuestos que no se vendieron") + " en todo el año" : "Ningún repuesto lleva un año sin venderse" },
      meses: {
        // Si el mejor mes se llama igual que el mes en curso (dos «dic» en el gráfico), va con el año.
        titulo: mayuscula(curso && curso.mes.slice(5) === meses[pico].mes.slice(5) ? mesLargo(meses[pico].mes) : nomMes(meses[pico].mes)) + " fue tu mejor mes",
        sub: "Ventas de cada mes en bolivianos. La línea es tu promedio: Bs " + milesTxt(prom) + " al mes.",
        promedio_bs: redondear(prom, 2), promedio_pct: redondear(meses[pico].monto_bs > 0 ? prom / meses[pico].monto_bs * 100 : 0, 1), barras: barras,
        aria: "Ventas de cada mes de " + mesLargo(meses[0].mes) + " a " + mesLargo(ult) + ". El más alto es " + mesLargo(meses[pico].mes) +
          ", con Bs " + milesTxt(meses[pico].monto_bs) + "; el promedio es Bs " + milesTxt(prom) + " al mes." +
          (curso ? " " + mesLargo(curso.mes) + " va en curso, con Bs " + milesTxt(curso.monto_bs) + " hasta hoy." : ""),
        en_curso: curso
      },
      temporada: temporada,
      clientes: { titulo: DC.titulo, sub: "Quién te compra, en bolivianos.", porciones: DC.porciones, centro_pct: DC.centro_pct, centro_txt: DC.centro_txt, aria: DC.aria },
      tipos: { titulo: r0 ? mayuscula(r0.articulo + " " + r0.texto) + " son lo que más vendes" : "Todavía no hay ventas", sub: "Ventas por tipo de repuesto, en bolivianos.",
        lista: tipos, primeros: BARRAS_TIPO, ver_todos: tipos.length > BARRAS_TIPO ? "Ver los " + tipos.length + " tipos" : null,
        aria: tipos.map(function (x) { return x.tipo + " Bs " + x.monto_txt; }).join(", ") },
      pie: pie
    };
  }

  // ---------------------------------------------------------------- ¿Qué se vende más? (Piezta, fase 7)

  // Junta lo que muestran Importancia y ritmo de venta (rotacion), Temporadas (temporadas) y la Predicción de ventas
  // (datos.prediccion, de src/analisis/prediccion_venta), con los nombres simples de REGLAS.md, y la acción de reposicion.
  var CLASES_SIMPLES = { A: "Imprescindibles", B: "Importantes", C: "Ocasionales" }, COLORES_ABC = { A: "#3451C7", B: "#7B93F0", C: "#B7C5FA" };
  var CHIPS = { alta: "Muy probable", media: "Posible", baja: "Poco probable" }, PRIMEROS_PRED = 10;
  function accionVenta(nivel, a, hoy) {
    if (!a || a.estado === "sin_datos") return "Falta el stock o el plazo para decidir.";
    if (a.estado === "sin_ventas") return "No lo pidas: no se vendió en todo el año.";
    if (a.estado === "pedir_ya") return nivel === "baja" ? "Pide lo justo: te queda poco, aunque es poco probable que se venda." : "Pídelo ya: te queda poco" + (nivel === "alta" ? " y es muy probable que se venda." : ".");
    if (a.estado === "pronto") return "Pídelo antes del " + fechaTxt(a.fecha_limite, hoy) + (nivel === "alta" ? ": es muy probable que se venda." : ".");
    return nivel === "alta" ? "Tienes para venderlo: no hace falta pedir." : "No hace falta pedir.";
  }
  function queSeVende(datos, tc, hoy, fechaDolar) {
    tc = num(tc);
    var nom = {};
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { nom[c.repuesto_id] = c.nombre; });
    var nombre = function (id) { return nom[id] || id; };
    var RT = rotacion(datos, tc), filas = RT.repuestos.filter(function (r) { return !r.sin_datos && r.clase_abc; });
    var clases = ["A", "B", "C"].map(function (k) {
      var de = filas.filter(function (r) { return r.clase_abc === k; }), pct = de.reduce(function (s, r) { return s + r.pct_valor; }, 0);
      return { k: k, nombre: CLASES_SIMPLES[k], n: de.length, pct: redondear(pct, 1), pct_txt: milesTxt(pct) + " %", color: COLORES_ABC[k],
        texto: de.length + " " + plural(de.length, "repuesto", "repuestos") + " · " + milesTxt(pct) + " % de tus ventas",
        repuestos: de.map(function (r) { return { id: r.id, nombre: nombre(r.id) }; }) };
    });
    var A = clases[0];
    var frase = A.n ? A.n + " " + plural(A.n, "repuesto no puede faltar: deja", "repuestos no pueden faltar: dejan") + " el " + A.pct_txt + " de tus ventas."
      : "Todavía no hay ventas para ordenar tus repuestos.";
    // Temporada: cuánto se vende cada mes de un año normal comparado con un mes normal (todos los repuestos juntos).
    var ind = temporadas(datos).total.indice, mx = 0, pico = -1;
    ind.forEach(function (x, i) { if (x !== null && x > mx) { mx = x; pico = i; } });
    var vsNormal = function (x) { var v = redondear((x - 1) * 100, 0); return v === 0 ? "igual" : (v > 0 ? "+" : "−") + milesTxt(Math.abs(v)) + " %"; };
    var cambio = function (x) { var v = redondear((x - 1) * 100, 0); return v === 0 ? "como un mes normal" : milesTxt(Math.abs(v)) + " % " + (v > 0 ? "más" : "menos"); };
    var meses = ind.map(function (x, i) {
      return { mes: MESES_CORTOS[i], nombre: MESES_TXT[i], indice: x === null ? null : redondear(x, 3), alto_pct: x === null || !mx ? 0 : redondear(x / mx * 100, 1),
        alta: x !== null && x >= TEMPORADA_ALTA, pico: i === pico, vs_normal: x === null ? "—" : vsNormal(x) };
    });
    var temporada = {
      frase: pico < 0 ? "Todavía no hay meses para comparar." : mayuscula(MESES_TXT[pico]) + " se vende " + cambio(ind[pico]) + " que un mes normal.",
      normal_pct: mx ? redondear(100 / mx, 1) : 0, meses: meses, nota: "El calendario de ventas viene de la base pública carparts.",
      aria: "Cuánto se vende cada mes comparado con un mes normal: " + ind.map(function (x, i) {
        return x === null ? null : MESES_TXT[i] + " " + vsNormal(x);
      }).filter(function (s) { return s !== null; }).join(", ") + "."
    };
    // Próximo mes: el nivel del modelo de SCRUM-80 con nombre simple y la acción según «pide antes del…».
    var P = datos.prediccion || { predicciones: [] }, R = {};
    reposicion(datos, tc, hoy).forEach(function (a) { R[a.id] = a; });
    var lista = (P.predicciones || []).slice().sort(function (a, b) { return b.probabilidad - a.probabilidad || porClave(a.repuesto_id, b.repuesto_id); })
      .map(function (p) {
        var a = R[p.repuesto_id], cien = redondear(p.probabilidad * 100, 0);
        return { id: p.repuesto_id, nombre: nombre(p.repuesto_id), nivel: p.nivel, chip: CHIPS[p.nivel] || p.nivel, de_cada_100: cien,
          info: "En " + cien + " de cada 100 casos como este, el repuesto se vendió el mes siguiente.",
          estado: a ? a.estado : null, accion: accionVenta(p.nivel, a, hoy) };
      });
    var cuenta = function (n) { return lista.filter(function (x) { return x.nivel === n; }).length; };
    return {
      frase: frase, clases: clases,
      barra_aria: clases.map(function (c) { return c.nombre + ": " + c.texto; }).join("; ") + ".",
      acumulan: { n: RT.acumulacion, valor_bs: redondear(RT.valor_acumulado_bs, 2), valor_txt: "Bs " + milesTxt(RT.valor_acumulado_bs),
        texto: RT.acumulacion ? RT.acumulacion + " " + plural(RT.acumulacion, "repuesto se está acumulando", "repuestos se están acumulando") + ": hay Bs " + milesTxt(RT.valor_acumulado_bs) + " parados en ellos."
          : "Ningún repuesto se está acumulando." },
      temporada: temporada,
      prediccion: { mes: P.mes_predicho ? mesLargo(P.mes_predicho) : "", lista: lista, primeros: PRIMEROS_PRED,
        ver_todos: lista.length > PRIMEROS_PRED ? "Ver los " + lista.length : null,
        resumen: lista.length ? "Para " + mesLargo(P.mes_predicho) + ": " + cuenta("alta") + " muy " + plural(cuenta("alta"), "probable", "probables") + ", " +
          cuenta("media") + " " + plural(cuenta("media"), "posible", "posibles") + " y " + cuenta("baja") + " poco " + plural(cuenta("baja"), "probable", "probables") + "." : "Todavía no hay predicción." },
      pie: pieTexto(dashboard(datos, tc).ultimo_mes, tc, fechaDolar)
    };
  }

  // ---------------------------------------------------------------- ¿Quién me compra? (Piezta, fase 8)

  // Todo lo que muestra «¿Quién me compra?», con las cifras de dashboard (compras por cliente, últimos 6 meses contra
  // los 6 anteriores, trimestres) y tableroClientes (tipo de cliente y sus repuestos más comprados).
  var BAJA_CLIENTE_PCT = 30, MEJORES_CLIENTES = 5;
  var CHIP_CLIENTE = { sube: ["mas", "Compra más"], baja: ["menos", "Compra menos"], estable: ["igual", "Igual"], nuevo: ["nuevo", "Cliente nuevo"], "sin compras": ["sin", "Sin compras"] };
  function trimestreTxt(t) { var q = num(t.slice(6)); return MESES_CORTOS[(q - 1) * 3] + "–" + MESES_CORTOS[q * 3 - 1] + " " + t.slice(0, 4); }
  // hoy: el mes en curso no entra en la tendencia (últimos 6 meses completos contra los 6 anteriores) ni en lo vendido.
  function quienMeCompra(datos, tc, fechaDolar, hoy) {
    tc = num(tc);
    var T = dashboard(datos, tc, hoy), TC = tableroClientes(datos, tc, hoy), pie = pieTexto(T.ultimo_mes, tc, fechaDolar);
    var nota = "Los clientes son de demostración: sus nombres y compras se inventaron sobre las ventas reales de carparts.";
    if (!T.clientes.length) return { vacio: true, frase: "Todavía no hay compras de clientes.", nota: nota, pie: pie };
    var nom = {}, info = {};
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { nom[c.repuesto_id] = c.nombre; });
    TC.clientes.forEach(function (c) { info[c.id] = c; });
    // La mitad de las ventas: cuántos clientes, de mayor a menor, hacen falta para llegar al 50 %.
    var ac = 0, n = 0;
    while (n < T.clientes.length && ac < 50 - EPS) { ac += T.clientes[n].pct_total; n++; }
    var frase = "La mitad de tus ventas viene de " + n + " " + plural(n, "cliente", "clientes") + ".";
    var k = Math.min(MEJORES_CLIENTES, T.clientes.length);
    var sub = "Tus " + k + " mejores clientes dejan el " + milesTxt(T.top5_pct) + " % de lo vendido desde " + mesLargo(T.meses[0]) + ".";
    var ultima = function (c) { return "Última compra: " + mesLargo(c.ultima_compra); };
    var chip = function (c) {
      var x = CHIP_CLIENTE[c.tendencia] || ["igual", c.tendencia];
      return { k: x[0], txt: x[1], info: "Últimos 6 meses: Bs " + milesTxt(c.ult6_bs) + "; los 6 anteriores: Bs " + milesTxt(c.prev6_bs) + "." };
    };
    var mx = T.clientes[0].monto_bs;
    var mejores = T.clientes.slice(0, k).map(function (c) {
      return { id: c.id, nombre: sinFicticio(c.nombre), monto_bs: redondear(c.monto_bs, 2), monto_txt: "Bs " + milesTxt(c.monto_bs),
        ancho_pct: redondear(mx > 0 ? c.monto_bs / mx * 100 : 0, 1), chip: chip(c), ultima: ultima(c) };
    });
    var bajan = T.clientes.filter(function (c) { return c.variacion_pct !== null && c.variacion_pct <= -BAJA_CLIENTE_PCT + EPS; })
      .sort(function (a, b) { return a.variacion_pct - b.variacion_pct || porClave(a.id, b.id); })
      .map(function (c) {
        return { id: c.id, nombre: sinFicticio(c.nombre), tipo: info[c.id] ? info[c.id].tipo : "", ultima: ultima(c),
          sugerencia: c.ult6_bs <= 0 ? "Llámale: no te compró nada en los últimos 6 meses." : "Llámale: compró " + milesTxt(Math.abs(c.variacion_pct)) + " % menos que antes." };
      });
    var dona = donaTipos(TC.por_tipo.map(function (x) { return { tipo: x.tipo, monto_bs: x.monto_bs }; })
      .sort(function (a, b) { return b.monto_bs - a.monto_bs || porClave(a.tipo, b.tipo); }));
    // Ficha de cada cliente para el panel: compras por trimestre y sus 3 repuestos más comprados.
    var fichas = {};
    T.clientes.forEach(function (c) {
      var i = info[c.id] || {}, mxT = Math.max.apply(null, c.trimestres.concat([0]));
      var tri = T.trimestres.map(function (t, j) { return { t: t, etiqueta: trimestreTxt(t), monto_bs: redondear(c.trimestres[j], 2), alto_pct: redondear(mxT > 0 ? c.trimestres[j] / mxT * 100 : 0, 1) }; });
      fichas[c.id] = {
        id: c.id, nombre: sinFicticio(c.nombre), tipo: i.tipo || "", zona: i.zona || "", monto_txt: "Bs " + milesTxt(c.monto_bs),
        pct_txt: milesTxt(c.pct_total) + " % de tus ventas", ultima: ultima(c), chip: chip(c), trimestres: tri,
        trim_aria: "Compras por trimestre de " + sinFicticio(c.nombre) + ": " + tri.map(function (x) { return x.etiqueta + " Bs " + milesTxt(x.monto_bs); }).join(", ") + ".",
        top: (i.top || []).map(function (r) { return { id: r.id, nombre: nom[r.id] || r.id, texto: milesTxt(r.unidades) + " " + plural(num(r.unidades), "unidad", "unidades") }; })
      };
    });
    return {
      vacio: false, frase: frase, sub: sub, dona: dona, mejores: mejores,
      mejores_aria: mejores.map(function (x) { return x.nombre + " " + x.monto_txt; }).join(", ") + ".",
      bajan: bajan, bajan_titulo: bajan.length ? bajan.length + " " + plural(bajan.length, "cliente bajó", "clientes bajaron") + " sus compras un " + BAJA_CLIENTE_PCT + " % o más" : "Ningún cliente bajó sus compras",
      fichas: fichas, nota: nota, pie: pie
    };
  }

  // ---------------------------------------------------------------- ¿Qué tengo que comprar? (Piezta)

  // Todo lo que muestra la pantalla «¿Qué tengo que comprar?», sobre las filas de reposicion (regla «pide antes del…»).
  // pedidos: los pedidos a proveedores del servidor ([{numero, repuesto_id, proveedor_id, cantidad, costo_bs,
  // fecha_pedido, fecha_llegada_estimada, estado}]); un repuesto con un pedido en camino hecho hoy queda en «Pedir hoy»
  // como «Pedido el …», aunque con lo que viene en camino ya no haga falta pedirlo.
  function hechoHoy(pedidos, hoy) {
    var o = {};
    (pedidos || []).forEach(function (p) {
      if (p.estado !== "en_camino" || String(p.fecha_pedido).slice(0, 10) !== hoy) return;
      if (!o[p.repuesto_id] || porClave(o[p.repuesto_id].numero, p.numero) < 0) o[p.repuesto_id] = p;
    });
    return o;
  }
  function queComprar(datos, tc, hoy, fechaDolar, pedidos) {
    tc = num(tc); hoy = String(hoy);
    var R = reposicion(datos, tc, hoy), P = datos.parametros, reserva = parametroRepo(P, "reserva_dias"), umbral = parametroRepo(P, "umbral_pronto_dias");
    var nom = {}, prov = {}, rep = {}, hechos = hechoHoy(pedidos, hoy);
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { nom[c.repuesto_id] = c.nombre; });
    datos.proveedores.forEach(function (p) { prov[p.proveedor_id] = p; });
    datos.repuestos.forEach(function (r) { rep[r.repuesto_id] = r; });
    var nombre = function (id) { return nom[id] || id; };
    var dias = function (n) { return milesTxt(n) + " " + plural(redondear(n, 0), "día", "días"); };
    // Una tarjeta de «Pedir hoy»: cuánto queda, quién lo trae, cuánto pedir y la barra «alcanza / tarda».
    var tarjeta = function (f) {
      var p = prov[f.proveedor_id], h = hechos[f.id], necesita = f.plazo + reserva;
      var alcanza = f.dias_que_alcanza === null ? null : Math.max(0, Math.floor(f.dias_que_alcanza + EPS));
      var escala = Math.max(alcanza || 0, necesita), x = {
        id: f.id, nombre: nombre(f.id), proveedor_id: f.proveedor_id, proveedor: p ? sinFicticio(p.nombre) : f.proveedor_id,
        stock: f.stock, en_camino: f.en_camino, plazo: f.plazo, cantidad: f.cantidad_sugerida, costo_bs: f.costo_bs,
        quedan_txt: (f.stock > 0 ? "Quedan " + milesTxt(f.stock) : "No queda ninguno") + (f.en_camino > 0 ? " y vienen " + milesTxt(f.en_camino) : " y no viene ninguno"),
        llega_txt: "Llega en unos " + dias(f.plazo),
        pide_txt: "Pide " + milesTxt(f.cantidad_sugerida) + " · Bs " + milesTxt(f.costo_bs),
        texto: f.texto,
        barra: alcanza === null ? null : { alcanza_pct: redondear(escala > 0 ? alcanza / escala * 100 : 0, 1), tarda_pct: redondear(escala > 0 ? necesita / escala * 100 : 0, 1),
          alcanza_txt: "Te alcanza para " + dias(alcanza), tarda_txt: "El pedido tarda " + dias(f.plazo) + ", más " + milesTxt(reserva) + " de reserva",
          aria: "Lo que tienes alcanza para " + dias(alcanza) + "; el pedido tarda " + dias(f.plazo) + " más " + dias(reserva) + " de reserva." },
        pedido: null
      };
      if (h) x.pedido = { numero: h.numero, cantidad: num(h.cantidad), fecha_pedido: h.fecha_pedido, fecha_llegada: h.fecha_llegada_estimada,
        texto: "Pedido el " + fechaTxt(String(h.fecha_pedido).slice(0, 10), hoy) + " · llega el " + fechaTxt(String(h.fecha_llegada_estimada).slice(0, 10), hoy) };
      return x;
    };
    // Lo que falta pedir hoy, del más urgente al menos urgente (el orden de reposicion): «los primeros K» del
    // presupuesto son los de arriba.
    var pendientes = R.filter(function (f) { return f.estado === "pedir_ya" && !hechos[f.id]; });
    var yaPedidos = R.filter(function (f) { return hechos[f.id] && f.estado !== "sin_datos"; });
    var hoyL = pendientes.map(tarjeta).concat(yaPedidos.map(tarjeta));
    var n = pendientes.length, costo = redondear(pendientes.reduce(function (s, f) { return s + f.costo_bs; }, 0), 2);
    var prox = R.filter(function (f) { return f.estado === "pronto" && !hechos[f.id]; }).map(function (f) {
      var p = prov[f.proveedor_id];
      return { id: f.id, nombre: nombre(f.id), fecha_limite: f.fecha_limite, fecha_txt: fechaTxt(f.fecha_limite, hoy), cantidad: f.cantidad_sugerida,
        costo_bs: f.costo_bs, costo_txt: "Bs " + milesTxt(f.costo_bs), proveedor_id: f.proveedor_id, proveedor: p ? sinFicticio(p.nombre) : f.proveedor_id,
        plazo: f.plazo, texto: f.texto };
    });
    var siguiente = R.filter(function (f) { return f.fecha_limite !== null && f.estado !== "pedir_ya" && !hechos[f.id]; })
      .sort(function (a, b) { return porClave(a.fecha_limite, b.fecha_limite) || porClave(a.id, b.id); })[0];
    var frase = n ? "Hoy hay que pedir " + n + " " + plural(n, "repuesto", "repuestos") + ". Cuesta Bs " + milesTxt(costo) + "."
      : (yaPedidos.length ? "Ya pediste lo urgente de hoy." : "Hoy no hay nada urgente.") +
        (siguiente ? " El próximo pedido es el " + fechaTxt(siguiente.fecha_limite, hoy) + ": " + nombre(siguiente.id) + "." : " Ningún repuesto hay que pedirlo por ahora.");
    var cuenta = { bien: 0, sin_ventas: 0, sin_datos: 0 };
    R.forEach(function (f) { if (!hechos[f.id] && cuenta[f.estado] !== undefined) cuenta[f.estado] += 1; });
    var otros = cuenta.bien + cuenta.sin_ventas;
    var bienTxt = (cuenta.bien ? "En " + milesTxt(cuenta.bien) + " lo que tienes alcanza más allá de los próximos " + dias(umbral) : "") +
      (cuenta.bien && cuenta.sin_ventas ? ", y " : "") +
      (cuenta.sin_ventas ? milesTxt(cuenta.sin_ventas) + " no se " + plural(cuenta.sin_ventas, "vendió", "vendieron") + " en todo el año" : "") +
      (otros ? ": no hace falta pedirlos." : "") +
      (cuenta.sin_datos ? (otros ? " " : "") + "A " + milesTxt(cuenta.sin_datos) + " " + plural(cuenta.sin_datos, "le falta", "les falta") + " el stock o el plazo para decidir." : "");
    return {
      hoy: hoy, n: n, costo_bs: costo, frase: frase,
      sub: n ? "Si no " + plural(n, "lo pides", "los pides") + " ahora, se " + plural(n, "acaba", "acaban") + " antes de que llegue el pedido." : null,
      pedir_hoy: hoyL, pedidos_hoy: yaPedidos.length,
      proximos: { titulo: "Próximos " + milesTxt(umbral) + " días", lista: prox,
        vacio: "Nada que pedir en los próximos " + dias(umbral) + "." },
      bien: { n: otros, titulo: otros ? "Los otros " + milesTxt(otros) + " " + plural(otros, "repuesto está bien", "repuestos están bien") : "Ningún otro repuesto para revisar", texto: bienTxt },
      como: { titulo: "¿Cómo lo sabe Piezta?",
        texto: "Mira cuánto vendiste por día en el último año, cuánto tienes y cuánto tarda el proveedor: si lo que tienes no alcanza para esperar el pedido más " +
          dias(reserva) + " de reserva, te avisa que lo pidas." },
      pie: pieTexto(dashboard(datos, tc).ultimo_mes, tc, fechaDolar)
    };
  }

  // «¿Cuánto tienes para comprar?»: cuáles de lo que falta pedir hoy entran en el presupuesto, en el orden de la
  // pantalla, y la barra con lo que cuesta cada uno. Sin presupuesto (vacío o no número), no responde.
  function alcanzaPara(Q, presupuesto) {
    var pend = Q.pedir_hoy.filter(function (x) { return !x.pedido; });
    if (presupuesto === null || presupuesto === undefined || String(presupuesto).trim() === "" || !isFinite(Number(presupuesto)) || Number(presupuesto) < 0)
      return { frase: null, dentro: [], fuera: [], barra: [], aria: "" };
    var pr = redondear(Number(presupuesto), 2), acum = 0, sigue = true, dentro = [], fuera = [];
    pend.forEach(function (x) {
      acum = redondear(acum + x.costo_bs, 2); sigue = sigue && acum <= pr + EPS;
      (sigue ? dentro : fuera).push(x.id);
    });
    var usado = redondear(pend.filter(function (x) { return dentro.indexOf(x.id) >= 0; }).reduce(function (s, x) { return s + x.costo_bs; }, 0), 2);
    var k = dentro.length, n = pend.length, total = Math.max(acum, pr);
    var frase = !n ? "Hoy no hace falta gastar: no hay nada urgente."
      : k === n ? "Te alcanza para " + plural(n, "el repuesto", "los " + n) + " y te sobran Bs " + milesTxt(pr - usado) + "."
      : k === 0 ? "No te alcanza ni para el primero: cuesta Bs " + milesTxt(pend[0].costo_bs) + "."
      : "Te alcanza para " + plural(k, "el primero", "los primeros " + k) + ". " + plural(n - k, "Queda fuera 1", "Quedan fuera " + (n - k)) +
        ": " + plural(n - k, "le faltan", "les faltan") + " Bs " + milesTxt(acum - pr) + ".";
    var x0 = 0, barra = pend.map(function (x) {
      var w = total > 0 ? x.costo_bs / total * 100 : 0, s = { id: x.id, nombre: x.nombre, desde_pct: redondear(x0, 2), ancho_pct: redondear(w, 2), entra: dentro.indexOf(x.id) >= 0 };
      x0 += w; return s;
    });
    return { frase: frase, dentro: dentro, fuera: fuera, usado_bs: usado, sobra_bs: redondear(Math.max(0, pr - usado), 2),
      presupuesto_pct: redondear(total > 0 ? pr / total * 100 : 0, 2), barra: barra,
      aria: "Presupuesto Bs " + milesTxt(pr) + ". " + pend.map(function (x) { return x.nombre + " Bs " + milesTxt(x.costo_bs) + (dentro.indexOf(x.id) >= 0 ? ", entra" : ", queda fuera"); }).join("; ") + "." };
  }

  // «Descargar pedido»: lo elegido, agrupado por proveedor, con la fecha, las cantidades y los costos, y el CSV para
  // abrir en Excel (separado con «;» y coma decimal). ids: los repuestos elegidos (de pedir_hoy o proximos).
  function csvCampo(s) { s = String(s); return /[";\n]/.test(s) ? "\"" + s.replace(/"/g, "\"\"") + "\"" : s; }
  function decimalCsv(x) { return redondear(num(x), 2).toFixed(2).replace(".", ","); }
  function pedidoPorProveedor(datos, Q, ids, tc) {
    var prov = {}, fil = {}, grupos = [], por = {};
    datos.proveedores.forEach(function (p) { prov[p.proveedor_id] = p; });
    Q.pedir_hoy.concat(Q.proximos.lista).forEach(function (x) { if (!fil[x.id] && !x.pedido) fil[x.id] = x; });
    (ids || []).forEach(function (id) {
      var x = fil[id]; if (!x || !(x.cantidad > 0)) return;
      if (!por[x.proveedor_id]) {
        var p = prov[x.proveedor_id];
        por[x.proveedor_id] = { proveedor_id: x.proveedor_id, proveedor: x.proveedor, origen: p ? p.origen : "", plazo: x.plazo,
          llega_txt: "Llega en unos " + milesTxt(x.plazo) + " " + plural(x.plazo, "día", "días"), lineas: [], unidades: 0, subtotal_bs: 0 };
        grupos.push(por[x.proveedor_id]);
      }
      var g = por[x.proveedor_id], unit = redondear(x.costo_bs / x.cantidad, 2);
      g.lineas.push({ id: x.id, nombre: x.nombre, cantidad: x.cantidad, costo_unit_bs: unit, costo_bs: x.costo_bs });
      g.unidades += x.cantidad; g.subtotal_bs = redondear(g.subtotal_bs + x.costo_bs, 2);
    });
    grupos.sort(function (a, b) { return porClave(a.proveedor, b.proveedor); });
    grupos.forEach(function (g) { g.lineas.sort(function (a, b) { return porClave(a.id, b.id); }); });
    var total = redondear(grupos.reduce(function (s, g) { return s + g.subtotal_bs; }, 0), 2), uds = grupos.reduce(function (s, g) { return s + g.unidades; }, 0);
    var filas = [["Fecha", "Proveedor", "Código", "Repuesto", "Cantidad", "Costo por unidad (Bs)", "Costo (Bs)"]];
    grupos.forEach(function (g) {
      g.lineas.forEach(function (l) { filas.push([Q.hoy, g.proveedor, l.id, l.nombre, String(l.cantidad), decimalCsv(l.costo_unit_bs), decimalCsv(l.costo_bs)]); });
      filas.push(["", "Subtotal " + g.proveedor, "", "", String(g.unidades), "", decimalCsv(g.subtotal_bs)]);
    });
    filas.push(["", "Total", "", "", String(uds), "", decimalCsv(total)]);
    return { fecha: Q.hoy, fecha_txt: fechaCorta(Q.hoy), grupos: grupos, unidades: uds, total_bs: total,
      titulo: "Pedido de Piezta del " + fechaCorta(Q.hoy),
      nota: "Costo final en Santa Cruz, con flete y aduana, con el dólar oficial de Bs " + dosDecimales(tc) + ".",
      csv: filas.map(function (f) { return f.map(csvCampo).join(";"); }).join("\r\n") + "\r\n" };
  }

  // ---------------------------------------------------------------- Cotizar y vender (Piezta)

  // «Bs 1.234,50»: miles con punto y dos decimales con coma.
  function bsDos(x) {
    var r = redondear(Math.abs(num(x)), 2), e = Math.floor(r + EPS), d = Math.round((r - e) * 100);
    if (d === 100) { e += 1; d = 0; }
    return (num(x) < 0 && r > 0 ? "−" : "") + "Bs " + String(e).replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + (d < 10 ? "0" : "") + d;
  }
  // Los tramos de descuento en palabras: «Desde 10 unidades, 5 % menos».
  function tramosTexto(tramos) {
    return (tramos || TRAMOS_EJEMPLO).slice().sort(function (a, b) { return a.desde - b.desde; }).map(function (t) {
      return { desde: t.desde, pct: t.pct, txt: "Desde " + milesTxt(t.desde) + " unidades, " + pctTxt(t.pct) + " menos" };
    });
  }
  // Lo que muestra el buscador de «Cotizar y vender»: una tarjeta por repuesto con el precio de lista del día y si hay
  // en el almacén, los tipos para filtrar, la frase de arriba, el descuento por cantidad y el pie.
  function vitrina(datos, tc, fechaDolar, tramos) {
    tc = num(tc);
    var cat = {}, prov = {}, tipos = {};
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { cat[c.repuesto_id] = c; });
    datos.proveedores.forEach(function (p) { prov[p.proveedor_id] = p; });
    var con = 0;
    var tarjetas = datos.repuestos.map(function (r) {
      var c = cat[r.repuesto_id] || {}, st = datoValido(r.stock_al_2026_11_10), p = prov[r.proveedor_id];
      var plazo = p ? datoValido(p.plazo_normal_dias) : null, precio = redondear(num(r.precio_venta_usd) * tc, 2), tipo = c.categoria || "Sin tipo";
      tipos[tipo] = (tipos[tipo] || 0) + 1;
      if (st !== null && st > 0) con += 1;
      return { id: r.repuesto_id, nombre: c.nombre || r.repuesto_id, tipo: tipo, imagen: c.imagen || null, descripcion: c.descripcion || "",
        precio_bs: precio, precio_txt: bsDos(precio), stock: st, hay: st !== null && st > 0,
        hay_txt: st === null ? "Stock sin dato" : st > 0 ? "Hay " + milesTxt(st) :
          "Bajo pedido" + (plazo ? ": llega en unos " + milesTxt(plazo) + " " + plural(plazo, "día", "días") : "") };
    });
    var n = tarjetas.length, T = tramosTexto(tramos);
    return {
      frase: n ? "Tienes " + milesTxt(n) + " " + plural(n, "repuesto", "repuestos") + " para vender: " + milesTxt(con) + " " + plural(con, "tiene", "tienen") + " stock hoy."
        : "Todavía no hay repuestos para vender.",
      sub: "Precios con el dólar oficial de hoy, Bs " + dosDecimales(tc) + ". " + T.map(function (t, i) { return i ? t.txt.charAt(0).toLowerCase() + t.txt.slice(1) : t.txt; }).join("; ") + ".",
      tarjetas: tarjetas, con_stock: con,
      tipos: Object.keys(tipos).sort(porClave).map(function (k) { return { tipo: k, n: tipos[k] }; }),
      tramos: T,
      pie: pieTexto(dashboard(datos, tc).ultimo_mes, tc, fechaDolar)
    };
  }
  // El panel «Cotizar» de un repuesto: el cálculo de cotizar y sus frases. Una cantidad que no es un entero de 1 o más
  // no se cotiza: vuelve con el aviso para el campo.
  function panelCotizar(datos, repId, cantidad, tc, tramos) {
    var c;
    try { c = cotizar(datos, repId, cantidad, tc, tramos); }
    catch (e) { return { error: "Escribe una cantidad entera de 1 o más." }; }
    var q = c.cantidad, unid = function (n) { return milesTxt(n) + " " + plural(n, "unidad", "unidades"); };
    var T = tramosTexto(tramos).map(function (t) { return { desde: t.desde, pct: t.pct, txt: t.txt, activo: c.pct_tramo > 0 && t.pct === c.pct_tramo }; });
    var sig = c.siguiente_tramo;
    return Object.assign({}, c, {
      error: null, tramos: T,
      lista_txt: bsDos(c.precio_lista_bs) + " por unidad",
      descuento_txt: c.pct_aplicado > 0 ? "Por llevar " + unid(q) + ", " + pctTxt(c.pct_aplicado) + " menos por unidad" +
        (c.tope ? ": es lo más que se puede sin vender por debajo del costo." : ".") : "Precio de lista: el descuento empieza " + (T.length ? T[0].txt.charAt(0).toLowerCase() + T[0].txt.slice(1).replace(/, .*$/, "") : "con más unidades") + ".",
      unit_txt: bsDos(c.precio_unitario_bs) + " por unidad",
      total_txt: bsDos(c.total_bs),
      ahorro_txt: c.descuento_bs > 0 ? "Ahorras " + bsDos(c.descuento_bs) + "." : null,
      siguiente_txt: sig ? "Si llevas " + unid(sig.faltan) + " más, pagas " + pctTxt(sig.pct) + " menos por unidad." : null,
      stock_txt: c.en_stock === null ? "No hay dato de stock: hay que confirmarlo." : c.por_pedir === 0 ? "Hay stock para entregar " + plural(q, "la unidad", "las " + unid(q)) + "." :
        (c.en_stock > 0 ? "Hay " + milesTxt(c.en_stock) + " en el almacén; " + plural(c.por_pedir, "la otra llega", "las otras " + milesTxt(c.por_pedir) + " llegan") : "No hay en el almacén; " + plural(q, "llega", "llegan")) +
        " en unos " + milesTxt(c.plazo_dias) + " " + plural(c.plazo_dias, "día", "días") + ", lo que tarda el proveedor."
    });
  }
  // La lista «Cotizaciones»: cuántas hay, cuántas se vendieron, la frase y los filtros (todas, sin vender, vendidas).
  // filas: las del servidor (GET /api/cotizaciones), cada una con convertida (0 o 1) y total_bs.
  var FILTROS_COT = [["todas", "Todas"], ["sin_vender", "Sin vender"], ["vendidas", "Vendidas"]];
  function resumenCotizaciones(filas, filtro) {
    filas = filas || [];
    var vend = filas.filter(function (f) { return num(f.convertida) === 1; }), n = filas.length, v = vend.length, s = n - v;
    var bs = redondear(vend.reduce(function (a, f) { return a + num(f.total_bs); }, 0), 2);
    var cuenta = { todas: n, sin_vender: s, vendidas: v };
    filtro = cuenta[filtro] === undefined ? "todas" : filtro;
    return {
      frase: n ? milesTxt(n) + " " + plural(n, "cotización", "cotizaciones") + ": " + (v ? milesTxt(v) + " " + plural(v, "se vendió", "se vendieron") + " (" + bsDos(bs) + ")" : "ninguna se vendió todavía") +
        (s ? " y " + milesTxt(s) + " " + plural(s, "sigue", "siguen") + " sin vender." : ".") : "Todavía no hay cotizaciones.",
      todas: n, sin_vender: s, vendidas: v, vendidas_bs: bs, filtro: filtro,
      filtros: FILTROS_COT.map(function (x) { return { k: x[0], t: x[1] + " (" + milesTxt(cuenta[x[0]]) + ")" }; }),
      numeros: filas.filter(function (f) { return filtro === "todas" || (filtro === "vendidas") === (num(f.convertida) === 1); }).map(function (f) { return f.numero; }),
      vacio: filtro === "vendidas" ? "Ninguna cotización se vendió todavía." : filtro === "sin_vender" ? "Todas las cotizaciones se vendieron." : "Todavía no hay cotizaciones."
    };
  }

  // ---------------------------------------------------------------- Tienda: buscador, stock en palabras y WhatsApp (Piezta)

  // Texto para comparar: minúsculas, sin tildes ni signos («Bujía» → «bujia»; «REP-0022» → «rep 0022»).
  function normalTxt(s) {
    return String(s === null || s === undefined ? "" : s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim();
  }
  function distancia(a, b) {   // Levenshtein
    var prev = [], cur, i, j;
    for (j = 0; j <= b.length; j++) prev.push(j);
    for (i = 1; i <= a.length; i++) {
      cur = [i];
      for (j = 1; j <= b.length; j++) cur.push(Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a.charAt(i - 1) === b.charAt(j - 1) ? 0 : 1)));
      prev = cur;
    }
    return prev[b.length];
  }
  var PALABRAS_VACIAS = ["de", "del", "la", "el", "los", "las", "y", "para", "con", "en", "a", "un", "una", "por", "mi"];
  // Cuánto se aleja una palabra buscada de una palabra del repuesto: 0 si es igual o es el comienzo (desde 3 letras),
  // la distancia de edición si es chica (1 error hasta 6 letras, 2 desde 7) y null si no se parece.
  function parecido(t, d) {
    if (t === d) return 0;
    if (t.length >= 3 && d.indexOf(t) === 0) return 0;
    if (d.length >= 4 && t.indexOf(d) === 0) return 0;
    var tol = /\d/.test(t) || t.length < 4 ? 0 : t.length < 7 ? 1 : 2;   // los números, sin errores
    if (!tol) return null;
    var x = Math.min(distancia(t, d), t.length < d.length ? distancia(t, d.slice(0, t.length)) + 1 : Infinity);
    return x <= tol ? x : null;
  }
  // Buscador de la tienda: por nombre, categoría y código, sin importar tildes, mayúsculas ni pequeños errores de tipeo.
  // items: [{id, nombre, categoria}]. Devuelve los id que coinciden, del más parecido al menos (empate: el orden dado).
  function buscarRepuestos(items, texto) {
    var q = normalTxt(texto), todas = q ? q.split(" ") : [];
    var toks = todas.filter(function (t) { return PALABRAS_VACIAS.indexOf(t) < 0; });
    if (!toks.length) toks = todas;
    if (!toks.length) return items.map(function (x) { return x.id; });
    // Un código («REP-0022», «rep 22», «0022») busca solo ese repuesto.
    var cod = q.replace(/ /g, "");
    if (/^(rep)?\d+$/.test(cod)) {
      var n = parseInt(cod.replace("rep", ""), 10);
      return items.filter(function (x) { var m = /(\d+)$/.exec(normalTxt(x.id).replace(/ /g, "")); return m && parseInt(m[1], 10) === n; })
        .map(function (x) { return x.id; });
    }
    var res = [];
    items.forEach(function (x, i) {
      var idn = normalTxt(x.id).replace(/ /g, "");
      var pal = normalTxt(x.nombre + " " + x.categoria + " " + x.id).split(" ").concat([idn]);
      var suma = 0;
      for (var k = 0; k < toks.length; k++) {
        var mejor = null;
        for (var j = 0; j < pal.length; j++) { var v = parecido(toks[k], pal[j]); if (v !== null && (mejor === null || v < mejor)) mejor = v; }
        if (mejor === null) return;
        suma += mejor;
      }
      res.push({ id: x.id, p: suma, i: i });
    });
    res.sort(function (a, b) { return a.p - b.p || a.i - b.i; });
    return res.map(function (x) { return x.id; });
  }
  // El stock de la tienda en palabras y su color: «Hay 10 en almacén» (si), «Queda 1 · llegan 5 hacia el 4 de
  // diciembre» (poco), «Agotado · llega el …» (no). llega: la fecha estimada del pedido en camino más cercano, o null.
  var STOCK_POCO = 3;
  function stockTienda(stock, enCamino, llega, plazo, hoy) {
    stock = datoValido(stock); enCamino = datoValido(enCamino) || 0; plazo = datoValido(plazo);
    var f = function (iso) { return fechaTxt(String(iso).slice(0, 10), hoy); };
    var viene = function (pre) {
      return llega ? pre + (enCamino === 1 ? "llega 1" : "llegan " + milesTxt(enCamino)) + " hacia el " + f(llega)
        : pre + (enCamino === 1 ? "viene 1" : "vienen " + milesTxt(enCamino)) + " en camino";
    };
    if (stock === null) return { txt: "Stock por confirmar", tono: "poco" };
    if (stock > STOCK_POCO) return { txt: "Hay " + milesTxt(stock) + " en almacén", tono: "si" };
    if (stock > 0) {
      var q = stock === 1 ? "Queda 1" : "Quedan " + milesTxt(stock);
      return { txt: enCamino > 0 ? viene(q + " · ") : q + " en almacén", tono: "poco" };
    }
    if (enCamino > 0) return { txt: llega ? "Agotado · llega el " + f(llega) : viene("Agotado · "), tono: "no" };
    return { txt: plazo ? "Agotado · si lo pides hoy, llega hacia el " + f(fechaMas(hoy, plazo)) : "Agotado", tono: "no" };
  }
  // Enlace de WhatsApp con el mensaje ya escrito. numero: solo dígitos con el código de país; vacío = demostración (Piezta
  // es ficticia: el enlace abre WhatsApp sin destinatario).
  function enlaceWhatsapp(numero, repuesto, auto) {
    var n = String(numero || "").replace(/\D+/g, "");
    var m = "Hola Piezta, busco " + (repuesto ? repuesto : "un repuesto") + " para mi " + (auto ? auto : "auto") + ". ¿Lo tienen?";
    return { mensaje: m, demo: !n, url: "https://wa.me/" + n + "?text=" + encodeURIComponent(m) };
  }

  // ---------------------------------------------------------------- Tienda: «Mi cotización» y demanda no atendida (Piezta)

  // «Mi cotización» como carrito: cada línea con cotizar (descuento por tramos, nunca bajo el costo), el total y el aviso
  // «Agrega 7 unidades más y obtienes 5 % de descuento». lineas: [{repuesto_id, cantidad}].
  function cotizarCarrito(datos, lineas, tc, tramos) {
    var out = [], total = 0, sub = 0, uds = 0, errores = 0;
    (lineas || []).forEach(function (l) {
      var existe = datos.repuestos.some(function (r) { return r.repuesto_id === l.repuesto_id; });
      if (!existe) { out.push({ id: l.repuesto_id, cantidad: l.cantidad, error: "Ese repuesto ya no está en el catálogo." }); errores += 1; return; }
      var c;
      try { c = cotizar(datos, l.repuesto_id, l.cantidad, tc, tramos); }
      catch (e) { out.push({ id: l.repuesto_id, cantidad: l.cantidad, error: "Escribe una cantidad entera de 1 o más." }); errores += 1; return; }
      var s = c.siguiente_tramo;
      c.aviso_txt = s ? "Agrega " + milesTxt(s.faltan) + " " + plural(s.faltan, "unidad", "unidades") + " más y obtienes " + pctTxt(s.pct) + " de descuento" : null;
      c.error = null;
      out.push(c); total = redondear(total + c.total_bs, 2); sub = redondear(sub + c.subtotal_bs, 2); uds += c.cantidad;
    });
    var n = out.length;
    return { lineas: out, n: n, unidades: uds, subtotal_bs: sub, descuento_bs: redondear(sub - total, 2), total_bs: total, total_txt: bsDos(total),
      errores: errores, resumen_txt: n ? milesTxt(n) + " " + plural(n, "repuesto", "repuestos") + " · " + bsDos(total) : "Todavía no agregaste repuestos." };
  }

  // «Lo que te piden y no tienes» (¿Qué tengo que comprar?) y «Cotizaciones que no se cerraron» (¿Quién me compra?),
  // con lo registrado en el mes de hoy. eventos: la tabla demanda (sin datos personales); solicitudes: «Pídenos el
  // repuesto»; cotizaciones: [{numero, fecha, total_bs, convertida}]; nombres: {repuesto_id: nombre}.
  var DEMANDA_TOP = 3;
  function contar(xs, clave, rotulo) {
    var o = {}, orden = [];
    xs.forEach(function (x) { var k = clave(x); if (!k) return; if (!o[k]) { o[k] = { rotulo: rotulo(x), n: 0 }; orden.push(k); } o[k].n += 1; });
    return orden.map(function (k) { return { clave: k, rotulo: o[k].rotulo, n: o[k].n }; })
      .sort(function (a, b) { return b.n - a.n || porClave(a.clave, b.clave); });
  }
  function resumenDemanda(eventos, solicitudes, cotizaciones, hoy, nombres) {
    hoy = String(hoy); nombres = nombres || {};
    var mes = hoy.slice(0, 7);
    // Del más viejo al más nuevo: el rótulo de cada grupo es el del primer registro, sin importar el orden en que lleguen.
    var delMes = (eventos || []).filter(function (e) { return String(e.fecha).slice(0, 7) === mes; })
      .sort(function (a, b) { return porClave(String(a.fecha), String(b.fecha)) || (num(a.id) || 0) - (num(b.id) || 0); });
    var autoDe = function (e) { return e.marca ? [e.marca, e.modelo].filter(Boolean).join(" ") : (e.auto || ""); };
    var autos = contar(delMes.filter(function (e) { return ["auto_sin_repuestos", "auto_no_esta", "solicitud"].indexOf(e.tipo) >= 0; }),
      // el mismo auto con o sin el año («Mazda BT-50 2015» y «MAZDA BT-50») cuenta junto
      function (e) { return normalTxt(autoDe(e)).replace(/\b(19|20)\d\d\b/g, " ").replace(/\s+/g, " ").trim(); }, autoDe);
    var busq = contar(delMes.filter(function (e) { return e.tipo === "busqueda"; }), function (e) { return normalTxt(e.texto); }, function (e) { return String(e.texto); });
    var agot = contar(delMes.filter(function (e) { return e.tipo === "agotado"; }), function (e) { return e.repuesto_id; },
      function (e) { return nombres[e.repuesto_id] || e.repuesto_id; });
    var sols = (solicitudes || []).slice().sort(function (a, b) { return b.id - a.id; }).map(function (s) {
      return { id: s.id, fecha: s.fecha, fecha_txt: fechaTxt(String(s.fecha).slice(0, 10), hoy), auto: s.auto, repuesto: s.repuesto, correo: s.correo,
        estado: s.estado === "respondida" ? "respondida" : "nueva", etiqueta: s.estado === "respondida" ? "Respondida" : "Nueva" };
    });
    var nuevas = sols.filter(function (s) { return s.estado === "nueva"; }).length;
    var frases = [];
    autos.slice(0, DEMANDA_TOP).forEach(function (a) { frases.push(milesTxt(a.n) + " " + plural(a.n, "cliente buscó", "clientes buscaron") + " repuestos para " + a.rotulo + " este mes."); });
    busq.slice(0, DEMANDA_TOP).forEach(function (b) { frases.push("«" + b.rotulo + "»: " + milesTxt(b.n) + " " + plural(b.n, "búsqueda", "búsquedas") + " sin resultado este mes."); });
    agot.slice(0, DEMANDA_TOP).forEach(function (a) { frases.push(milesTxt(a.n) + " " + plural(a.n, "consulta", "consultas") + " por " + a.rotulo + " mientras estaba agotado."); });
    if (nuevas) frases.push(milesTxt(nuevas) + " " + plural(nuevas, "pedido de repuesto espera", "pedidos de repuestos esperan") + " respuesta.");
    var cotMes = (cotizaciones || []).filter(function (c) { return String(c.fecha).slice(0, 7) === mes; });
    var abiertas = cotMes.filter(function (c) { return num(c.convertida) !== 1; });
    var monto = redondear(abiertas.reduce(function (s, c) { return s + num(c.total_bs); }, 0), 2), na = abiertas.length;
    return {
      mes: mes, n_total: (eventos || []).length, n_mes: delMes.length, frases: frases, vacio: frases.length ? null : "Este mes nadie buscó algo que no tengas.",
      autos: autos, busquedas: busq, agotados: agot, solicitudes: sols, nuevas: nuevas,
      no_cerradas: { n: na, monto_bs: monto, monto_txt: bsDos(monto), del_mes: cotMes.length,
        frase: na ? "Este mes, " + milesTxt(na) + " " + plural(na, "cotización no se cerró", "cotizaciones no se cerraron") + ": " + bsDos(monto) + "."
          : cotMes.length ? "Este mes se cerraron todas las cotizaciones." : "Todavía no hay cotizaciones este mes." }
    };
  }

  // ---------------------------------------------------------------- Cómo funciona por dentro (Piezta, fase 9)

  // Las cifras de cada técnica para la pantalla «Cómo funciona por dentro» (la única con términos técnicos: es para el
  // docente y la defensa). Todo sale de las funciones del motor y de datos_app.json; el ejemplo es un repuesto real.
  var ADI_CORTE = 1.32, CV2_CORTE = 0.49, ABC_PARETO = [80, 95], CF_EJEMPLO = "REP-0022", CF_COMPARA = ["REP-0022", "REP-0023", "REP-0029", "REP-0030"];
  var CLASICA_EQUIV = { pedir_ya: "Pedir ya", pronto: "Vigilar", bien: "Cubierto" };
  var FUNCIONES_MOTOR = ["costoPuesto", "pronostico", "simular", "quiebreDolar", "sensibilidad", "alertas", "reposicion", "planPresupuesto", "queComprar", "alcanzaPara", "pedidoPorProveedor", "vitrina", "panelCotizar", "resumenCotizaciones", "buscarRepuestos", "stockTienda", "enlaceWhatsapp", "cotizarCarrito", "resumenDemanda", "almacen",
    "avisoVenta", "respuestasMenu", "comoVamos", "queSeVende", "quienMeCompra", "comoFunciona", "compararProveedores", "pasado", "temporadas", "cotizar",
    "tableroClientes", "dashboard", "rotacion", "proveedoresParecidos", "coberturaRepuesto"];
  function unicos(xs) { var o = []; xs.forEach(function (x) { if (x && o.indexOf(x) < 0) o.push(x); }); return o; }
  function comoFunciona(datos, tc, hoy, fechaDolar, conSimulacion) {
    tc = num(tc);
    var nom = {}, id = CF_EJEMPLO;
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { nom[c.repuesto_id] = c.nombre; });
    var rep = datos.repuestos.filter(function (r) { return r.repuesto_id === id; })[0];
    if (!rep) throw new Error("Falta el repuesto de ejemplo " + id);
    var ej = { id: id, nombre: nom[id] || id };
    // 1. Datos: qué es real y qué es de demostración, con fechas.
    var mesesV = datos.ventas[id].map(function (x) { return Array.isArray(x) ? x[0] : null; }).filter(function (x) { return x; });
    var serieTc = (datos.tc && datos.tc.serie) || [], stockClave = Object.keys(rep).filter(function (k) { return /^stock_al_\d{4}_\d{2}_\d{2}$/.test(k); })[0];
    var secDatos = {
      ventas: { repuestos: Object.keys(datos.ventas).length, desde: mesesV[0], hasta: mesesV[mesesV.length - 1], meses: mesesV.length,
        fuente: "carparts (Hyndman, Koehler, Ord y Snyder, 2008)" },
      dolar: { valor: num(datos.tc.oficial.valor), fecha: datos.tc.oficial.fecha, fuente: datos.tc.oficial.fuente, dias: serieTc.length,
        desde: serieTc.length ? serieTc[0][0] : null, hasta: serieTc.length ? serieTc[serieTc.length - 1][0] : null, fecha_dolar: fechaDolar || null },
      // Flete por origen: real (INE) o supuesto del equipo, con el período de la fuente real; gastos de importación de demostración.
      flete: unicos(datos.proveedores.map(function (p) { return p.origen; })).map(function (o) {
        var ps = datos.proveedores.filter(function (p) { return p.origen === o; }), f = String(ps[0].flete_fuente || ""), per = f.match(/(\d{4}-\d{2}) a (\d{4}-\d{2})/);
        return { origen: o, real: /^REAL/.test(f), pct: num(ps[0].flete_pct_fob_origen), desde: per ? per[1] : null, hasta: per ? per[2] : null, proveedores: ps.length };
      }),
      gastos_pct: unicos(datos.proveedores.map(function (p) { return String(p.gastos_pct_cif); })).map(num),
      demo: { clientes: datos.clientes.lista.length, proveedores: datos.proveedores.length,
        stock_fecha: stockClave ? stockClave.slice(9).replace(/_/g, "-") : null, corte: datos.corte, generado: datos.generado }
    };
    // 2. Clasificación: ABC por dinero de 12 meses (rotacion), ABC de SCRUM-55 por unidades y tipo de demanda.
    var RT = rotacion(datos, tc), filas = RT.repuestos.filter(function (r) { return !r.sin_datos && r.clase_abc; })
      .sort(function (a, b) { return a.pct_acumulado - b.pct_acumulado; });
    var cuentaClase = function (k) { return filas.filter(function (r) { return r.clase_abc === k; }); };
    var claseA = cuentaClase("A");
    var cuenta55 = { A: 0, B: 0, C: 0 }, tipos = {};
    datos.repuestos.forEach(function (r) { if (r.clase_abc in cuenta55) cuenta55[r.clase_abc]++; tipos[r.tipo_demanda] = (tipos[r.tipo_demanda] || 0) + 1; });
    var primeros = filas.slice(0, 2).map(function (r) { return { id: r.id, nombre: nom[r.id] || r.id, valor_bs: redondear(r.valor12_bs, 2), pct: redondear(r.pct_valor, 2), acumulado: redondear(r.pct_acumulado, 2) }; });
    var secClas = {
      abc: { cortes: ABC_PARETO, primeros: primeros, a: claseA.length, b: cuentaClase("B").length, c: cuentaClase("C").length,
        a_pct: redondear(claseA.reduce(function (s, r) { return s + r.pct_valor; }, 0), 2), total12_bs: redondear(RT.valor12_total_bs, 2) },
      abc55: cuenta55,
      demanda: { adi_corte: ADI_CORTE, cv2_corte: CV2_CORTE, tipos: tipos,
        ejemplo: { id: id, adi: redondear(num(rep.adi), 4), cv2: redondear(num(rep.cv2), 4), meses_con_venta: num(rep.meses_con_venta), meses_con_dato: num(rep.meses_con_dato), tipo: rep.tipo_demanda } }
    };
    // 3. Pronóstico: SBA paso a paso, frente al promedio de 12 meses y a la venta reciente con temporada.
    var serie = datos.ventas[id].map(function (x) { return num(Array.isArray(x) ? x[1] : x); });
    var z = null, p = null, q = 0;
    serie.forEach(function (v) { q++; if (v > 0) { if (z === null) { z = v; p = q; } else { z += ALFA_SBA * (v - z); p += ALFA_SBA * (q - p); } q = 0; } });
    var pr = pronostico(datos.ventas[id], rep.tipo_demanda), ult12 = serie.slice(-12), u12 = ult12.reduce(function (s, x) { return s + x; }, 0);
    var RP = reposicion(datos, tc, hoy), R = {};
    RP.forEach(function (a) { R[a.id] = a; });
    var r22 = R[id];
    var secPron = {
      sba: { alfa: ALFA_SBA, factor: redondear(1 - ALFA_SBA / 2, 4), z: redondear(z, 4), p: redondear(p, 4), mensual: redondear(pr.unidades_mes, 4), metodo: pr.metodo },
      ultimos12: ult12, u12: u12, promedio12: redondear(u12 / 12, 4), promedio_todo: redondear(serie.reduce(function (s, x) { return s + x; }, 0) / serie.length, 4),
      meses: serie.length,
      nueva: { venta_diaria: redondear(r22.venta_diaria, 6), indice: redondear(r22.indice_temporada, 4), venta_mes: redondear(r22.venta_diaria * 30, 4), unidades_12m: r22.unidades_12m }
    };
    // 4. Regla de reposición: la clásica (s, S) y «pide antes del…».
    var AL = alertas(datos, tc), A = {};
    AL.forEach(function (a) { A[a.id] = a; });
    var P = datos.parametros;
    var secRepo = {
      clasica: { s: num(rep.punto_pedido_s), S: num(rep.nivel_maximo_S), stock: A[id].stock, en_camino: A[id].en_camino, posicion: A[id].stock + A[id].en_camino,
        etiqueta: A[id].etiqueta, venta_mes: redondear(A[id].venta_mes, 4) },
      nueva: { reserva: num(P.reserva_dias), cobertura: num(P.cobertura_dias), umbral: num(P.umbral_pronto_dias), plazo: r22.plazo, posicion: r22.posicion,
        dias_que_alcanza: redondear(r22.dias_que_alcanza, 2), dias_para_pedir: redondear(r22.dias_para_pedir, 2), fecha_limite: r22.fecha_limite, etiqueta: r22.etiqueta,
        sin_temporada: redondear(r22.posicion / (r22.unidades_12m / 365) - (r22.plazo + num(P.reserva_dias)), 2) },
      tabla: CF_COMPARA.map(function (k) {
        var x = R[k], c = A[k];
        return { id: k, nombre: nom[k] || k, u12: x.unidades_12m, clasica: c.etiqueta, nueva: x.etiqueta,
          dias: x.dias_para_pedir === null ? null : redondear(x.dias_para_pedir, 1), venta_mes_sba: redondear(c.venta_mes, 2) };
      }),
      cambian: RP.filter(function (x) { return CLASICA_EQUIV[x.estado] !== A[x.id].etiqueta; }).length, total: RP.length
    };
    // 5. Monte Carlo con el proveedor asignado y los supuestos de base (lo más pesado: se puede pedir aparte).
    var secMC = { n: num(P.simulaciones), semilla: num(P.semilla), horizonte: 90 };
    if (conSimulacion !== false) {
      var sup = { tc_base: tc, tc_90: tc, venta_pct: 0, atraso_dias: 0, precio_sigue_dolar: true }, o = { n: num(P.simulaciones), semilla: num(P.semilla), horizonte_dias: 90, hoy: hoy };
      var S = simular(datos, id, rep.proveedor_id, sup, o), Q = quiebreDolar(datos, id, rep.proveedor_id, sup, o), SE = sensibilidad(datos, id, rep.proveedor_id, sup, o);
      secMC.proveedor = rep.proveedor_id;
      secMC.alternativas = ["A", "B", "C", "D"].map(function (k) {
        var x = S[k]; return { k: k, cantidad: x.cantidad, puntaje: x.puntaje, riesgo: x.riesgo_quiebre, ganancia: redondear(x.ganancia_media_bs, 2), ganancia_p10: redondear(x.ganancia_p10_bs, 2) }; });
      secMC.mejor = S.mejor;
      secMC.quiebre = Q ? { valor: Q.valor, antes: Q.antes, despues: Q.despues } : null;
      secMC.sensibilidad = SE.map(function (x) { return { supuesto: x.supuesto, rango_bs: redondear(x.rango_bs, 2) }; });
    }
    // 6. Regresión logística: el cálculo de la probabilidad del ejemplo, término por término, y la validación.
    var PR = datos.prediccion, co = PR.coeficientes, pe = PR.predicciones.filter(function (x) { return x.repuesto_id === id; })[0], zz = co.constante;
    var terminos = PR.variables.map(function (v, i) {
      var x = num(pe.variables[v.clave]), s = (x - co.medias[i]) / co.desvios[i], b = co.estandarizados.filter(function (e) { return e.clave === v.clave; })[0].coef;
      zz += b * s;
      return { clave: v.clave, nombre: v.nombre, x: x, media: co.medias[i], desvio: co.desvios[i], s: redondear(s, 4), b: b, aporte: redondear(b * s, 4) };
    });
    var V = PR.validacion;
    var secLog = {
      terminos: terminos, constante: co.constante, z: redondear(zz, 4), p: redondear(1 / (1 + Math.exp(-zz)), 4), p_portal: pe.probabilidad, lambda: PR.lambda_l2,
      corte: PR.corte, corte_youden: PR.corte_youden, mes_predicho: PR.mes_predicho, entreno: V.entreno, prueba: V.prueba, modelo: V.modelo, youden: V.modelo_corte_youden,
      regla: V.regla_mes_anterior, brier_base: V.brier_tasa_base, tasa_base: V.tasa_base_entreno, calibracion: V.calibracion,
      fuerte: terminos.slice().sort(function (a, b) { return Math.abs(b.b) - Math.abs(a.b); })[0].nombre
    };
    // 7. Calidad: qué funciones tienen su copia en Python y la serie del dólar que se actualiza cada día.
    var secCal = { funciones: FUNCIONES_MOTOR.slice(), n_funciones: FUNCIONES_MOTOR.length, dolar_dias: serieTc.length,
      dolar_desde: secDatos.dolar.desde, dolar_hasta: secDatos.dolar.hasta, generado: datos.generado };
    return { ejemplo: ej, datos: secDatos, clasificacion: secClas, pronostico: secPron, reposicion: secRepo, montecarlo: secMC, logistica: secLog, calidad: secCal,
      pie: pieTexto(dashboard(datos, tc).ultimo_mes, tc, fechaDolar) };
  }

  // Aviso al vender (fase 3B): «Vendiste 2 unidades de … Ahora hay que pedirlo antes del 4 de diciembre.»
  function avisoVenta(cantidad, nombre, fila, hoy) {
    var q = num(cantidad);
    var ahora = fila.estado === "pedir_ya" ? "Ahora hay que pedirlo ya." :
      fila.estado === "pronto" ? "Ahora hay que pedirlo antes del " + fechaTxt(fila.fecha_limite, hoy) + "." : fila.texto;
    return "Vendiste " + q + " " + plural(q, "unidad", "unidades") + " de " + nombre + ". " + ahora;
  }

  // ---------------------------------------------------------------- proveedores

  function compararProveedores(datos, repId, tc) {
    var rep = buscarRepuesto(datos, repId);
    var filas = datos.proveedores.map(function (p) {
      var c = costoPuesto(rep, p, tc);
      return {
        proveedor_id: p.proveedor_id, nombre: p.nombre, origen: p.origen, incoterm: p.incoterm,
        plazo_normal_dias: num(p.plazo_normal_dias), desvio_plazo_dias: num(p.desvio_plazo_dias),
        pct_entregas_a_tiempo: num(p.pct_entregas_a_tiempo), asignado: p.proveedor_id === rep.proveedor_id,
        fabrica_bs: c.fabrica_bs, flete_bs: c.flete_bs, gastos_bs: c.gastos_bs, total_bs: c.total_bs,
        total_usd: c.total_usd, flete_incluido: c.flete_incluido
      };
    });
    filas.sort(function (x, y) {
      if (x.total_bs !== y.total_bs) return x.total_bs - y.total_bs;
      // A igual costo, primero el asignado: así «¿Cuánto pido?» abre con el de «¿Qué tengo que comprar?».
      if (x.asignado !== y.asignado) return x.asignado ? -1 : 1;
      return x.proveedor_id < y.proveedor_id ? -1 : 1;
    });
    return filas;
  }

  // Asistente «Pregúntale a Piezta»: los proveedores que cuestan casi lo mismo que el más barato (menos de
  // PARECIDO_PCT % más caros). Entre ellos el costo no decide: se comparan plazo y puntualidad. Las filas son las de
  // compararProveedores, en su orden, con la diferencia contra el más barato (en %, con 2 decimales).
  var PARECIDO_PCT = 1;
  function proveedoresParecidos(datos, repId, tc) {
    var lista = compararProveedores(datos, repId, tc), min = lista.length ? lista[0].total_bs : null;
    var filas = lista.map(function (p) {
      var d = min > 0 ? (p.total_bs - min) / min * 100 : null;
      return Object.assign({}, p, { diferencia_pct: d === null ? null : redondear(d, 2), casi_igual: d !== null && d < PARECIDO_PCT - EPS });
    });
    var parecidos = filas.filter(function (p) { return p.casi_igual; });
    return { umbral_pct: PARECIDO_PCT, proveedores: filas, n_parecidos: parecidos.length,
      parecidos: parecidos.map(function (p) { return p.proveedor_id; }), decide_costo: parecidos.length <= 1 };
  }

  // Asistente: cuánto alcanza un repuesto, con y sin lo que viene en camino, sobre la fila de reposicion (la misma
  // venta diaria con temporada). null si el repuesto no está.
  function coberturaRepuesto(datos, tc, hoy, repId) {
    var f = null, R = reposicion(datos, tc, hoy);
    for (var i = 0; i < R.length; i++) if (R[i].id === repId) { f = R[i]; break; }
    if (!f) return null;
    var vd = f.venta_diaria, sin = vd > 0 && f.stock !== null ? f.stock / vd : null;
    return { id: f.id, estado: f.estado, etiqueta: f.etiqueta, stock: f.stock, en_camino: f.en_camino, posicion: f.posicion,
      venta_diaria: vd, plazo: f.plazo, dias_con_camino: f.dias_que_alcanza, dias_sin_camino: sin,
      semanas_con_camino: f.semanas_que_alcanza, semanas_sin_camino: sin === null ? null : sin / 7,
      fecha_limite: f.fecha_limite, cantidad_sugerida: f.cantidad_sugerida, costo_bs: f.costo_bs, texto: f.texto };
  }

  // ---------------------------------------------------------------- ¿qué hubiera pasado?

  function diasDelMes(anio, mes) {
    if (mes === 2) return (anio % 4 === 0 && (anio % 100 !== 0 || anio % 400 === 0)) ? 29 : 28;
    return [4, 6, 9, 11].indexOf(mes) >= 0 ? 30 : 31;
  }

  function dos(x) { return x < 10 ? "0" + x : "" + x; }

  // Días del 1-11-2025 al 31-10-2026: [fecha, mes, días del mes].
  function calendarioPasado() {
    var dias = [];
    var anio = 2025, mes = 11;
    for (var k = 0; k < 12; k++) {
      var dm = diasDelMes(anio, mes);
      for (var d = 1; d <= dm; d++) dias.push([anio + "-" + dos(mes) + "-" + dos(d), anio + "-" + dos(mes), dm]);
      mes += 1;
      if (mes > 12) { mes = 1; anio += 1; }
    }
    return dias;
  }

  function tablaTC(serie) {
    var t = {};
    for (var i = 0; i < serie.length; i++) t[serie[i][0]] = num(serie[i][1]);
    return t;
  }

  function tcDelDia(fecha, tabla, serie) {
    if (fecha < INICIO_TCO) return TC_FIJO;
    if (tabla[fecha] !== undefined) return tabla[fecha];
    var v = TC_FIJO;
    for (var i = 0; i < serie.length; i++) if (serie[i][0] <= fecha) v = num(serie[i][1]);
    return v;
  }

  function pasado(datos, politica) {
    if (["lo_justo", "cubrir_60", "dos_pedidos"].indexOf(politica) < 0) throw new Error("Política desconocida: " + politica);
    var par = datos.parametros;
    var cped = num(par.costo_pedido_bs), tasaCap = num(par.costo_capital_mensual);
    var dias = calendarioPasado();
    var nd = dias.length;
    var serie = datos.tc.serie, tabla = tablaTC(serie);
    var tcs = dias.map(function (x) { return tcDelDia(x[0], tabla, serie); });
    var total = { politica: politica, ventas_perdidas: 0, ventas_atendidas: 0, capital_promedio_bs: 0, pedidos: 0, ganancia_bs: 0, ordenes: [] };

    for (var ri = 0; ri < datos.repuestos.length; ri++) {
      var rep = datos.repuestos[ri];
      var prov = buscarProveedor(datos, rep.proveedor_id);
      var plazo = num(prov.plazo_normal_dias);
      var cu = costoPuesto(rep, prov, 1).total_usd;
      var precio = num(rep.precio_venta_bs), tcRef = num(rep.tc_referencia_bs_por_usd);
      var ventas = datos.ventas[rep.repuesto_id];
      var porMes = {};
      for (var i = 0; i < ventas.length; i++) porMes[ventas[i][0]] = num(ventas[i][1]);
      var stock = num(rep.nivel_maximo_S);
      var llegadas = [], programadas = [];
      var compras = 0, ingreso = 0, capSum = 0, pedidos = 0, perdidas = 0, atendidas = 0;
      var valorInicial = stock * cu * tcs[0];

      var pedir = function (idx, q) {
        compras += q * cu * tcs[idx];
        pedidos += 1;
        llegadas.push([idx + plazo, q]);
        total.ordenes.push({ repuesto_id: rep.repuesto_id, fecha: dias[idx][0], cantidad: q, tc: tcs[idx] });
      };

      for (var di = 0; di < nd; di++) {
        var fecha = dias[di][0], mesActual = dias[di][1];
        var k;
        for (k = 0; k < llegadas.length; k++) if (llegadas[k][0] === di) stock += llegadas[k][1];
        for (k = 0; k < programadas.length; k++) if (programadas[k][0] === di) pedir(di, programadas[k][1]);
        if (fecha.slice(8) === "01") {
          var hist = [];
          for (k = 0; k < ventas.length; k++) if (ventas[k][0] < mesActual) hist.push(ventas[k]);
          var pr = pronostico(hist, rep.tipo_demanda);
          var tasa = pr.unidades_mes / 30;
          var sigma = desvio(ultimos(valores(hist), 24));
          var pos = stock;
          for (k = 0; k < llegadas.length; k++) if (llegadas[k][0] > di) pos += llegadas[k][1];
          for (k = 0; k < programadas.length; k++) if (programadas[k][0] > di) pos += programadas[k][1];
          var qa = necesidad(tasa, sigma, rep.clase_abc, plazo, pos).cantidad;
          if (qa > 0) {
            if (politica === "lo_justo") pedir(di, qa);
            else {
              var qc = qa + techo(60 * tasa);
              if (politica === "cubrir_60") pedir(di, qc);
              else {
                var q1 = Math.floor((qc + 1) / 2), q2 = qc - q1;
                pedir(di, q1);
                if (q2 > 0 && di + 30 < nd) programadas.push([di + 30, q2]);
              }
            }
          }
        }
        var dem = (porMes[mesActual] || 0) / dias[di][2];
        var vend = Math.min(stock, dem);
        stock -= vend;
        perdidas += dem - vend;
        atendidas += vend;
        ingreso += vend * precio * tcs[di] / tcRef;
        capSum += stock * cu * tcs[di];
      }
      var enCamino = 0;
      for (k = 0; k < llegadas.length; k++) if (llegadas[k][0] >= nd) enCamino += llegadas[k][1];
      var valorFinal = (stock + enCamino) * cu * tcs[nd - 1];
      total.ventas_perdidas += perdidas;
      total.ventas_atendidas += atendidas;
      total.capital_promedio_bs += capSum / nd;
      total.pedidos += pedidos;
      total.ganancia_bs += ingreso - compras - cped * pedidos - capSum * tasaCap / 30 + valorFinal - valorInicial;
    }
    return total;
  }

  // ---------------------------------------------------------------- temporadas (SCRUM-75)

  // Venta promedio por mes del año. Los meses son los de la serie re-fechada de SCRUM-55 (enero de 1998 de carparts
  // es agosto de 2022), así que muestran el patrón de carparts corrido siete meses, no las temporadas de Santa Cruz.
  // Un mes vacío o no válido no cuenta como cero: no entra al promedio de su mes.
  function perfilMensual(serie) {
    var suma = [], obs = [], i;
    for (i = 0; i < 12; i++) { suma.push(0); obs.push(0); }
    for (i = 0; i < serie.length; i++) {
      var u = datoValido(serie[i][1]);
      if (u === null) continue;
      var m = Number(String(serie[i][0]).slice(5, 7)) - 1;
      if (!(m >= 0 && m < 12)) continue;
      suma[m] += u;
      obs[m] += 1;
    }
    var prom = [], acum = 0, conDato = 0;
    for (i = 0; i < 12; i++) {
      prom.push(obs[i] ? suma[i] / obs[i] : null);
      if (obs[i]) { acum += prom[i]; conDato++; }
    }
    var media = conDato ? acum / conDato : null;
    var indice = [], fuertes = [], pico = null, flojo = null;
    for (i = 0; i < 12; i++) {
      indice.push(prom[i] === null || !media ? null : prom[i] / media);
      if (prom[i] === null) continue;
      if (media !== null && prom[i] > media + EPS) fuertes.push(i + 1);
      if (pico === null || prom[i] > prom[pico - 1] + EPS) pico = i + 1;
      if (flojo === null || prom[i] < prom[flojo - 1] - EPS) flojo = i + 1;
    }
    return { promedio_mes: prom, observaciones: obs, media: media, indice: indice, meses_fuertes: fuertes,
             mes_pico: pico, mes_flojo: flojo };
  }

  function temporadas(datos) {
    var ids = datos.repuestos.map(function (r) { return r.repuesto_id; });
    var porMes = {}, claves = [];
    var repuestos = ids.map(function (id) {
      var serie = datos.ventas[id] || [];
      for (var i = 0; i < serie.length; i++) {
        var u = datoValido(serie[i][1]);
        if (u === null) continue;
        if (!(serie[i][0] in porMes)) { porMes[serie[i][0]] = 0; claves.push(serie[i][0]); }
        porMes[serie[i][0]] += u;
      }
      var p = perfilMensual(serie);
      p.id = id;
      return p;
    });
    claves.sort();
    var total = perfilMensual(claves.map(function (k) { return [k, porMes[k]]; }));
    return { repuestos: repuestos, total: total };
  }

  // ---------------------------------------------------------------- cotización (SCRUM-72)

  // Tramos de EJEMPLO decididos por Sam el 13-11-2026: 5 % desde 10 unidades y 10 % desde 50.
  var TRAMOS_EJEMPLO = [{ desde: 10, pct: 5 }, { desde: 50, pct: 10 }];

  function cotizar(datos, repId, cantidad, tc, tramos) {
    var rep = buscarRepuesto(datos, repId);
    var q = Number(cantidad);
    if (!isFinite(q) || q < 1 || Math.floor(q) !== q) throw new Error("La cantidad debe ser un número entero de 1 o más");
    tc = num(tc);
    if (!isFinite(tc) || tc <= 0) throw new Error("El dólar debe ser un número mayor que cero");
    var t = (tramos || TRAMOS_EJEMPLO).slice().sort(function (a, b) { return a.desde - b.desde; });
    var prov = buscarProveedor(datos, rep.proveedor_id);
    var costo = costoPuesto(rep, prov, tc).total_bs;
    var lista = redondear(num(rep.precio_venta_usd) * tc, 2);
    var pct = 0, siguiente = null;
    for (var i = 0; i < t.length; i++) {
      if (q >= t[i].desde) pct = t[i].pct;
      else if (siguiente === null) siguiente = { desde: t[i].desde, pct: t[i].pct, faltan: t[i].desde - q };
    }
    // El descuento nunca deja el precio por debajo del costo puesto.
    var maxPct = lista > 0 ? Math.max(0, (1 - costo / lista) * 100) : 0;
    var tope = pct > maxPct + EPS;
    var unitario = tope ? costo : redondear(lista * (1 - pct / 100), 2);
    var subtotal = redondear(lista * q, 2), total = redondear(unitario * q, 2);
    var stock = datoValido(rep.stock_al_2026_11_10);
    var enStock = stock === null ? null : Math.min(stock, q);
    return {
      id: rep.repuesto_id, cantidad: q, tc: tc, precio_lista_bs: lista, costo_puesto_bs: costo,
      pct_tramo: pct, pct_aplicado: tope ? redondear(maxPct, 2) : pct, tope: tope,
      precio_unitario_bs: unitario, subtotal_bs: subtotal, descuento_bs: redondear(subtotal - total, 2), total_bs: total,
      siguiente_tramo: siguiente, stock: stock, en_stock: enStock,
      por_pedir: enStock === null ? null : q - enStock, plazo_dias: num(prov.plazo_normal_dias)
    };
  }

  // ---------------------------------------------------------------- clientes (SCRUM-76)

  // Tablero de clientes SINTÉTICOS. Temporada = meses fuertes de los 30 repuestos juntos (temporadas().total).
  // Monto = unidades × precio de lista con el dólar que se le pasa (en la app, el oficial del día), igual que el cotizador.
  // hoy (opcional): las compras del mes en curso, sin terminar, no se cuentan.
  function tableroClientes(datos, tc, hoy) {
    tc = num(tc);
    var mesHoy = hoy ? String(hoy).slice(0, 7) : null;
    var temporada = temporadas(datos).total.meses_fuertes, enTemp = {};
    temporada.forEach(function (m) { enTemp[m] = true; });
    var precio = {};
    datos.repuestos.forEach(function (r) { precio[r.repuesto_id] = redondear(num(r.precio_venta_usd) * tc, 2); });
    var C = {}, orden = [];
    datos.clientes.lista.forEach(function (c) {
      C[c.cliente_id] = { id: c.cliente_id, nombre: c.nombre, tipo: c.tipo, zona: c.zona, unidades: 0, monto_bs: 0,
        unid_temp: 0, unid_fuera: 0, monto_temp_bs: 0, monto_fuera_bs: 0, _rep: {} };
      orden.push(c.cliente_id);
    });
    var total = { unidades: 0, monto_bs: 0, monto_temp_bs: 0, monto_fuera_bs: 0 };
    datos.clientes.ventas.forEach(function (v) {
      var c = C[v[2]], u = datoValido(v[3]);
      if (!c || u === null || !(v[1] in precio) || (mesHoy !== null && String(v[0]) >= mesHoy)) return;
      var monto = u * precio[v[1]], t = enTemp[Number(String(v[0]).slice(5, 7))] === true;
      c.unidades += u; c.monto_bs += monto;
      if (t) { c.unid_temp += u; c.monto_temp_bs += monto; total.monto_temp_bs += monto; }
      else { c.unid_fuera += u; c.monto_fuera_bs += monto; total.monto_fuera_bs += monto; }
      c._rep[v[1]] = (c._rep[v[1]] || 0) + u;
      total.unidades += u; total.monto_bs += monto;
    });
    var lista = orden.map(function (id) {
      var c = C[id];
      c.pct_temp = c.monto_bs > 0 ? c.monto_temp_bs / c.monto_bs * 100 : null;
      c.pct_total = total.monto_bs > 0 ? c.monto_bs / total.monto_bs * 100 : null;
      c.top = Object.keys(c._rep).map(function (r) { return { id: r, unidades: c._rep[r] }; })
        .sort(function (a, b) { return b.unidades - a.unidades || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); }).slice(0, 3);
      delete c._rep;
      return c;
    });
    lista.sort(function (a, b) { return b.monto_bs - a.monto_bs || (a.id < b.id ? -1 : 1); });
    var tipos = {}, ordenTipos = [];
    lista.forEach(function (c) {
      if (!(c.tipo in tipos)) { tipos[c.tipo] = { tipo: c.tipo, clientes: 0, monto_bs: 0, monto_temp_bs: 0 }; ordenTipos.push(c.tipo); }
      tipos[c.tipo].clientes += 1; tipos[c.tipo].monto_bs += c.monto_bs; tipos[c.tipo].monto_temp_bs += c.monto_temp_bs;
    });
    var porTipo = ordenTipos.map(function (t) { return tipos[t]; })
      .sort(function (a, b) { return b.monto_bs - a.monto_bs || (a.tipo < b.tipo ? -1 : 1); });
    return { temporada: temporada, clientes: lista, por_tipo: porTipo, total: total };
  }

  // ---------------------------------------------------------------- dashboard (SCRUM-79)

  function mesMenos(mes, k) {
    var a = Number(String(mes).slice(0, 4)), m = Number(String(mes).slice(5, 7)) - 1 - k;
    a += Math.floor(m / 12); m = ((m % 12) + 12) % 12;
    return a + "-" + dos(m + 1);
  }
  function trimestre(mes) { return String(mes).slice(0, 4) + "-T" + (Math.floor((Number(String(mes).slice(5, 7)) - 1) / 3) + 1); }
  function porClave(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  // Todo sale de las compras por cliente (datos.clientes.ventas): suman lo mismo que las ventas reales por repuesto y,
  // en el portal, incluyen las cotizaciones marcadas como venta. Dinero = unidades × precio de lista con el dólar
  // oficial del día, igual que el cotizador y el tablero de clientes (carparts no trae precios históricos).
  // Las compras por cliente válidas, valoradas a precio de lista con el dólar de hoy (las usan dashboard y comoVamos).
  function filasVenta(datos, tc) {
    var precio = {}, cli = {}, filas = [];
    datos.repuestos.forEach(function (r) { precio[r.repuesto_id] = redondear(num(r.precio_venta_usd) * tc, 2); });
    datos.clientes.lista.forEach(function (c) { cli[c.cliente_id] = true; });
    datos.clientes.ventas.forEach(function (v) {
      var u = datoValido(v[3]), mes = String(v[0]);
      if (u === null || !(v[1] in precio) || !(v[2] in cli) || !/^\d{4}-\d{2}$/.test(mes)) return;
      filas.push({ mes: mes, rep: v[1], cli: v[2], u: u, bs: u * precio[v[1]] });
    });
    return filas;
  }
  // Mes en curso: con hoy, las ventas del mes de hoy (sin terminar) quedan aparte, en en_curso ({mes, unidades,
  // monto_bs}); todo lo demás (meses, mejor mes, promedios, los 12 meses contra los 12 anteriores, la tendencia de cada
  // cliente) sale solo de los meses completos. Sin hoy, como antes: todas las ventas.
  function dashboard(datos, tc, hoy) {
    tc = num(tc);
    var nombre = {};
    datos.clientes.lista.forEach(function (c) { nombre[c.cliente_id] = c.nombre; });
    var mesHoy = hoy ? String(hoy).slice(0, 7) : null, enCurso = null;
    var filas = filasVenta(datos, tc).filter(function (f) {
      if (mesHoy === null || f.mes < mesHoy) return true;
      if (!enCurso) enCurso = { mes: mesHoy, unidades: 0, monto_bs: 0 };
      enCurso.unidades += f.u; enCurso.monto_bs += f.bs;
      return false;
    });
    var total = { unidades: 0, monto_bs: 0 };
    if (!filas.length) return { meses: [], demanda_mes: [], por_anio: [], total: total, repuestos: [], clientes: [], trimestres: [],
      ultimo_mes: null, ult12_bs: 0, prev12_bs: 0, top5_pct: null, en_curso: enCurso };
    var meses = filas.map(function (f) { return f.mes; }).sort(porClave);
    var desde = meses[0], ultimo = meses[meses.length - 1];
    var lista = [];
    for (var k = 0; ; k++) { var m = mesMenos(ultimo, k); lista.unshift(m); if (m === desde) break; }
    var dm = {}, anios = {}, reps = {}, clis = {}, trims = [];
    lista.forEach(function (m) { dm[m] = { mes: m, unidades: 0, monto_bs: 0 }; var t = trimestre(m); if (trims[trims.length - 1] !== t) trims.push(t); });
    var r6 = mesMenos(ultimo, 5), p6 = mesMenos(ultimo, 11), r12 = mesMenos(ultimo, 11), p12 = mesMenos(ultimo, 23);
    var ult12 = 0, prev12 = 0;
    filas.forEach(function (f) {
      total.unidades += f.u; total.monto_bs += f.bs;
      dm[f.mes].unidades += f.u; dm[f.mes].monto_bs += f.bs;
      var a = f.mes.slice(0, 4);
      if (!anios[a]) anios[a] = { anio: a, unidades: 0, monto_bs: 0, meses: {} };
      anios[a].unidades += f.u; anios[a].monto_bs += f.bs; anios[a].meses[f.mes] = true;
      if (!reps[f.rep]) reps[f.rep] = { id: f.rep, unidades: 0, monto_bs: 0 };
      reps[f.rep].unidades += f.u; reps[f.rep].monto_bs += f.bs;
      if (!clis[f.cli]) clis[f.cli] = { id: f.cli, nombre: nombre[f.cli], unidades: 0, monto_bs: 0, ult6_bs: 0, prev6_bs: 0, ultima_compra: f.mes, _t: {} };
      var c = clis[f.cli];
      c.unidades += f.u; c.monto_bs += f.bs; c._t[trimestre(f.mes)] = (c._t[trimestre(f.mes)] || 0) + f.bs;
      if (f.mes > c.ultima_compra) c.ultima_compra = f.mes;
      if (f.mes >= r6) c.ult6_bs += f.bs; else if (f.mes >= p6) c.prev6_bs += f.bs;
      if (f.mes >= r12) ult12 += f.bs; else if (f.mes >= p12) prev12 += f.bs;
    });
    var porAnio = Object.keys(anios).sort(porClave).map(function (a) {
      var x = anios[a]; return { anio: a, unidades: x.unidades, monto_bs: x.monto_bs, meses: Object.keys(x.meses).length };
    });
    var repuestos = Object.keys(reps).map(function (k) { var x = reps[k]; x.pct_unidades = x.unidades / total.unidades * 100; return x; })
      .sort(function (a, b) { return b.unidades - a.unidades || b.monto_bs - a.monto_bs || porClave(a.id, b.id); });
    var clientes = Object.keys(clis).map(function (k) {
      var c = clis[k];
      c.trimestres = trims.map(function (t) { return c._t[t] || 0; });
      c.pct_total = c.monto_bs / total.monto_bs * 100;
      c.variacion_pct = c.prev6_bs > 0 ? (c.ult6_bs - c.prev6_bs) / c.prev6_bs * 100 : null;
      c.tendencia = c.ult6_bs === 0 && c.prev6_bs === 0 ? "sin compras" : c.prev6_bs === 0 ? "nuevo" :
        c.variacion_pct >= 10 ? "sube" : c.variacion_pct <= -10 ? "baja" : "estable";
      delete c._t;
      return c;
    }).sort(function (a, b) { return b.monto_bs - a.monto_bs || porClave(a.id, b.id); });
    var top5 = clientes.slice(0, 5).reduce(function (s, c) { return s + c.monto_bs; }, 0);
    return {
      meses: lista, demanda_mes: lista.map(function (m) { return dm[m]; }), por_anio: porAnio, total: total,
      repuestos: repuestos, clientes: clientes, trimestres: trims, ultimo_mes: ultimo,
      ult12_bs: ult12, prev12_bs: prev12, top5_pct: total.monto_bs > 0 ? top5 / total.monto_bs * 100 : null, en_curso: enCurso
    };
  }

  // ---------------------------------------------------------------- rotación e importancia (SCRUM-81)

  var ROT_ALTA_MESES = 3, ROT_MEDIA_MESES = 12, ACUM_MESES = 24, ABC_CORTES = [0.80, 0.95];

  // ABC por valor vendido en los últimos 12 meses (Pareto 80/95, por el acumulado ANTERIOR, como SCRUM-55) cruzado
  // con la rotación: cobertura = meses que dura el stock de hoy al ritmo de los últimos 12 meses.
  function rotacion(datos, tc) {
    tc = num(tc);
    var filas = datos.repuestos.map(function (r) {
      var id = r.repuesto_id, serie = datos.ventas[id] || [], v = [], k;
      for (k = 0; k < serie.length; k++) v.push(datoValido(Array.isArray(serie[k]) ? serie[k][1] : serie[k]));
      var stock = datoValido(r.stock_al_2026_11_10), transito = datoValido(r.en_transito_al_2026_11_10) || 0;
      var smax = datoValido(r.nivel_maximo_S), pv = redondear(num(r.precio_venta_usd) * tc, 2), cp = num(r.costo_puesto_usd) * tc;
      var validos = v.filter(function (x) { return x !== null; });
      if (validos.length < 12 || stock === null) {
        return { id: id, sin_datos: true, motivo: validos.length < 12 ? "no tiene 12 meses de ventas" : "no tiene stock registrado",
          u12: null, valor12_bs: 0, stock: stock, transito: transito, nivel_maximo: smax };
      }
      var u12 = ultimos(validos, 12).reduce(function (s, x) { return s + x; }, 0), sin = 0;
      for (k = validos.length - 1; k >= 0 && validos[k] === 0; k--) sin++;
      var cob = u12 > 0 ? stock / (u12 / 12) : null, rot = stock > 0 ? u12 / stock : null;
      var clase = u12 === 0 ? "baja" : cob <= ROT_ALTA_MESES + EPS ? "alta" : cob <= ROT_MEDIA_MESES + EPS ? "media" : "baja";
      var motivosAcum = [];
      if (smax !== null && stock + transito > smax) motivosAcum.push("stock y tránsito superan el nivel máximo");
      if (cob !== null && cob > ACUM_MESES + EPS) motivosAcum.push("stock para más de " + ACUM_MESES + " meses");
      if (u12 === 0 && stock > 0) motivosAcum.push("sin ventas en 12 meses y con stock");
      return {
        id: id, sin_datos: false, u12: u12, valor12_bs: u12 * pv, stock: stock, transito: transito, nivel_maximo: smax,
        cobertura_meses: cob, rotacion_anual: rot, meses_sin_venta: sin, clase_rot: clase,
        baja_rotacion: u12 === 0 || (rot !== null && rot < 1 - EPS), acumulacion: motivosAcum.length > 0, motivos_acumulacion: motivosAcum,
        valor_stock_bs: stock * cp
      };
    });
    var total = filas.reduce(function (s, f) { return s + f.valor12_bs; }, 0), acum = 0;
    filas.slice().sort(function (a, b) { return b.valor12_bs - a.valor12_bs || porClave(a.id, b.id); }).forEach(function (f) {
      if (f.sin_datos) { f.clase_abc = null; return; }
      var previo = total > 0 ? acum / total : 1;
      f.clase_abc = previo < ABC_CORTES[0] - EPS ? "A" : previo < ABC_CORTES[1] - EPS ? "B" : "C";
      f.pct_valor = total > 0 ? f.valor12_bs / total * 100 : 0;
      acum += f.valor12_bs;
      f.pct_acumulado = total > 0 ? acum / total * 100 : 0;
    });
    var matriz = {};
    ["A", "B", "C"].forEach(function (a) { matriz[a] = { alta: 0, media: 0, baja: 0 }; });
    filas.forEach(function (f) { if (!f.sin_datos) matriz[f.clase_abc][f.clase_rot] += 1; });
    var orden = { A: 0, B: 1, C: 2 };
    filas.sort(function (a, b) {
      if (a.sin_datos !== b.sin_datos) return a.sin_datos ? 1 : -1;
      return (orden[a.clase_abc] || 0) - (orden[b.clase_abc] || 0) || b.valor12_bs - a.valor12_bs || porClave(a.id, b.id);
    });
    var conDatos = filas.filter(function (f) { return !f.sin_datos; });
    return {
      repuestos: filas, matriz: matriz, valor12_total_bs: total,
      acumulacion: conDatos.filter(function (f) { return f.acumulacion; }).length,
      baja_rotacion: conDatos.filter(function (f) { return f.baja_rotacion; }).length,
      valor_acumulado_bs: conDatos.filter(function (f) { return f.acumulacion; }).reduce(function (s, f) { return s + f.valor_stock_bs; }, 0),
      umbrales: { rot_alta_meses: ROT_ALTA_MESES, rot_media_meses: ROT_MEDIA_MESES, acum_meses: ACUM_MESES, abc: ABC_CORTES }
    };
  }

  return {
    costoPuesto: costoPuesto, pronostico: pronostico, simular: simular, quiebreDolar: quiebreDolar,
    sensibilidad: sensibilidad, alertas: alertas, reposicion: reposicion, planPresupuesto: planPresupuesto, queComprar: queComprar, alcanzaPara: alcanzaPara,
    pedidoPorProveedor: pedidoPorProveedor, vitrina: vitrina, panelCotizar: panelCotizar, resumenCotizaciones: resumenCotizaciones, buscarRepuestos: buscarRepuestos, stockTienda: stockTienda, enlaceWhatsapp: enlaceWhatsapp, cotizarCarrito: cotizarCarrito, resumenDemanda: resumenDemanda, almacen: almacen, avisoVenta: avisoVenta, respuestasMenu: respuestasMenu, comoVamos: comoVamos, queSeVende: queSeVende, quienMeCompra: quienMeCompra, comoFunciona: comoFunciona,
    compararProveedores: compararProveedores, pasado: pasado, temporadas: temporadas, cotizar: cotizar, tableroClientes: tableroClientes,
    dashboard: dashboard, rotacion: rotacion, proveedoresParecidos: proveedoresParecidos, coberturaRepuesto: coberturaRepuesto,
    TRAMOS_EJEMPLO: TRAMOS_EJEMPLO,
    _interno: { mulberry32: mulberry32, normalIH: normalIH, expSerie: expSerie, redondear: redondear, volatilidadDiaria: volatilidadDiaria, fechaMas: fechaMas }
  };
})();

if (typeof module !== "undefined") module.exports = Motor;
