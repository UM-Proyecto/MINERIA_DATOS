/*
 * Asistente «Pregúntale a Piezta»: el cliente del modelo de lenguaje.
 *
 * Usa el binding env.AI de Workers AI (sin clave de API) con llamadas a herramientas. El modelo está en una sola
 * constante, MODELO: glm-4.7-flash, del catálogo de Workers AI, con llamadas a herramientas y sin plan de pago
 * (revisado en developers.cloudflare.com el 08-12-2026; se cobra de la cuota gratuita de 10.000 neuronas por día).
 *
 * El cliente es inyectable: el orquestador solo usa chat({modelo, mensajes, herramientas, eleccion, max_tokens}), que
 * devuelve {texto, llamadas: [{id, nombre, argumentos}], uso}. Las pruebas pasan un cliente falso con la misma forma.
 */
"use strict";

var AsistenteLLM = (function () {
  var MODELO = "@cf/zai-org/glm-4.7-flash";

  // Herramientas en el formato de Workers AI (estilo OpenAI): {type: "function", function: {name, description, parameters}}.
  function comoTools(hs) {
    return hs.map(function (h) { return { type: "function", function: { name: h.nombre, description: h.descripcion, parameters: h.parametros } }; });
  }

  function argumentos(a) {
    if (a && typeof a === "object") return a;
    try { var o = JSON.parse(a || "{}"); return o && typeof o === "object" ? o : {}; } catch (e) { return {}; }
  }
  // Sin el razonamiento en el texto, si el modelo lo deja.
  function limpio(t) { return typeof t === "string" ? t.replace(/<think>[\s\S]*?<\/think>/g, "").trim() : ""; }

  // La salida de env.AI.run, en la forma nueva (choices[0].message, como OpenAI) o la de antes ({response, tool_calls}).
  function normalizar(r) {
    r = r || {};
    var msg = r.choices && r.choices[0] && r.choices[0].message, calls, texto;
    if (msg) {
      texto = msg.content;
      calls = (msg.tool_calls || []).map(function (c, i) {
        var f = c.function || c;
        return { id: c.id || "llamada_" + i, nombre: f.name, argumentos: argumentos(f.arguments) };
      });
    } else {
      texto = typeof r.response === "string" ? r.response : r.response ? JSON.stringify(r.response) : "";
      calls = (r.tool_calls || []).map(function (c, i) { return { id: c.id || "llamada_" + i, nombre: c.name, argumentos: argumentos(c.arguments) }; });
    }
    return { texto: limpio(texto), llamadas: calls.filter(function (c) { return c.nombre; }), uso: r.usage || null };
  }

  function crearClienteWorkersAI(ai) {
    return {
      modelo: MODELO,
      chat: async function (p) {
        var entrada = { messages: p.mensajes, max_completion_tokens: p.max_tokens || 700, temperature: 0.2,
          chat_template_kwargs: { enable_thinking: false } };
        if (p.herramientas && p.herramientas.length) {
          entrada.tools = comoTools(p.herramientas);
          entrada.tool_choice = p.eleccion || "auto";
        }
        return normalizar(await ai.run(p.modelo || MODELO, entrada));
      }
    };
  }

  // ¿El error de Workers AI es por la cuota gratuita del día? (código 4006, «daily free allocation»).
  function esCuotaAgotada(e) { return /4006|daily free allocation|neurons?\b|quota/i.test(String(e && (e.message || e))); }

  return { MODELO: MODELO, crearClienteWorkersAI: crearClienteWorkersAI, normalizar: normalizar, comoTools: comoTools, esCuotaAgotada: esCuotaAgotada };
})();

if (typeof module !== "undefined") module.exports = AsistenteLLM;
