/*
 * Asistente «Pregúntale a Piezta»: el bucle del orquestador.
 *
 *  1. El orquestador lee la pregunta y decide a qué especialistas delegar (delegar_reposicion, delegar_proveedores,
 *     delegar_demanda; puede ser más de uno).
 *  2. Cada especialista elige sus herramientas en una sola llamada al modelo (como máximo 6 herramientas) y devuelve
 *     los resultados en JSON, sin redactar. Las herramientas son funciones de solo lectura sobre el motor.
 *  3. El orquestador redacta la respuesta con esos resultados.
 *  4. El verificador revisa que cada cifra tenga respaldo en los resultados. Si no, el orquestador corrige y se vuelve
 *     a verificar (como máximo 2 vueltas). Si después de 2 vueltas sigue habiendo cifras sin respaldo, no se muestra
 *     la respuesta: se avisa que no se pudo dar una con cifras respaldadas.
 *
 * Tope de llamadas al modelo: 4 para responder (decidir + especialistas + redactar, así que como mucho 2
 * especialistas), más 1 del verificador y 2 por cada corrección (redactar y verificar): 9 en el peor caso. Hay además
 * un tiempo máximo por llamada y por pregunta. Devuelve {respuesta, traza, ...}: la traza lista, en orden, qué agente
 * llamó qué herramienta, con qué argumentos y un resumen del resultado.
 */
"use strict";

