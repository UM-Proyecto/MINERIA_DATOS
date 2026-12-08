/*
 * Asistente «Pregúntale a Piezta»: las herramientas de los especialistas.
 *
 * Cada herramienta es una función pura de solo lectura sobre los datos del portal: recibe el contexto
 * {datos, tc, fecha_dolar, fuente_dolar, hoy} (los datos del dataset con lo guardado encima, como los arma el servidor)
 * y los argumentos que eligió el modelo, y devuelve lo que calcula el motor (src/simulador/motor.js), sin cuentas
 * propias: aquí solo se elige qué campos van y se buscan nombres. Nunca escribe nada: no crea pedidos ni cotizaciones.
 * Cada una trae su esquema JSON (para el modelo) y un resumen corto de su resultado (para la traza).
 *
 * Corre igual en el Worker (armar_portal.py lo pone después del motor) y en Node (las pruebas lo cargan con require).
 */
"use strict";

var AsistenteHerramientas = (function (Motor) {
  var OPCIONES = { A: "Lo justo", B: "Para 1 mes más", C: "Para 2 meses más", D: "En dos partes" };
  var REPUESTO = { type: "object", properties: { repuesto: { type: "string", description: "Nombre o código del repuesto, por ejemplo «bujía de iridio» o «REP-0022»." } }, required: ["repuesto"] };
  var NADA = { type: "object", properties: {} };

  function nombres(datos) {
    var n = {};
    ((datos.catalogo && datos.catalogo.repuestos) || []).forEach(function (c) { n[c.repuesto_id] = c.nombre; });
    datos.repuestos.forEach(function (r) { if (!n[r.repuesto_id] && r.nombre) n[r.repuesto_id] = r.nombre; });
    return n;
  }
  function proveedor(datos, id) {
    for (var i = 0; i < datos.proveedores.length; i++) if (datos.proveedores[i].proveedor_id === id) return datos.proveedores[i];
    return null;
  }
  function sinFicticio(s) { return String(s).replace(" (ficticio)", ""); }
  function elegir(o, campos) { var x = {}; campos.forEach(function (k) { x[k] = o[k]; }); return x; }
  // Solo para el resumen de la traza: el monto del motor con punto de miles.
  function miles(x) { return String(Math.round(x)).replace(/\B(?=(\d{3})+(?!\d))/g, "."); }

  // El repuesto que nombra el modelo, con el buscador de la tienda (Motor.buscarRepuestos: tolera tildes y errores).
  function repuestoDe(datos, texto) {
    var nom = nombres(datos);
    var items = datos.repuestos.map(function (r) {
      var c = ((datos.catalogo && datos.catalogo.repuestos) || []).filter(function (x) { return x.repuesto_id === r.repuesto_id; })[0];
      return { id: r.repuesto_id, nombre: nom[r.repuesto_id] || r.repuesto_id, categoria: c ? c.categoria : "" };
    });
    var t = String(texto || "").trim();
    if (!t) return { error: "Falta el nombre o el código del repuesto." };
    var ids = Motor.buscarRepuestos(items, t);
    if (!ids.length) return { error: "No encontré un repuesto que se parezca a «" + t + "»." };
    return { id: ids[0], nombre: nom[ids[0]] || ids[0], otros_parecidos: ids.slice(1, 4).map(function (i) { return nom[i] || i; }) };
  }

  var CAMPOS_REPO = ["id", "estado", "etiqueta", "stock", "en_camino", "plazo", "dias_que_alcanza", "fecha_limite", "cantidad_sugerida", "costo_bs", "proveedor_id", "texto"];

  var H = {
    // ------------------------------------------------------------ reposición
    pedir_hoy: {
      agente: "reposicion",
      descripcion: "Repuestos que hay que pedir hoy (estado «pedir ya») y los que hay que pedir pronto, con cantidad sugerida, costo y el total de hoy.",
      parametros: NADA,
      ejecutar: function (c) {
        var R = Motor.reposicion(c.datos, c.tc, c.hoy), Q = Motor.queComprar(c.datos, c.tc, c.hoy, c.fecha_dolar, []), nom = nombres(c.datos);
        var fila = function (f) {
          var p = proveedor(c.datos, f.proveedor_id);
          return Object.assign(elegir(f, CAMPOS_REPO), { nombre: nom[f.id] || f.id, proveedor: p ? sinFicticio(p.nombre) : f.proveedor_id });
        };
        return { hoy: c.hoy, n_pedir_ya: Q.n, costo_total_hoy_bs: Q.costo_bs, frase: Q.frase,
          pedir_ya: R.filter(function (f) { return f.estado === "pedir_ya"; }).map(fila),
          pronto: R.filter(function (f) { return f.estado === "pronto"; }).map(fila) };
      },
      resumir: function (r) { return r.n_pedir_ya + " para pedir ya (Bs " + miles(r.costo_total_hoy_bs) + ") y " + r.pronto.length + " pronto"; }
    },
    stock_repuesto: {
      agente: "reposicion",
      descripcion: "Stock en el almacén, lo que viene en camino y los días que alcanza un repuesto con y sin lo que viene en camino.",
      parametros: REPUESTO,
      ejecutar: function (c, a) {
        var rep = repuestoDe(c.datos, a.repuesto);
        if (rep.error) return rep;
        var x = Motor.coberturaRepuesto(c.datos, c.tc, c.hoy, rep.id), p = proveedor(c.datos, (c.datos.repuestos.filter(function (r) { return r.repuesto_id === rep.id; })[0] || {}).proveedor_id);
        return Object.assign({ nombre: rep.nombre, proveedor: p ? sinFicticio(p.nombre) : null }, x);
      },
      resumir: function (r) { return r.error || (r.nombre + ": " + r.stock + " en almacén, " + r.en_camino + " en camino, " + r.etiqueta.toLowerCase()); }
    },
    // ------------------------------------------------------------ proveedores y costos
    comparar_proveedores: {
      agente: "proveedores",
      descripcion: "Costo final en Santa Cruz (con flete y aduana) de un repuesto con cada proveedor, con plazo y puntualidad; marca los que cuestan casi lo mismo que el más barato.",
      parametros: REPUESTO,
      ejecutar: function (c, a) {
        var rep = repuestoDe(c.datos, a.repuesto);
        if (rep.error) return rep;
        var P = Motor.proveedoresParecidos(c.datos, rep.id, c.tc);
        return { repuesto: rep.id, nombre: rep.nombre, dolar_bs: c.tc, umbral_pct: P.umbral_pct, decide_costo: P.decide_costo, parecidos: P.parecidos,
          proveedores: P.proveedores.map(function (p) {
            return Object.assign(elegir(p, ["proveedor_id", "origen", "plazo_normal_dias", "pct_entregas_a_tiempo", "asignado", "total_bs", "diferencia_pct", "casi_igual"]),
              { nombre: sinFicticio(p.nombre) });
          }) };
      },
      resumir: function (r) { return r.error || (r.nombre + ": " + r.proveedores.length + " proveedores, " + r.parecidos.length + " casi iguales al más barato"); }
    },
    dolar_hoy: {
      agente: "proveedores",
      descripcion: "Dólar oficial del día (bolivianos por dólar), su fecha y su fuente.",
      parametros: NADA,
      ejecutar: function (c) { return { valor_bs: c.tc, fecha: c.fecha_dolar, fuente: c.fuente_dolar || null }; },
      resumir: function (r) { return "Bs " + r.valor_bs + " del " + r.fecha; }
    },
    sensibilidad_dolar: {
      agente: "proveedores",
      descripcion: "Cuánto cuesta un repuesto con el dólar de hoy y desde qué dólar conviene comprar más ahora (dólar de quiebre).",
      parametros: REPUESTO,
      ejecutar: function (c, a) {
        var rep = repuestoDe(c.datos, a.repuesto);
        if (rep.error) return rep;
        var r = c.datos.repuestos.filter(function (x) { return x.repuesto_id === rep.id; })[0], p = proveedor(c.datos, r.proveedor_id);
        var sup = { tc_base: c.tc, tc_90: c.tc, venta_pct: 0, atraso_dias: 0, precio_sigue_dolar: true };
        var P = c.datos.parametros, Q = Motor.quiebreDolar(c.datos, rep.id, r.proveedor_id, sup, { n: P.simulaciones, semilla: P.semilla, horizonte_dias: 90, hoy: c.hoy });
        return { repuesto: rep.id, nombre: rep.nombre, proveedor: p ? sinFicticio(p.nombre) : r.proveedor_id, dolar_hoy_bs: c.tc,
          costo_hoy_bs: Motor.costoPuesto(r, p, c.tc).total_bs,
          dolar_quiebre_bs: Q ? Q.valor : null, costo_en_quiebre_bs: Q ? Motor.costoPuesto(r, p, Q.valor).total_bs : null,
          conviene_antes: Q ? OPCIONES[Q.antes] : null, conviene_despues: Q ? OPCIONES[Q.despues] : null,
          nota: Q ? null : "Entre 9 y 15 Bs por dólar conviene la misma cantidad: el dólar no cambia la decisión." };
      },
      resumir: function (r) { return r.error || (r.nombre + ": dólar de quiebre " + (r.dolar_quiebre_bs === null ? "no hay" : "Bs " + r.dolar_quiebre_bs)); }
    },
    // ------------------------------------------------------------ demanda
    prediccion_venta: {
      agente: "demanda",
      descripcion: "Si es probable que un repuesto se venda el mes siguiente (modelo de predicción de ventas) y qué conviene hacer.",
      parametros: REPUESTO,
      ejecutar: function (c, a) {
        var rep = repuestoDe(c.datos, a.repuesto);
        if (rep.error) return rep;
        var V = Motor.queSeVende(c.datos, c.tc, c.hoy, c.fecha_dolar), P = c.datos.prediccion || {};
        var f = V.prediccion.lista.filter(function (x) { return x.id === rep.id; })[0];
        if (!f) return { repuesto: rep.id, nombre: rep.nombre, error: "No hay predicción para este repuesto." };
        return { repuesto: rep.id, nombre: rep.nombre, mes_predicho: V.prediccion.mes, ultimo_mes_con_dato: P.ultimo_mes_con_dato,
          nivel: f.chip, de_cada_100: f.de_cada_100, explicacion: f.info, accion: f.accion, resumen_general: V.prediccion.resumen };
      },
      resumir: function (r) { return r.error || (r.nombre + ": " + r.nivel.toLowerCase() + " para " + r.mes_predicho); }
    },
    clasificar_demanda: {
      agente: "demanda",
      descripcion: "Importancia del repuesto en las ventas (imprescindible, importante u ocasional), su ritmo de venta y el tipo de demanda (ADI y CV²).",
      parametros: REPUESTO,
      ejecutar: function (c, a) {
        var rep = repuestoDe(c.datos, a.repuesto);
        if (rep.error) return rep;
        var r = c.datos.repuestos.filter(function (x) { return x.repuesto_id === rep.id; })[0];
        var f = Motor.rotacion(c.datos, c.tc).repuestos.filter(function (x) { return x.id === rep.id; })[0];
        var cl = Motor.queSeVende(c.datos, c.tc, c.hoy, c.fecha_dolar).clases.filter(function (k) { return k.repuestos.some(function (x) { return x.id === rep.id; }); })[0];
        return { repuesto: rep.id, nombre: rep.nombre, importancia: cl ? cl.nombre : null, clase_abc: f ? f.clase_abc || null : null,
          pct_de_las_ventas: f ? f.pct_valor : null, unidades_12m: f ? f.u12 : null, ritmo: f ? f.clase_rot || null : null,
          tipo_demanda: r.tipo_demanda, adi: r.adi === undefined ? null : r.adi, cv2: r.cv2 === undefined ? null : r.cv2 };
      },
      resumir: function (r) { return r.error || (r.nombre + ": " + (r.importancia || "sin clase") + ", demanda " + r.tipo_demanda); }
    },
    indice_temporada: {
      agente: "demanda",
      descripcion: "Cuánto se vende cada mes comparado con un mes normal (todos los repuestos y, si se indica, uno en particular) y qué pasa el mes que viene.",
      parametros: { type: "object", properties: { repuesto: REPUESTO.properties.repuesto } },
      ejecutar: function (c, a) {
        var V = Motor.queSeVende(c.datos, c.tc, c.hoy, c.fecha_dolar).temporada, sig = Number(Motor._interno.fechaMas(c.hoy.slice(0, 8) + "01", 32).slice(5, 7));
        var out = { frase_general: V.frase, mes_que_viene: V.meses[sig - 1].nombre, mes_que_viene_vs_normal: V.meses[sig - 1].vs_normal,
          meses: V.meses.map(function (m) { return { mes: m.nombre, vs_normal: m.vs_normal }; }), nota: V.nota };
        if (a && a.repuesto) {
          var rep = repuestoDe(c.datos, a.repuesto);
          if (rep.error) return Object.assign(out, { error_repuesto: rep.error });
          var T = Motor.temporadas(c.datos).repuestos.filter(function (x) { return x.id === rep.id; })[0];
          out.repuesto = { id: rep.id, nombre: rep.nombre, indice_por_mes: T.indice, mes_pico: T.mes_pico, mes_flojo: T.mes_flojo, meses_fuertes: T.meses_fuertes };
        }
        return out;
      },
      resumir: function (r) { return r.mes_que_viene + ": " + r.mes_que_viene_vs_normal + " que un mes normal" + (r.repuesto ? " (" + r.repuesto.nombre + ")" : ""); }
    }
  };

  // El esquema que va al modelo: {nombre, descripcion, parametros}.
  function esquema(nombre) { var h = H[nombre]; return { nombre: nombre, descripcion: h.descripcion, parametros: h.parametros }; }

  // Corre una herramienta. Un error de datos no corta la respuesta: vuelve como {error} para que el modelo lo diga.
  function ejecutar(nombre, ctx, args) {
    var h = H[nombre];
    if (!h) return { resultado: { error: "La herramienta «" + nombre + "» no existe." }, resumen: "herramienta desconocida" };
    var r;
    try { r = h.ejecutar(ctx, args || {}); } catch (e) { r = { error: "No se pudo calcular: " + e.message }; }
    var s;
    try { s = r && r.error ? r.error : h.resumir(r); } catch (e) { s = "resultado sin resumen"; }
    return { resultado: r, resumen: s };
  }

  return { H: H, nombres: Object.keys(H), esquema: esquema, ejecutar: ejecutar, repuestoDe: repuestoDe, OPCIONES: OPCIONES };
})(typeof Motor !== "undefined" ? Motor : require("../simulador/motor.js"));

if (typeof module !== "undefined") module.exports = AsistenteHerramientas;