var Asistente = (function (H, AG, LLM) {
  var MAX_LLAMADAS_RESPUESTA = 4, MAX_HERRAMIENTAS = 6, MAX_CORRECCIONES = 2;
  var TIEMPO_LLAMADA_MS = 20000, TIEMPO_TOTAL_MS = 55000;
  var SIN_RESPALDO = "No pude dar una respuesta con todas las cifras respaldadas por los datos. Prueba con una pregunta más concreta o revisa la pantalla de esa pregunta en el menú.";

  function ErrorAsistente(codigo, mensaje) { var e = new Error(mensaje); e.codigo = codigo; return e; }

  // El primer objeto JSON del texto del verificador (puede venir entre ``` o con texto alrededor).
  function leerVeredicto(t) {
    var i = String(t || "").indexOf("{"), j = String(t || "").lastIndexOf("}");
    if (i < 0 || j < i) return null;
    try {
      var o = JSON.parse(t.slice(i, j + 1));
      if (typeof o.ok !== "boolean") return null;
      return { ok: o.ok, cifras_sin_respaldo: Array.isArray(o.cifras_sin_respaldo) ? o.cifras_sin_respaldo.map(String) : [] };
    } catch (e) { return null; }
  }

  async function responder(pregunta, ctx, opc) {
    opc = opc || {};
    var cliente = opc.cliente;
    if (!cliente || typeof cliente.chat !== "function") throw ErrorAsistente("sin_modelo", "El asistente no tiene un modelo de lenguaje conectado.");
    var tLlamada = opc.tiempo_llamada_ms || TIEMPO_LLAMADA_MS, tTotal = opc.tiempo_total_ms || TIEMPO_TOTAL_MS, t0 = Date.now();
    var A = AG.A, traza = [], resultados = [], n = { respuesta: 0, verificacion: 0 };

    function anotar(agente, herramienta, argumentos, resumen) {
      traza.push({ paso: traza.length + 1, agente: agente, nombre: A[agente] ? A[agente].nombre : agente, herramienta: herramienta, argumentos: argumentos || {}, resumen: resumen });
    }
    async function llamar(agente, mensajes, herramientas, eleccion, tipo) {
      if (Date.now() - t0 > tTotal) throw ErrorAsistente("tiempo", "El asistente tardó demasiado en responder. Intenta de nuevo con una pregunta más corta.");
      n[tipo] += 1;
      var reloj, limite = new Promise(function (_, no) {
        reloj = setTimeout(function () { no(ErrorAsistente("tiempo", "El modelo tardó demasiado en responder. Intenta de nuevo en un momento.")); }, tLlamada);
      });
      try {
        return await Promise.race([cliente.chat({ modelo: A[agente].modelo, mensajes: mensajes, herramientas: herramientas, eleccion: eleccion }), limite]);
      } finally { clearTimeout(reloj); }
    }

    // 1. El orquestador decide a quién delegar.
    var orq = A.orquestador;
    var deleg = orq.herramientas.map(function (k) { return { nombre: k, descripcion: AG.DELEGACIONES[k].descripcion, parametros: AG.DELEGACIONES[k].parametros }; });
    var r1 = await llamar("orquestador", [{ role: "system", content: orq.sistema }, { role: "user", content: pregunta }], deleg, "auto", "respuesta");
    var pedidos = [];
    r1.llamadas.forEach(function (c) {
      var d = AG.DELEGACIONES[c.nombre];
      if (!d) { anotar("orquestador", c.nombre, c.argumentos, "no existe: se ignora"); return; }
      var ya = pedidos.filter(function (p) { return p.agente === d.agente; })[0];
      if (ya) ya.args.push(c.argumentos); else pedidos.push({ agente: d.agente, herramienta: c.nombre, args: [c.argumentos] });
    });

    // 2. Los especialistas, mientras quede cupo (1 llamada para decidir y 1 para redactar).
    var cupo = MAX_LLAMADAS_RESPUESTA - 2, omitidos = [];
    for (var i = 0; i < pedidos.length; i++) {
      var p = pedidos[i], consulta = p.args.map(function (a) { return String(a.consulta || pregunta) + (a.repuesto ? " (repuesto: " + a.repuesto + ")" : ""); }).join(" / ");
      if (i >= cupo) {
        anotar("orquestador", p.herramienta, { consulta: consulta }, "no se consultó: se llegó al tope de " + MAX_LLAMADAS_RESPUESTA + " llamadas al modelo");
        omitidos.push(p.agente);
        continue;
      }
      var esp = A[p.agente];
      anotar("orquestador", p.herramienta, { consulta: consulta }, "delega en el " + esp.nombre.charAt(0).toLowerCase() + esp.nombre.slice(1));
      var rs = await llamar(p.agente, [{ role: "system", content: esp.sistema }, { role: "user", content: consulta }], esp.herramientas.map(H.esquema), "required", "respuesta");
      var calls = rs.llamadas.slice(0, MAX_HERRAMIENTAS);
      if (!calls.length) anotar(p.agente, null, {}, "no llamó ninguna herramienta");
      calls.forEach(function (c) {
        var x = esp.herramientas.indexOf(c.nombre) >= 0 ? H.ejecutar(c.nombre, ctx, c.argumentos)
          : { resultado: { error: "La herramienta «" + c.nombre + "» no es de este agente." }, resumen: "herramienta no permitida" };
        anotar(p.agente, c.nombre, c.argumentos, x.resumen);
        resultados.push({ agente: p.agente, herramienta: c.nombre, argumentos: c.argumentos, resultado: x.resultado });
      });
      if (rs.llamadas.length > MAX_HERRAMIENTAS) anotar(p.agente, null, {}, "se ignoraron " + (rs.llamadas.length - MAX_HERRAMIENTAS) + " llamadas: el tope es " + MAX_HERRAMIENTAS);
    }

    // 3. El orquestador redacta (si no delegó, su primera respuesta ya es la respuesta).
    var redaccion = [{ role: "system", content: orq.sistema }, { role: "user", content: "Pregunta: " + pregunta +
      "\n\nResultados de los especialistas (JSON):\n" + JSON.stringify({ resultados: resultados, no_consultados: omitidos }) +
      "\n\nRedacta la respuesta siguiendo tus reglas." }];
    var borrador;
    if (!pedidos.length) {
      borrador = r1.texto;
      anotar("orquestador", null, {}, "respondió sin delegar");
    } else {
      borrador = (await llamar("orquestador", redaccion, null, null, "respuesta")).texto;
      anotar("orquestador", null, {}, "redactó la respuesta");
    }
    if (!borrador) return { respuesta: "No pude armar una respuesta. Intenta de nuevo con otras palabras.", traza: traza, resultados: resultados, llamadas_modelo: n, verificada: false, cifras_sin_respaldo: [] };

    // 4. Verificar y corregir (como máximo 2 vueltas).
    for (var vuelta = 0; ; vuelta++) {
      if (!/\d/.test(borrador)) { anotar("verificador", null, {}, "la respuesta no tiene cifras que verificar"); return fin(borrador, true, []); }
      var ver = A.verificador;
      var rv = await llamar("verificador", [{ role: "system", content: ver.sistema }, { role: "user", content: JSON.stringify({ respuesta: borrador, resultados: resultados }) }], null, null, "verificacion");
      var v = leerVeredicto(rv.texto);
      if (!v) { anotar("verificador", null, {}, "no devolvió un veredicto legible"); return fin(borrador, false, []); }
      if (v.ok && !v.cifras_sin_respaldo.length) { anotar("verificador", null, {}, "todas las cifras tienen respaldo"); return fin(borrador, true, []); }
      var malas = v.cifras_sin_respaldo;
      anotar("verificador", null, { cifras_sin_respaldo: malas }, (malas.length || "Hay") + " " + (malas.length === 1 ? "cifra" : "cifras") + " sin respaldo" + (malas.length ? ": " + malas.join(", ") : ""));
      if (vuelta >= MAX_CORRECCIONES) { anotar("orquestador", null, {}, "no se muestra la respuesta: después de " + MAX_CORRECCIONES + " correcciones sigue habiendo cifras sin respaldo"); return fin(SIN_RESPALDO, false, malas); }
      redaccion = redaccion.concat([{ role: "assistant", content: borrador }, { role: "user", content: "El verificador encontró cifras sin respaldo en los resultados: " +
        (malas.join(", ") || "(no las nombró)") + ". Reescribe la respuesta sin esas cifras, usando solo cifras de los resultados." }]);
      var corregido = (await llamar("orquestador", redaccion, null, null, "respuesta")).texto;
      anotar("orquestador", null, {}, "corrigió la respuesta (vuelta " + (vuelta + 1) + " de " + MAX_CORRECCIONES + ")");
      if (corregido) borrador = corregido;
    }

    function fin(texto, verificada, malas) {
      return { respuesta: texto, traza: traza, resultados: resultados, llamadas_modelo: n, verificada: verificada, cifras_sin_respaldo: malas };
    }
  }

  return { responder: responder, leerVeredicto: leerVeredicto, ErrorAsistente: ErrorAsistente,
    MAX_LLAMADAS_RESPUESTA: MAX_LLAMADAS_RESPUESTA, MAX_HERRAMIENTAS: MAX_HERRAMIENTAS, MAX_CORRECCIONES: MAX_CORRECCIONES,
    TIEMPO_LLAMADA_MS: TIEMPO_LLAMADA_MS, TIEMPO_TOTAL_MS: TIEMPO_TOTAL_MS, SIN_RESPALDO: SIN_RESPALDO };
})(typeof AsistenteHerramientas !== "undefined" ? AsistenteHerramientas : require("./herramientas.js"),
   typeof AsistenteAgentes !== "undefined" ? AsistenteAgentes : require("./agentes.js"),
   typeof AsistenteLLM !== "undefined" ? AsistenteLLM : require("./cliente_llm.js"));

if (typeof module !== "undefined") module.exports = Asistente;
